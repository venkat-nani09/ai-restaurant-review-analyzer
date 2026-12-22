from collections import Counter
import csv
import io
from pathlib import Path
import requests
import streamlit as st

from database import init_db, save_results, load_history, DB_FILE

ANALYZE_URL = "http://127.0.0.1:8000/analyze"
LOOKUP_URL = "http://127.0.0.1:8000/lookup-restaurant"

BADGE_MAP = {
    "positive": "🟢 positive",
    "neutral": "🟡 neutral",
    "negative": "🔴 negative",
    "error": "⚪ error",
}

PILL_CLASS = {
    "positive": "pill-pos",
    "neutral": "pill-neu",
    "negative": "pill-neg",
    "error": "pill-err",
}

SAMPLE_REVIEWS = [
    "The biryani tasted amazing and arrived piping hot!",
    "The food was bad and it became cold as it was delivered 20mins late",
    "Great ambiance and friendly staff, though prices are a bit high.",
    "Packaging leaked everywhere and the curry spilled inside the bag.",
    "Average food, nothing special, but quick service.",
    "Best dosa in town! Definitely ordering again.",
]

st.set_page_config(
    page_title="AI Restaurant Review Analyzer",
    page_icon="🔎",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    }

    /* Warm restaurant-themed background (espresso + candlelit amber glow) */
    .stApp {
        background:
            radial-gradient(circle at 12% 8%, rgba(245, 158, 11, 0.14), transparent 36%),
            radial-gradient(circle at 88% 16%, rgba(234, 88, 12, 0.12), transparent 34%),
            radial-gradient(circle at 50% 95%, rgba(180, 83, 9, 0.10), transparent 40%),
            linear-gradient(160deg, #14100d 0%, #1c1410 48%, #110d0b 100%) !important;
        background-attachment: fixed;
    }

    /* Hide left sidebar, toggle arrow, top Deploy button, menu & footer */
    [data-testid="stSidebar"],
    [data-testid="collapsedControl"],
    [data-testid="stSidebarCollapsedControl"],
    [data-testid="stAppDeployButton"],
    [data-testid="stToolbarActions"],
    #MainMenu,
    footer,
    header[data-testid="stHeader"] {
        display: none !important;
        visibility: hidden !important;
    }

    .block-container {
        padding-top: 2.2rem !important;
        padding-bottom: 3rem;
        max-width: 1180px;
    }

    /* Hero banner */
    .hero-box {
        background: linear-gradient(135deg, rgba(245, 158, 11, 0.14), rgba(234, 88, 12, 0.08));
        border: 1px solid rgba(245, 158, 11, 0.24);
        border-radius: 16px;
        padding: 22px 26px;
        margin-bottom: 18px;
    }
    .hero-title {
        font-size: 2rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        margin: 0 0 6px 0;
        color: #fef3c7;
    }
    .hero-sub {
        font-size: 0.96rem;
        color: #e7e5e4;
        margin: 0;
        line-height: 1.5;
    }
    .hero-badge {
        display: inline-block;
        margin-top: 12px;
        margin-right: 6px;
        padding: 3px 10px;
        font-size: 0.74rem;
        font-weight: 600;
        color: #fcd34d;
        background: rgba(245, 158, 11, 0.12);
        border: 1px solid rgba(245, 158, 11, 0.30);
        border-radius: 999px;
    }

    /* Equal-height KPI cards (no text truncation!) */
    .kpi-grid {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 14px;
        margin: 10px 0 16px 0;
    }
    .kpi-card {
        background: linear-gradient(180deg, rgba(39, 28, 22, 0.84), rgba(22, 16, 13, 0.88));
        border: 1px solid rgba(245, 158, 11, 0.22);
        border-top: 3px solid #f59e0b;
        border-radius: 14px;
        padding: 16px 18px;
        display: flex;
        flex-direction: column;
        justify-content: flex-start;
        min-height: 112px;
        box-shadow: 0 6px 20px rgba(0, 0, 0, 0.28);
    }
    .kpi-label {
        font-size: 0.74rem;
        font-weight: 600;
        color: #d6c5b3;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        margin-bottom: 8px;
    }
    .kpi-value {
        font-size: 1.12rem;
        font-weight: 700;
        color: #fef3c7;
        line-height: 1.38;
        word-break: break-word;
    }

    /* About / info card */
    .info-card {
        background: rgba(34, 24, 19, 0.80);
        border: 1px solid rgba(245, 158, 11, 0.20);
        border-left: 4px solid #f59e0b;
        border-radius: 12px;
        padding: 16px 20px;
        margin: 6px 0 22px 0;
        line-height: 1.55;
        color: #f5f0e8;
    }

    /* Full-width review / theme insight cards (zero clipping!) */
    .insight-card {
        background: rgba(34, 24, 19, 0.82);
        border: 1px solid rgba(245, 158, 11, 0.16);
        border-radius: 12px;
        padding: 14px 18px;
        margin-bottom: 10px;
    }
    .insight-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        flex-wrap: wrap;
        margin-bottom: 8px;
    }
    .insight-theme {
        font-size: 0.98rem;
        font-weight: 700;
        color: #fef3c7;
        text-transform: capitalize;
    }
    .pill {
        font-size: 0.76rem;
        font-weight: 600;
        padding: 3px 10px;
        border-radius: 999px;
    }
    .pill-pos { background: rgba(16, 185, 129, 0.16); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.35); }
    .pill-neu { background: rgba(245, 158, 11, 0.16); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.35); }
    .pill-neg { background: rgba(239, 68, 68, 0.16); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.35); }
    .pill-err { background: rgba(148, 163, 184, 0.16); color: #cbd5e1; border: 1px solid rgba(148, 163, 184, 0.30); }
    .score-row {
        display: flex;
        align-items: center;
        gap: 10px;
        margin-bottom: 8px;
    }
    .score-track {
        flex: 1;
        height: 7px;
        background: rgba(245, 158, 11, 0.14);
        border-radius: 999px;
        overflow: hidden;
    }
    .score-fill {
        height: 100%;
        border-radius: 999px;
        background: linear-gradient(90deg, #ea580c, #f59e0b);
    }
    .score-num {
        font-size: 0.80rem;
        font-weight: 600;
        color: #e7e5e4;
        min-width: 38px;
        text-align: right;
    }
    .insight-text {
        font-size: 0.93rem;
        color: #f5f0e8;
        line-height: 1.55;
        margin: 0;
        word-break: break-word;
    }

    /* Primary button */
    button[kind="primary"] {
        background: linear-gradient(135deg, #ea580c, #d97706) !important;
        border: none !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
        color: #fff !important;
        transition: transform 0.15s ease, box-shadow 0.15s ease;
    }
    button[kind="primary"]:hover {
        transform: translateY(-1px);
        box-shadow: 0 6px 16px rgba(234, 88, 12, 0.38);
    }

    /* Clean tab styling */
    button[data-baseweb="tab"] {
        font-weight: 600;
        padding: 10px 18px;
        border-radius: 10px 10px 0 0;
    }

    @media (max-width: 900px) {
        .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def render_review_cards(items):
    """Render full-width untruncated review/insight cards with score bars."""
    cards_html = ""
    for item in items:
        lbl = str(item.get("label", "neutral")).lower().strip()
        score = int(item.get("score", 0))
        pct = max(0, min(100, score * 20))
        theme = item.get("theme", "general")
        text = item.get("text", "")
        cards_html += f"""
        <div class="insight-card">
            <div class="insight-top">
                <span class="insight-theme">{theme}</span>
                <span class="pill {PILL_CLASS.get(lbl, 'pill-neu')}">{BADGE_MAP.get(lbl, lbl)}</span>
            </div>
            <div class="score-row">
                <div class="score-track"><div class="score-fill" style="width: {pct}%;"></div></div>
                <span class="score-num">{score} / 5</span>
            </div>
            <p class="insight-text">{text}</p>
        </div>
        """
    st.markdown(cards_html, unsafe_allow_html=True)


def _load_samples():
    sample_file = Path("sample_reviews.txt")
    st.session_state["reviews_input"] = (
        sample_file.read_text(encoding="utf-8")
        if sample_file.exists()
        else "\n".join(SAMPLE_REVIEWS)
    )


def _clear_reviews():
    st.session_state.pop("results", None)
    st.session_state["reviews_input"] = ""


init_db()

# --- Hero Header ---
st.markdown(
    """
    <div class="hero-box">
        <div class="hero-title">🔎 AI Restaurant Review Analyzer</div>
        <p class="hero-sub">Enter any restaurant and location to pull live public review signals, structured sentiment themes, and actionable fixes — or upload/paste raw customer reviews.</p>
        <span class="hero-badge">FastAPI</span>
        <span class="hero-badge">DuckDuckGo Mini-RAG</span>
        <span class="hero-badge">Gemini Structured JSON</span>
        <span class="hero-badge">Pydantic</span>
        <span class="hero-badge">SQLite</span>
        <span class="hero-badge">Streamlit</span>
    </div>
    """,
    unsafe_allow_html=True,
)

tab_lookup, tab_paste, tab_history = st.tabs([
    "🔎 Lookup Restaurant",
    "📝 Paste / Upload Reviews",
    "📚 Saved History",
])

# ==========================================
# TAB 1: AI Restaurant Lookup (Live Search)
# ==========================================
with tab_lookup:
    c1, c2, c3 = st.columns([2.2, 2.2, 1.2], vertical_alignment="bottom")
    rest_name = c1.text_input("Restaurant name", placeholder="e.g. Paradise Biryani")
    rest_location = c2.text_input("Location (area / city)", placeholder="e.g. Secunderabad, Hyderabad")
    lookup_clicked = c3.button("Search & Analyze", type="primary", use_container_width=True)

    if lookup_clicked:
        if not rest_name.strip() or not rest_location.strip():
            st.warning("Please enter both a restaurant name and its location.")
        else:
            with st.spinner(f"Searching the web for '{rest_name}' in {rest_location}..."):
                try:
                    resp = requests.post(
                        LOOKUP_URL,
                        json={"name": rest_name.strip(), "location": rest_location.strip()},
                        timeout=60,
                    )
                    if resp.status_code != 200:
                        st.error(f"Backend error ({resp.status_code}): {resp.text}")
                    else:
                        st.session_state["lookup_report"] = resp.json()
                except Exception as e:
                    st.error(f"Could not reach backend: {e}")

    report = st.session_state.get("lookup_report")
    if report:
        st.divider()
        if not report.get("found"):
            st.warning(
                report.get("message")
                or "Restaurant not found. Please copy and paste the exact restaurant name from Google Maps or Google Search."
            )
        else:
            st.markdown(
                f"""
                <div class="kpi-grid">
                    <div class="kpi-card">
                        <div class="kpi-label">Restaurant</div>
                        <div class="kpi-value">{report.get("name") or rest_name}</div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-label">Public Rating</div>
                        <div class="kpi-value">{report.get("overall_rating") or "Not listed"}</div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-label">Overall Sentiment</div>
                        <div class="kpi-value">{BADGE_MAP.get(report.get("overall_label"), report.get("overall_label") or "N/A")}</div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-label">Cuisine</div>
                        <div class="kpi-value">{report.get("cuisine") or "N/A"}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            st.markdown(
                f'<div class="info-card"><strong>About:</strong> {report.get("general_info") or "No summary available."}'
                f'<br><small>Location: {report.get("location") or rest_location}</small></div>',
                unsafe_allow_html=True,
            )

            insights = report.get("insights") or []
            if insights:
                ch1, ch2 = st.columns(2)
                with ch1:
                    st.caption("Theme Sentiment Breakdown")
                    sent_counts = Counter(i["label"] for i in insights)
                    st.bar_chart(
                        {
                            "Sentiment": ["positive", "neutral", "negative"],
                            "Count": [
                                sent_counts.get("positive", 0),
                                sent_counts.get("neutral", 0),
                                sent_counts.get("negative", 0),
                            ],
                        },
                        x="Sentiment",
                        y="Count",
                    )
                with ch2:
                    st.caption("Theme Scores (1–5)")
                    st.bar_chart(
                        {
                            "Theme": [i["theme"] for i in insights],
                            "Score": [i["score"] for i in insights],
                        },
                        x="Theme",
                        y="Score",
                    )

                st.subheader("What Customers Say")
                render_review_cards([
                    {
                        "theme": i["theme"],
                        "label": i["label"],
                        "score": i["score"],
                        "text": i["summary"],
                    }
                    for i in insights
                ])

                if st.button("💾 Save insights to database", key="save_lookup"):
                    rows_to_save = [
                        {
                            "review": f"[{report.get('name')}] {i['summary']}",
                            "label": i["label"],
                            "score": i["score"],
                            "theme": i["theme"],
                        }
                        for i in insights
                    ]
                    save_results(rows_to_save)
                    st.success(f"Saved {len(rows_to_save)} grounded insight(s) to {DB_FILE}!")

            suggestions = report.get("suggestions") or []
            if suggestions:
                st.subheader("Actionable Improvements")
                for s in suggestions:
                    st.write(f"- {s}")

            sources = report.get("sources") or []
            if sources:
                with st.expander(f"🔗 Verified Web Sources ({len(sources)})"):
                    for url in sources:
                        st.markdown(f"- [{url}]({url})")

# ==========================================
# TAB 2: Batch Analyze Pasted or Uploaded Reviews
# ==========================================
with tab_paste:
    reviews_text = st.text_area(
        "Paste customer reviews (one review per line)",
        key="reviews_input",
        height=160,
        placeholder="The biryani was amazing!\nDelivery took 90 minutes and arrived cold.",
    )

    uploaded_file = st.file_uploader(
        "Or upload a local file (.txt — one review per line, or .csv)",
        type=["txt", "csv"],
    )

    b1, b2, b3, _ = st.columns([1.3, 1.8, 1.2, 3.5])
    analyze_clicked = b1.button("🚀 Analyze", type="primary", use_container_width=True)
    b2.button("Load sample reviews", on_click=_load_samples, use_container_width=True)
    b3.button("Clear", on_click=_clear_reviews, use_container_width=True)

    if analyze_clicked:
        if uploaded_file is not None:
            raw = uploaded_file.read().decode("utf-8", errors="ignore")
            if uploaded_file.name.lower().endswith(".csv"):
                reader = csv.DictReader(io.StringIO(raw))
                col = next(
                    (c for c in (reader.fieldnames or []) if c.lower().strip() in ("review", "text", "comment", "feedback")),
                    (reader.fieldnames or [None])[0],
                )
                reviews = [row[col].strip() for row in reader if col and row.get(col, "").strip()]
            else:
                reviews = [line.strip() for line in raw.splitlines() if line.strip()]
        else:
            reviews = [line.strip() for line in reviews_text.splitlines() if line.strip()]

        if not reviews:
            st.warning("Paste at least one review, upload a file, or click **Load sample reviews**.")
        else:
            results = []
            progress = st.progress(0, text="Starting analysis...")
            for idx, review in enumerate(reviews, start=1):
                progress.progress(idx / len(reviews), text=f"Analyzing review {idx} of {len(reviews)}...")
                try:
                    response = requests.post(ANALYZE_URL, json={"text": review}, timeout=30)
                    response.raise_for_status()
                    data = response.json()
                    results.append({
                        "review": review,
                        "label": data["label"].lower().strip(),
                        "score": int(data["score"]),
                        "theme": data["theme"].strip(),
                    })
                except Exception as e:
                    st.error(f"Review {idx} failed: {e}")
                    results.append({"review": review, "label": "error", "score": 0, "theme": "error"})
            progress.empty()
            st.session_state["results"] = results

    if st.session_state.get("results"):
        results = st.session_state["results"]
        valid = [r for r in results if r["label"] != "error"]

        st.divider()
        if valid:
            scores = [r["score"] for r in valid]
            pos = sum(1 for r in valid if r["label"] == "positive")
            neg = sum(1 for r in valid if r["label"] == "negative")
            top_theme = Counter(r["theme"] for r in valid).most_common(1)[0][0]

            st.markdown(
                f"""
                <div class="kpi-grid">
                    <div class="kpi-card">
                        <div class="kpi-label">Reviews Analyzed</div>
                        <div class="kpi-value">{len(results)}</div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-label">Average Score</div>
                        <div class="kpi-value">{sum(scores)/len(scores):.1f} / 5</div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-label">% Positive</div>
                        <div class="kpi-value">{round(pos/len(valid)*100)}% ({neg} negative)</div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-label">Top Theme</div>
                        <div class="kpi-value">{top_theme}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        sentiment_filter = st.selectbox("Filter by sentiment", ["All", "positive", "neutral", "negative", "error"])
        filtered = results if sentiment_filter == "All" else [r for r in results if r["label"] == sentiment_filter]

        render_review_cards([
            {
                "theme": r["theme"],
                "label": r["label"],
                "score": r["score"],
                "text": r["review"],
            }
            for r in filtered
        ])

        a1, a2, _ = st.columns([1.6, 1.4, 4])
        if a1.button("💾 Save to database", key="save_paste", use_container_width=True):
            save_results(results)
            st.success(f"Saved {len(results)} review(s) to {DB_FILE}!")

        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=["review", "label", "score", "theme"])
        writer.writeheader()
        writer.writerows(results)
        a2.download_button("⬇️ Export CSV", data=buf.getvalue(), file_name="analyzed_reviews.csv", mime="text/csv", use_container_width=True)

# ==========================================
# TAB 3: Saved SQLite History
# ==========================================
with tab_history:
    history = load_history()
    if history:
        st.caption(f"Showing **{len(history)}** saved row(s) from `{DB_FILE}`.")
        render_review_cards([
            {
                "theme": r[3],
                "label": r[1],
                "score": r[2],
                "text": r[0],
            }
            for r in history
        ])
    else:
        st.info("Nothing saved yet. Run a lookup or paste reviews, then click **Save to database**.")