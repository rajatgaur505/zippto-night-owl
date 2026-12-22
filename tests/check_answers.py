"""Recompute the 12 answers from the raw CSV in pandas, sharing no code with the SQL. Run: python tests/check_answers.py"""
import json
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parent.parent / "data/raw"
raw = pd.read_csv(RAW / "orders.csv")
stores = pd.read_csv(RAW / "stores.csv")
groups = pd.read_csv(RAW / "experiment_assignment.csv")
rider = pd.read_csv(RAW / "cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
cost = json.loads((RAW / "cost_sheet.json").read_text())

utc = raw.created_at.str.endswith("Z")
print("Q10", raw.order_id.duplicated().sum(), "| Q11", utc.sum())
raw["ts"] = pd.to_datetime(raw.created_at.str.replace("T", " ").str.rstrip("Z")) + pd.to_timedelta(utc * 330, unit="min")
naive_hour = raw.created_at.str[11:13].astype(int)
city_map = {"bombay": "Mumbai", "bangalore": "Bengaluru", "blr": "Bengaluru", "gurgaon": "Gurugram", "hyd": "Hyderabad"}
raw["city"] = raw.city.str.strip().str.lower().map(lambda c: city_map.get(c, c.capitalize()))   # by name, not by store

real = raw[~raw.order_id.duplicated() & ~raw.is_test]
o = real[real.status == "DELIVERED"].set_index("order_id")
ref = real[real.status == "REFUNDED"]
o["refund"] = pd.Series(-ref.gmv.to_numpy(), index=ref.order_id.str[:-2])
o["refund"] = o.refund.fillna(0)
o["hour"], o["night"] = o.ts.dt.hour, o.ts.dt.hour < 4
print("Q1", len(o))
p = o[o.ts >= "2026-09-28"].copy()
print("Q2", (p.gmv - p.refund).groupby(p.city).sum().sort_values(ascending=False).round(2).to_dict())
print("Q3", round(100 * p.night.mean(), 2))
g = p.groupby("night")
print("Q4", g.gmv.mean().round(2).to_dict())
print("Q5", (100 * (p.delivered_minutes <= p.promised_minutes).groupby(p.night).mean()).round(2).to_dict())
p["m"] = (cost["gross_margin_on_goods"] * (p.gmv - p.discount) + p.delivery_fee
          - p.hour.map(rider) - cost["packaging_cost_per_order"])
per_city = stores[stores.night_enabled].groupby("city").size() * 56 * cost["night_store_cost_per_store_per_night_inr"]
n = p[p.night]
print("Q6 night", round((n.m.sum() - per_city.sum()) / len(n), 2), "day", round(p[~p.night].m.mean(), 2))
print("Q7", ((n.groupby("city").m.sum() - per_city) / n.groupby("city").size()).round(2).to_dict())
print("Q8", round(100 * (n.customer_id.value_counts() >= 2).mean(), 2))
print("Q9", (100 * g.refund.sum() / g.gmv.sum()).round(2).to_dict())
rate = n.merge(groups).experiment_group.value_counts() / groups.experiment_group.value_counts()
print("Q12", rate.round(4).to_dict(), "lift", round(100 * (rate["free_delivery"] / rate["control"] - 1), 2))

# What would have happened without the UTC fix (delivered, de-duplicated, non-test orders)?
nh = naive_hour[real.index[real.status == "DELIVERED"]]
print("night orders without UTC fix:", (nh < 4).sum(), "of which really night:", ((nh.to_numpy() < 4) & o.night.to_numpy()).sum(), "true:", o.night.sum())
