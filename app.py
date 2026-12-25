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
import llm  # noqa: E402

BLUE, ORANGE, RED, GREEN, AMBER, INK, MUTED, GRID = (
    "#1b64be", "#f47230", "#d64545", "#0a8f4f", "#e0a100", "#14213d", "#5b6b82", "#e9eef5")
CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")

st.markdown("""<style>
.block-container {max-width: 1280px; padding-top: 2rem; padding-bottom: 4rem}
[data-testid="stMetric"] {background: #fff; border: 1px solid #e3e8ef; border-radius: 14px; padding: 14px 18px;
                          box-shadow: 0 1px 2px rgba(20,33,61,.04)}
[data-testid="stMetricLabel"] p {font-size: .82rem; color: #5b6b82; font-weight: 500}
[data-testid="stMetricValue"] {font-size: 1.55rem; font-weight: 700}
[data-testid="stVerticalBlockBorderWrapper"] {background: #fff; box-shadow: 0 1px 2px rgba(20,33,61,.04)}
.stTabs [data-baseweb="tab-list"] {gap: 4px; border-bottom: 1px solid #e3e8ef}
.stTabs [data-baseweb="tab"] {font-weight: 600; padding: 10px 14px; border-radius: 10px 10px 0 0}
.stTabs [aria-selected="true"] {background: #fff}
.hero {background: linear-gradient(135deg, #0e2a4d 0%, #1b4f8f 100%); color: #fff; border-radius: 18px; padding: 26px 30px; margin: 4px 0 18px}
.hero .kicker {text-transform: uppercase; letter-spacing: .14em; font-size: .74rem; opacity: .75; font-weight: 600}
.hero .big {font-size: 1.9rem; font-weight: 800; line-height: 1.2; margin: 6px 0 8px}
.hero .sub {font-size: 1rem; opacity: .9; max-width: 920px; line-height: 1.55}
.stat {display: flex; gap: 12px; margin-top: 18px; flex-wrap: wrap}
.stat div {background: rgba(255,255,255,.1); border: 1px solid rgba(255,255,255,.12); border-radius: 12px; padding: 10px 16px; flex: 1; min-width: 160px}
.stat b {display: block; font-size: 1.4rem; font-weight: 700}
.stat span {font-size: .82rem; opacity: .8}
.tabhead {margin: 6px 0 16px}
.tabhead .kicker, .sec .kicker {font-size: .74rem; font-weight: 700; color: #1b64be; text-transform: uppercase; letter-spacing: .12em}
.tabhead .title {font-size: 1.45rem; font-weight: 800; color: #14213d; margin: 2px 0 4px; line-height: 1.25}
.tabhead .sub {color: #5b6b82; font-size: .98rem; max-width: 980px}
.sec {margin: 0 0 6px}
.sec .title {font-size: 1.08rem; font-weight: 700; color: #14213d; margin: 2px 0 2px; line-height: 1.3}
.sec .sub {color: #5b6b82; font-size: .9rem}
.card {background: #fff; border: 1px solid #e3e8ef; border-radius: 14px; padding: 16px 18px; height: 100%}
.card h4 {margin: 2px 0 4px; font-size: 1.02rem; color: #14213d}
.card p {margin: 0; color: #36445a; font-size: .93rem}
.ans {background: #fff; border: 1px solid #e3e8ef; border-radius: 14px; padding: 14px 16px; min-height: 150px; margin-bottom: 4px}
.ans .q {font-size: .72rem; font-weight: 700; color: #1b64be; letter-spacing: .1em}
.ans .question {font-size: .9rem; color: #5b6b82; margin: 2px 0 8px; min-height: 2.4em}
.ans .a {font-size: 1.05rem; font-weight: 700; color: #14213d; line-height: 1.35}
.ans .alt {font-size: .8rem; color: #8a5a00; background: #fff5dc; border-radius: 8px; padding: 6px 8px; margin-top: 8px}
.tag {display: inline-block; padding: 2px 10px; border-radius: 99px; font-size: .74rem; font-weight: 700; margin-bottom: 6px}
.keep {background: #e2f5ea; color: #087443} .test {background: #fff3d6; color: #8a5a00} .pause {background: #fde6e6; color: #a32323}
.check {display: flex; gap: 10px; align-items: flex-start}
.check .ok {background: #e2f5ea; color: #087443; border-radius: 99px; width: 24px; height: 24px; display: flex; align-items: center; justify-content: center; font-weight: 800; flex: none}
section[data-testid="stSidebar"] h2 {color: #fff}
@keyframes fadeUp {from {opacity: 0; transform: translateY(14px)} to {opacity: 1; transform: none}}
[data-testid="stVerticalBlockBorderWrapper"], .debate, .score, .cta {animation: fadeUp .7s ease both}
.sky {position: relative; overflow: hidden; color: #fff; border-radius: 22px; padding: 38px 40px 30px; margin: 4px 0 16px;
      background: radial-gradient(1.5px 1.5px at 12% 22%, #fff 50%, transparent 51%), radial-gradient(1px 1px at 28% 68%, #fff 50%, transparent 51%),
      radial-gradient(1.5px 1.5px at 46% 14%, #fff 50%, transparent 51%), radial-gradient(1px 1px at 63% 42%, #fff 50%, transparent 51%),
      radial-gradient(1.5px 1.5px at 78% 72%, #fff 50%, transparent 51%), radial-gradient(1px 1px at 88% 24%, #fff 50%, transparent 51%),
      radial-gradient(1px 1px at 36% 88%, #fff 50%, transparent 51%), radial-gradient(1px 1px at 92% 52%, #fff 50%, transparent 51%),
      linear-gradient(160deg, #050b1f 0%, #0e2a4d 55%, #1b3f73 100%)}
.sky .moon {position: absolute; right: 36px; top: 26px; font-size: 3.2rem; filter: drop-shadow(0 0 18px rgba(255,236,170,.6))}
.sky .kicker {text-transform: uppercase; letter-spacing: .16em; font-size: .74rem; opacity: .7; font-weight: 600}
.sky .hook {font-size: 2.35rem; font-weight: 800; line-height: 1.15; margin: 10px 0 12px; max-width: 900px}
.sky .sub {font-size: 1.02rem; opacity: .85; max-width: 760px; line-height: 1.6}
.sky .vs {display: flex; align-items: center; gap: 16px; margin-top: 22px; flex-wrap: wrap}
.sky .side {background: rgba(255,255,255,.08); border: 1px solid rgba(255,255,255,.14); border-radius: 14px; padding: 12px 20px; min-width: 190px}
.sky .side span {display: block; font-size: .8rem; opacity: .75} .sky .side b {font-size: 1.8rem; font-weight: 800}
.sky .mid {font-weight: 800; opacity: .6; letter-spacing: .1em}
.red {color: #ff7b7b} .green {color: #5fd99a}
.debate {display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin: 0 0 18px}
.voice {border-radius: 16px; padding: 18px 20px; border: 1px solid #e3e8ef; background: #fff}
.voice.cfo {border-left: 5px solid #d64545} .voice.growth {border-left: 5px solid #0a8f4f}
.voice .who {font-size: .78rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: #5b6b82}
.voice .quote {font-size: 1.45rem; font-weight: 800; color: #14213d; margin: 4px 0}
.voice .claim {color: #5b6b82; font-size: .93rem}
.chap .num {font-size: .72rem; font-weight: 700; color: #1b64be; letter-spacing: .12em; text-transform: uppercase}
.chap .bar {height: 4px; background: #e9eef5; border-radius: 4px; margin: 6px 0 10px} .chap .bar i {display: block; height: 100%; background: #1b64be; border-radius: 4px}
.chap .ctitle {font-size: 1.2rem; font-weight: 800; color: #14213d; line-height: 1.25}
.chap .chook {color: #5b6b82; font-size: .93rem; margin: 2px 0 4px; font-style: italic}
.verdict {border-radius: 12px; padding: 10px 14px; margin-top: 2px; font-size: .9rem; display: flex; flex-direction: column; gap: 2px}
.verdict b {font-size: .82rem; letter-spacing: .04em} .verdict span {color: #36445a}
.v-cfo {background: #fdeeee} .v-cfo b {color: #a32323} .v-growth {background: #e6f6ee} .v-growth b {color: #087443}
.v-split {background: #fff5dc} .v-split b {color: #8a5a00}
.score {text-align: center; border-radius: 20px; padding: 26px; margin: 18px 0 22px; color: #fff;
        background: linear-gradient(135deg, #0e2a4d, #1b4f8f)}
.score .kicker {text-transform: uppercase; letter-spacing: .16em; font-size: .74rem; opacity: .7; font-weight: 600}
.score .tally {display: flex; justify-content: center; gap: 34px; margin: 10px 0 8px}
.score .tally b {display: block; font-size: 2.6rem; font-weight: 800; line-height: 1} .score .tally span {font-size: .85rem; opacity: .8}
.score .final {font-size: 1.15rem; font-weight: 600; max-width: 760px; margin: 6px auto 0; line-height: 1.5}
.cta {display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap; align-items: center; margin: 16px 0 6px;
      background: #fff; border: 1px dashed #b8c8de; border-radius: 16px; padding: 16px 20px; font-size: .98rem}
.cta .red {color: #d64545; font-weight: 800} .cta .go {color: #1b64be; font-weight: 600}
@media (max-width: 760px) {.debate {grid-template-columns: 1fr} .sky .hook {font-size: 1.7rem} .sky .moon {display: none}}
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


def style(fig, y_title="", height=340, legend=True):
    """One chart style everywhere. Titles live in the page above each chart, so they never overlap it."""
    fig.update_layout(height=height, margin=dict(l=8, r=8, t=34 if legend else 12, b=8), plot_bgcolor="white",
                      paper_bgcolor="white", font=dict(family="Inter, sans-serif", color=INK, size=12.5),
                      yaxis=dict(title=y_title, gridcolor=GRID, zerolinecolor="#b8c2d0", title_font=dict(color=MUTED)),
                      xaxis=dict(showgrid=False, title_font=dict(color=MUTED)), bargap=0.35, showlegend=legend,
                      legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, xanchor="left", font=dict(size=12)),
                      hoverlabel=dict(bgcolor="white", font=dict(family="Inter, sans-serif")))
    return fig


def chart(fig, **kw):
    st.plotly_chart(style(fig, **kw), width="stretch", config={"displayModeBar": False})


def tab_header(kicker, title, sub=""):
    st.markdown(f'<div class="tabhead"><div class="kicker">{kicker}</div><div class="title">{title}</div>'
                + (f'<div class="sub">{sub}</div>' if sub else "") + "</div>", unsafe_allow_html=True)


def section(kicker, title, sub=""):
    st.markdown(f'<div class="sec"><div class="kicker">{kicker}</div><div class="title">{title}</div>'
                + (f'<div class="sub">{sub}</div>' if sub else "") + "</div>", unsafe_allow_html=True)


def rupees(v, d=0):
    return f"{'−' if v < 0 else ''}₹{abs(v):,.{d}f}"


METRICS = """count(*) AS orders, sum(gmv) AS gmv, avg(gmv) AS aov, avg(margin) AS margin_per_order,
             sum(margin) AS total_margin, 100.0 * avg(CAST(is_on_time AS INT)) AS on_time_pct"""
LABELS = {"orders": "Orders", "gmv": "GMV (₹)", "aov": "AOV (₹)", "margin_per_order": "Margin per order (₹)",
          "total_margin": "Total margin (₹)", "on_time_pct": "On-time %"}
COLUMNS = {"city": st.column_config.TextColumn("City"), "store_id": st.column_config.TextColumn("Store"),
           "orders": st.column_config.NumberColumn("Orders", format="localized"),
           "gmv": st.column_config.NumberColumn("GMV (₹)", format="localized"),
           "aov": st.column_config.NumberColumn("AOV (₹)", format="%.2f"),
           "margin_per_order": st.column_config.NumberColumn("Margin / order (₹)", format="%.2f"),
           "total_margin": st.column_config.NumberColumn("Total margin (₹)", format="localized"),
           "on_time_pct": st.column_config.ProgressColumn("On-time", format="%.1f%%", min_value=0, max_value=100)}


def table(df, **kw):
    return st.dataframe(df, hide_index=True, width="stretch", column_config=COLUMNS, **kw)


# ---------- Filters (sidebar) ----------
with st.sidebar:
    st.markdown("## 🌙 Filters")
    st.caption("These drive the **Explore** and **Drill-down** tabs.")
    cities = st.multiselect("City", CITIES, placeholder="All cities", key="f_city")
    bands = st.multiselect("Hour band", run("SELECT DISTINCT hour_band FROM orders ORDER BY 1").hour_band.tolist(),
                           placeholder="All hours", format_func=lambda b: b[2:], key="f_band")
    weeks = st.slider("Week", 1, 16, (9, 16), key="f_week", help="Weeks count from 3 Aug. Night delivery launched in week 9.")
    group = st.selectbox("Experiment group", ["All", "free_delivery", "control"], key="f_group",
                         format_func={"All": "All", "free_delivery": "Free delivery", "control": "Control"}.get)
    st.divider()
    st.caption("Night = 00:00–04:00 IST · cleaned, delivered orders · 3 Aug – 22 Nov 2026")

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

st.title("Zippto Night Owl")
st.caption("Midnight-to-4 AM delivery launched in 4 cities on 28 Sep 2026. The CFO says nights burn cash; Growth says they build a habit.")

story, whatif, explore, drill, experiment, answers, memo, bonus, ask = st.tabs(
    ["🌙 The story", "🧮 What if?", "📊 Explore", "🔎 Drill-down", "🧪 Experiment", "✅ 12 answers", "📋 Memo & data", "🔮 Bonus",
     "💬 Ask the data"])

band = output("margin_by_band").iloc[0]
eff = output("exp_effects").set_index("metric")
scen = output("city_paid_scenario").set_index("city").loc[CITIES]
weekly = output("exp_weekly")

# ---------- 1. The story ----------
with story:
    per_night = band.total_margin / 56                    # 56 nights since launch
    st.markdown(f"""<div class="sky">
      <div class="moon">🌙</div>
      <div class="kicker">Zippto Night Owl · 8 weeks of midnight deliveries</div>
      <div class="hook">Every night Zippto stays open,<br>it loses about <span class="red">₹{abs(per_night):,.0f}</span>.</div>
      <div class="sub">Two leaders, one question. The CFO says nights burn cash. Growth says they build a habit.
      {int(band.orders):,} night orders later, the data has an answer. Follow the evidence in four chapters.</div>
      <div class="vs"><div class="side"><span>Every night order</span><b class="red">−₹{abs(band.margin):.2f}</b></div>
      <div class="mid">vs</div><div class="side"><span>Every day order</span><b class="green">+₹97.17</b></div></div>
    </div>""", unsafe_allow_html=True)

    st.markdown("""<div class="debate">
      <div class="voice cfo"><div class="who">💼 The CFO</div><div class="quote">“Nights burn cash.”</div>
      <div class="claim">Night orders cost more to deliver and keep stores open with too few customers.</div></div>
      <div class="voice growth"><div class="who">🚀 Growth</div><div class="quote">“Nights build a habit.”</div>
      <div class="claim">Night customers keep coming back, and free delivery brings in more orders.</div></div>
    </div>""", unsafe_allow_html=True)

    def chapter(n, title, hook):
        st.markdown(f'<div class="chap"><div class="num">Chapter {n} of 4</div><div class="bar"><i style="width:{n * 25}%"></i></div>'
                    f'<div class="ctitle">{title}</div><div class="chook">{hook}</div></div>', unsafe_allow_html=True)

    def verdict(winner, text):
        cls = {"CFO": "v-cfo", "Growth": "v-growth", "Split": "v-split"}[winner]
        label = {"CFO": "💼 Point to the CFO", "Growth": "🚀 Point to Growth", "Split": "⚖️ Split decision"}[winner]
        st.markdown(f'<div class="verdict {cls}"><b>{label}</b><span>{text}</span></div>', unsafe_allow_html=True)

    left, right = st.columns(2, gap="medium")
    with left, st.container(border=True):
        chapter(1, "The cost of staying awake", "A night order brings in about ₹114. Watch where it goes.")
        steps = [("Goods<br>margin", band.goods_margin), ("Delivery<br>fee", band.delivery_fee), ("Rider", -band.rider_cost),
                 ("Pack-<br>aging", -band.packaging_cost), ("Store<br>cost", -band.store_cost)]
        fig = go.Figure(go.Waterfall(
            x=[s[0] for s in steps] + ["What's<br>left"], y=[s[1] for s in steps] + [0],
            measure=["relative"] * len(steps) + ["total"], text=[f"{v:+.0f}" for _, v in steps] + [f"{band.margin:.2f}"],
            textposition="outside", increasing=dict(marker_color=BLUE), decreasing=dict(marker_color=ORANGE),
            totals=dict(marker_color=RED), connector=dict(line=dict(color="#c3cbd6", width=1)),
            hovertemplate="%{x}: ₹%{y:.2f}<extra></extra>"))
        fig.update_yaxes(range=[-40, 135])
        chart(fig, y_title="₹ per night order", height=300, legend=False)
        verdict("CFO", "Riders cost ₹58 at night instead of ₹34, and the store cost takes ₹70.23. Every order ends ₹21.52 down.")

    with right, st.container(border=True):
        chapter(2, "Not every city sleeps the same", "A store needs about 37 orders a night to pay for itself.")
        fig = go.Figure(go.Bar(x=CITIES, y=scen.orders_per_store_night, marker_color=[GREEN, AMBER, RED, RED],
                               text=[f"{v:.0f}" for v in scen.orders_per_store_night], textposition="outside",
                               hovertemplate="%{x}: %{y:.1f} orders per store-night<extra></extra>"))
        fig.add_hline(y=37.1, line_dash="dash", line_color=INK, annotation_text="Break-even ≈ 37",
                      annotation_position="top right", annotation_font_color=INK)
        fig.update_yaxes(range=[0, 52])
        chart(fig, y_title="Orders per store-night (all paying ₹25)", height=300, legend=False)
        verdict("Split", "Bengaluru clears the bar with ≈43 orders. Mumbai sits on it. Gurugram and Hyderabad reach only ≈21.")

    left, right = st.columns(2, gap="medium")
    with left, st.container(border=True):
        chapter(3, "The twist: free delivery's sugar rush", "Free delivery looked like a win in week 1. Then this happened.")
        fig = go.Figure(go.Scatter(
            x=weekly.week, y=weekly.lift_pct, mode="lines+markers+text", line=dict(color=BLUE, width=3), marker_size=9,
            text=[f"{v:.0f}%" for v in weekly.lift_pct.clip(lower=0)], textposition="top right",
            fill="tozeroy", fillcolor="rgba(27,100,190,0.08)", hovertemplate="Week %{x}: %{y:.1f}% more night orders<extra></extra>"))
        fig.add_hline(y=0, line_color="#b8c2d0")
        fig.update_xaxes(title="Weeks since launch", dtick=1)
        fig.update_yaxes(range=[-5, 45])
        chart(fig, y_title="Extra night orders (%)", height=300, legend=False)
        verdict("CFO", f"The +37% boost fades to zero by week 8, while each customer brings "
                       f"₹{-eff['diff']['Night margin before store cost per assigned customer (Rs)']:.2f} less margin.")

    with right, st.container(border=True):
        chapter(4, "Growth's best argument", "Do night customers really come back?")
        habit = output("bonus_day_habit")
        c1, c2 = st.columns(2)
        c1.metric("Reorder at night", "85.7%", help="Q8: of 8,968 night customers, 7,687 ordered at night twice or more.")
        c2.metric("Extra day orders", f"{habit.night_users[2] - habit.other_users[2]:+.2f}",
                  help="Per night customer, 8 weeks before vs after launch, compared with other customers (p = 0.09).")
        fig = go.Figure()
        for col, name, colour in [("night_users", "Night customers", BLUE), ("other_users", "Everyone else", "#a9b4c4")]:
            fig.add_bar(x=["Day orders before launch", "Day orders after launch"], y=habit[col][:2], name=name, marker_color=colour,
                        text=[f"{v:.2f}" for v in habit[col][:2]], textposition="outside",
                        hovertemplate="%{x}: %{y:.3f}<extra>" + name + "</extra>")
        fig.update_yaxes(range=[0, 4.4])
        chart(fig, y_title="Per customer", height=190)
        verdict("Growth", "The habit is real: 86% come back at night. But it stays at night, so it doesn't pay back the loss by day.")

    st.markdown(f"""<div class="score"><div class="kicker">The verdict</div>
      <div class="tally"><div><b>2</b><span>💼 CFO</span></div><div><b>1</b><span>⚖️ Split</span></div><div><b>1</b><span>🚀 Growth</span></div></div>
      <div class="final">The CFO is right about the money. Growth is right about the habit,
      but only Bengaluru has enough of it to pay the bills.</div></div>""", unsafe_allow_html=True)

    section("The decision", "Four moves, one per city", "End free night delivery everywhere first, then:")
    plan = [("Bengaluru", "keep", "Keep", "≈43 orders a night clears break-even: about <span style=\"white-space:nowrap\">+₹337</span> per store per night."),
            ("Mumbai", "test", "Test 4 weeks", "≈37 orders, right at break-even. Keep only if it averages 38+ with the fee."),
            ("Gurugram", "pause", "Pause", "≈21 orders. Even with the fee, about −₹1,011 per store per night."),
            ("Hyderabad", "pause", "Pause", "≈21 orders. Even with the fee, about −₹941 per store per night.")]
    for col, (city, cls, tag, text) in zip(st.columns(4), plan):
        col.markdown(f'<div class="card"><span class="tag {cls}">{tag}</span><h4>{city}</h4><p>{text}</p></div>',
                     unsafe_allow_html=True)
    st.markdown(f"""<div class="cta"><div><b>Doing nothing has a price.</b> At the current rate, four more weeks of nights cost
      about <span class="red">₹{abs(per_night) * 28 / 1e5:.2f} lakh</span>.</div>
      <div class="go">Think you can make nights pay? Open <b>🧮 What if?</b> and pull the levers yourself →</div></div>""",
                unsafe_allow_html=True)
    st.caption("Biggest risk: the cost sheet leaves refunds out of margin. If refunds are a full loss, even Bengaluru loses money at night.")

# ---------- 2. What if? ----------
with whatif:
    tab_header("Decision simulator", "What would it take for nights to make money?",
               "Drag the levers. Defaults reproduce the memo: everyone pays ₹25, demand as in the control group, costs from the cost sheet.")
    with st.container(border=True):
        a, b, c, d = st.columns(4, gap="large")
        fee = a.slider("Night delivery fee (₹)", 0, 50, 25, 5, key="w_fee",
                       help="Every ₹1 of fee is ₹1 of margin per order. The test showed ₹0 lifts orders ~15% at first, ~7% later.")
        demand = b.slider("Change in night demand (%)", -30, 50, 0, 5, key="w_demand",
                          help="Applied to orders per store per night in every city.")
        rider = c.slider("Night rider cost per order (₹)", 30, 70, 58, 2, key="w_rider")
        store = d.slider("Store cost per night (₹)", 1000, 3000, 2300, 100, key="w_store")
    per_order = scen.margin_per_order_before_store + (fee - 25) + (58 - rider)
    orders = scen.orders_per_store_night * (1 + demand / 100)
    profit = orders * per_order - store
    need = store / per_order.where(per_order > 0)
    wins = int((profit > 0).sum())
    total = (profit * 4 * 56).sum()
    st.markdown(f"""<div class="hero" style="padding:20px 26px"><div class="kicker">With these settings</div>
      <div class="big" style="font-size:1.6rem">{wins} of 4 cities make money at night</div>
      <div class="stat"><div><b>{"+" if total >= 0 else "−"}₹{abs(total) / 1e5:.2f} lakh</b><span>night profit over 8 weeks, all 16 stores</span></div>
      <div><b>₹{per_order.mean():.0f}</b><span>earned per order before store cost</span></div>
      <div><b>{need.mean():.0f}</b><span>orders per store-night to break even</span></div>
      <div><b>−₹6.32 lakh</b><span>what actually happened (half had free delivery)</span></div></div></div>""",
                unsafe_allow_html=True)
    left, right = st.columns([3, 2], gap="medium")
    with left, st.container(border=True):
        section("Profit curve", "Where each city sits", "Profit per store-night against orders per store-night.")
        x = list(range(0, 81))
        fig = go.Figure()
        fig.add_hrect(y0=0, y1=2000, fillcolor="rgba(10,143,79,0.06)", line_width=0)
        fig.add_hrect(y0=-2500, y1=0, fillcolor="rgba(214,69,69,0.06)", line_width=0)
        fig.add_hline(y=0, line_color="#b8c2d0")
        fig.add_scatter(x=x, y=[v * per_order.mean() - store for v in x], mode="lines", name="Average city",
                        line=dict(color="#a9b4c4", width=2, dash="dot"), hovertemplate="%{x} orders: ₹%{y:,.0f}<extra></extra>")
        fig.add_scatter(x=orders, y=profit, mode="markers+text", text=CITIES, name="Cities",
                        textposition=["top center", "top left", "bottom right", "top left"],
                        marker=dict(size=18, color=[GREEN if p > 0 else RED for p in profit], line=dict(color="white", width=2)),
                        hovertemplate="%{text}: %{x:.1f} orders, ₹%{y:,.0f} per store-night<extra></extra>")
        fig.update_xaxes(title="Orders per store per night", range=[0, 80])
        fig.update_yaxes(range=[-2500, 2000])
        chart(fig, y_title="₹ per store per night", height=380)
    with right, st.container(border=True):
        section("City by city", "Verdict at these settings")
        for city in CITIES:
            p = profit[city]
            verdict = "Keep" if p > 150 else ("Borderline" if p > -150 else "Pause")
            cls = {"Keep": "keep", "Borderline": "test", "Pause": "pause"}[verdict]
            st.markdown(f'<div class="card" style="margin:8px 0;padding:10px 14px"><span class="tag {cls}">{verdict}</span> '
                        f'<b>{city}</b><p>{"+" if p >= 0 else "−"}₹{abs(p):,.0f} per store-night · '
                        f'{orders[city]:.0f} orders, needs {need[city]:.0f}</p></div>', unsafe_allow_html=True)
        st.caption("Control group (always paid ₹25) scaled to all customers. Refunds are left out, as in the cost sheet.")

# ---------- 3. Explore ----------
with explore:
    tab_header("Explore", "Slice orders, money and service by city, hour, week and group",
               "Use the filters in the sidebar. Every number on this tab follows them.")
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
        st.write("")
        weekly_f = run(f"SELECT week_no, is_night, {METRICS} FROM orders WHERE {where} GROUP BY 1, 2 ORDER BY 1", params)
        by_band = run(f"SELECT hour_band, {METRICS} FROM orders WHERE {where} GROUP BY 1 ORDER BY 1", params)
        left, right = st.columns([3, 2], gap="medium")
        with left, st.container(border=True):
            section("Trend", "Night against day, week by week")
            pick = st.segmented_control("Measure", ["margin_per_order", "orders", "gmv", "aov", "on_time_pct"],
                                        default="margin_per_order", format_func=LABELS.get,
                                        label_visibility="collapsed") or "margin_per_order"
            fig = go.Figure()
            for is_night, name, colour in [(False, "Day", ORANGE), (True, "Night", BLUE)]:
                d = weekly_f[weekly_f.is_night == is_night]
                if len(d):
                    fig.add_scatter(x=d.week_no, y=d[pick], name=name, mode="lines+markers", line=dict(color=colour, width=2.5),
                                    marker_size=7, hovertemplate="Week %{x}: %{y:,.1f}<extra>" + name + "</extra>")
            fig.update_xaxes(title="Week (launch = week 9)", dtick=1)
            if pick != "margin_per_order":
                fig.update_yaxes(rangemode="tozero")
            chart(fig, y_title=LABELS[pick], height=330)
        with right, st.container(border=True):
            section("By hour band", "Margin per order (₹)", "Only the night band is negative.")
            short = {"Night": "Night", "Morning": "Morn.", "Afternoon": "Aftn.", "Evening": "Eve.", "Late": "Late"}
            fig = go.Figure(go.Bar(x=[f"{short[b.split()[1]]}<br>{b.split()[2]}" for b in by_band.hour_band], y=by_band.margin_per_order,
                                   marker_color=[RED if v < 0 else BLUE for v in by_band.margin_per_order],
                                   text=by_band.margin_per_order.round(1), textposition="outside",
                                   hovertemplate="%{x}: ₹%{y:.2f}<extra></extra>"))
            fig.update_xaxes(tickangle=0)
            lo, hi = min(0, by_band.margin_per_order.min()), by_band.margin_per_order.max()
            fig.update_yaxes(range=[lo * 1.35 - 8, hi * 1.18 + 5])
            chart(fig, height=368, legend=False)
        heat = run(f"""SELECT city, order_hour, avg(margin) AS margin, count(*) AS orders FROM orders WHERE {where}
                       GROUP BY ALL ORDER BY ALL""", params)
        with st.container(border=True):
            section("Heatmap", "Where the money is lost: margin per order by city and hour",
                    "Red cells are losses. Every night hour loses money in every city; Gurugram and Hyderabad lose most "
                    "because their store cost is spread over half as many orders.")
            z = heat.pivot(index="city", columns="order_hour", values="margin")
            n = heat.pivot(index="city", columns="order_hour", values="orders")
            fig = go.Figure(go.Heatmap(z=z.values, x=[f"{h:02d}:00" for h in z.columns], y=z.index, customdata=n.values,
                                       zmid=0, colorscale=[[0, RED], [0.5, "#f3f5f8"], [1, BLUE]], xgap=3, ygap=3,
                                       colorbar=dict(title=dict(text="₹/order"), thickness=10, len=0.9),
                                       hovertemplate="%{y}, %{x}: ₹%{z:.1f} per order, %{customdata:,} orders<extra></extra>"))
            fig.update_xaxes(type="category", tickangle=0, nticks=12)
            chart(fig, height=260, legend=False)
        st.caption("Margin = 22% of (GMV − discount) + delivery fee − rider − ₹7 packaging − night store cost. "
                   "Each store-night's ₹2,300 is spread over that store-night's orders.")

# ---------- 4. Drill-down ----------
with drill:
    tab_header("Drill-down", "City → store → hour → order",
               "Click a city row to open its stores, then a store row to see its hours and latest orders. Sidebar filters apply.")
    by_city = run(f"SELECT city, {METRICS} FROM orders WHERE {where} GROUP BY 1 ORDER BY margin_per_order", params)
    pick_row = dict(on_select="rerun", selection_mode="single-row")
    if by_city.empty:
        st.warning("No orders match these filters.")
    else:
        left, right = st.columns([2, 3], gap="medium")
        with left, st.container(border=True):
            section("Level 1", "Margin per order by city (₹)")
            fig = go.Figure(go.Bar(y=by_city.city, x=by_city.margin_per_order, orientation="h",
                                   marker_color=[RED if v < 0 else BLUE for v in by_city.margin_per_order],
                                   text=by_city.margin_per_order.round(2), textposition="outside",
                                   hovertemplate="%{y}: ₹%{x:.2f}<extra></extra>"))
            fig.update_xaxes(range=[min(0, by_city.margin_per_order.min()) * 1.3 - 5, by_city.margin_per_order.max() * 1.25 + 5])
            chart(fig, height=250, legend=False)
        with right, st.container(border=True):
            section("Cities", "Select a row to open its stores")
            chosen = table(by_city, key="city_table", **pick_row).selection.rows
        if chosen and chosen[0] < len(by_city):
            city = by_city.city[chosen[0]]
            by_store = run(f"SELECT store_id, {METRICS} FROM orders WHERE {where} AND city = ? GROUP BY 1 ORDER BY 1",
                           params + [city])
            with st.container(border=True):
                section("Level 2", f"{city}: stores", "Night-enabled stores (00–03) carry the store cost; select one to open it.")
                picked = table(by_store, key=f"store_table_{city}", **pick_row).selection.rows
            if picked and picked[0] < len(by_store):
                store_id = by_store.store_id[picked[0]]
                by_hour = run(f"SELECT order_hour, {METRICS} FROM orders WHERE {where} AND store_id = ? GROUP BY 1 ORDER BY 1",
                              params + [store_id])
                with st.container(border=True):
                    section("Level 3", f"{store_id}: margin per order by hour (₹)")
                    fig = go.Figure(go.Bar(x=by_hour.order_hour, y=by_hour.margin_per_order,
                                           marker_color=[RED if v < 0 else BLUE for v in by_hour.margin_per_order],
                                           hovertemplate="%{x}:00: ₹%{y:.2f}<extra></extra>"))
                    fig.update_xaxes(title="Hour of day (IST)", dtick=1)
                    chart(fig, height=280, legend=False)
                with st.container(border=True):
                    section("Level 4", f"{store_id}: latest 200 orders")
                    recent = run(f"""SELECT order_id, ordered_at, gmv, discount, delivery_fee, rider_cost, store_cost, margin,
                                     refund_amount, delivered_minutes, is_on_time, experiment_group FROM orders
                                     WHERE {where} AND store_id = ? ORDER BY ordered_at DESC LIMIT 200""", params + [store_id])
                    st.dataframe(recent, hide_index=True, width="stretch", height=320,
                                 column_config={c: st.column_config.NumberColumn(format="%.2f") for c in
                                                ["gmv", "discount", "delivery_fee", "rider_cost", "store_cost", "margin",
                                                 "refund_amount"]})

# ---------- 5. Experiment ----------
with experiment:
    tab_header("Free delivery vs control", "More night orders, less money, and the lift fades",
               "Whole experiment: weeks 9–16, all 42,000 assigned customers, compared per customer. Sidebar filters do not apply.")
    c = st.columns(4)
    c[0].metric("Night orders per customer", "+14.9%", help="0.7467 free vs 0.6501 control, p < 0.0001")
    c[1].metric("Conversion", "+0.35 pts", help="Not significant, p = 0.38")
    c[2].metric("Night AOV", "+₹0.99", help="Not significant, p = 0.71")
    c[3].metric("Margin per customer", "−₹12.48", help="Before store cost. 95% interval −₹14.16 to −₹10.80")
    st.write("")
    left, right = st.columns([3, 2], gap="medium")
    with left, st.container(border=True):
        section("Effect sizes", "Lift with 95% intervals", "Green: reliably up. Red: reliably down. Grey: no clear effect.")
        names = {"Conversion (% with a night order)": "Conversion", "Night orders per assigned customer": "Night orders / customer",
                 "Night orders per night customer": "Night orders / night buyer", "Night AOV (Rs)": "Night AOV",
                 "Night margin before store cost per assigned customer (Rs)": "Margin / customer",
                 "Day orders per assigned customer": "Day orders / customer"}
        e = eff.loc[list(names)].assign(label=lambda df: [names[i] for i in df.index]).iloc[::-1]
        colours = [GREEN if lo > 0 else RED if hi < 0 else "#a9b4c4" for lo, hi in zip(e.lift_low, e.lift_high)]
        fig = go.Figure(go.Scatter(x=e.lift_pct, y=e.label, mode="markers+text", marker=dict(size=13, color=colours),
                                   text=[f"{v:+.1f}%" for v in e.lift_pct], textposition="top center",
                                   error_x=dict(type="data", array=e.lift_high - e.lift_pct, arrayminus=e.lift_pct - e.lift_low,
                                                color="#9aa6b8", thickness=2, width=6),
                                   hovertemplate="%{y}: %{x:+.1f}%<extra></extra>"))
        fig.add_vline(x=0, line_color="#b8c2d0")
        fig.update_xaxes(title="Free delivery vs control (%)", zeroline=False)
        chart(fig, height=360, legend=False)
    with right, st.container(border=True):
        section("Fair test?", "Randomisation checks all pass", "p above 0.05 means no sign of imbalance.")
        checks = output("exp_checks")
        text = {0: "Group sizes 21,098 vs 20,902", 1: "Same city mix in both groups",
                2: "Same orders per customer before launch", 3: "Same GMV per customer before launch"}
        for i, r in checks.iterrows():
            st.markdown(f'<div class="check" style="margin:10px 0"><div class="ok">✓</div><div><b>{text[i]}</b><br>'
                        f'<span style="color:#5b6b82">p = {r.p:.2f}</span></div></div>', unsafe_allow_html=True)
        st.markdown('<div class="check" style="margin:10px 0"><div class="ok">✓</div><div><b>Every night order paid its '
                    'group\'s fee</b><br><span style="color:#5b6b82">₹0 for free delivery, ₹25 for control</span></div></div>',
                    unsafe_allow_html=True)
    with st.container(border=True):
        section("Novelty", "Week-by-week lift in night orders", "37% in week 1, 7% by week 7, zero in week 8.")
        fig = go.Figure(go.Bar(x=[f"Week {w}" for w in weekly.week], y=weekly.lift_pct,
                               marker_color=[BLUE if lo > 0 else "#a9b4c4" for lo in weekly.lift_low],
                               error_y=dict(array=weekly.lift_high - weekly.lift_pct, arrayminus=weekly.lift_pct - weekly.lift_low,
                                            color="#9aa6b8", thickness=1.5),
                               text=[f"{v:.0f}%" for v in weekly.lift_pct.clip(lower=0)], textposition="inside", insidetextanchor="start",
                               textfont=dict(color="white"),
                               hovertemplate="%{x}: %{y:.1f}%<extra></extra>"))
        chart(fig, y_title="Lift (%)", height=280, legend=False)
    with st.container(border=True):
        section("By city", "Free delivery lifts orders in most cities, and loses money in every one",
                "Lift in night orders (left) and change in margin per assigned customer (right), with 95% intervals.")
        bc = output("exp_by_city").set_index("city").loc[CITIES[::-1]]
        l2, r2 = st.columns(2)
        with l2:
            fig = go.Figure(go.Scatter(x=bc.lift_pct, y=bc.index, mode="markers+text", marker=dict(size=12, color=BLUE),
                                       text=[f"{v:+.0f}%" for v in bc.lift_pct], textposition="top center",
                                       error_x=dict(array=bc.lift_high - bc.lift_pct, arrayminus=bc.lift_pct - bc.lift_low,
                                                    color="#9aa6b8", thickness=2, width=6),
                                       hovertemplate="%{y}: %{x:+.1f}% night orders<extra></extra>"))
            fig.add_vline(x=0, line_color="#b8c2d0")
            fig.update_xaxes(title="Lift in night orders (%)")
            fig.update_yaxes(range=[-0.6, 3.7])
            chart(fig, height=250, legend=False)
        with r2:
            fig = go.Figure(go.Scatter(x=bc.margin_diff, y=bc.index, mode="markers+text", marker=dict(size=12, color=RED),
                                       text=[f"−₹{abs(v):.2f}" for v in bc.margin_diff], textposition="top center",
                                       error_x=dict(array=bc.margin_high - bc.margin_diff, arrayminus=bc.margin_diff - bc.margin_low,
                                                    color="#9aa6b8", thickness=2, width=6),
                                       hovertemplate="%{y}: ₹%{x:.2f} per customer<extra></extra>"))
            fig.add_vline(x=0, line_color="#b8c2d0")
            fig.update_xaxes(title="Change in margin per customer (₹)")
            fig.update_yaxes(range=[-0.6, 3.7])
            chart(fig, height=250, legend=False)
        st.caption("City intervals overlap, so differences in lift between cities may be noise; Hyderabad's lift is not "
                   "significant on its own (p = 0.06). The margin loss is clear in every city, so no city justifies free delivery.")
    with st.expander("Full results table"):
        cols = {"metric": "Measure", "free": "Free delivery", "control": "Control", "diff": "Difference",
                "ci_low": "95% low", "ci_high": "95% high", "lift_pct": "Lift %", "p": "p-value"}
        full = output("exp_effects")[list(cols)].round(4)
        full["p"] = full.p.map(lambda p: "<0.0001" if p < 0.0001 else f"{p:.4f}")
        st.dataframe(full.rename(columns=cols), hide_index=True, width="stretch")

# ---------- 6. 12 answers ----------
ANSWERS = ["316,981 delivered orders", "1 Bengaluru ₹3.21 cr · 2 Mumbai ₹2.92 cr · 3 Gurugram ₹1.70 cr · 4 Hyderabad ₹1.68 cr",
           "16.89% of orders", "Night ₹475.08 · Day ₹575.30", "Night 80.31% · Day 66.58%", "Night −₹21.52 · Day ₹97.17",
           "Hyderabad (−₹52.14)", "85.72% (7,687 of 8,968)", "Night 2.72% · Day 1.81%", "3,702 rows", "102,224 rows",
           "Free 0.7467 · Control 0.6501 · Lift 14.85%"]
ALTERNATIVES = {2: "If refunds count by the date they were booked: same ranking, totals within ₹4,000 (Bengaluru ₹3.212 cr).",
                9: "If refunds count by the hour they were booked: night 3.71%, day 1.66%.",
                10: "Counting delivered rows only: 3,477. Counting exact copies only: 1,133.",
                11: "Excluding test orders: 101,970. After removing duplicates: 101,137."}
with answers:
    tab_header("The brief", "The 12 business questions, answered",
               "Each answer was computed twice, in SQL and separately in pandas, and both match. Open a card to see its query. "
               "Where the brief's wording allows another reading, the yellow note gives that answer too.")
    rows = output("answers")
    for start in range(0, 12, 3):
        for col, (_, r) in zip(st.columns(3, gap="small"), rows.iloc[start:start + 3].iterrows()):
            with col:
                alt = (f'<div class="alt">Other definition: {ALTERNATIVES[r.q]}</div>' if r.q in ALTERNATIVES else "")
                st.markdown(f'<div class="ans"><div class="q">Q{r.q}</div><div class="question">{r.question.replace(" (Rs)", "")}</div>'
                            f'<div class="a">{ANSWERS[r.q - 1]}</div>{alt}</div>', unsafe_allow_html=True)
                with st.expander("Query"):
                    st.code(r["query"], language="sql")

# ---------- 7. Bonus ----------
with memo:
    tab_header("CFO memo, data quality and AI use", "What to do, and why the numbers can be trusted",
               "Sidebar filters do not apply.")
    left, right = st.columns(2)
    for col, label, name in ((left, "⬇️ CFO memo (1 page, PDF)", "cfo_memo.pdf"), (right, "⬇️ Full report (PDF)", "report.pdf")):
        with open(f"{ROOT}/docs/{name}", "rb") as f:
            col.download_button(label, f.read(), file_name=name, mime="application/pdf", width="stretch")

    st.subheader("CFO memo")
    st.image(f"{ROOT}/docs/cfo_memo.png", width="stretch")

    st.subheader("Data quality")
    st.dataframe(output("dq_issues").rename(columns={"issue": "Issue", "rows_affected": "Rows affected", "fix": "Fix"}),
                 hide_index=True, width="stretch")
    st.caption("One row can have several issues, so these counts overlap. The steps below apply the fixes in order.")
    st.dataframe(output("dq_steps").rename(columns={"step": "Step", "row_count": "Rows left"}),
                 hide_index=True, width="stretch")

    st.subheader("AI judgment")
    st.markdown("""
**Where AI helped.** I used Claude to profile the data, write the SQL, Python and dashboard code, choose the statistical tests, and draft the report.

**How the work was checked**
- All 12 answers were recomputed from the raw file in pandas, with separate logic (`tests/check_answers.py`). All 12 matched.
- The build stops if any of nine data checks fails, such as a refund with no matching order or a night order before launch.
- The dashboard is tested against the answer table (`tests/test_app.py`).

**Where AI was wrong.** Its first version numbered weeks by dividing days since launch by 7. SQL integer division rounds towards zero, so the last week before launch was merged into launch week. Launch week showed 33,540 day orders, when a normal week has about 18,000. The weekly table exposed it. The fix was to count weeks from 3 August, the first day of the data. Left alone, it would have suggested that launching nights doubled daytime orders.
""")


with bonus:
    tab_header("Bonus", "Forecast and the day-habit question", "Results from src/bonus.py. Sidebar filters do not apply.")
    daily, forecast = output("bonus_night_daily"), output("bonus_forecast")
    left, right = st.columns([3, 1], gap="medium")
    city = right.selectbox("Forecast for", ["All cities"] + CITIES)
    past = daily if city == "All cities" else run(
        "SELECT order_date AS night, count(*) AS orders FROM orders WHERE is_night AND city = ? GROUP BY 1 ORDER BY 1", [city])
    f = forecast[forecast.city == city]
    right.metric("Orders per night", f"{f.forecast.mean():,.0f}")
    right.metric("Next 4 weeks", f"{f.forecast.sum():,.0f}")
    right.caption("Average of the last 14 nights, which beat a trend line when tested on past weeks (3.9% error).")
    with left, st.container(border=True):
        section("4-week forecast", f"Night orders: {city}", "Blue is actual, orange is the forecast, shading is the typical nightly range.")
        fig = go.Figure()
        fig.add_scatter(x=f.night, y=f.high, line_width=0, showlegend=False, hoverinfo="skip")
        fig.add_scatter(x=f.night, y=f.low, line_width=0, fill="tonexty", fillcolor="rgba(244,114,48,0.16)",
                        name="Typical range", hoverinfo="skip")
        fig.add_scatter(x=past.night, y=past.orders, name="Actual", line=dict(color=BLUE, width=2))
        fig.add_scatter(x=f.night, y=f.forecast, name="Forecast", line=dict(color=ORANGE, width=2.5))
        fig.update_yaxes(rangemode="tozero")
        chart(fig, y_title="Orders per night", height=340)
    with st.container(border=True):
        section("Day habit", "Do night users order more during the day too? No.",
                "Day orders per customer, 8 weeks before and after launch.")
        habit = output("bonus_day_habit")
        st.dataframe(habit.rename(columns={"test": "Comparison", "night_users": "Night users", "other_users": "Everyone else",
                                           "diff": "Difference", "ci_low": "95% low", "ci_high": "95% high", "p": "p-value"}).round(3),
                     hide_index=True, width="stretch")

# ---------- 8. Ask the data ----------
SUGGESTIONS = ["Night margin by city", "On-time for night vs day", "Refund rate by city", "Night orders by week",
               "Night repeat rate", "AOV by experiment group"]


def gemini_key():
    try:
        return st.secrets.get("GEMINI_API_KEY")
    except Exception:              # no secrets file when running locally
        return None


@st.cache_data(ttl=86400, show_spinner=False)
def gemini_model(key):
    return llm.pick_model(key)


@st.cache_resource
def sandbox():
    return llm.sandbox(f"{ROOT}/data/order_margin/*.parquet")


def keyword_answer(question, note=""):
    result = question_to_sql(question)
    if result is None:
        st.session_state.chat.append({"role": "assistant", "text": note + "I could not find a measure in that question. "
                                      "Try “on-time by city” or “night margin by week”."})
    else:
        label, sql = result
        st.session_state.chat.append({"role": "assistant", "text": note + label, "sql": sql, "data": run(sql).round(2)})


def answer(question):
    st.session_state.chat.append({"role": "user", "text": question})
    key = gemini_key()
    if not key:
        return keyword_answer(question)
    try:
        with st.spinner("Writing and checking the query…"):
            reply = llm.ai_answer(question, key, gemini_model(key), sandbox())
        if "data" in reply:
            reply["data"] = reply["data"].round(2)
        st.session_state.chat.append({"role": "assistant", **reply})
    except Exception as e:                          # API down, bad SQL or blocked query: fall back, and say so
        keyword_answer(question, note=f"AI query not used ({str(e)[:300]}). Keyword answer: ")


with ask:
    ai_on = bool(gemini_key())
    tab_header("Ask the data", "Type a question, get the number and the SQL behind it",
               ("🤖 <b>AI mode (Gemini).</b> The model writes SQL; the app checks it is a read-only query on the orders table, "
                "runs it in a locked-down copy of the data and shows the result. Every number comes from the query, never "
                "from the model." if ai_on else
                "Keyword mode: matches your words to a query. It cannot invent numbers. Covers orders since launch unless "
                "you say “before launch” or “all 16 weeks”."))
    st.session_state.setdefault("chat", [])
    chips = st.pills("Try one", SUGGESTIONS, key="ask_pick", label_visibility="collapsed")
    if chips and st.session_state.get("last_pick") != chips:
        st.session_state.last_pick = chips
        answer(chips)
    for m in st.session_state.chat:
        with st.chat_message(m["role"]):
            st.write(m["text"])
            if "sql" in m:
                st.dataframe(m["data"], hide_index=True)
                with st.expander("SQL"):
                    st.code(m["sql"], language="sql")
    if question := st.chat_input("For example: night margin by city"):
        answer(question)
        st.rerun()
