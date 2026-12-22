"""Free-delivery experiment readout. Every comparison is per assigned customer. Run after build.py."""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
LAUNCH_WEEK = 9


def load():
    """One row per assigned customer. Customers who never ordered at night get zeros."""
    orders = pd.read_parquet(ROOT / "data/order_margin")
    users = pd.read_csv(ROOT / "data/raw/experiment_assignment.csv").merge(
        pd.read_csv(ROOT / "data/raw/customers.csv"), on="customer_id").set_index("customer_id")
    night = orders[orders.is_night & orders.is_post_launch]
    day_post = orders[~orders.is_night & orders.is_post_launch]
    pre = orders[~orders.is_post_launch]
    users["night_orders"] = night.groupby("customer_id").size()
    users["night_gmv"] = night.groupby("customer_id").gmv.sum()
    users["night_margin"] = night.groupby("customer_id").margin_before_store.sum()
    users["night_refund"] = night.groupby("customer_id").refund_amount.sum()
    users["day_orders"] = day_post.groupby("customer_id").size()
    users["pre_orders"] = pre.groupby("customer_id").size()
    users["pre_gmv"] = pre.groupby("customer_id").gmv.sum()
    for week in range(1, 9):
        rows = night[night.week_no == week + LAUNCH_WEEK - 1]
        users[f"w{week}"] = rows.groupby("customer_id").size()
        users[f"m{week}"] = rows.groupby("customer_id").margin_before_store.sum()
    users = users.fillna(0)
    users["converted"] = (users.night_orders > 0).astype(float)
    return users


def compare(free, control):
    """Difference in means with a Welch 95% interval and p-value. Lift interval uses the delta method."""
    diff = free.mean() - control.mean()
    vf, vc = free.var(ddof=1) / len(free), control.var(ddof=1) / len(control)
    ratio = free.mean() / control.mean()
    se_ratio = np.sqrt(vf / control.mean() ** 2 + ratio ** 2 * vc / control.mean() ** 2)
    se = np.sqrt(vf + vc)
    return dict(free=free.mean(), control=control.mean(), diff=diff, ci_low=diff - 1.96 * se, ci_high=diff + 1.96 * se,
                lift_pct=100 * (ratio - 1), lift_low=100 * (ratio - 1 - 1.96 * se_ratio),
                lift_high=100 * (ratio - 1 + 1.96 * se_ratio),
                p=stats.ttest_ind(free, control, equal_var=False).pvalue)


def aov(group):
    """GMV / orders, with a standard error that allows for several orders per customer (delta method)."""
    r = group.night_gmv.sum() / group.night_orders.sum()
    resid = group.night_gmv - r * group.night_orders
    return r, np.sqrt(resid.var(ddof=1) / len(group)) / group.night_orders.mean()


def main():
    u = load()
    f, c = u[u.experiment_group == "free_delivery"], u[u.experiment_group == "control"]

    # 1. Randomisation: group sizes, city mix, and behaviour before launch.
    checks = [("Group sizes 50/50 (free vs control)", len(f), len(c), stats.chisquare([len(f), len(c)]).pvalue),
              ("City mix (chi-square)", np.nan, np.nan,
               stats.chi2_contingency(pd.crosstab(u.experiment_group, u.city)).pvalue)]
    for col, name in [("pre_orders", "Orders per customer before launch"), ("pre_gmv", "GMV per customer before launch")]:
        checks.append((name, f[col].mean(), c[col].mean(), stats.ttest_ind(f[col], c[col], equal_var=False).pvalue))
    checks = pd.DataFrame(checks, columns=["check", "free", "control", "p"])

    # 2. Main effects.
    buyers_f, buyers_c = f[f.converted == 1], c[c.converted == 1]
    rows = {"Conversion (% with a night order)": compare(100 * f.converted, 100 * c.converted),
            "Night orders per assigned customer": compare(f.night_orders, c.night_orders),
            "Night orders per night customer": compare(buyers_f.night_orders, buyers_c.night_orders),
            "Night margin before store cost per assigned customer (Rs)": compare(f.night_margin, c.night_margin),
            "Day orders per assigned customer": compare(f.day_orders, c.day_orders)}
    (af, sf), (ac, sc) = aov(f), aov(c)
    se = np.hypot(sf, sc)
    se_lift = 100 * np.sqrt((sf / ac) ** 2 + (af * sc / ac ** 2) ** 2)
    lift = 100 * (af / ac - 1)
    rows["Night AOV (Rs)"] = dict(free=af, control=ac, diff=af - ac, ci_low=af - ac - 1.96 * se, ci_high=af - ac + 1.96 * se,
                                  lift_pct=lift, lift_low=lift - 1.96 * se_lift, lift_high=lift + 1.96 * se_lift,
                                  p=2 * stats.norm.sf(abs(af - ac) / se))
    effects = pd.DataFrame(rows).T.rename_axis("metric").reset_index()

    # 3. Novelty: the effect week by week, then early (weeks 1-2) against late (weeks 5-8).
    weekly = pd.DataFrame([dict(week=w, **compare(f[f"w{w}"], c[f"w{w}"])) for w in range(1, 9)])
    early, late = u[["w1", "w2"]].mean(axis=1), u[["w5", "w6", "w7", "w8"]].mean(axis=1)
    is_f = u.experiment_group == "free_delivery"
    fade = pd.DataFrame([dict(period="Weeks 1-2, orders per week", **compare(early[is_f], early[~is_f])),
                         dict(period="Weeks 5-8, orders per week", **compare(late[is_f], late[~is_f])),
                         dict(period="Early minus late", **compare((early - late)[is_f], (early - late)[~is_f]))])
    ml = u[["m5", "m6", "m7", "m8"]].mean(axis=1)
    fade = pd.concat([fade, pd.DataFrame([dict(period="Weeks 5-8, margin per week (Rs)", **compare(ml[is_f], ml[~is_f]))])])

    # 4. Does free delivery work differently by city? Same comparison inside each city.
    by_city = []
    for city, g in u.groupby("city"):
        gf, gc = g[g.experiment_group == "free_delivery"], g[g.experiment_group == "control"]
        orders, margin = compare(gf.night_orders, gc.night_orders), compare(gf.night_margin, gc.night_margin)
        by_city.append(dict(city=city, customers=len(g), lift_pct=orders["lift_pct"], lift_low=orders["lift_low"],
                            lift_high=orders["lift_high"], p=orders["p"], margin_diff=margin["diff"],
                            margin_low=margin["ci_low"], margin_high=margin["ci_high"]))
    by_city = pd.DataFrame(by_city)

    # 5. City view if everyone paid the Rs 25 fee: scale the control group up to all customers.
    scen = []
    rng = np.random.default_rng(42)
    for city, g in u.groupby("city"):
        ctl = g[g.experiment_group == "control"]
        per_night = len(g) / (4 * 56)                      # customers per store-night: 4 stores x 56 nights
        m, r = ctl.night_margin.to_numpy(), ctl.night_refund.to_numpy()
        idx = rng.integers(0, len(ctl), (2000, len(ctl)))   # bootstrap customers
        boot = m[idx].mean(axis=1) * per_night - 2300
        scen.append(dict(city=city, orders_per_store_night=ctl.night_orders.mean() * per_night,
                         margin_per_order_before_store=ctl.night_margin.sum() / ctl.night_orders.sum(),
                         breakeven_orders=2300 / (ctl.night_margin.sum() / ctl.night_orders.sum()),
                         profit_per_store_night=m.mean() * per_night - 2300,
                         low=np.percentile(boot, 2.5), high=np.percentile(boot, 97.5),
                         if_refunds_lose_22pct=(m.mean() - 0.22 * r.mean()) * per_night - 2300,
                         if_refunds_lose_all=(m - r).mean() * per_night - 2300))
    scen = pd.DataFrame(scen)

    for name, df in [("exp_checks", checks), ("exp_effects", effects), ("exp_weekly", weekly),
                     ("exp_fade", fade), ("exp_by_city", by_city),
                     ("city_paid_scenario", scen)]:
        df.to_csv(OUT / f"{name}.csv", index=False)
        print(f"\n{name}\n{df.round(4).to_string()}")


if __name__ == "__main__":
    main()
