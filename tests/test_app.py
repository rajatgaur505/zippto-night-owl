"""Checks that the dashboard and the chat agree with the answer table. Run: python tests/test_app.py"""
import sys
from pathlib import Path

import duckdb
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "src"))
from ask import question_to_sql  # noqa: E402

con = duckdb.connect()
con.execute(f"CREATE TABLE orders AS SELECT * FROM '{ROOT}/data/order_margin/*.parquet'")


def ask(question):
    return con.execute(question_to_sql(question)[1]).fetchall()


assert ask("how many orders in all 16 weeks") == [(316981,)]
assert round(ask("night margin per order")[0][0], 2) == -21.52
assert round(ask("daytime margin")[0][0], 2) == 97.17
assert round(ask("night repeat rate")[0][0], 2) == 85.72
assert round(dict(ask("on-time for night vs day"))[True], 2) == 80.31
assert round(dict(ask("night margin by city"))["Hyderabad"], 2) == -52.14
assert len(ask("night orders in BLR and Mumbai")) == 2
assert len(ask("night orders by week for free delivery")) == 8
assert question_to_sql("tell me a joke") is None

app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
assert not app.exception, app.exception
cards = lambda: {m.label: m.value for m in app.metric}
print(cards())
assert cards()["Orders"] == "173,726", cards()
app.multiselect(key="f_band").set_value(["1 Night 00-04"]).run()
print(cards())
assert cards()["Orders"] == "29,343" and cards()["Margin per order"] == "₹-21.52" and cards()["Repeat rate"] == "85.7%"
app.multiselect(key="f_city").set_value(["Hyderabad"]).run()
assert cards()["Margin per order"] == "₹-52.14"
app.selectbox(key="f_group").set_value("control").run()
app.slider(key="f_week").set_value((1, 8)).run()
assert not app.exception and "No orders match" in app.warning[0].value
app.chat_input[0].set_value("night margin by city").run()
assert not app.exception
print("all checks passed")

# The simulator reproduces the memo at its defaults, and reacts to the fee.
app.slider(key="w_fee").set_value(25).run()
assert any("1 of 4 cities make money" in m.value for m in app.markdown), "simulator default"
app.slider(key="w_fee").set_value(0).run()
assert any("0 of 4 cities make money" in m.value for m in app.markdown), "simulator at zero fee"
print("simulator checks passed")
