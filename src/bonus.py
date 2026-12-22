"""Bonus: (1) do night users order more by day? (2) a 4-week night demand forecast. Run after build.py."""
from pathlib import Path

import numpy as np
import pandas as pd

from experiment import OUT, ROOT, compare, load


def day_habit():
    """Compare night users with everyone else before AND after launch, so existing differences cancel out."""
    u = load()
    night_user = u.converted == 1
    change = u.day_orders - u.pre_orders          # both periods are 8 weeks; before launch all orders were day orders
    rows = [dict(test="Before launch: day orders per customer", **compare(u.pre_orders[night_user], u.pre_orders[~night_user])),
            dict(test="Since launch: day orders per customer", **compare(u.day_orders[night_user], u.day_orders[~night_user])),
            dict(test="Change (after minus before)", **compare(change[night_user], change[~night_user]))]
    cols = ["test", "free", "control", "diff", "ci_low", "ci_high", "p"]
    return pd.DataFrame(rows)[cols].rename(columns={"free": "night_users", "control": "other_users"})


def methods(train):
    """Candidate forecasts of nightly orders. Each takes past nights and returns one level for future nights."""
    last14 = train.tail(14).mean()
    x = np.arange(len(train))
    slope, start = np.polyfit(x, train.to_numpy(), 1)
    return {"Average of all nights": lambda h: np.full(h, train.mean()),
            "Average of last 14 nights": lambda h: np.full(h, last14),
            "Straight-line trend": lambda h: start + slope * (len(train) + np.arange(h))}


def forecast():
    orders = pd.read_parquet(ROOT / "data/order_margin")
    night = orders[orders.is_night]
    daily = night.groupby(pd.to_datetime(night.order_date)).size()

    # Backtest: stand at the end of weeks 3, 4 and 5 and forecast the following 21 nights.
    errors = []
    for cut in (21, 28, 35):
        actual = daily.iloc[cut:cut + 21].to_numpy()
        for name, f in methods(daily.iloc[:cut]).items():
            errors.append((name, 100 * np.mean(np.abs(f(len(actual)) - actual) / actual)))
    backtest = pd.DataFrame(errors, columns=["method", "mape_pct"]).groupby("method").mape_pct.mean().sort_values()
    best = backtest.index[0]

    future = pd.date_range(daily.index[-1] + pd.Timedelta(days=1), periods=28)
    rows = []
    groups = [("All cities", daily)] + [
        (c, g.groupby(pd.to_datetime(g.order_date)).size()) for c, g in night.groupby("city")]
    for city, series in groups:
        level = methods(series)[best](28)
        spread = 1.96 * series.tail(28).std()             # night-to-night variation in the last 4 weeks
        rows += [dict(city=city, night=d.date(), forecast=v, low=v - spread, high=v + spread) for d, v in zip(future, level)]
    return backtest.reset_index(), pd.DataFrame(rows), daily.rename("orders").rename_axis("night").reset_index()


if __name__ == "__main__":
    habit = day_habit()
    backtest, fc, daily = forecast()
    for name, df in [("bonus_day_habit", habit), ("bonus_backtest", backtest), ("bonus_forecast", fc), ("bonus_night_daily", daily)]:
        df.to_csv(OUT / f"{name}.csv", index=False)
    print(habit.round(3).to_string(), backtest, sep="\n")
    fc["wk"] = fc.groupby("city").cumcount() // 7 + 1
    print(fc.groupby(["city", "wk"])[["forecast"]].sum().unstack().round(0), fc.groupby("city")[["forecast", "low", "high"]].first(), sep="\n")
    print(daily.orders.tail(28).std(), daily.orders.tail(28).mean() ** .5)
