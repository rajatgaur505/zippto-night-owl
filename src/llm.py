"""Ask the data with an AI model: the model writes SQL, our code checks and runs it, and every number shown comes
from the query result. The model never states a number itself. Without an API key, the keyword matcher is used."""
import json
import re

import duckdb
import requests

API = "https://generativelanguage.googleapis.com/v1beta"
SCHEMA = """Table `orders`: one row per cleaned, delivered order, 3 Aug to 22 Nov 2026, times in IST.
Columns: order_id, customer_id, store_id, city ('Bengaluru','Mumbai','Gurugram','Hyderabad'), ordered_at (timestamp),
order_date (date), order_hour (0-23), is_night (bool, 00:00-04:00), is_post_launch (bool, on/after 28 Sep 2026),
week_no (1-16; launch = week 9), hour_band ('1 Night 00-04','2 Morning 04-12','3 Afternoon 12-18','4 Evening 18-22','5 Late 22-24'),
gmv, discount, delivery_fee, promo_code, refund_amount (0 if none), promised_minutes, delivered_minutes,
is_on_time (bool), experiment_group ('free_delivery' or 'control'), goods_margin (22% of gmv - discount),
rider_cost, packaging_cost, store_cost (night store cost spread over that store-night's orders), margin_before_store,
margin (contribution margin per order, after all costs).
Definitions: AOV = avg(gmv). Net GMV = sum(gmv - refund_amount). Refund rate = sum(refund_amount)/sum(gmv).
On-time % = avg(is_on_time). Repeat rate = share of customers with 2+ orders. Unless the user says otherwise,
use orders since launch (is_post_launch)."""

PROMPT = """You turn questions about a grocery delivery dataset into one DuckDB SQL query.
{schema}
Rules: write a single read-only SELECT (CTEs allowed) on the table `orders` only. Round money to 2 decimals.
Give columns readable names. Return at most 50 rows. If the question is not about this data, set "sql" to null.
Reply as JSON: {{"sql": "...", "explains": "one short sentence on what the query measures, with no numbers"}}
Question: {question}"""

BLOCKED = re.compile(r"\b(attach|copy|install|load|pragma|create|insert|update|delete|drop|alter|export|import|call|"
                     r"read_\w+|glob|httpfs|set|information_schema|duckdb_\w+|pg_\w+|sqlite_\w+)\b|;.+", re.I | re.S)


def safe_sql(sql):
    """Accept only one read-only query on `orders`. Returns the query wrapped with a row limit, or raises ValueError."""
    sql = (sql or "").strip().rstrip(";").strip()
    if not re.match(r"(?is)^(select|with)\b", sql):
        raise ValueError("Only SELECT queries are allowed.")
    if BLOCKED.search(sql) or "'/" in sql or '"/' in sql:
        raise ValueError("The query used something that is not allowed.")
    tables = {t.lower() for t in re.findall(r"(?i)\b(?:from|join)\s+([a-z_][a-z0-9_]*)", sql)}
    ctes = {c.lower() for c in re.findall(r"(?i)\b([a-z_][a-z0-9_]*)\s+as\s*\(", sql)}
    if not tables or not tables - ctes <= {"orders"}:
        raise ValueError("The query may only read the orders table.")
    return f"SELECT * FROM ({sql}) AS answer LIMIT 50"


def pick_model(key):
    """Text models to try, in order. Free-tier quota differs by model, so the app needs several options:
    the newest light models first, then Flash-Lite and Flash."""
    r = requests.get(f"{API}/models", headers={"x-goog-api-key": key}, params={"pageSize": 200}, timeout=20)
    r.raise_for_status()
    names = [m["name"].split("/")[-1] for m in r.json().get("models", [])
             if "generateContent" in m.get("supportedGenerationMethods", [])]
    skip = ("image", "tts", "live", "audio", "exp", "transcribe", "embedding")
    text = [n for n in names if not any(w in n for w in skip)]
    order = []
    for family in ("hydrogen", "helium", "flash-lite", "flash"):
        match = sorted((n for n in text if family in n and n not in order), reverse=True)
        match.sort(key=lambda n: "preview" in n)          # stable versions first
        order += match[:2]
    if not order:
        raise RuntimeError("No usable model found for this API key.")
    return order


def ask_model(question, key, models):
    """Try each model in turn when one is out of quota, retired or briefly unavailable."""
    body = {"contents": [{"role": "user", "parts": [{"text": PROMPT.format(schema=SCHEMA, question=question)}]}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
    models = [models] if isinstance(models, str) else models
    tried = []                                            # "model status", shown if every model fails
    for i, model in enumerate(models):
        try:
            r = requests.post(f"{API}/models/{model}:generateContent", headers={"x-goog-api-key": key}, json=body,
                              timeout=30)
        except requests.RequestException:                 # slow or dropped connection: try the next model
            tried.append(f"{model.removeprefix('gemini-')} no reply")
            if i < len(models) - 1:
                continue
            raise RuntimeError(f"Gemini did not reply. Tried: {', '.join(tried)}")
        if not r.ok:
            tried.append(f"{model.removeprefix('gemini-')} {r.status_code}")
        if r.status_code in (400, 403, 404, 429, 500, 503) and i < len(models) - 1:
            continue
        if r.status_code == 429:
            raise RuntimeError(f"the free Gemini limit is reached. Tried: {', '.join(tried)}")
        if not r.ok:
            raise RuntimeError(f"Gemini returned an error. Tried: {', '.join(tried)}")
        return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])


def sandbox(parquet_glob):
    """A separate database holding only the orders table, with file and network access switched off and locked."""
    con = duckdb.connect()
    con.execute(f"CREATE TABLE orders AS SELECT * FROM '{parquet_glob}'")
    con.execute("SET enable_external_access = false")
    con.execute("SET lock_configuration = true")
    return con


def ai_answer(question, key, model, con):
    """Full flow for one question. Returns a dict for the chat: text, and sql + data when a query ran."""
    reply = ask_model(question, key, model)
    if not reply.get("sql"):
        return {"text": "That question isn't about this dataset, so I didn't run a query. Try asking about orders, "
                        "GMV, margin, refunds, on-time delivery or the experiment."}
    sql = safe_sql(reply["sql"])
    return {"text": reply.get("explains") or "Result", "sql": reply["sql"].strip(), "data": con.execute(sql).df()}
