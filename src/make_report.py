"""Build docs/report.pdf and docs/cfo_memo.pdf from outputs/*.csv (needs matplotlib and Google Chrome)."""
import base64
import html
import io
import subprocess
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BLUE, ORANGE, INK, MUTED = "#257de0", "#f47230", "#191919", "#666666"
plt.rcParams.update({"font.family": "Inter", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.spines.left": False, "axes.edgecolor": "#999999", "text.color": INK, "xtick.color": INK,
                     "ytick.color": MUTED, "axes.titlelocation": "left", "axes.titleweight": "bold", "axes.titlesize": 10,
                     "ytick.left": False, "xtick.bottom": False})
T = {f.stem: pd.read_csv(f) for f in (ROOT / "outputs").glob("*.csv")}


def nb(text):
    return f'<span style="white-space:nowrap">{text}</span>'


def rs(x, d=2):
    return f"{'−' if round(x, d) < 0 else ''}₹{abs(x):,.{d}f}"


def img(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    return f'<img src="data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}">'


def table(headers, rows, cls=""):
    head = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="{cls}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def chart_city():
    d = T["margin_night_by_city"].sort_values("margin", ascending=False)
    fig, ax = plt.subplots(figsize=(6.6, 2.3))
    x = range(len(d))
    ax.bar([i - .19 for i in x], d.margin_before_store, .35, color=BLUE, label="Before night store cost")
    ax.bar([i + .19 for i in x], d.margin, .35, color=ORANGE, label="After night store cost")
    for i, (a, b) in enumerate(zip(d.margin_before_store, d.margin)):
        ax.text(i - .19, a + 2, f"{a:.0f}", ha="center")
        ax.text(i + .19, b - 2, f"{b:.0f}".replace("-", "−"), ha="center", va="top")
    ax.axhline(0, color="#999999", lw=.8)
    ax.set_xticks(list(x), d.city)
    ax.set_ylim(-68, 72)
    ax.grid(axis="y", color="#ececec")
    ax.set_axisbelow(True)
    ax.set_title("Margin per night order (₹)", pad=22)
    ax.legend(frameon=False, ncol=2, loc="lower left", bbox_to_anchor=(-.01, .98))
    return img(fig)


def chart_novelty():
    w = T["exp_weekly"]
    fig, ax = plt.subplots(figsize=(6.6, 2.0))
    ax.errorbar(w.week, w.lift_pct, yerr=[w.lift_pct - w.lift_low, w.lift_high - w.lift_pct], color=BLUE, lw=2,
                elinewidth=1, marker="o", ms=6, capsize=3)
    for _, r in w.iterrows():
        ax.text(r.week + .1, r.lift_pct + 1.5, f"{max(r.lift_pct, 0):.0f}%")
    ax.axhline(0, color="#999999", lw=.8)
    ax.grid(axis="y", color="#ececec")
    ax.set_xticks(range(1, 9), [f"Week {i}" for i in range(1, 9)])
    ax.set_title("Lift in night orders from free delivery, with 95% intervals (%)")
    return img(fig)


e = T["exp_effects"].set_index("metric")
s = T["city_paid_scenario"].set_index("city")
night = T["margin_by_band"].iloc[0]
fade = T["exp_fade"].set_index("period")
habit = T["bonus_day_habit"].iloc[2]
keep = (s.profit_per_store_night[["Bengaluru", "Mumbai"]] * 224).sum()
CITY = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]

MEMO = f"""
<h1>Night delivery: end free delivery, keep Bengaluru, test Mumbai, pause two cities</h1>
<p class="meta"><b>To:</b> CFO &nbsp; <b>Data:</b> delivered orders, 28 September to 22 November 2026 (8 weeks since launch)</p>
<h2>Decision needed</h2>
<p>Nights lost <b>{rs(abs(night.total_margin) / 1e5)} lakh in 8 weeks</b>, or {rs(abs(night.margin))} on every order. The loss is concentrated and fixable. I recommend that we:</p>
<ol>
<li><b>End free night delivery</b> in all four cities and charge the ₹25 fee.</li>
<li><b>Keep nights in Bengaluru</b>, the only city that should make money once everyone pays.</li>
<li><b>Give Mumbai four more weeks</b> with the fee. Keep it only if it averages at least 38 orders per store per night.</li>
<li><b>Pause nights in Gurugram and Hyderabad.</b></li>
</ol>
<p>On the last 8 weeks' demand, this would have turned the {rs(abs(night.total_margin) / 1e5)} lakh loss into a gain of about {rs(keep / 1e5, 1)} lakh.</p>
<h2>Evidence</h2>
<p><b>1. Too few orders to cover the store cost.</b> A night order earns {rs(night.margin_before_store)} before store costs, but each store costs ₹2,300 a night. At the ₹25 fee, a store needs about 37 orders a night to break even.</p>
{table(["If everyone paid the fee", *CITY],
       [["Orders per store per night", *[f"{s.orders_per_store_night[c]:.0f}" for c in CITY]],
        ["Profit per store per night", *[rs(s.profit_per_store_night[c], 0) for c in CITY]],
        ["95% interval", *[nb(f"{rs(s.low[c], 0)} to {rs(s.high[c], 0)}") for c in CITY]]], "num")}
<p><b>2. Free delivery loses money.</b> In the randomised test it raised night orders by {e.lift_pct["Night orders per assigned customer"]:.0f}%, but cut margin by {rs(-e["diff"]["Night margin before store cost per assigned customer (Rs)"])} per customer. The lift also faded, from {T["exp_weekly"].lift_pct[0]:.0f}% in week 1 to zero in week 8.</p>
<p><b>3. Nights are not building a wider habit.</b> 86% of night customers do order at night again, which supports Growth's view. But their daytime ordering did not rise after launch, so night losses are not being repaid by day.</p>
<h2>Risks</h2>
<ul>
<li><b>Refunds could erase Bengaluru's profit.</b> The cost sheet leaves refunds out. If each refunded rupee is a full loss, Bengaluru moves from {rs(s.profit_per_store_night["Bengaluru"], 0)} to {rs(s.if_refunds_lose_all["Bengaluru"], 0)} per store per night. Finance should confirm the treatment before we commit.</li>
<li><b>Demand may dip when the fee returns.</b> The forecast uses customers who always paid. Customers who lose a free perk may react more sharply.</li>
<li><b>Savings need the store cost to be avoidable.</b> If the ₹2,300 is locked in by contracts or shifts, pausing saves less. Each night order would then still contribute about ₹60.</li>
</ul>
"""

effects_rows = []
for m, d in [("Conversion (% with a night order)", 2), ("Night orders per assigned customer", 3), ("Night orders per night customer", 2),
             ("Night AOV (Rs)", 2), ("Night margin before store cost per assigned customer (Rs)", 2), ("Day orders per assigned customer", 3)]:
    r = e.loc[m]
    sign = lambda v: f"{v:+.{d}f}".replace("-", "−")
    effects_rows.append([m.replace("(Rs)", "(₹)"), f"{r.free:.{d}f}", f"{r.control:.{d}f}", sign(r["diff"]),
                         f"{sign(r.ci_low)} to {sign(r.ci_high)}", f"{r.lift_pct:+.1f}%".replace("-", "−"),
                         "&lt;0.0001" if r.p < .0001 else f"{r.p:.2f}"])

ANS = ["316,981", "1. Bengaluru ₹32,123,771.74<br>2. Mumbai ₹29,164,027.49<br>3. Gurugram ₹17,017,372.66<br>4. Hyderabad ₹16,815,852.52",
       "16.89%", "Night ₹475.08, day ₹575.30", "Night 80.31%, day 66.58%", "Night −₹21.52, day ₹97.17", "Hyderabad (−₹52.14)",
       "85.72% (7,687 of 8,968 customers)", "Night 2.72%, day 1.81%", "3,702", "102,224", "Free delivery 0.7467, control 0.6501, lift 14.85%"]
bands = T["margin_by_band"]
cb = T["margin_by_city_band"].pivot(index="city", columns="hour_band", values="margin").loc[CITY]
fc = T["bonus_forecast"].groupby("city").agg(nightly=("forecast", "mean"), low=("low", "mean"), high=("high", "mean"), total=("forecast", "sum"))

REPORT = f"""
<h1>Zippto Night Owl: are late-night orders making or losing money?</h1>
<p class="meta">Data Analyst (Gen AI), Round 2 &nbsp;|&nbsp; 3 August to 22 November 2026, times in IST</p>
<div class="box"><b>They are losing money.</b> A night order loses {rs(abs(night.margin))}, while a day order earns ₹97.17. Night orders cover their own
rider and packaging, but there are too few to pay for keeping stores open. Free delivery makes the loss worse, and its effect on orders fades to zero by week 8.
<b>Recommendation:</b> end free delivery, keep Bengaluru, test Mumbai for four more weeks, and pause Gurugram and Hyderabad.</div>

<h2>1. Data quality</h2>
{table(["Issue", "Rows affected", "Fix"], [[r.issue, f"{r.rows_affected:,}", r.fix.replace("Rs ", "₹")] for r in T["dq_issues"].itertuples()], "dq")}
<p>One row can have several issues, so these counts overlap. The table below applies the fixes in order.</p>
{table(["Step", "Rows left"], [[r.step, f"{r.row_count:,}"] for r in T["dq_steps"].itertuples()], "num narrow")}
<p><b>The time zone fix matters most.</b> Without it, 27,275 delivered orders look like night orders. Only 20,508 of them are, and 8,835 real night orders are missed.
The conversion is supported by the data: after it, no order falls between 04:00 and 06:00, and no night order comes before launch.</p>
<p><b>Duplicates hide from a simple check.</b> Only 1,133 of the 3,702 are exact copies. The rest repeat an order with a different city spelling or time format, so I matched on <code>order_id</code>.
Of the 3,702, 3,477 are delivered rows, 123 are refunds and 102 are cancelled.</p>

<h2>2. Unit economics</h2>
<p>Margin per order = 22% × (GMV − discount) + delivery fee − rider − packaging − night store cost. The store cost is ₹2,300 for each of 16 stores on each of 56 nights, ₹20.6 lakh in total.</p>
{table(["₹ per order, since launch", *[nb(b[2:]) for b in bands.hour_band]],
       [[n, *[(f"{sg * v:,.2f}" if v else "0.00").replace("-", "−") for v in bands[c]]] for n, c, sg in
        [("GMV", "gmv", 1), ("Discount", "discount", -1), ("Goods margin (22% of GMV less discount)", "goods_margin", 1), ("Delivery fee", "delivery_fee", 1), ("Rider", "rider_cost", -1),
         ("Packaging", "packaging_cost", -1), ("Margin before store cost", "margin_before_store", 1), ("Night store cost", "store_cost", -1), ("<b>Contribution margin</b>", "margin", 1)]], "num")}
<p><b>Night orders are not margin-positive in any city.</b> Baskets are smaller, riders cost ₹58 instead of ₹34, and the store cost adds ₹70.23 per order.</p>
{chart_city()}
{table(["Margin per order (₹)", *[nb(b[2:]) for b in cb.columns]], [[c, *[f"{v:.2f}".replace("-", "−") for v in cb.loc[c]]] for c in CITY], "num")}
<p><b>The gap between cities is about volume, not baskets.</b> All four earn ₹48 to ₹50 per night order before store cost. Bengaluru spreads the store cost over 45 orders a night per store; Hyderabad and Gurugram have about 23.</p>

<h2 class='break'>3. The 12 questions</h2>
{table(["#", "Question", "Answer"], [[r.q, r.question.replace("(Rs)", ""), a] for r, a in zip(T["answers"].itertuples(), ANS)], "ans")}
<p><b>Where the brief allows another reading,</b> here is that answer too, so the choice is visible:</p>
{table(["#", "Other definition", "Answer"], [
    ["2", "Refunds counted by the date they were booked", "Same ranking; totals change by under ₹4,000 (Bengaluru ₹32,119,888.75)"],
    ["9", "Refunds counted by the hour they were booked", "Night 3.71%, day 1.66%"],
    ["10", "Only delivered rows / only exact copies", "3,477 / 1,133"],
    ["11", "Excluding test orders / after removing duplicates", "101,970 / 101,137"]], "ans")}
<p>The query for each answer is in the appendix and in <code>outputs/answer_table.md</code>. Three definitions to know:</p>
<ul><li><b>Refunds (Q2, Q9)</b> count against the original order's date and period, not the date of the refund.</li>
<li><b>Duplicates (Q10)</b> cover all raw rows, including refunds and cancelled orders.</li>
<li><b>On-time (Q5)</b> compares different promises: 15 minutes at night and 10 by day. Night's higher score does not mean faster delivery.</li></ul>

<h2>4. Experiment: free delivery against control</h2>
<p><b>The randomisation looks sound.</b> The split is 21,098 to 20,902 (p = 0.34). City mix (p = 0.49), orders before launch (p = 0.83) and GMV before launch (p = 0.53) are all balanced. Every night order paid the fee its group should have: ₹0 or ₹25.</p>
{table(["Measure", "Free", "Control", "Difference", "95% interval", "Lift", "p"], effects_rows, "num exp")}
<p><b>Free delivery gets existing night customers to order more often.</b> It does not measurably bring in new ones or change basket size. The extra orders do not cover the lost fee, so margin per customer falls by 31%.</p>
{chart_novelty()}
<p><b>There is a clear novelty effect.</b> The lift averaged {fade.lift_pct.iloc[0]:.0f}% in weeks 1 to 2 and {fade.lift_pct.iloc[1]:.0f}% in weeks 5 to 8. The drop is statistically significant (p &lt; 0.0001). The 14.85% headline therefore overstates the lasting effect.</p>
<p><b>By city:</b> free delivery raised night orders in every city, but city intervals overlap and Hyderabad's lift is not
significant on its own (p = 0.06). Margin fell in every city, so no city justifies free delivery.</p>
{table(["City", "Lift in night orders", "95% interval", "Margin change per customer", "95% interval"],
       [[r.city, f"{r.lift_pct:+.1f}%", nb(f"{r.lift_low:+.1f}% to {r.lift_high:+.1f}%"), rs(r.margin_diff),
         nb(f"{rs(r.margin_low)} to {rs(r.margin_high)}")] for r in T["exp_by_city"].set_index("city").loc[CITY].reset_index().itertuples()], "num")}
<h3>Method and limits</h3>
<ul><li>I compared customers, not orders, because one customer's orders are related. Customers with no night orders count as zero.</li>
<li>Tests are Welch t-tests. AOV uses the delta method, since it is a ratio of two totals.</li>
<li>"Orders per night customer" compares only people who chose to order, so it is descriptive rather than a clean experimental result.</li>
<li>I tested several measures. The two main results would survive a strict correction, but any single week should be read with care.</li></ul>
<p><b>Could the result be wrong?</b> The margin result is hard to overturn, because even the top of its interval is a loss of ₹10.80 per customer. The long-run lift is less certain: weeks 5 to 8 average {fade.lift_pct.iloc[1]:.0f}% (interval 2% to 13%), while week 8 alone is zero.
The test also cannot show what happens when a free perk is taken away, or whether another fee would work better.</p>

<h2>5. What should happen in each city</h2>
<p>To estimate nights without free delivery, I scaled each city's control group, who always paid ₹25, up to all its customers.</p>
{table(["Per store per night, everyone paying", *CITY],
       [["Orders", *[f"{s.orders_per_store_night[c]:.1f}" for c in CITY]], ["Orders needed to break even", *[f"{s.breakeven_orders[c]:.1f}" for c in CITY]],
        ["Profit", *[rs(s.profit_per_store_night[c], 0) for c in CITY]], ["95% interval", *[nb(f"{rs(s.low[c], 0)} to {rs(s.high[c], 0)}") for c in CITY]],
        ["Profit if refunds lose 22% of their value", *[rs(s.if_refunds_lose_22pct[c], 0) for c in CITY]],
        ["Profit if refunds lose their full value", *[rs(s.if_refunds_lose_all[c], 0) for c in CITY]]], "num")}
<p><b>Refund treatment is the main open question.</b> The cost sheet leaves refunds out of margin, so I did too. If the full refunded amount is lost, no city makes money at night.</p>

<h2>6. Dashboard</h2>
<p><b>Live link:</b> https://zippto-night-owl-rajat.streamlit.app (opens without a login).</p>
<ul><li><b>The story:</b> the answer told in four chapters (unit economics, city volume, the experiment, the habit), each ending in a verdict, then the plan for each city.</li>
<li><b>What if?:</b> sliders for the night fee, demand, rider cost and store cost recalculate each city's night profit and break-even point.</li>
<li><b>Explore:</b> orders, GMV, AOV, margin per order, repeat rate and on-time %, filtered by city, hour band, week and experiment group, with a city-by-hour heatmap.</li>
<li><b>Drill-down:</b> city, then store, then hour, then individual orders.</li>
<li><b>Experiment, 12 answers, Bonus and Ask the data</b> show the results in sections 3, 4 and 7.</li></ul>
<h2>7. Bonus</h2>
<p><b>Do night users order more during the day too? No.</b> Between the 8 weeks before and after launch, night users' day orders fell by {-habit["night_users"]:.3f} per customer, while they rose by {habit["other_users"]:.3f} for everyone else. The difference is not significant (p = {habit.p:.2f}).
The experiment agrees: free delivery raised night orders but not day orders (p = {e.p["Day orders per assigned customer"]:.2f}).</p>
<p><b>Four-week night forecast (23 November to 20 December), if nothing changes.</b> The average of the last 14 nights beat a trend line and a full average when tested on past weeks, with an average error of {T["bonus_backtest"].mape_pct[0]:.1f}%.</p>
{table(["City", "Orders per night", "Typical nightly range", "4-week total"], [[c, f"{r.nightly:.0f}", f"{r.low:.0f} to {r.high:.0f}", f"{r.total:,.0f}"] for c, r in fc.loc[[*CITY, "All cities"]].iterrows()], "num")}
<p>The forecast assumes half of customers still get free delivery. It has no holiday effect, because 8 weeks of nights cannot show one. The range covers night-to-night variation only.</p>
<p><b>Ask the data.</b> A chat tab where an AI model (Google Gemini) turns a question into SQL. The app accepts only a single read-only query on the orders table, runs it on a locked-down copy of the data with file and network access switched off, and shows the query with its result. Every number comes from the query, not from the model. If the model is unavailable, a keyword matcher answers instead and says so.</p>

<h2>8. AI judgment</h2>
<p><b>Where AI helped.</b> I used Claude to profile the data, write the SQL, Python and dashboard code, choose the statistical tests, and draft this report.</p>
<p><b>How the work was checked.</b></p>
<ul><li>All 12 answers were recomputed from the raw file in pandas, with separate logic (<code>tests/check_answers.py</code>). All 12 matched.</li>
<li>The build stops if any of nine data checks fails, such as a refund with no matching order or a night order before launch.</li>
<li>The dashboard is tested against the answer table (<code>tests/test_app.py</code>).</li></ul>
<p><b>Where AI was wrong.</b> Its first version numbered weeks by dividing days since launch by 7. SQL integer division rounds towards zero, so the last week before launch was merged into launch week. Launch week showed 33,540 day orders, when a normal week has about 18,000.
The weekly table exposed it. The fix was to count weeks from 3 August, the first day of the data, so no number is negative. Left alone, it would have suggested that launching nights doubled daytime orders.</p>
"""
APPENDIX = "<h2 class='break'>Appendix: the 12 queries</h2>" + "".join(
    f"<h3>Q{r.q}. {r.question.replace('(Rs)', '')}</h3><pre>{html.escape(r.query)}</pre>" for r in T["answers"].itertuples())

CSS = """@page{size:A4;margin:17mm 17mm} body{font:11pt/1.42 Inter;color:#191919;margin:0} h1{font-size:19pt;line-height:1.2;margin:0 0 6px}
h2{font-size:13.5pt;margin:20px 0 6px;break-after:avoid} h3{font-size:11pt;margin:12px 0 4px;break-after:avoid} p{margin:6px 0} ul,ol{margin:6px 0;padding-left:20px} li{margin:3px 0}
.meta{color:#555;font-size:10pt} .box{border-left:3px solid #257de0;background:#f3f7fd;padding:9px 13px;margin:12px 0}
table{border-collapse:collapse;width:100%;font-size:9.5pt;line-height:1.3;margin:8px 0} tr{break-inside:avoid} thead{display:table-header-group}
th{text-align:left;border-bottom:1.2px solid #191919;padding:4px 6px;vertical-align:bottom} td{border-bottom:1px solid #e3e3e3;padding:4px 6px;vertical-align:top}
.num th:not(:first-child),.num td:not(:first-child),.dq th:nth-child(2),.dq td:nth-child(2){text-align:right;font-variant-numeric:tabular-nums} .num td{font-variant-numeric:tabular-nums}
.exp td:nth-child(5){white-space:nowrap} .narrow{width:62%} img{width:100%;margin:8px 0;break-inside:avoid} code{font-size:9.5pt} .break{break-before:page}
pre{font-size:8pt;line-height:1.35;background:#f6f6f6;padding:7px 9px;white-space:pre-wrap;break-inside:avoid;margin:4px 0}"""


def pdf(name, body, extra=""):
    page = ROOT / "docs" / f"{name}.html"
    page.write_text(f"<!doctype html><html lang='en'><meta charset='utf-8'><title>{name}</title><style>{CSS}{extra}</style><body>{body}</body></html>")
    subprocess.run(["google-chrome", "--headless", "--no-sandbox", "--no-pdf-header-footer",
                    f"--print-to-pdf={ROOT}/docs/{name}.pdf", str(page)], check=True, capture_output=True)
    page.unlink()


pdf("cfo_memo", MEMO, "h2{margin-top:12px}")
pdf("report", MEMO + "<div class='break'></div>" + REPORT + APPENDIX, "h2{margin-top:16px}")
