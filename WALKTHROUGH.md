# Project walkthrough

A plain-English guide to what this project does, in the order the code runs. Every number comes from the files in `outputs/`.

## 1. The question

Zippto delivers groceries in 10 minutes. On 28 September 2026 it started delivering from midnight to 4 AM in four cities, and gave a random half of customers free night delivery.

- **The CFO says** nights burn cash.
- **Growth says** nights build a habit.

**The answer:** nights lose money. A night order loses ₹21.52, while a day order earns ₹97.17. Free delivery makes it worse, and its boost to orders fades to zero by week 8.

**A simple way to picture it:** a tea stall that opens at night. Each cup still makes a profit, but the stall pays for staff and lights all night. With enough customers it earns money; with too few it loses.

## 2. Cleaning the data (`sql/01_clean.sql`)

The raw file has 340,249 rows. Six problems had to be fixed before any number could be trusted.

| Problem | Rows | Fix |
|---|---|---|
| Duplicate orders | 3,702 | Keep one row per `order_id` |
| City spelled 13 ways ("BLR", "Bombay", "Gurgaon"...) | 102,359 | Use the city of the store, giving 4 cities |
| Times in UTC instead of IST | 102,224 | Add 5 hours 30 minutes to rows ending in `Z` |
| Refunds stored as negative rows | 10,128 | Attach the amount to the original order |
| Test orders | 917 | Remove (customer `C_TEST_QA`, GMV of ₹1) |
| Cancelled orders | 8,793 | Remove: the questions cover delivered orders |

These counts are from the raw file and overlap (a duplicate can also be a test or refund row), so each step below removes a little less.

Row count after each step: 340,249 → 336,547 (duplicates) → 335,647 (tests) → 325,642 (refunds moved) → **316,981 delivered orders**.

**Why the time zone fix matters most.** Night means 00:00 to 04:00 IST, which is 18:30 to 22:30 UTC the day before. Without the fix, 27,275 orders look like night orders, but only 20,508 really are. That misses 8,835 real night orders and wrongly counts 6,767 day orders.

**How we know it worked:** after the fix, no order falls between 04:00 and 06:00, and no night order appears before launch.

**Why duplicates needed care:** only 1,133 of the 3,702 are exact copies. The rest repeat an order with a different city spelling or time format, so matching on `order_id` was the right test. Once cleaned, every copy agrees on every field.

## 3. Profit per order (`sql/02_margin.sql`)

The cost sheet gives the formula:

> Margin = 22% × (GMV − discount) + delivery fee − rider cost − ₹7 packaging − night store cost

Average order since launch, in ₹:

| Step | Night | Afternoon 12-18 (a day band) |
|---|---|---|
| 22% of (GMV − discount) | 102.13 | 124.42 |
| + Delivery fee | 11.58 | 15.00 |
| − Rider | 58.00 | 34.00 |
| − Packaging | 7.00 | 7.00 |
| **= Before store cost** | **48.71** | **98.42** |
| − Night store cost | 70.23 | 0.00 |
| **= Contribution margin** | **−21.52** | **98.42** |

The last column is one band of the day. Across all day hours, the margin is ₹97.17 per order.

**Night store cost:** 16 night stores × 56 nights × ₹2,300 = ₹20,60,800. Spread over 29,343 night orders, that is ₹70.23 each. The code lists every store for every night first, so a night with no orders would still be charged (there were none).

**Why nights lose:** smaller baskets (₹475 against ₹575), riders cost ₹58 instead of ₹34, and too few orders to cover the store.

**By city**, margin per night order: Bengaluru −₹1.77, Mumbai −₹9.41, Gurugram −₹50.65, Hyderabad −₹52.14. All four earn ₹48 to ₹50 before store cost. The difference is volume: Bengaluru stores get about 45 orders a night, Gurugram and Hyderabad about 23.

## 4. The 12 questions (`sql/questions/`)

Each question has its own short query. All 12 were recomputed separately in pandas (`tests/check_answers.py`) and matched.

| # | Answer |
|---|---|
| 1 | 316,981 delivered orders |
| 2 | Bengaluru ₹3,21,23,771.74; Mumbai ₹2,91,64,027.49; Gurugram ₹1,70,17,372.66; Hyderabad ₹1,68,15,852.52 |
| 3 | 16.89% of orders since launch are night orders |
| 4 | AOV: night ₹475.08, day ₹575.30 |
| 5 | On-time: night 80.31%, day 66.58% |
| 6 | Margin per order: night −₹21.52, day ₹97.17 |
| 7 | Hyderabad (−₹52.14 per night order) |
| 8 | 85.72% of night customers ordered at night twice or more |
| 9 | Refund rate: night 2.72%, day 1.81% |
| 10 | 3,702 duplicate rows removed |
| 11 | 102,224 raw rows in UTC |
| 12 | Night orders per assigned customer: free 0.7467, control 0.6501, lift 14.85% |

**Definitions to know:**
- A refund counts in the period of the order it refunds, not the day it was booked (Q2, Q9).
- Night orders are promised in 15 minutes and day orders in 10, so night's better on-time score does not mean faster delivery (Q5).
- Q12 divides by every assigned customer, including those who never ordered at night.

**Other readings of the brief** (shown on the dashboard and in the report): Q2 with refunds by booking date keeps the same ranking; Q9 by refund booking hour is night 3.71%, day 1.66%; Q10 is 3,477 counting delivered rows only; Q11 is 101,970 excluding test orders.

## 5. The experiment (`src/experiment.py`)

**Was the split fair?** Yes. 21,098 free against 20,902 control (p = 0.34). City mix, orders before launch and GMV before launch all match (p = 0.49, 0.83, 0.53).

**What changed:**

| Measure | Free | Control | Result |
|---|---|---|---|
| Customers who ordered at night | 21.53% | 21.18% | No real difference (p = 0.38) |
| Night orders per customer | 0.747 | 0.650 | +14.9% (p < 0.0001) |
| Night AOV | ₹475.54 | ₹474.54 | No real difference (p = 0.71) |
| Margin before store cost, per customer | ₹27.82 | ₹40.30 | −₹12.48 (95% range −₹14.16 to −₹10.80) |

**In plain words:** free delivery made existing night customers order more often, but did not bring in new ones or bigger baskets. The extra orders did not cover the lost ₹25 fee.

**Novelty effect:** the lift was 37% in week 1, 27% in week 2, about 10 to 14% in weeks 3 to 6, 7% in week 7 and 0% in week 8. People reacted to something new, then went back to normal.

**Method:** customers are compared, not orders, because one person's orders are linked. Welch t-tests compare averages; AOV uses the delta method because it is a ratio.

**By city:** free delivery raised night orders in every city (Bengaluru +11%, Mumbai +18%, Gurugram +22%, Hyderabad +10%), but the intervals overlap and Hyderabad's lift is not significant on its own (p = 0.06). Margin fell in every city, by ₹10 to ₹14 per customer.

**Could it be wrong?** The margin loss is solid: even the best end of its range is a loss. The lasting lift is less certain: weeks 5 to 8 average 7% (range 2% to 13%), while week 8 alone is zero. The test also cannot show how customers react when a free perk is taken away.

## 6. The recommendation

If everyone paid the ₹25 fee, each night order earns about ₹62 before store cost, so a store needs about 37 orders a night to break even.

| City | Orders per store per night | Profit per store per night |
|---|---|---|
| Bengaluru | 42.6 | ₹337 |
| Mumbai | 36.7 | −₹27 |
| Gurugram | 21.1 | −₹1,011 |
| Hyderabad | 21.5 | −₹941 |

So: **end free delivery, keep Bengaluru, test Mumbai for four weeks (keep it at 38+ orders a night), and pause Gurugram and Hyderabad.**

**Biggest risk:** the cost sheet leaves refunds out of margin. If refunds are a full loss, Bengaluru drops to −₹247 per store per night.

## 7. Bonus (`src/bonus.py`)

- **Do night users order more by day? No.** Their day orders did not rise after launch compared with other customers (p = 0.09).
- **4-week forecast:** about 508 night orders a night, 14,210 over four weeks. It uses the average of the last 14 nights, which beat a trend line when tested on past weeks (3.9% average error).
- **Ask the data:** an AI model (Google Gemini) turns a question into SQL. Two guardrails: the app accepts only one read-only query on the orders table, and runs it on a locked-down copy of the data with file and network access switched off. Every number comes from the query, never from the model. Without an API key, or if the model fails, a keyword matcher answers instead.

## 8. Dashboard (`app.py`)

Live at https://zippto-night-owl-rajat.streamlit.app. Streamlit, reading the cleaned data.

| Tab | What it shows |
|---|---|
| 🌙 The story | The answer in four chapters, each ending in a verdict (CFO, Growth or split), then the plan for each city |
| 🧮 What if? | Sliders for fee, demand, rider cost and store cost; each city's night profit and break-even update live |
| 📊 Explore | Orders, GMV, AOV, margin per order, repeat rate, on-time %, weekly trend, hour bands, city-by-hour heatmap |
| 🔎 Drill-down | City → store → hour → individual orders |
| 🧪 Experiment | Effect sizes with 95% intervals, randomisation checks, week-by-week lift |
| ✅ 12 answers | Each answer with the query behind it |
| 📋 Memo & data | CFO memo, data quality tables, AI judgment, PDF downloads |
| 🔮 Bonus | 4-week forecast and the day-habit test |
| 💬 Ask the data | Google Gemini turns a question into SQL, with the query shown; keyword matching is the backup |

The sidebar filters (city, hour band, week, experiment group) drive Explore and Drill-down. `tests/test_app.py` checks the dashboard against the answer table, including the simulator.
