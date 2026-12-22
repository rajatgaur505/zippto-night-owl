"""Raw zip -> clean tables -> data-quality log, unit economics, 12 answers. Run: python src/build.py"""
import json
import shutil
import urllib.request
import zipfile
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "data" / "raw", ROOT / "outputs"
DATASET = ROOT / "data" / "zippto_night_owl_v1.1.zip"
DATASET_URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"

QUESTIONS = [
    "Delivered orders after cleaning (16 weeks)", "Net GMV by city since launch, ranked (Rs)",
    "Night share of orders since launch (%)", "Average order value since launch (Rs)",
    "On-time % since launch", "Contribution margin per order since launch (Rs)",
    "City with the most negative margin per night order (Rs)", "Night repeat rate (%)",
    "Refund rate since launch (% of GMV)", "Duplicate order rows removed",
    "Raw rows stamped in UTC", "Night orders per assigned user and lift",
]


def connect():
    """Load the raw files and run the two cleaning scripts."""
    if not DATASET.exists():                       # the dataset is not stored in the repo
        print("Downloading the dataset from the brief...")
        urllib.request.urlretrieve(DATASET_URL, DATASET)
    with zipfile.ZipFile(DATASET) as z:
        z.extractall(RAW)
    con = duckdb.connect()
    con.execute(f"""CREATE TABLE raw_orders AS SELECT row_number() OVER () AS row_no, *
                    FROM read_csv('{RAW}/orders.csv', all_varchar = true)""")
    for table, file in [("customers", "customers"), ("stores", "stores"), ("riders", "riders"),
                        ("experiment_assignment", "experiment_assignment"), ("rider_cost", "cost_rider_by_hour")]:
        con.execute(f"CREATE TABLE {table} AS SELECT * FROM read_csv('{RAW}/{file}.csv')")
    con.execute((ROOT / "sql/01_clean.sql").read_text())
    con.execute((ROOT / "sql/02_margin.sql").read_text())
    return con


def one(con, sql):
    return con.execute(sql).fetchone()[0]


def data_quality(con):
    """Every issue with the rows affected, then the row count after each step."""
    n = lambda where: one(con, f"SELECT count(*) FROM stg_orders WHERE {where}")
    issues = [
        ("Duplicate order rows", one(con, "SELECT count(*) - count(DISTINCT order_id) FROM raw_orders"),
         "Keep the first row per order_id. Copies agree on every field once city and time are standardised."),
        ("City spelled differently", n("raw_city <> city"),
         "Use the city of the store. 13 spellings become 4 cities."),
        ("Timestamps in UTC", n("is_utc"), "Rows ending in Z (all from legacy_pos): add 5h30m to get IST."),
        ("Refunds as negative rows", n("status = 'REFUNDED'"),
         "Move the amount onto the original order; do not count the row as an order."),
        ("Test orders", n("is_test"), "Remove (customer C_TEST_QA, GMV of Rs 1)."),
        ("Cancelled orders", n("status = 'CANCELLED'"), "Remove: the questions cover delivered orders."),
        ("Blank delivered_minutes", n("delivered_minutes IS NULL"),
         "No fix needed: only on cancelled and refund rows."),
    ]
    d = "SELECT count(*) FROM dedup_orders WHERE "
    steps = [
        ("Raw rows", one(con, "SELECT count(*) FROM raw_orders")),
        ("After removing duplicates", one(con, "SELECT count(*) FROM dedup_orders")),
        ("After removing test orders", one(con, d + "NOT is_test")),
        ("After moving refunds onto their orders", one(con, d + "NOT is_test AND status <> 'REFUNDED'")),
        ("After removing cancelled orders", one(con, "SELECT count(*) FROM clean_orders")),
    ]
    con.execute("CREATE OR REPLACE TABLE dq_issues (issue TEXT, rows_affected BIGINT, fix TEXT)")
    con.executemany("INSERT INTO dq_issues VALUES (?, ?, ?)", issues)
    con.execute("CREATE OR REPLACE TABLE dq_steps (step TEXT, row_count BIGINT)")
    con.executemany("INSERT INTO dq_steps VALUES (?, ?)", steps)


def checks(con):
    """Fail loudly if a cleaning assumption is wrong."""
    zero = {
        "duplicate copies disagree": """SELECT count(*) FROM (SELECT order_id FROM stg_orders GROUP BY 1
            HAVING count(DISTINCT (customer_id, store_id, rider_id, ordered_at, status, gmv, discount,
                                   delivery_fee, promo_code, delivered_minutes)) > 1)""",
        "customer city differs from store city": """SELECT count(*) FROM clean_orders o
            JOIN customers c USING (customer_id) WHERE c.city <> o.city""",
        "refund without a clean delivered order": """SELECT count(*) FROM refunds
            LEFT JOIN clean_orders o USING (order_id) WHERE o.order_id IS NULL""",
        "refund larger than its order": "SELECT count(*) FROM clean_orders WHERE refund_amount > gmv + 0.01",
        "night order before launch": "SELECT count(*) FROM clean_orders WHERE is_night AND NOT is_post_launch",
        "order between 04:00 and 06:00 IST": "SELECT count(*) FROM clean_orders WHERE order_hour IN (4, 5)",
        "store-night with no orders": "SELECT count(*) FROM store_nights WHERE night_orders = 0",
        "order without margin": "SELECT count(*) FROM order_margin WHERE margin IS NULL",
        "margin rows differ from clean rows": """SELECT (SELECT count(*) FROM order_margin)
            - (SELECT count(*) FROM clean_orders)""",
    }
    for name, sql in zero.items():
        found = one(con, sql)
        print(f"{'ok  ' if found == 0 else 'FAIL'} {name}: {found}")
        assert found == 0, name
    cost = json.loads((RAW / "cost_sheet.json").read_text())
    assert (cost["gross_margin_on_goods"], cost["packaging_cost_per_order"],
            cost["night_store_cost_per_store_per_night_inr"]) == (0.22, 7.0, 2300.0)


def answers(con):
    """Run q01..q12 and write the answer table with each query beside its answer."""
    lines = ["# Answer table", "", "Every query runs on the tables built by `sql/01_clean.sql` and `sql/02_margin.sql`.", ""]
    rows = []
    for i, title in enumerate(QUESTIONS, 1):
        sql = (ROOT / f"sql/questions/q{i:02d}.sql").read_text().strip()
        df = con.execute(sql).df()
        text = "; ".join(", ".join(f"{k}: {v:,}" if not isinstance(v, str) else v for k, v in r.items())
                         for r in df.to_dict("records"))
        rows.append((i, title, text, sql))
        lines += [f"## Q{i}. {title}", "", f"**{text}**", "", "```sql", sql, "```", ""]
        print(f"Q{i}: {text}")
    (OUT / "answer_table.md").write_text("\n".join(lines))
    con.execute("CREATE OR REPLACE TABLE answers (q INT, question TEXT, answer TEXT, query TEXT)")
    con.executemany("INSERT INTO answers VALUES (?, ?, ?, ?)", rows)


def unit_economics(con):
    """Margin build-up per order since launch, by hour band and city."""
    for name, keys in [("margin_by_band", "hour_band"), ("margin_by_city_band", "city, hour_band"),
                       ("margin_night_by_city", "city")]:
        where = "AND is_night" if name == "margin_night_by_city" else ""
        con.execute(f"""CREATE OR REPLACE TABLE {name} AS
            SELECT {keys}, count(*) AS orders, avg(gmv) AS gmv, avg(discount) AS discount,
                   avg(goods_margin) AS goods_margin, avg(delivery_fee) AS delivery_fee,
                   avg(rider_cost) AS rider_cost, avg(packaging_cost) AS packaging_cost,
                   avg(margin_before_store) AS margin_before_store,
                   avg(store_cost) AS store_cost, avg(margin) AS margin, sum(margin) AS total_margin
            FROM order_margin WHERE is_post_launch {where} GROUP BY ALL ORDER BY ALL""")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    con = connect()
    checks(con)
    data_quality(con)
    answers(con)
    unit_economics(con)
    for t in ["dq_issues", "dq_steps", "answers", "margin_by_band", "margin_by_city_band", "margin_night_by_city"]:
        con.execute(f"COPY {t} TO '{OUT}/{t}.csv' (HEADER)")
    # Written in parts under 3 MB so each file can be uploaded through the GitHub website.
    shutil.rmtree(ROOT / "data/order_margin", ignore_errors=True)
    con.execute(f"""COPY (SELECT * FROM order_margin ORDER BY city, ordered_at)
                    TO '{ROOT}/data/order_margin' (FORMAT parquet, COMPRESSION zstd, FILE_SIZE_BYTES '2500KB')""")
    print(con.execute("FROM dq_issues").df().to_string(), con.execute("FROM dq_steps").df().to_string(), sep="\n")
    for t in ["margin_by_band", "margin_night_by_city", "margin_by_city_band"]:
        print(con.execute(f"FROM {t}").df().round(2).to_string())
