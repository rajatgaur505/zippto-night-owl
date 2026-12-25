# Zippto Night Owl: are late-night orders making or losing money?

**They are losing money.** A night order loses ₹21.52, while a day order earns ₹97.17. Free delivery raises night orders by 14.85%, but it loses money and the lift fades to zero by week 8.

**Recommendation:** end free delivery, keep nights in Bengaluru, test Mumbai for four more weeks, and pause Gurugram and Hyderabad.

| Deliverable | Where |
|---|---|
| Live dashboard (CFO memo and data quality are in the **📋 Memo & data** tab) | https://zippto-night-owl-rajat.streamlit.app |
| Report | [docs/report.pdf](docs/report.pdf) |
| CFO memo (1 page) | [docs/cfo_memo.pdf](docs/cfo_memo.pdf) |
| Plain-English walkthrough | [WALKTHROUGH.md](WALKTHROUGH.md) |
| 12 answers with queries | [outputs/answer_table.md](outputs/answer_table.md) |

## How AI was used

- **Building:** I used Claude to profile the data, write the SQL, Python and dashboard code, choose the statistical tests and draft the report, to move faster from raw data to a decision.
- **In the app:** Google Gemini turns a typed question into SQL. The numbers come from running that query, never from the model, and keyword matching is the backup.
- **Checks:** the 12 answers are recomputed separately in pandas, and the dashboard is tested against them. The report's "AI judgment" section also records a mistake the AI made and how it was fixed.

## Run it

```bash
pip install -r requirements.txt
python src/build.py            # clean data, margin, 12 answers
python src/experiment.py       # experiment readout and city scenarios
python src/bonus.py            # day habit and 4-week forecast
python tests/check_answers.py  # recompute the 12 answers in pandas
python tests/test_app.py       # check the dashboard against the answers
python tests/test_llm.py       # check the AI chat guardrails
streamlit run app.py
```

**AI chat:** add a Google Gemini API key as `GEMINI_API_KEY` in Streamlit secrets (`.streamlit/secrets.toml` locally, or the app's Secrets setting on Streamlit Cloud). Without it, the chat falls back to keyword matching. `python tests/test_llm.py` checks the AI flow and its guardrails without a key.

`src/build.py` downloads the dataset from the brief's link if `data/zippto_night_owl_v1.1.zip` is missing. `src/make_report.py` rebuilds the PDFs. It also needs `matplotlib`, the Inter font and Google Chrome.

## What is where

| Path | What it does |
|---|---|
| `sql/01_clean.sql` | Fixes time zones, cities, duplicates, refunds and test orders |
| `sql/02_margin.sql` | Builds contribution margin per order |
| `sql/questions/` | One query for each of the 12 questions |
| `src/` | Runs the SQL, the statistics, the forecast and the chat |
| `app.py` | Streamlit dashboard |
| `outputs/` | Every result table as CSV |

## Definitions

- **Night:** orders placed from 00:00 up to 04:00 IST. **Since launch:** from 28 September 2026, 00:00 IST.
- **Margin:** 22% × (GMV − discount) + delivery fee − rider − ₹7 packaging − night store cost.
- **Night store cost:** ₹2,300 for each night-enabled store on every night since launch, with or without orders.
- **Refunds** count against the original order's period. The cost sheet does not include them in margin.
