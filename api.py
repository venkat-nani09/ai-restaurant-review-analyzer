import os
import time
from typing import Literal

from ddgs import DDGS
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()

app = FastAPI(title="Customer Feedback Analyzer API")
client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))


# --- Pydantic Models (Data Contracts) ---

class ReviewRequest(BaseModel):
    text: str


class Analysis(BaseModel):
    label: Literal["positive", "negative", "neutral"]
    score: int = Field(ge=1, le=5)
    theme: str


class RestaurantLookupRequest(BaseModel):
    name: str = Field(min_length=2)
    location: str = Field(min_length=2)


class ThemeInsight(BaseModel):
    theme: str
    label: Literal["positive", "negative", "neutral"]
    score: int = Field(ge=1, le=5)
    summary: str


class RestaurantReport(BaseModel):
    found: bool
    name: str | None = None
    location: str | None = None
    cuisine: str | None = None
    overall_rating: str | None = None
    overall_score: int | None = Field(default=None, ge=1, le=5)
    overall_label: Literal["positive", "negative", "neutral"] | None = None
    general_info: str | None = None
    insights: list[ThemeInsight] = []
    suggestions: list[str] = []
    sources: list[str] = []
    message: str | None = None


# --- Endpoints ---

@app.post("/analyze", response_model=Analysis)
def analyze(review: ReviewRequest):
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=(
            "Analyze this customer review:\n"
            "- label must be 'positive', 'negative', or 'neutral'.\n"
            "- score must be an integer between 1 (very negative) and 5 (very positive).\n"
            "- theme must be a concise 1-word category (e.g. 'food', 'delivery', 'service', 'price', 'ambiance', 'hygiene').\n"
            f"Review: {review.text}\n"
        ),
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=Analysis,
        ),
    )
    return response.parsed


@app.post("/lookup-restaurant", response_model=RestaurantReport)
def lookup_restaurant(req: RestaurantLookupRequest):
    try:
        # 1. RETRIEVE: Fast, free live web search via DuckDuckGo (10s timeout)
        print(f"1) Searching web for: {req.name} {req.location}")
        snippets = []
        sources = []
        with DDGS(timeout=10) as ddgs:
            q = f"{req.name} {req.location} restaurant reviews zomato google"
            for r in ddgs.text(q, max_results=6):
                url = r.get("href") or ""
                title = r.get("title") or ""
                body = r.get("body") or ""
                if body:
                    snippets.append(f"Title: {title}\nURL: {url}\nSnippet: {body}")
                    if url.startswith("http") and url not in sources:
                       sources.append(url)

        print(f"2) Found {len(snippets)} snippets.")

        if not snippets:
            return RestaurantReport(
                found=False,
                message="Restaurant not found. Please copy and paste the exact restaurant name from Google Maps or Google Search.",
                sources=[],
            )

        context_text = "\n\n---\n\n".join(snippets)

        # 2. AUGMENT + GENERATE: Structured JSON grounded strictly in search snippets
        prompt = f"""
You are a restaurant review analyst. Use ONLY the web search snippets below.
Target restaurant: {req.name}
Target location: {req.location}

Web Search Snippets:
{context_text}

STRICT RULES:
1. If the snippets do NOT clearly match this restaurant at this location, set found=false and set message="Restaurant not found. Please copy and paste the exact restaurant name from Google Maps or Google Search."
2. If found=true, summarize ONLY facts and review themes present in the snippets. Never invent fake quotes or ratings.
3. Provide 4 to 6 distinct theme insights with a 1-word theme (e.g. food, delivery, service, price, ambiance, hygiene), label ('positive', 'neutral', or 'negative'), score (1-5), and a 1-sentence summary.
4. Provide 2 to 3 short, actionable improvement suggestions based on recurring complaints (or general growth tips if mostly positive).
"""
        response = None
        last_err = None
        for model_name in ("gemini-3.5-flash-lite", "gemini-2.5-flash"):
            for attempt in range(2):
                try:
                    print(f"3) Calling {model_name} (attempt {attempt + 1})...")
                    response = client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=RestaurantReport,
                            temperature=0.2,
                        ),
                    )
                    break
                except Exception as err:
                    last_err = err
                    print(f"   -> {model_name} failed: {err}")
                    if "503" in str(err) or "429" in str(err):
                        time.sleep(2)
                        continue
                    raise
            if response is not None:
                break
            raise last_err

        report = response.parsed
        report.sources = sources if report.found else []
        if not report.found and not report.message:
            report.message = "Restaurant not found. Please copy and paste the exact restaurant name from Google Maps or Google Search."
        print("4) Done!")
        return report

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lookup failed: {e}")