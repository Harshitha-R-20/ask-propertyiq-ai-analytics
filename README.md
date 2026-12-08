# Ask PropertyIQ — AI-Powered Real Estate Analytics

**[🌐 Open the deployed Ask PropertyIQ app](https://ask-propertyiq-ai.streamlit.app/)** · [Original PROPERTY IQ analytics](https://github.com/Harshitha-R-20/property-iq-bengaluru-real-estate)

An interactive **natural-language-to-SQL analytics application** built with **Streamlit, Gemini, SQLite, pandas and Plotly**. It extends the original [PROPERTY IQ — Bengaluru Real Estate Market Intelligence](https://github.com/Harshitha-R-20/property-iq-bengaluru-real-estate) portfolio project.

> **Project scope:** This demonstration queries **8 released locality-level summaries**, derived from a study of 298 collected Bengaluru residential property listings (251 comparable 2BHK observations). It **cannot** inspect the unpublished individual listings. Values are **asking-price-based estimates**, not achieved investment returns.

## What the app does

- Ask a question in plain English, such as **"Which Bengaluru localities have an estimated rental yield above 4%?"**
- **Gemini** generates a SQLite `SELECT` statement constrained to the allowed `investment_summary` table and known schema.
- A separate **SQL guard** checks and executes the query using a read-only SQLite connection, a table/function allowlist and query limits.
- Results appear as an **answer summary, supporting table, interactive chart and exact SQL executed**.
- Built-in verified examples run **without** an API key.
- Download non-sensitive query results as CSV.

## Data and verified examples

The public `data/aggregate_investment_summary.csv` contains metrics aggregated by locality: counts, median monthly rent, median rent per sq ft, median asking sale price (lakh), price per sq ft, two estimated gross yield methods and qualitative sample quality.

| Example | Answer from released data |
|---|---|
| Highest area-adjusted gross yield | Chandapura — **4.15%** |
| Yield above 4% | Chandapura **4.15%**, Whitefield **4.03%**, Electronic City **4.01%** |
| Lowest area-adjusted yield | Bellandur — **2.91%** |
| Median asking sale price | Whitefield **₹130 lakh** vs Electronic City **₹68 lakh** |

The **area-adjusted gross rental yield** estimate is `12 × median monthly asking rent per sq ft / median sale asking price per sq ft × 100`. The separate rent and sale snapshots are **not matched properties**, and results are not representative market-wide transaction returns.

## Project structure

```text
app.py                          Streamlit app and Gemini natural-language-to-SQL
build_db.py                     Builds the local SQLite DB from approved aggregates
sql_guard.py                    Read-only execution and SQL restrictions
data/aggregate_investment_summary.csv
tests/test_sql_guard.py
requirements.txt
.streamlit/secrets.toml.example API key template — no real credentials
.gitignore                      Prevents accidental secrets and environment commits
README.md
```

The SQLite file `propertyiq_demo.db` is **generated automatically on the first run** when absent. The original property-level SQLite database and source listings are not published.

## Run locally

Use Python 3.12 or another version compatible with the dependencies:

```bash
python -m venv .venv
# Windows: .venv\Scripts\python.exe -m pip install -r requirements.txt
pip install -r requirements.txt
streamlit run app.py
```

Open the local URL displayed by Streamlit. You can run the built-in examples without any key.

For optional AI questions, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and set:

```toml
GEMINI_API_KEY = "YOUR_KEY_FROM_GOOGLE_AI_STUDIO"
```

**Never commit this file or an actual API key.** Your Gemini project must have access to the model defined by `MODEL` in `app.py`; model names, free-tier usage availability and quotas can change. A live API call can return an error even if the key is configured.

## Run automated SQL tests

```bash
python -m pip install pytest
python -m pytest -q
```

Tests cover sample queries and rejection of unsupported SQL operations. The app's guard provides useful protection, but public LLM applications should be subjected to additional adversarial testing and abuse/rate-limit controls before broad deployment.

## Deploy on Streamlit Community Cloud

1. Connect the GitHub repository to [Streamlit Community Cloud](https://share.streamlit.io/) and select `app.py` on `main`.
2. Configure **Secrets** in Streamlit deployment settings. Paste the TOML key-value entry there, **not into GitHub**.
3. Deploy and test a built-in question before a Gemini-generated custom question.
4. If the model is unavailable or quota-limited, test a project-accessible model or use the built-in examples. The live app should not be described as having reliable unlimited AI access.

The repository was prepared privately for review. Verify the files and secrets before making it public.

## Limitations and responsible use

- Read-only aggregate analytics: no raw property-level addresses, listings, or identifiable transaction data.
- AI-generated SQL can still be wrong or incomplete; users can inspect the exact statement executed.
- Comparisons are descriptive and do **not** establish causation, predict future prices or guarantee returns.
- Gross yields exclude maintenance, vacancy, taxes, financing and transaction fees.
- This is an independent educational portfolio demonstration, not individualized financial or investment advice.

**Built by Harshitha R** · [Original PROPERTY IQ analysis](https://github.com/Harshitha-R-20/property-iq-bengaluru-real-estate)
