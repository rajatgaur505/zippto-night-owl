"""Zippto Night Owl dashboard. Run locally: streamlit run app.py"""
import sys
from pathlib import Path

import duckdb
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.append(str(ROOT / "src"))
from ask import question_to_sql  # noqa: E402

BLUE, ORANGE, GREY = "#257de0", "#f47230", "#666666"
st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")


@st.cache_resource
def database():
    con = duckdb.connect()
    con.execute(f"CREATE TABLE orders AS SELECT * FROM '{ROOT}/data/order_margin/*.parquet'")
    return con


def run(sql, params=None):
    return database().cursor().execute(sql, params or []).df()


def output(name):
    return pd.read_csv(ROOT / "outputs" / f"{name}.csv")


def style(fig, title, y_title="", height=320):
    fig.update_layout(title=title, height=height, margin=dict(l=10, r=10, t=50, b=10), plot_bgcolor="white",
                      yaxis=dict(title=y_title, gridcolor="#ececec", zerolinecolor="#999999"),
                      xaxis=dict(showgrid=False), legend=dict(orientation="h", y=1.08, x=1, xanchor="right"),
                      font=dict(color="#191919"), bargap=0.35)
    return fig


METRICS = """count(*) AS orders, sum(gmv) AS gmv, avg(gmv) AS aov, avg(margin) AS margin_per_order,
             sum(margin) AS total_margin, 100.0 * avg(CAST(is_on_time AS INT)) AS on_time_pct"""
LABELS = {"orders": "Orders", "gmv": "GMV (₹)", "aov": "AOV (₹)", "margin_per_order": "Margin per order (₹)",
          "total_margin": "Total margin (₹)", "on_time_pct": "On-time %", "repeat_pct": "Repeat rate %"}
TABLE_FORMAT = {"orders": "{:,.0f}", "gmv": "{:,.0f}", "aov": "{:,.2f}", "margin_per_order": "{:,.2f}",
                "total_margin": "{:,.0f}", "on_time_pct": "{:.1f}", "repeat_pct": "{:.1f}"}


def show_table(df):
    st.dataframe(df.style.format({k: v for k, v in TABLE_FORMAT.items() if k in df}), hide_index=True, width="stretch",
                 column_config={k: v for k, v in LABELS.items()})


st.title("Zippto Night Owl: are late-night orders making money?")
st.caption("Cleaned, delivered orders, 3 Aug to 22 Nov 2026 (IST). Night is 00:00 to 04:00. Night delivery launched in week 9 (28 Sep).")

st.info("**No. A night order loses ₹21.52, while a day order earns ₹97.17** (since launch). Free delivery makes it worse. "
        "Recommendation: end free delivery, keep Bengaluru, test Mumbai for four weeks, and pause Gurugram and Hyderabad.")

# ---------- One row of filters that drives the Overview and Drill-down tabs ----------
c1, c2, c3, c4 = st.columns([1.2, 1.4, 1.2, 1.2])
cities = c1.multiselect("City", ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"], placeholder="All cities")
bands = c2.multiselect("Hour band", run("SELECT DISTINCT hour_band FROM orders ORDER BY 1").hour_band.tolist(),
                       placeholder="All hours", format_func=lambda b: b[2:])
weeks = c3.slider("Week", 1, 16, (9, 16))
group = c4.selectbox("Experiment group", ["All", "free_delivery", "control"],
                     format_func={"All": "All", "free_delivery": "Free delivery", "control": "Control"}.get)

where, params = "week_no BETWEEN ? AND ?", [weeks[0], weeks[1]]
if cities:
    where += f" AND city IN ({', '.join('?' * len(cities))})"
    params += cities
if bands:
    where += f" AND hour_band IN ({', '.join('?' * len(bands))})"
    params += bands
if group != "All":
    where += " AND experiment_group = ?"
    params.append(group)

overview, drill, experiment, answers, bonus, ask = st.tabs(
    ["Overview", "Drill-down", "Experiment", "12 answers", "Bonus", "Ask the data"])

with overview:
    k = run(f"SELECT {METRICS} FROM orders WHERE {where}", params).iloc[0]
    if k.orders == 0:
        st.warning("No orders match these filters. Night orders exist only from week 9.")
    else:
        repeat = run(f"""SELECT 100.0 * avg(CAST(n >= 2 AS INT)) AS r FROM
                         (SELECT customer_id, count(*) AS n FROM orders WHERE {where} GROUP BY 1)""", params).r[0]
        cards = st.columns(6)
        cards[0].metric("Orders", f"{k.orders:,.0f}")
        cards[1].metric("GMV", f"₹{k.gmv / 1e7:,.2f} cr" if k.gmv >= 1e7 else f"₹{k.gmv / 1e5:,.1f} lakh")
        cards[2].metric("AOV", f"₹{k.aov:,.0f}")
        cards[3].metric("Margin per order", f"₹{k.margin_per_order:,.2f}")
        cards[4].metric("Repeat rate", f"{repeat:.1f}%", help="Customers with 2 or more orders inside the current filters.")
        cards[5].metric("On-time", f"{k.on_time_pct:.1f}%", help="Night orders are promised in 15 minutes, day orders in 10.")

        weekly = run(f"""SELECT week_no, is_night, {METRICS} FROM orders WHERE {where} GROUP BY 1, 2 ORDER BY 1""", params)
        pick = st.segmented_control("Weekly measure", ["orders", "gmv", "aov", "margin_per_order", "on_time_pct"],
                                    default="orders", format_func=LABELS.get) or "orders"
        left, right = st.columns(2)
        fig = go.Figure()
        for is_night, name, colour in [(False, "Day", ORANGE), (True, "Night", BLUE)]:
            d = weekly[weekly.is_night == is_night]
            if len(d):
                fig.add_scatter(x=d.week_no, y=d[pick], name=name, mode="lines+markers", line=dict(color=colour, width=2),
                                marker_size=8, hovertemplate="Week %{x}: %{y:,.1f}<extra>" + name + "</extra>")
        fig.update_xaxes(title="Week", dtick=1)
        fig.update_yaxes(rangemode="tozero")
        left.plotly_chart(style(fig, f"{LABELS[pick]} by week", ""), width="stretch")

        by_band = run(f"SELECT hour_band, {METRICS} FROM orders WHERE {where} GROUP BY 1 ORDER BY 1", params)
        fig = go.Figure(go.Bar(x=by_band.hour_band.str[2:], y=by_band.margin_per_order, marker_color=BLUE,
                               text=by_band.margin_per_order.round(1), textposition="outside",
                               hovertemplate="%{x}: ₹%{y:.2f}<extra></extra>"))
        right.plotly_chart(style(fig, "Margin per order by hour band (₹)"), width="stretch")
        st.caption("Margin = 22% of (GMV − discount) + delivery fee − rider − ₹7 packaging − night store cost. "
                   "Each store-night's ₹2,300 is spread over that store-night's orders.")
        with st.expander("See the numbers"):
            show_table(by_band.assign(hour_band=by_band.hour_band.str[2:]))

with drill:
    st.write("Select a city row to see its stores, then a store row to see its hours and orders.")
    by_city = run(f"SELECT city, {METRICS} FROM orders WHERE {where} GROUP BY 1 ORDER BY margin_per_order", params)
    pick_row = dict(hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row", column_config=LABELS)
    chosen = st.dataframe(by_city.style.format(TABLE_FORMAT, subset=[c for c in TABLE_FORMAT if c in by_city]),
                          key="city_table", **pick_row).selection.rows
    if chosen and chosen[0] < len(by_city):
        city = by_city.city[chosen[0]]
        st.subheader(f"{city}: stores")
        by_store = run(f"SELECT store_id, {METRICS} FROM orders WHERE {where} AND city = ? GROUP BY 1 ORDER BY 1", params + [city])
        picked = st.dataframe(by_store.style.format(TABLE_FORMAT, subset=[c for c in TABLE_FORMAT if c in by_store]),
                              key=f"store_table_{city}", **pick_row).selection.rows
        if picked and picked[0] < len(by_store):
            store = by_store.store_id[picked[0]]
            by_hour = run(f"SELECT order_hour, {METRICS} FROM orders WHERE {where} AND store_id = ? GROUP BY 1 ORDER BY 1", params + [store])
            fig = go.Figure(go.Bar(x=by_hour.order_hour, y=by_hour.margin_per_order, marker_color=BLUE,
                                   hovertemplate="%{x}:00: ₹%{y:.2f}<extra></extra>"))
            fig.update_xaxes(title="Hour of day (IST)", dtick=1)
            st.plotly_chart(style(fig, f"{store}: margin per order by hour (₹)"), width="stretch")
            st.write("Latest 200 orders")
            st.dataframe(run(f"""SELECT order_id, ordered_at, gmv, discount, delivery_fee, rider_cost, store_cost, margin, refund_amount,
                                 delivered_minutes, is_on_time, experiment_group FROM orders WHERE {where} AND store_id = ?
                                 ORDER BY ordered_at DESC LIMIT 200""", params + [store]).round(2), hide_index=True, width="stretch")

with experiment:
    st.caption("This tab covers the whole experiment (weeks 9 to 16, all customers). The filters above do not apply.")
    w = output("exp_weekly")
    left, right = st.columns([3, 2])
    fig = go.Figure(go.Scatter(x=w.week, y=w.lift_pct, mode="lines+markers", line=dict(color=BLUE, width=2), marker_size=9,
                               error_y=dict(array=w.lift_high - w.lift_pct, color=BLUE, thickness=1),
                               hovertemplate="Week %{x}: %{y:.1f}%<extra></extra>"))
    fig.update_xaxes(title="Weeks since launch", dtick=1)
    left.plotly_chart(style(fig, "Lift in night orders from free delivery, by week (95% interval)", "Lift %", 380), width="stretch")
    right.markdown("**Free delivery wins orders but loses money.**\n\n"
                   "- Night orders per customer: **+14.9%** overall\n"
                   "- The lift fades from **37% in week 1** to **zero in week 8**\n"
                   "- Conversion and AOV do not change measurably\n"
                   "- Margin before store cost: **₹12.48 lower** per assigned customer")
    names = {"metric": "Measure", "free": "Free delivery", "control": "Control", "diff": "Difference", "ci_low": "95% low",
             "ci_high": "95% high", "lift_pct": "Lift %", "p": "p-value"}
    effects = output("exp_effects")[list(names)].round(4)
    effects["p"] = effects.p.map(lambda p: "<0.0001" if p < 0.0001 else f"{p:.4f}")
    st.dataframe(effects.rename(columns=names), hide_index=True, width="stretch")
    st.write("Randomisation checks (a p-value above 0.05 means no sign of a problem)")
    st.dataframe(output("exp_checks").rename(columns={"check": "Check", "free": "Free delivery", "control": "Control", "p": "p-value"}).round(4),
                 hide_index=True, width="stretch")

with answers:
    st.caption("Fixed answers to the brief's 12 questions. The filters above do not apply.")
    for _, r in output("answers").iterrows():
        with st.expander(f"{r.q}. {r.question}: {r.answer}"):
            st.code(r["query"], language="sql")

with bonus:
    st.caption("Fixed results from src/bonus.py. The filters above do not apply.")
    daily, forecast = output("bonus_night_daily"), output("bonus_forecast")
    city = st.selectbox("Forecast for", ["All cities", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"])
    past = daily if city == "All cities" else run(
        "SELECT order_date AS night, count(*) AS orders FROM orders WHERE is_night AND city = ? GROUP BY 1 ORDER BY 1", [city])
    f = forecast[forecast.city == city]
    fig = go.Figure()
    fig.add_scatter(x=f.night, y=f.high, line_width=0, showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=f.night, y=f.low, line_width=0, fill="tonexty", fillcolor="rgba(244,114,48,0.18)", name="Typical nightly range", hoverinfo="skip")
    fig.add_scatter(x=past.night, y=past.orders, name="Actual", line=dict(color=BLUE, width=2))
    fig.add_scatter(x=f.night, y=f.forecast, name="Forecast", line=dict(color=ORANGE, width=2))
    fig.update_yaxes(rangemode="tozero")
    st.plotly_chart(style(fig, f"Night orders and 4-week forecast: {city}", "Orders per night", 380), width="stretch")
    st.write(f"Forecast: about **{f.forecast.mean():,.0f} orders a night**, or **{f.forecast.sum():,.0f}** over 4 weeks, if nothing changes. "
             "It is the average of the last 14 nights, which beat a trend line when tested on past weeks.")
    st.write("**Do night users order more during the day too? No.** Their day orders did not rise after launch compared with other customers.")
    names = {"test": "Day orders per customer (8 weeks each)", "night_users": "Night users", "other_users": "Everyone else",
             "diff": "Difference", "ci_low": "95% low", "ci_high": "95% high", "p": "p-value"}
    st.dataframe(output("bonus_day_habit").rename(columns=names).round(3), hide_index=True, width="stretch")

with ask:
    st.write("Ask about orders, GMV, AOV, margin, refunds, on-time or repeat rate, by city, store, week, hour or group.")
    st.caption("This matches keywords to SQL and shows the query it ran. It covers orders since launch unless you say "
               "“before launch” or “all 16 weeks”. The filters above do not apply.")
    for m in st.session_state.setdefault("chat", []):
        with st.chat_message(m["role"]):
            st.write(m["text"])
            if "sql" in m:
                st.dataframe(m["data"], hide_index=True)
                st.code(m["sql"], language="sql")
    if question := st.chat_input("For example: night margin by city"):
        st.session_state.chat.append({"role": "user", "text": question})
        result = question_to_sql(question)
        if result is None:
            st.session_state.chat.append({"role": "assistant", "text": "I could not find a measure in that question. "
                                          "Try “on-time by city” or “night margin by week”."})
        else:
            label, sql = result
            st.session_state.chat.append({"role": "assistant", "text": label, "sql": sql, "data": run(sql).round(2)})
        st.rerun()
