# AI Restaurant Review Analyzer

A full-stack Gen AI web app that turns scattered restaurant feedback into structured sentiment scores, theme insights, and actionable improvements.

## Features

- **Live Restaurant Lookup (Mini-RAG):** Enter a restaurant name and location. Retrieves live public web snippets via DuckDuckGo (`ddgs`), grounds Gemini's response strictly in those snippets, validates output with Pydantic (`RestaurantReport`), suggests actionable fixes, and lists real clickable source URLs. Includes a `found=false` guard so unknown restaurants prompt the user instead of hallucinating.
- **Batch Paste & File Upload:** Paste multiple reviews or upload local `.txt` / `.csv` files for line-by-line sentiment classification (`positive` / `neutral` / `negative`), `1–5` scoring, theme tagging, sentiment filtering, and CSV export.
- **Resilient Backend:** Automatic retry + model fallback (`gemini-3.5-flash-lite` → `gemini-2.5-flash`) to handle temporary `429`/`503` spikes, plus strict `Literal` and `Field(ge=1, le=5)` Pydantic validation.
- **Persistent History:** Saves analyzed reviews and grounded insights locally to SQLite (`feedback.db`) and displays them in a dedicated History tab.
- **Custom Dark Dashboard UI:** Warm espresso-and-amber Streamlit interface with equal-height KPI cards, sentiment/theme bar charts, and untruncated review cards with visual score bars.

## Tech Stack

- **Backend:** Python, FastAPI, Pydantic, `google-genai`, `ddgs`, `python-dotenv`
- **Database:** SQLite (`sqlite3`)
- **Frontend:** Streamlit, `requests`, custom CSS

## Architecture

`Streamlit (app.py)` → `FastAPI (api.py)` → `DuckDuckGo Retrieval + Gemini Structured JSON`  
`Streamlit Save` → `database.py` → `SQLite (feedback.db)`

## Run Locally

1. Clone this repository:
   ```bash
   git clone [https://github.com/venkat-nani09/ai-restaurant-review-analyzer.git](https://github.com/venkat-nani09/ai-restaurant-review-analyzer.git)
   cd ai-restaurant-review-analyzer
   ```
