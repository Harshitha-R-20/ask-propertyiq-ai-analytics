"""Ask PropertyIQ — polished Streamlit text-to-SQL demo.

Uses eight publicly released locality-level summaries only. Generated queries are
executed by the existing sql_guard module against read-only SQLite.
"""
from __future__ import annotations

import html
import os
import sqlite3
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from sql_guard import UnsafeQuery, execute_query, normalize_sql

ROOT = Path(__file__).resolve().parent
DB = ROOT / "propertyiq_demo.db"
MODEL = "gemini-3.5-flash-lite"
PROJECT_URL = "https://github.com/Harshitha-R-20/property-iq-bengaluru-real-estate"

st.set_page_config(page_title="Ask PropertyIQ | AI Real Estate Analytics", page_icon="🏙️", layout="wide", initial_sidebar_state="collapsed")

PRESETS = {
    "Which locality has the highest area-adjusted rental yield?": """
SELECT locality, area_adjusted_yield_pct AS yield_pct, sample_quality
FROM investment_summary ORDER BY area_adjusted_yield_pct DESC LIMIT 8""",
    "Compare median rent per sq ft across localities": """
SELECT locality, median_rent_per_sqft AS rent_inr_per_sqft_month
FROM investment_summary ORDER BY rent_inr_per_sqft_month DESC""",
    "Which localities have the lowest median sale price per sq ft?": """
SELECT locality, median_price_per_sqft AS sale_price_inr_per_sqft
FROM investment_summary ORDER BY sale_price_inr_per_sqft ASC""",
    "Show rental and sale sample counts by locality": """
SELECT locality, property_count_rental, property_count_sale
FROM investment_summary ORDER BY locality""",
    "Compare the two rental yield methods": """
SELECT locality, gross_rental_yield_pct AS absolute_median_yield_pct,
       area_adjusted_yield_pct
FROM investment_summary ORDER BY area_adjusted_yield_pct DESC""",
}

BUSINESS_NOTES = """
- One table: investment_summary, one row for each of 8 localities.
- This is aggregate 2BHK listing data; no individual apartment, address, furnishing or listing URLs.
- Use area_adjusted_yield_pct to rank estimated area-adjusted gross yields.
- area_adjusted_yield_pct = 12 * median_rent_per_sqft / median_price_per_sqft * 100.
- gross_rental_yield_pct uses absolute median rent divided by median asking sale price.
- No MEDIAN() aggregate in built-in SQLite; medians are already calculated.
- Rental and sale observations are separate snapshots, not matched units.
- Prices are asking prices, not completed sale transactions; samples are non-random.
- Do not imply forecasts, causal metro effects, unit-level findings, actual investment returns or net yields.
- If the user requests unavailable data, return CANNOT_ANSWER.
"""

CSS = """
<style>
:root{
 --forest:#103e2a; --forest-deep:#082b1d; --forest-soft:#1f6245;
 --lime:#d7f16e; --ink:#162c22; --muted:#65776c;
 --border:#e1e9df; --paper:#f6f8f2; --card:#ffffff;
}
html,body,[class*="css"],.stApp {font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;}
.stApp {background:linear-gradient(160deg,#f5f8f1 0%,#f9faf6 47%,#eff5eb 100%);color:var(--ink);}
.block-container {max-width:1240px;padding-top:2rem;padding-bottom:3.5rem;}
h1,h2,h3,h4 {color:var(--ink);letter-spacing:-.035em;font-weight:750;}
p, label, [data-testid="stMarkdownContainer"] {color:var(--ink);}
[data-testid="stCaptionContainer"],.stCaption {color:#6d8073;}
[data-testid="stHeader"] {background:rgba(246,248,242,.93);}
[data-testid="stSidebar"] {background:#fff;border-right:1px solid #e4eadf;}
[data-testid="stSidebar"] h3,[data-testid="stSidebar"] h4 {color:var(--forest);}
[data-testid="stSidebar"] [data-testid="stMetricValue"] {color:var(--forest);}
[data-testid="stSidebar"] [data-testid="stMetricLabel"] {color:#5a7763;}
[data-testid="stSidebar"] hr {border-color:#e9eee5;}
[data-testid="stSidebar"] .stButton button,[data-testid="stSidebar"] .stLinkButton a {border-radius:12px;}
.hero {
 display:flex;align-items:center;justify-content:space-between;gap:2rem;
 padding:2rem 2.3rem;border-radius:26px;
 background:radial-gradient(circle at 87% 12%,#28654c 0%,transparent 42%),linear-gradient(125deg,#103d29,#082b1d);
 box-shadow:0 14px 34px rgba(16,62,42,.12);
 margin-bottom:1.45rem;color:#fff;overflow:hidden;
}
.hero-main{flex:1;min-width:0;}
.eyebrow{letter-spacing:.17em;font-size:.70rem;font-weight:800;color:#cce9a0;text-transform:uppercase;margin-bottom:.6rem;}
.hero h1{font-size:clamp(2.3rem,3.7vw,3.7rem);color:#fff;font-weight:800;line-height:1.08;margin:.1rem 0 .8rem;}
.hero p{color:#d5e4d5;font-size:1.03rem;max-width:590px;line-height:1.65;margin:0 0 1rem;}
.pill{display:inline-block;border-radius:99px;background:rgba(255,255,255,.09);border:1px solid rgba(255,255,255,.18);padding:.33rem .75rem;margin:.17rem .3rem .12rem 0;color:#e5f0e5;font-size:.75rem;font-weight:700;}
.hero-widget{width:240px;min-width:205px;border:1px solid rgba(255,255,255,.2);border-radius:21px;background:rgba(255,255,255,.11);padding:1.2rem;box-shadow:inset 0 1px 0 rgba(255,255,255,.13);}
.hero-widget .micro{color:#c9dfce;font-size:.76rem;font-weight:650;letter-spacing:.04em;}
.hero-widget .hero-number{font-size:2.6rem;color:#e2f783;font-weight:850;letter-spacing:-.06em;margin:.5rem 0;}
.hero-widget .hero-sub{color:#dfebe0;font-size:.81rem;}
.hero-widget .hero-tag{display:inline-block;margin-top:1rem;padding:.4rem .68rem;border-radius:99px;background:#d7f16e;color:#193a21;font-size:.73rem;font-weight:800;}
.kpi{min-height:132px;border:1px solid var(--border);background:#fff;border-radius:20px;padding:1.25rem 1.35rem;margin-bottom:.8rem;box-shadow:0 6px 20px rgba(19,57,35,.035);position:relative;overflow:hidden;}
.kpi:before{content:"";position:absolute;top:0;left:0;width:100%;height:4px;background:linear-gradient(90deg,#bdda72,#d9efab);}
.kpi .label{font-size:.78rem;letter-spacing:.02em;color:#65786c;font-weight:650;}
.kpi .value{font-size:2rem;font-weight:850;color:#133e2a;margin:.4rem 0 .2rem;line-height:1.2;letter-spacing:-.045em;}
.kpi .detail{font-size:.76rem;color:#7d8e80;}
.answer{border:1px solid #c3e0c4;background:linear-gradient(125deg,#ffffff,#f1f8ed);border-radius:22px;padding:1.55rem 1.7rem;margin:1.2rem 0 1rem;box-shadow:0 7px 24px rgba(22,67,39,.055);}
.answer .eyebrow{color:#2c7951;}
.answer h2{color:#153c2a;font-size:1.85rem;margin:.25rem 0 .65rem;}
.answer p{margin:0;color:#456452;line-height:1.7;}
.stButton button[kind="primary"]{background:#123f2d;color:#fff;border:none;border-radius:13px;padding:.72rem 1.5rem;font-weight:750;box-shadow:0 5px 15px rgba(8,54,32,.13);}
.stButton button[kind="primary"]:hover{background:#235f42;color:#fff;border:none;}
.stButton button[kind="secondary"],.stDownloadButton button{background:#fff;color:#12442d;border:1px solid #cbdacb;border-radius:12px;}
[data-testid="stTabs"] button{font-weight:700;color:#6d7c6d;}
[data-testid="stTabs"] button[aria-selected="true"]{color:#13573a;}
[data-testid="stTabs"] [data-baseweb="tab-highlight"]{background:#2e8657;}
[data-testid="stTextInput"] input,[data-baseweb="select"]>div{background:#fff;border-radius:12px;color:#153d29;border-color:#d5e2d5;}
[data-testid="stDataFrame"],[data-testid="stAlert"]{border-radius:15px;overflow:hidden;}
div[data-testid="stVerticalBlockBorderWrapper"]{border-radius:18px;}
.divider-note{font-size:.80rem;color:#697e6c;}
@media(max-width:800px){.hero{padding:1.4rem;gap:1rem;}.hero-widget{min-width:145px;width:170px;padding:.9rem;}.hero-widget .hero-number{font-size:2rem;}}
@media(max-width:620px){.block-container{padding-top:1.1rem;}.hero{display:block;border-radius:21px;padding:1.4rem;}.hero h1{font-size:2.4rem;}.hero-widget{width:auto;margin-top:1.2rem;}.kpi{min-height:112px;}.answer{padding:1.2rem;}.answer h2{font-size:1.45rem;}}

/* Readability and contrast improvements */
html,body,.stApp{font-size:17px;line-height:1.55;}
.block-container{padding-top:4.7rem !important;}
.stApp h2,.stApp h3{font-weight:800;}
.stApp p,.stApp li{font-size:1.04rem;line-height:1.7;}
[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] p,.stCaption{font-size:.94rem !important;color:#506b58 !important;line-height:1.6;}
[data-testid="stSidebar"] [data-testid="stMetricValue"]{font-size:2.12rem !important;font-weight:800;}
[data-testid="stSidebar"] [data-testid="stMetricLabel"],[data-testid="stSidebar"] p{font-size:.96rem !important;line-height:1.7;}
[data-testid="stSidebar"] h3,[data-testid="stSidebar"] h4{font-size:1.13rem;}
.hero{padding:2.1rem 2.25rem;align-items:center;}
.hero h1{font-size:clamp(2.25rem,3.3vw,3.45rem);line-height:1.15;color:#fff !important;}
.hero p{font-size:1.12rem !important;line-height:1.7;color:#e2f1e5 !important;}
.hero .eyebrow{font-size:.80rem;}
.hero .pill{font-size:.86rem;}
.hero-widget .micro{font-size:.87rem;}
.hero-widget .hero-sub{font-size:.94rem;}
.kpi{min-height:143px;}
.kpi .label{font-size:.95rem;color:#405e4a;font-weight:750;}
.kpi .value{font-size:2.2rem;}
.kpi .detail{font-size:.90rem;color:#586e5e;}
.answer h2{font-size:2rem;}
.answer p{font-size:1.07rem;color:#31513e;}
/* Streamlit primary button: enforce readable white text, including nested Markdown. */
.stApp div.stButton > button[kind="primary"],
.stApp div.stButton > button[data-testid="stBaseButton-primary"]{
  background:#17613f !important;
  color:#fff !important;
  border:2px solid #17613f !important;
  min-height:52px;
  padding:.8rem 1.85rem !important;
  border-radius:14px !important;
  box-shadow:0 7px 18px rgba(18,75,46,.17);
  font-size:1.05rem !important;
  font-weight:800 !important;
  opacity:1 !important;
}
.stApp div.stButton > button[kind="primary"] *,
.stApp div.stButton > button[data-testid="stBaseButton-primary"] *,
.stApp div.stButton > button[kind="primary"] p,
.stApp div.stButton > button[data-testid="stBaseButton-primary"] p{
  color:#fff !important;
  font-size:1.05rem !important;
  font-weight:800 !important;
  opacity:1 !important;
}
.stApp div.stButton > button[kind="primary"]:hover,
.stApp div.stButton > button[data-testid="stBaseButton-primary"]:hover{
  background:#237d54 !important;
  border-color:#237d54 !important;
}
.stApp div.stButton > button[kind="primary"]:focus-visible{outline:3px solid #b6e89c;outline-offset:3px;}
[data-testid="stTextInput"] input,[data-baseweb="select"]>div{
  min-height:49px;
  font-size:1.02rem !important;
  color:#193e2a !important;
}
[data-testid="stTextInput"] label,[data-testid="stSelectbox"] label{font-size:1rem !important;font-weight:700 !important;color:#234834 !important;}
[data-testid="stTabs"] button{font-size:1rem !important;}
@media(max-width:620px){
 .block-container{padding-top:3.8rem !important;}
 .hero h1{font-size:2.2rem;}
 .hero p{font-size:1.02rem !important;}
 .kpi{min-height:120px;}
}

/* Polished responsive application layout */
.block-container{max-width:1190px;padding-top:5.1rem !important;padding-left:clamp(1.1rem,3vw,2.3rem);padding-right:clamp(1.1rem,3vw,2.3rem);}
.metrics-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1rem;margin:1rem 0 2rem;}
.metrics-grid .kpi{min-width:0;min-height:129px;margin:0;padding:1.15rem;}
.metrics-grid .kpi .value{font-size:clamp(1.7rem,2.4vw,2.15rem);}
.metrics-grid .kpi .label{font-size:.93rem;}
.metrics-grid .kpi .detail{font-size:.84rem;}
.hero{position:relative;gap:1.4rem;padding:1.9rem 2rem;}
.hero-main{min-width:0;flex:1 1 0;}
.hero h1{font-size:clamp(2.2rem,3.05vw,3.35rem) !important;line-height:1.17;margin:.22rem 0 .8rem;overflow-wrap:break-word;}
.hero-widget{width:205px;min-width:185px;flex-shrink:0;}
/* All button text retains contrast while button remains compact on desktop. */
.stApp div.stButton > button[kind="primary"],.stApp div.stButton > button[data-testid="stBaseButton-primary"]{min-width:220px;max-width:100%;min-height:50px;}
.stApp div.stButton > button[kind="primary"] p,.stApp div.stButton > button[data-testid="stBaseButton-primary"] p{color:#fff !important;}
[data-testid="stTextInput"] input{font-size:1.03rem !important;}
[data-testid="stSelectbox"] [data-baseweb="select"]{max-width:100%;}
[data-testid="stSidebar"]{width:min(300px,90vw) !important;}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p{color:#597364 !important;}
/* Readable, responsive stacked form. Avoid horizontally compressed controls. */
@media(max-width:930px){
 .metrics-grid{grid-template-columns:repeat(2,minmax(0,1fr));}
 .hero-widget{width:168px;min-width:158px;padding:1rem;}
}
@media(max-width:640px){
 .block-container{padding:4.2rem 1rem 2.5rem !important;}
 .hero{display:block;padding:1.5rem;border-radius:20px;margin-bottom:1rem;}
 .hero h1{font-size:clamp(1.95rem,8vw,2.45rem) !important;line-height:1.15;}
 .hero p{font-size:1.01rem !important;}
 .hero .eyebrow{font-size:.7rem;}
 .hero .pill{font-size:.76rem;padding:.3rem .6rem;}
 .hero-widget{display:flex;flex-wrap:wrap;align-items:center;column-gap:.65rem;row-gap:.15rem;width:100%;min-width:0;margin-top:1.1rem;padding:.85rem 1rem;border-radius:14px;}
 .hero-widget .micro{width:100%;font-size:.7rem;}
 .hero-widget .hero-number{font-size:1.85rem;margin:0;}
 .hero-widget .hero-sub{font-size:.84rem;flex:1;}
 .hero-widget .hero-tag{margin:0;font-size:.66rem;}
 .metrics-grid{gap:.65rem;margin:.75rem 0 1.5rem;}
 .metrics-grid .kpi{min-height:113px;padding:1rem .85rem;border-radius:15px;}
 .metrics-grid .kpi .label{font-size:.79rem;line-height:1.35;}
 .metrics-grid .kpi .value{font-size:1.8rem;margin:.35rem 0 .18rem;}
 .metrics-grid .kpi .detail{font-size:.74rem;line-height:1.3;}
 .stApp div.stButton > button[kind="primary"],.stApp div.stButton > button[data-testid="stBaseButton-primary"]{width:100% !important;min-width:0;}
 [data-testid="stButton"]{width:100%;}
 .answer{padding:1.1rem;border-radius:17px;}
 .answer h2{font-size:1.42rem;}
 .answer p{font-size:.96rem;}
 [data-testid="stTabs"]{overflow-x:auto;}
}
@media(max-width:360px){
 .metrics-grid{grid-template-columns:1fr;}
 .hero-widget .hero-tag{width:100%;text-align:center;}
}
</style>
"""


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def get_key() -> str:
    try:
        value = st.secrets.get("GEMINI_API_KEY", "")
    except (FileNotFoundError, KeyError):
        value = ""
    return value or os.environ.get("GEMINI_API_KEY", "")


@st.cache_data(show_spinner=False)
def get_snapshot():
    if not DB.exists():
        from build_db import build_database
        build_database(DB)
    cols, rows = execute_query(DB, "SELECT * FROM investment_summary ORDER BY locality")
    return pd.DataFrame(rows, columns=cols)


def get_schema():
    with sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True) as connection:
        results = connection.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='investment_summary'")
        return "\n".join(r[0] for r in results)


def question_to_sql(question: str) -> str:
    from google import genai
    from google.genai import types

    key = get_key()
    if not key:
        raise ValueError("Gemini is not connected yet. Choose a verified example, or set GEMINI_API_KEY in Streamlit secrets.")

    
    instruction = (
        "You are an expert real estate data analyst. "
        "Return exactly one read-only SQLite SELECT query, "
        "or the exact token CANNOT_ANSWER if the data is unavailable. "
        "Return SQL only, without markdown or explanations.\n"

        "DATABASE RULES:\n"
        "Use only the investment_summary table. "
        "Never invent columns or tables. "
        "Use only fields from the provided schema.\n"

        "ANALYTICS RULES:\n"
        "1. Always return relevant numerical values, not just locality names.\n"
        "2. For rental-yield questions, include locality, "
        "area_adjusted_yield_pct AS yield_pct, and sample_quality.\n"
        "3. For yield rankings, sort by area_adjusted_yield_pct DESC.\n"
        "4. For rent comparisons, include locality and median_rent.\n"
        "5. For sale-price comparisons, include locality and median_price_lakh.\n"
        "6. When filtering by a number, include the filtered column "
        "in the SELECT output.\n"
        "7. Use clear aliases such as yield_pct, rent_inr, price_lakh.\n"
        "8. Use LIMIT 20 for rankings unless another limit is requested.\n"
        "9. Never generate INSERT, UPDATE, DELETE, DROP or ALTER.\n"
        "10. Never invent individual apartment data or future predictions.\n"

        + get_schema()
        + "\nDefinitions:\n"
        + BUSINESS_NOTES
    )

    client = genai.Client(
    api_key=key,
    http_options=types.HttpOptions(
        retry_options=types.HttpRetryOptions(
            attempts=3,
            initial_delay=1.0,
            max_delay=8.0,
        )
    ),
)
    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=question[:800],
            config=types.GenerateContentConfig(
                system_instruction=instruction,
                temperature=0,
                max_output_tokens=1200,
            ),
        )
        raw = (response.text or "").strip()
    finally:
        client.close()
    if raw == "CANNOT_ANSWER":
        return raw
    return normalize_sql(raw)


def format_value(value, field):
    if pd.isna(value):
        return "N/A"
    if isinstance(value, (int, float)):
        name = field.lower()
        if "lakh" in name:
            return f"₹{value:,.2f} lakh"
        if "yield" in name or name.endswith("_pct"):
            return f"{value:,.2f}%"
        if "rent" in name or "price" in name:
            return f"₹{value:,.2f}" if "sqft" in name else f"₹{value:,.0f}"
        if float(value).is_integer():
            return f"{int(value):,}"
        return f"{value:,.2f}"
    return str(value)




def build_insight(df: pd.DataFrame, question: str):
    """Create explanations using actual SQLite query results."""

    if df.empty:
        return "No matching results", "No records matched your question."

    numeric_cols = df.select_dtypes(include="number").columns.tolist()
    label_col = "locality" if "locality" in df.columns else None

    if not numeric_cols:
        return (
            f"{len(df)} results",
            "Matching records are available in the Table tab."
        )

    # Prefer a metric relevant to the user's question.
    q = question.lower()

    if "yield" in q:
        preferred = ["yield_pct", "area_adjusted_yield_pct",
                     "gross_rental_yield_pct"]
    elif "rent" in q:
        preferred = ["median_rent", "rent_inr",
                     "median_rent_per_sqft"]
    elif "price" in q or "sale" in q or "cost" in q:
        preferred = ["median_price_lakh", "price_lakh",
                     "median_price_per_sqft"]
    else:
        preferred = []

    metric = next(
        (c for c in preferred if c in numeric_cols),
        numeric_cols[0]
    )

    def display_value(value):
        value = float(value)
        if "yield" in metric.lower():
            return f"{value:,.2f}%"
        if "lakh" in metric.lower():
            return f"₹{value:,.2f} lakh"
        if "rent" in metric.lower():
            return f"₹{value:,.0f}"
        if "price_per_sqft" in metric.lower():
            return f"₹{value:,.2f}/sq ft"
        return f"{value:,.2f}"

    # Rental yield questions
    if "yield" in metric.lower() and label_col:
        ordered = df.sort_values(metric, ascending=False)
        parts = [
            f"{row[label_col]} ({display_value(row[metric])})"
            for _, row in ordered.head(5).iterrows()
        ]

        if len(ordered) == 1:
            row = ordered.iloc[0]
            return (
                f"{row[label_col]} — {display_value(row[metric])}",
                "Estimated gross rental yield from the "
                "published locality-level asking-price data."
            )

        explanation = (
            f"{len(ordered)} localities match your question: "
            + ", ".join(parts) + "."
        )

        if len(ordered) > 5:
            explanation += " Showing the five highest returned yields."

        if "sample_quality" in ordered.columns:
            if ordered["sample_quality"].nunique() == 1:
                explanation += (
                    " All returned localities have a "
                    + str(ordered["sample_quality"].iloc[0]).lower()
                    + " classification."
                )

        return f"{len(ordered)} localities found", explanation

    # Two-locality comparisons for rent, price or other metrics
    if len(df) == 2 and label_col:
        ordered = df.sort_values(metric, ascending=False)
        higher = ordered.iloc[0]
        lower = ordered.iloc[1]

        high_val = float(higher[metric])
        low_val = float(lower[metric])
        difference = high_val - low_val

        pct = (
            (difference / low_val) * 100
            if low_val > 0 else None
        )

        if "lakh" in metric.lower():
            diff_text = f"₹{difference:,.2f} lakh"
        elif "rent" in metric.lower() or "price" in metric.lower():
            diff_text = f"₹{difference:,.2f}"
        else:
            diff_text = f"{difference:,.2f}"

        explanation = (
            f"{higher[label_col]}: {display_value(high_val)}; "
            f"{lower[label_col]}: {display_value(low_val)}. "
            f"The difference is {diff_text}"
        )

        if pct is not None:
            explanation += f" ({pct:.1f}% higher relative to the lower value)"

        explanation += ". Figures are from the collected asking-price sample."

        return (
    f"{higher[label_col]} has the higher median asking price"
    if "price" in metric.lower()
    else f"{higher[label_col]} has the higher median rent"
    if "rent" in metric.lower()
    else f"{higher[label_col]} has the higher value",
    explanation
)

    # Single-locality result
    if len(df) == 1:
        row = df.iloc[0]
        label = str(row[label_col]) if label_col else "Result"

        return (
            f"{label} — {display_value(row[metric])}",
            "Result retrieved from the SQLite dataset."
        )

    # General multi-row comparisons
    if label_col:
        ordered = df.sort_values(metric, ascending=False)
        top = ordered.iloc[0]

        return (
            f"{len(df)} localities compared",
            f"{top[label_col]} has the highest returned "
            f"{metric.replace('_', ' ')} at "
            f"{display_value(top[metric])}. "
            "See the Table and Chart tabs for the full comparison."
        )

    return (
        f"{len(df)} results",
        "The results are available in the Table and Chart tabs."
    )


def chart(df: pd.DataFrame):
    numeric = df.select_dtypes(include="number").columns.tolist()
    labels = [c for c in df.columns if c not in numeric and c.lower() != "sample_quality"]
    if len(df) < 2 or not numeric or not labels:
        st.info("A comparative chart needs at least two rows, one label and one numeric field.")
        return
    preferred = next((c for c in numeric if "yield" in c.lower()), numeric[0])
    measure = st.selectbox("Measure", numeric, index=numeric.index(preferred))
    order = st.toggle("Sort highest to lowest", value=True)
    data = df[[labels[0], measure]].copy().dropna(subset=[measure])
    if order:
        data = data.sort_values(measure, ascending=False)
    data[labels[0]] = data[labels[0]].astype(str)
    maximum = float(data[measure].max()) if not data.empty else 0.0
    hues = ["#1f6945" if float(v) == maximum else "#a7d5a0" for v in data[measure]]
    fig = go.Figure(go.Bar(
        x=data[measure], y=data[labels[0]], orientation="h",
        marker=dict(color=hues, line=dict(width=0)),
        text=[format_value(v, measure) for v in data[measure]],
        textposition="outside", cliponaxis=False,
        hovertemplate="%{y}<br>%{x:,.2f}<extra></extra>",
    ))
    fig.update_layout(
        template="plotly_white", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#274a34", family="Arial"),
        margin=dict(l=18, r=90, t=18, b=25),
        height=max(340, 50 * len(data) + 75),
        xaxis=dict(title=measure.replace("_", " "), showgrid=True, gridcolor="rgba(42,95,59,.12)", zeroline=False),
        yaxis=dict(title="", autorange="reversed", showgrid=False),
        showlegend=False,
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    st.caption("Calculated from eight published locality-level summaries, not matched property transactions.")


st.markdown(CSS, unsafe_allow_html=True)

with st.sidebar:
    st.markdown("### ◈ Ask PropertyIQ")
    st.caption("Bengaluru property intelligence")
    st.markdown("**Explore the market with data-backed answers.**")
    st.caption("8 locality summaries · 251 comparable 2BHK observations")
    with st.expander("About this data", expanded=False):
        st.write("Built from public locality-level aggregates based on 298 collected listings.")
        st.caption("Yields are estimates based on asking prices, not actual returns.")
        st.caption("Formula: 12 × median monthly asking rent/sq ft ÷ median asking sale price/sq ft × 100.")
    st.link_button("View original PROPERTY IQ project", PROJECT_URL, use_container_width=True)

st.markdown("""
<div class="hero">
  <div class="hero-main">
    <div class="eyebrow">◈ PROPERTY IQ / BENGALURU REAL ESTATE</div>
    <h1>Meet your real estate<br>AI analyst.</h1>
    <p>Ask about property prices, rents and rental yields in plain English. Explore the numbers, visuals and SQL behind every answer.</p>
    <span class="pill">✦ Gemini AI</span>
    <span class="pill">SQL-backed insights</span>
    <span class="pill">Interactive charts</span>
  </div>
  <div class="hero-widget">
    <div class="micro">LOCAL MARKET COVERAGE</div>
    <div class="hero-number">8</div>
    <div class="hero-sub">Bengaluru localities tracked</div>
    <div class="hero-tag">● LIVE ANALYTICS DEMO</div>
  </div>
</div>
""", unsafe_allow_html=True)

snapshot = get_snapshot()
if snapshot.empty:
    st.error("Demo database is missing or empty. Run `python build_db.py` from the project folder, then restart the app.")
    st.stop()

max_yield = snapshot["area_adjusted_yield_pct"].max()
max_locality = snapshot.loc[snapshot["area_adjusted_yield_pct"].idxmax(), "locality"]
metrics = [
    ("Localities tracked", "8", "Published aggregate records"),
    ("Underlying listings", "298", "Not stored in this demo"),
    ("Comparable sample", "251", "149 rental + 102 sale"),
    ("Highest gross yield", f"{max_yield:.2f}%", str(max_locality)),
]
cards_html = "".join(
    '<div class="kpi">'
    f'<div class="label">{esc(label)}</div>'
    f'<div class="value">{esc(value)}</div>'
    f'<div class="detail">{esc(detail)}</div>'
    '</div>'
    for label, value, detail in metrics
)
st.markdown(f'<div class="metrics-grid">{cards_html}</div>', unsafe_allow_html=True)

st.markdown("### Explore property insights")
st.caption("Ask in plain English or start with a suggested question.")
question = st.text_input(
    "Your question",
    placeholder="e.g. Compare prices in Whitefield and Electronic City",
    key="custom_question",
)
example = st.selectbox(
    "Or choose a suggested question",
    list(PRESETS),
    key="example_select",
)
if st.button("✦ Get insights", type="primary", use_container_width=False):
    chosen = question.strip() or example
    try:
        if question.strip():
            with st.spinner("Converting your question into read-only SQLite..."):
                sql = question_to_sql(question.strip())
        else:
            sql = PRESETS[example]
        if sql == "CANNOT_ANSWER":
            st.session_state["answer"] = {"unsupported": True, "question": chosen}
        else:
            names, records = execute_query(DB, sql)
            st.session_state["answer"] = {
                "question": chosen, "sql": sql, "df": pd.DataFrame(records, columns=names)
            }
    except (UnsafeQuery, ValueError) as exc:
        st.session_state.pop("answer", None)
        st.warning(str(exc))
    except Exception as exc:
        st.session_state.pop("answer", None)
        st.error(
            f"AI request failed ({type(exc).__name__}; "
            f"status {getattr(exc, 'code', 'unknown')}). "
            "Please check model access, quota, or connection."
        )
result = st.session_state.get("answer")
if result:
    st.divider()
    st.markdown("### Your insights")
    st.caption(f"Question: {result['question']}")
    if result.get("unsupported"):
        st.warning("The released eight-locality table cannot answer that question. Try a question about rents, asking prices or yields.")
    else:
        df = result["df"]
        headline, explanation = build_insight(df, result["question"])
        st.markdown(
            f'<div class="answer"><div class="eyebrow">Answer from your SQLite dataset</div><h2>{esc(headline)}</h2><p>{esc(explanation)}</p></div>',
            unsafe_allow_html=True,
        )
        summary, table, plot, sql_tab, notes = st.tabs(["✦ Insight", "▤ Table", "▥ Chart", "⌘ SQL", "ⓘ Methodology"])
        with summary:
            st.markdown("#### Supporting evidence")
            st.caption("The summary above comes from query results, not AI-invented numerical values.")
            if not df.empty:
                st.dataframe(df.head(5), use_container_width=True, hide_index=True)
        with table:
            st.dataframe(df, use_container_width=True, hide_index=True)
            st.download_button("↓ Download results (CSV)", df.to_csv(index=False), file_name="ask_propertyiq_results.csv", mime="text/csv")
        with plot:
            chart(df)
        with sql_tab:
            st.markdown("#### Exact SQL executed")
            st.code(result["sql"], language="sql")
            st.caption("Read-only connection + table/function allowlist + query execution limits. Review AI-generated queries before relying on them.")
        with notes:
            st.markdown("""
**What this dataset can tell you**
- Relative asking rents, asking sale prices and estimated gross rental yields across eight localities.
- The counts and sample-quality classifications in the released summary.

**What it cannot establish**
- Apartment-level recommendations: the original 298 listing records are not included.
- Achieved rental returns, after-cost net yields, sale transactions or future price forecasts.
- That metro proximity caused any locality differences.

**Yield definitions**
- Area-adjusted gross yield (%) = `12 × median monthly asking rent per sq ft ÷ median asking sale price per sq ft × 100`.
- Alternative absolute-median yield (%) = `12 × median monthly asking rent ÷ median sale asking price × 100`.
- Separate rental and sale samples are **not** matched apartments.
""")
else:
    st.info("Start with a verified question above to see the insight, supporting data, chart and exact SQL.")

st.divider()
st.caption("Ask PropertyIQ • Independent educational portfolio project • Published aggregate data only • Not personalized investment advice")