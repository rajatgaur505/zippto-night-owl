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

BLUE, ORANGE, RED, GREEN, INK, MUTED = "#257de0", "#f47230", "#dc3c3d", "#0a8f1f", "#191919", "#666666"
CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")

st.markdown("""<style>
.block-container {max-width: 1240px; padding-top: 2.2rem; padding-bottom: 3rem}
h1 {font-size: 2.1rem !important; letter-spacing: -0.02em}
[data-testid="stMetric"] {background: #f6f8fb; border: 1px solid #e6eaf0; border-radius: 12px; padding: 14px 16px}
[data-testid="stMetricLabel"] p {font-size: 0.85rem; color: #555}
[data-testid="stMetricValue"] {font-size: 1.6rem}
.hero {background: linear-gradient(135deg, #0e2a4d 0%, #1b4f8f 100%); color: white; border-radius: 16px; padding: 26px 30px; margin: 6px 0 18px}
.hero .kicker {text-transform: uppercase; letter-spacing: .12em; font-size: .78rem; opacity: .8}
.hero .big {font-size: 2rem; font-weight: 700; line-height: 1.2; margin: 6px 0 8px}
.hero .sub {font-size: 1.05rem; opacity: .92; max-width: 900px}
.stat {display: flex; gap: 14px; margin-top: 18px; flex-wrap: wrap}
.stat div {background: rgba(255,255,255,.1); border-radius: 10px; padding: 10px 16px; min-width: 150px; flex: 1}
.stat b {display: block; font-size: 1.45rem}
.stat span {font-size: .85rem; opacity: .85}
.step {font-size: .78rem; font-weight: 700; color: #1b64be; text-transform: uppercase; letter-spacing: .1em}
.headline {font-size: 1.25rem; font-weight: 700; margin: 2px 0 4px; line-height: 1.3}
.note {color: #555; font-size: .95rem; margin-bottom: 4px}
.card {border: 1px solid #e6eaf0; border-radius: 12px; padding: 16px 18px; height: 100%}
.card h4 {margin: 0 0 4px; font-size: 1.05rem}
.tag {display: inline-block; padding: 2px 10px; border-radius: 99px; font-size: .78rem; font-weight: 700; margin-bottom: 8px}
.keep {background: #e3f6e6; color: #0a6b19} .test {background: #fff2d6; color: #8a5a00} .pause {background: #fde4e4; color: #a32323}
.stTabs [data-baseweb="tab"] {font-size: 1rem; padding: 8px 4px}
</style>""", unsafe_allow_html=True)


@st.cache_resource
def database():
    con = duckdb.connect()
    con.execute(f"CREATE TABLE orders AS SELECT * FROM '{ROOT}/data/order_margin/*.parquet'")
    return con


def run(sql, params=None):
    return database().cursor().execute(sql, params or []).df()


@st.cache_data
def output(name):
    return pd.read_csv(ROOT / "outputs" / f"{name}.csv")


def style(fig, title="", y_title="", height=360):
    fig.update_layout(title=dict(text=title, font=dict(size=15)), height=height, margin=dict(l=10, r=10, t=50 if title else 20, b=10),
                      plot_bgcolor="white", paper_bgcolor="white", font=dict(color=INK, size=13),
                      yaxis=dict(title=y_title, gridcolor="#eceff3", zerolinecolor="#9aa3ad"), xaxis=dict(showgrid=False),
                      legend=dict(orientation="h", y=1.02, x=1, xanchor="right", yanchor="bottom"), bargap=0.35,
                      hoverlabel=dict(bgcolor="white"))
    return fig


def section(step, headline, note=""):
    st.markdown(f'<div class="step">{step}</div><div class="headline">{headline}</div>'
                + (f'<div class="note">{note}</div>' if note else ""), unsafe_allow_html=True)


METRICS = """count(*) AS orders, sum(gmv) AS gmv, avg(gmv) AS aov, avg(margin) AS margin_per_order,
             sum(margin) AS total_margin, 100.0 * avg(CAST(is_on_time AS INT)) AS on_time_pct"""
LABELS = {"orders": "Orders", "gmv": "GMV (₹)", "aov": "AOV (₹)", "margin_per_order": "Margin per order (₹)",
          "total_margin": "Total margin (₹)", "on_time_pct": "On-time %", "repeat_pct": "Repeat rate %"}
TABLE_FORMAT = {"orders": "{:,.0f}", "gmv": "{:,.0f}", "aov": "{:,.2f}", "margin_per_order": "{:,.2f}",
                "total_margin": "{:,.0f}", "on_time_pct": "{:.1f}", "repeat_pct": "{:.1f}"}


def show_table(df, **kwargs):
    return st.dataframe(df.style.format({k: v for k, v in TABLE_FORMAT.items() if k in df}), hide_index=True,
                        width="stretch", column_config=LABELS, **kwargs)


# ---------- Filters (sidebar): they drive the Explore and Drill-down tabs ----------
with st.sidebar:
    st.header("Filters")
    st.caption("Apply to the **Explore** and **Drill-down** tabs.")
    cities = st.multiselect("City", CITIES, placeholder="All cities", key="f_city")
    bands = st.multiselect("Hour band", run("SELECT DISTINCT hour_band FROM orders ORDER BY 1").hour_band.tolist(),
                           placeholder="All hours", format_func=lambda b: b[2:], key="f_band")
    weeks = st.slider("Week", 1, 16, (9, 16), key="f_week", help="Weeks count from 3 Aug. Night delivery launched in week 9.")
    group = st.selectbox("Experiment group", ["All", "free_delivery", "control"],
                         format_func={"All": "All", "free_delivery": "Free delivery", "control": "Control"}.get, key="f_group")
    st.divider()
    st.caption("Night = 00:00 to 04:00 IST. Cleaned, delivered orders, 3 Aug to 22 Nov 2026.")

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

st.title("🌙 Zippto Night Owl")
st.caption("Midnight-to-4 AM delivery launched in 4 cities on 28 Sep 2026. The CFO says nights burn cash; Growth says they build a habit.")

story, whatif, explore, drill, experiment, answers, bonus, ask = st.tabs(
    ["🎯 The answer", "🧮 What if?", "📊 Explore", "🔎 Drill-down", "🧪 Experiment", "✅ 12 answers", "🔮 Bonus",
     "💬 Ask the data"])

# ---------- 1. The story ----------
with story:
    band = output("margin_by_band").iloc[0]
    eff = output("exp_effects").set_index("metric")
    scen = output("city_paid_scenario").set_index("city").loc[CITIES]
    weekly = output("exp_weekly")
    st.markdown(f"""<div class="hero"><div class="kicker">The verdict</div>
      <div class="big">Night orders lose money: −₹{abs(band.margin):.2f} on every order</div>
      <div class="sub">Each night order covers its own rider and packaging, but there are too few to pay for keeping stores open.
      Free delivery adds orders for a while, then the effect fades and only the lost fee remains.</div>
      <div class="stat"><div><b>−₹21.52</b><span>margin per night order</span></div>
      <div><b>₹97.17</b><span>margin per day order</span></div>
      <div><b>−₹{abs(band.total_margin) / 1e5:.2f} lakh</b><span>lost at night in 8 weeks</span></div>
      <div><b>16.9%</b><span>of orders since launch are at night</span></div></div></div>""", unsafe_allow_html=True)

    left, right = st.columns(2, gap="large")
    with left, st.container(border=True):
        section("1 · Unit economics", "A night order earns ₹48.71, then the store cost takes ₹70.23",
                "Average night order since launch (₹). Goods margin = 22% of (GMV − discount).")
        steps = [("Goods<br>margin", band.goods_margin), ("Delivery<br>fee", band.delivery_fee),
                 ("Rider", -band.rider_cost), ("Pack-<br>aging", -band.packaging_cost), ("Store<br>cost", -band.store_cost)]
        fig = go.Figure(go.Waterfall(
            x=[s[0] for s in steps] + ["Margin"], y=[s[1] for s in steps] + [0],
            measure=["relative"] * len(steps) + ["total"], text=[f"{v:+.2f}" for _, v in steps] + [f"{band.margin:.2f}"],
            textposition="outside", increasing=dict(marker_color=BLUE), decreasing=dict(marker_color=ORANGE),
            totals=dict(marker_color=RED), connector=dict(line=dict(color="#c3c9d1", width=1)),
            hovertemplate="%{x}: ₹%{y:.2f}<extra></extra>"))
        fig.update_yaxes(range=[-40, 130])
        fig.update_xaxes(tickangle=0)
        st.plotly_chart(style(fig, height=340), width="stretch")

    with right, st.container(border=True):
        section("2 · Volume", "Only Bengaluru gets enough orders to cover a store",
                "Orders per store per night if everyone paid the ₹25 fee, against the ~37 needed to break even")
        colours = [GREEN, "#e0a100", RED, RED]          # keep, test, pause, pause: matches the recommendation
        fig = go.Figure(go.Bar(x=CITIES, y=scen.orders_per_store_night, marker_color=colours,
                               text=[f"{v:.0f}" for v in scen.orders_per_store_night], textposition="outside",
                               hovertemplate="%{x}: %{y:.1f} orders per store-night<extra></extra>"))
        fig.add_hline(y=37.1, line_dash="dash", line_color=INK, annotation_text="Break-even ≈ 37",
                      annotation_position="top right")
        fig.update_yaxes(range=[0, 52])
        st.plotly_chart(style(fig, y_title="Orders per store-night", height=340), width="stretch")

    left, right = st.columns(2, gap="large")
    with left, st.container(border=True):
        section("3 · The experiment", "Free delivery's boost fades from 37% to zero in 8 weeks",
                f"Overall +{eff.lift_pct['Night orders per assigned customer']:.1f}% night orders, but "
                f"₹{-eff['diff']['Night margin before store cost per assigned customer (Rs)']:.2f} less margin per customer")
        fig = go.Figure(go.Scatter(x=weekly.week, y=weekly.lift_pct, mode="lines+markers+text", line=dict(color=BLUE, width=3),
                                   marker_size=10, text=[f"{v:.0f}%" for v in weekly.lift_pct.clip(lower=0)],
                                   textposition="top center", error_y=dict(array=weekly.lift_high - weekly.lift_pct,
                                   arrayminus=weekly.lift_pct - weekly.lift_low, color="#9dc8f7", thickness=1.5),
                                   hovertemplate="Week %{x}: %{y:.1f}% lift<extra></extra>"))
        fig.add_hline(y=0, line_color="#9aa3ad")
        fig.update_xaxes(title="Weeks since launch", dtick=1)
        st.plotly_chart(style(fig, y_title="Lift in night orders (%)", height=330), width="stretch")

    with right, st.container(border=True):
        section("4 · The habit", "Night customers come back at night, but not more by day",
                "This is Growth's strongest point, and its limit")
        habit = output("bonus_day_habit")
        c1, c2 = st.columns(2)
        c1.metric("Reorder at night", "85.7%", help="Q8: of 8,968 night customers, 7,687 ordered at night twice or more.")
        c2.metric("Change in day orders", f"{habit.night_users[2] - habit.other_users[2]:+.2f}",
                  help="Per night customer, 8 weeks before vs after launch, compared with other customers (p = 0.09).")
        fig = go.Figure()
        for col, name, colour in [("night_users", "Night customers", BLUE), ("other_users", "Everyone else", "#9aa3ad")]:
            fig.add_bar(x=["8 weeks before launch", "8 weeks after launch"], y=habit[col][:2], name=name, marker_color=colour,
                        text=[f"{v:.2f}" for v in habit[col][:2]], textposition="outside",
                        hovertemplate="%{x}: %{y:.3f} day orders<extra>" + name + "</extra>")
        fig.update_yaxes(range=[0, 4.3])
        st.plotly_chart(style(fig, y_title="Day orders per customer", height=215), width="stretch")
        st.markdown("The habit is real but stays inside the loss-making window, so nothing pays back the night loss.")

    st.markdown("&nbsp;")
    section("Recommendation", "End free delivery, then decide city by city")
    plan = [("Bengaluru", "keep", "Keep", "≈43 orders per store-night clears break-even: about&nbsp;+₹337 per store per night."),
            ("Mumbai", "test", "Test 4 weeks", "≈37 orders, right at break-even. Keep only if it averages 38+ with the fee."),
            ("Gurugram", "pause", "Pause", "≈21 orders. Even with the fee, about −₹1,011 per store per night."),
            ("Hyderabad", "pause", "Pause", "≈21 orders. Even with the fee, about −₹941 per store per night.")]
    for col, (city, cls, tag, text) in zip(st.columns(4), plan):
        col.markdown(f'<div class="card"><span class="tag {cls}">{tag}</span><h4>{city}</h4>{text}</div>', unsafe_allow_html=True)
    st.caption("Biggest risk: the cost sheet leaves refunds out of margin. If refunds are a full loss, even Bengaluru loses money at night.")

# ---------- 2. What if? A live decision simulator ----------
with whatif:
    st.markdown("**Change the levers and watch each city's night P&L update.** Defaults reproduce the memo: everyone pays ₹25, "
                "demand as in the control group, costs from the cost sheet.")
    base = output("city_paid_scenario").set_index("city").loc[CITIES]
    with st.container(border=True):
        a, b, c, d = st.columns(4)
        fee = a.slider("Night delivery fee (₹)", 0, 50, 25, 5, key="w_fee",
                       help="Every ₹1 of fee is ₹1 of margin per order. The test showed ₹0 lifts orders ~15% at first, ~7% later.")
        demand = b.slider("Change in night demand (%)", -30, 50, 0, 5, key="w_demand",
                          help="Applied to orders per store per night in every city.")
        rider = c.slider("Night rider cost per order (₹)", 30, 70, 58, 2, key="w_rider")
        store = d.slider("Store cost per night (₹)", 1000, 3000, 2300, 100, key="w_store")
    per_order = base.margin_per_order_before_store + (fee - 25) + (58 - rider)
    orders = base.orders_per_store_night * (1 + demand / 100)
    profit = orders * per_order - store
    need = store / per_order.where(per_order > 0)
    wins = int((profit > 0).sum())
    total = (profit * 4 * 56).sum()
    sign = "+" if total >= 0 else "−"
    st.markdown(f"""<div class="hero" style="padding:20px 26px"><div class="kicker">With these settings</div>
      <div class="big" style="font-size:1.6rem">{wins} of 4 cities make money at night</div>
      <div class="stat"><div><b>{sign}₹{abs(total) / 1e5:.2f} lakh</b><span>night profit over 8 weeks, all 16 stores</span></div>
      <div><b>₹{per_order.mean():.0f}</b><span>earned per order before store cost</span></div>
      <div><b>{need.mean():.0f}</b><span>orders per store-night to break even</span></div>
      <div><b>−₹6.32 lakh</b><span>what actually happened (half had free delivery)</span></div></div></div>""", unsafe_allow_html=True)

    left, right = st.columns([3, 2], gap="large")
    with left, st.container(border=True):
        x = list(range(0, 81))
        avg = per_order.mean()
        fig = go.Figure()
        fig.add_hrect(y0=0, y1=2000, fillcolor="rgba(10,143,31,0.06)", line_width=0)
        fig.add_hrect(y0=-2500, y1=0, fillcolor="rgba(220,60,61,0.06)", line_width=0)
        fig.add_hline(y=0, line_color="#9aa3ad")
        fig.add_scatter(x=x, y=[v * avg - store for v in x], mode="lines", line=dict(color="#9aa3ad", width=2, dash="dot"),
                        name="Profit curve (average city)", hovertemplate="%{x} orders: ₹%{y:,.0f}<extra></extra>")
        fig.add_scatter(x=orders, y=profit, mode="markers+text", text=CITIES,
                        textposition=["top center", "top left", "bottom right", "top left"],
                        marker=dict(size=18, color=[GREEN if p > 0 else RED for p in profit], line=dict(color="white", width=2)),
                        name="Cities", hovertemplate="%{text}: %{x:.1f} orders, ₹%{y:,.0f} per store-night<extra></extra>")
        fig.update_xaxes(title="Orders per store per night", range=[0, 80])
        fig.update_yaxes(range=[-2500, 2000])
        st.plotly_chart(style(fig, "Profit per store-night: where each city sits on the curve", "₹ per store per night", 400),
                        width="stretch")
    with right, st.container(border=True):
        st.markdown("**City by city**")
        for city in CITIES:
            p = profit[city]
            verdict = "Keep" if p > 150 else ("Borderline" if p > -150 else "Pause")
            cls = {"Keep": "keep", "Borderline": "test", "Pause": "pause"}[verdict]
            st.markdown(f'<div class="card" style="margin-bottom:8px;padding:10px 14px"><span class="tag {cls}">{verdict}</span> '
                        f'<b>{city}</b><br>{"+" if p >= 0 else "−"}₹{abs(p):,.0f} per store-night · '
                        f'{orders[city]:.0f} orders, needs {need[city]:.0f}</div>', unsafe_allow_html=True)
        st.caption("Uses the control group (always paid ₹25) scaled to all customers. Refunds are left out, as in the cost sheet.")

# ---------- 3. Explore ----------
with explore:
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

        st.markdown("&nbsp;")
        weekly_f = run(f"SELECT week_no, is_night, {METRICS} FROM orders WHERE {where} GROUP BY 1, 2 ORDER BY 1", params)
        by_band = run(f"SELECT hour_band, {METRICS} FROM orders WHERE {where} GROUP BY 1 ORDER BY 1", params)
        pick = st.segmented_control("Weekly measure", ["orders", "gmv", "aov", "margin_per_order", "on_time_pct"],
                                    default="margin_per_order", format_func=LABELS.get) or "margin_per_order"
        left, right = st.columns([3, 2], gap="large")
        with left, st.container(border=True):
            fig = go.Figure()
            for is_night, name, colour in [(False, "Day", ORANGE), (True, "Night", BLUE)]:
                d = weekly_f[weekly_f.is_night == is_night]
                if len(d):
                    fig.add_scatter(x=d.week_no, y=d[pick], name=name, mode="lines+markers", line=dict(color=colour, width=2.5),
                                    marker_size=8, hovertemplate="Week %{x}: %{y:,.1f}<extra>" + name + "</extra>")
            fig.update_xaxes(title="Week (launch = week 9)", dtick=1)
            if pick != "margin_per_order":
                fig.update_yaxes(rangemode="tozero")
            st.plotly_chart(style(fig, f"{LABELS[pick]} by week"), width="stretch")
        with right, st.container(border=True):
            fig = go.Figure(go.Bar(x=by_band.hour_band.str[2:].str.replace(" ", "<br>"), y=by_band.margin_per_order,
                                   marker_color=[RED if v < 0 else BLUE for v in by_band.margin_per_order],
                                   text=by_band.margin_per_order.round(1), textposition="outside",
                                   hovertemplate="%{x}: ₹%{y:.2f}<extra></extra>"))
            fig.update_xaxes(tickangle=0)
            fig.update_yaxes(range=[min(0, by_band.margin_per_order.min()) * 1.3 - 5, by_band.margin_per_order.max() * 1.15 + 5])
            st.plotly_chart(style(fig, "Margin per order by hour band (₹)"), width="stretch")
        st.caption("Margin = 22% of (GMV − discount) + delivery fee − rider − ₹7 packaging − night store cost. "
                   "Each store-night's ₹2,300 is spread over that store-night's orders.")
        heat = run(f"""SELECT city, order_hour, avg(margin) AS margin, count(*) AS orders FROM orders WHERE {where}
                       GROUP BY ALL ORDER BY ALL""", params)
        if len(heat):
            with st.container(border=True):
                z = heat.pivot(index="city", columns="order_hour", values="margin")
                n = heat.pivot(index="city", columns="order_hour", values="orders")
                fig = go.Figure(go.Heatmap(z=z.values, x=[f"{h:02d}" for h in z.columns], y=z.index, customdata=n.values,
                                           zmid=0, colorscale=[[0, RED], [0.5, "#f2f2f2"], [1, BLUE]], xgap=2, ygap=2,
                                           colorbar=dict(title="₹/order", thickness=12),
                                           hovertemplate="%{y}, %{x}:00: ₹%{z:.1f} per order, %{customdata:,} orders<extra></extra>"))
                fig.update_xaxes(title="Hour of day (IST)", type="category")
                st.plotly_chart(style(fig, "Where the money is lost: margin per order by city and hour (₹)", height=300),
                                width="stretch")
                st.caption("Red cells are losses. Every night hour loses money in every city. Gurugram and Hyderabad lose the most "
                           "because their store cost is spread over half as many orders.")
        with st.expander("See the numbers by hour band"):
            show_table(by_band.assign(hour_band=by_band.hour_band.str[2:]))

# ---------- 3. Drill-down ----------
with drill:
    st.markdown("**City → store → hour → orders.** Select a city row, then a store row. The sidebar filters apply.")
    by_city = run(f"SELECT city, {METRICS} FROM orders WHERE {where} GROUP BY 1 ORDER BY margin_per_order", params)
    pick_row = dict(on_select="rerun", selection_mode="single-row")
    chosen = show_table(by_city, key="city_table", **pick_row).selection.rows
    if chosen and chosen[0] < len(by_city):
        city = by_city.city[chosen[0]]
        st.subheader(f"{city}: stores")
        by_store = run(f"SELECT store_id, {METRICS} FROM orders WHERE {where} AND city = ? GROUP BY 1 ORDER BY 1", params + [city])
        picked = show_table(by_store, key=f"store_table_{city}", **pick_row).selection.rows
        if picked and picked[0] < len(by_store):
            store = by_store.store_id[picked[0]]
            by_hour = run(f"SELECT order_hour, {METRICS} FROM orders WHERE {where} AND store_id = ? GROUP BY 1 ORDER BY 1", params + [store])
            fig = go.Figure(go.Bar(x=by_hour.order_hour, y=by_hour.margin_per_order,
                                   marker_color=[RED if v < 0 else BLUE for v in by_hour.margin_per_order],
                                   hovertemplate="%{x}:00: ₹%{y:.2f}<extra></extra>"))
            fig.update_xaxes(title="Hour of day (IST)", dtick=1)
            st.plotly_chart(style(fig, f"{store}: margin per order by hour (₹)"), width="stretch")
            st.write("Latest 200 orders")
            recent = run(f"""SELECT order_id, ordered_at, gmv, discount, delivery_fee, rider_cost, store_cost, margin, refund_amount,
                             delivered_minutes, is_on_time, experiment_group FROM orders WHERE {where} AND store_id = ?
                             ORDER BY ordered_at DESC LIMIT 200""", params + [store])
            st.dataframe(recent, hide_index=True, width="stretch",
                         column_config={c: st.column_config.NumberColumn(format="%.2f") for c in
                                        ["gmv", "discount", "delivery_fee", "rider_cost", "store_cost", "margin", "refund_amount"]})

# ---------- 4. Experiment ----------
with experiment:
    st.caption("Whole experiment, weeks 9 to 16, all 42,000 assigned customers. The sidebar filters do not apply.")
    c = st.columns(4)
    c[0].metric("Night orders per customer", "+14.9%", help="0.7467 free vs 0.6501 control, p < 0.0001")
    c[1].metric("Conversion", "+0.35 pts", help="Not significant, p = 0.38")
    c[2].metric("Night AOV", "+₹0.99", help="Not significant, p = 0.71")
    c[3].metric("Margin per customer", "−₹12.48", help="Before store cost. 95% interval −₹14.16 to −₹10.80")
    names = {"metric": "Measure", "free": "Free delivery", "control": "Control", "diff": "Difference", "ci_low": "95% low",
             "ci_high": "95% high", "lift_pct": "Lift %", "p": "p-value"}
    effects = output("exp_effects")[list(names)].round(4)
    effects["p"] = effects.p.map(lambda p: "<0.0001" if p < 0.0001 else f"{p:.4f}")
    with st.container(border=True):
        st.markdown("**Effects** (compared per assigned customer, Welch t-tests; AOV by the delta method)")
        st.dataframe(effects.rename(columns=names), hide_index=True, width="stretch")
    with st.container(border=True):
        st.markdown("**Randomisation checks** (p above 0.05 means no sign of a problem)")
        st.dataframe(output("exp_checks").rename(columns={"check": "Check", "free": "Free delivery", "control": "Control",
                                                          "p": "p-value"}).round(4), hide_index=True, width="stretch")

# ---------- 5. 12 answers ----------
with answers:
    st.caption("Fixed answers to the brief's 12 questions, each with the query that produced it. The sidebar filters do not apply.")
    for _, r in output("answers").iterrows():
        with st.expander(f"**Q{r.q}.** {r.question.replace(' (Rs)', '')}: {r.answer}"):
            st.code(r["query"], language="sql")

# ---------- 6. Bonus ----------
with bonus:
    st.caption("Results from src/bonus.py. The sidebar filters do not apply.")
    daily, forecast = output("bonus_night_daily"), output("bonus_forecast")
    city = st.selectbox("Forecast for", ["All cities"] + CITIES)
    past = daily if city == "All cities" else run(
        "SELECT order_date AS night, count(*) AS orders FROM orders WHERE is_night AND city = ? GROUP BY 1 ORDER BY 1", [city])
    f = forecast[forecast.city == city]
    with st.container(border=True):
        fig = go.Figure()
        fig.add_scatter(x=f.night, y=f.high, line_width=0, showlegend=False, hoverinfo="skip")
        fig.add_scatter(x=f.night, y=f.low, line_width=0, fill="tonexty", fillcolor="rgba(244,114,48,0.18)",
                        name="Typical nightly range", hoverinfo="skip")
        fig.add_scatter(x=past.night, y=past.orders, name="Actual", line=dict(color=BLUE, width=2))
        fig.add_scatter(x=f.night, y=f.forecast, name="Forecast", line=dict(color=ORANGE, width=2.5))
        fig.update_yaxes(rangemode="tozero")
        st.plotly_chart(style(fig, f"Night orders and 4-week forecast: {city}", "Orders per night", 380), width="stretch")
        st.write(f"About **{f.forecast.mean():,.0f} orders a night**, or **{f.forecast.sum():,.0f}** over 4 weeks, if nothing changes. "
                 "It uses the average of the last 14 nights, which beat a trend line when tested on past weeks (3.9% error).")
    with st.container(border=True):
        st.markdown("**Do night users order more during the day too? No.** Their day orders did not rise after launch "
                    "compared with other customers.")
        names = {"test": "Day orders per customer (8 weeks each)", "night_users": "Night users", "other_users": "Everyone else",
                 "diff": "Difference", "ci_low": "95% low", "ci_high": "95% high", "p": "p-value"}
        st.dataframe(output("bonus_day_habit").rename(columns=names).round(3), hide_index=True, width="stretch")

# ---------- 7. Ask the data ----------
with ask:
    st.write("Ask about orders, GMV, AOV, margin, refunds, on-time or repeat rate, by city, store, week, hour or group.")
    st.caption("This matches keywords to SQL and shows the query it ran, so it cannot invent numbers. It covers orders since "
               "launch unless you say “before launch” or “all 16 weeks”. The sidebar filters do not apply.")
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
