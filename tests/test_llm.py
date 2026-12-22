"""Checks the AI chat flow and its guardrails with a fake model, so no API key is needed. Run: python tests/test_llm.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "src"))
import llm  # noqa: E402

con = llm.sandbox(f"{ROOT}/data/order_margin/*.parquet")
replies = {"good": {"sql": "SELECT city, round(avg(margin), 2) AS margin FROM orders WHERE is_night GROUP BY city ORDER BY margin",
                    "explains": "Average night margin per order by city"},
           "off": {"sql": None, "explains": ""},
           "evil": {"sql": "SELECT * FROM read_csv('/etc/passwd')", "explains": "x"}}
llm.ask_model = lambda question, key, model: replies[question]

out = llm.ai_answer("good", "k", "m", con)
assert out["data"].iloc[0].tolist() == ["Hyderabad", -52.14], out["data"]
assert "isn't about this dataset" in llm.ai_answer("off", "k", "m", con)["text"]
try:
    llm.ai_answer("evil", "k", "m", con)
    raise AssertionError("evil query ran")
except ValueError:
    pass
for attack in ["drop table orders", "select 1; drop table orders", "select * from customers",
               "select * from orders, information_schema.tables", "copy orders to 'x.csv'"]:
    try:
        llm.safe_sql(attack)
        raise AssertionError(attack)
    except ValueError:
        pass
print("AI chat checks passed")
