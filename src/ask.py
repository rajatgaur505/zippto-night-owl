"""Turn a plain-English question into SQL by keyword matching. No AI model, so it cannot invent numbers."""
import re

METRICS = [  # (words to look for, label, SQL). The first match wins, so specific phrases come first.
    (r"repeat", "Night repeat rate %", None),
    (r"on.?time|late deliver", "On-time %", "100.0 * avg(CAST(is_on_time AS INT))"),
    (r"refund", "Refund rate %", "100.0 * sum(refund_amount) / sum(gmv)"),
    (r"net gmv", "Net GMV (Rs)", "sum(gmv - refund_amount)"),
    (r"aov|average order|basket", "AOV (Rs)", "avg(gmv)"),
    (r"total (margin|profit|loss)", "Total margin (Rs)", "sum(margin)"),
    (r"margin|profit|loss|losing|money", "Margin per order (Rs)", "avg(margin)"),
    (r"gmv|sales|revenue", "GMV (Rs)", "sum(gmv)"),
    (r"customers|users", "Customers", "count(DISTINCT customer_id)"),
    (r"orders|demand|how many", "Orders", "count(*)"),
]
GROUPS = [(r"(by|per|each|which|across) (the )?(city|cities)", "city"), (r"(by|per|each|which) week|weekly|over time|trend", "week_no"),
          (r"(by|per|each|which) hour(?! band)", "order_hour"), (r"hour band", "hour_band"),
          (r"(by|per|each|which) store", "store_id"), (r"(by|per|each|which) (experiment )?group|free delivery (vs|versus|and) control", "experiment_group"),
          (r"night (vs|versus|and|or) day|day (vs|versus|and|or) night", "is_night")]
CITIES = {"bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru", "mumbai": "Mumbai", "bombay": "Mumbai",
          "gurugram": "Gurugram", "gurgaon": "Gurugram", "hyderabad": "Hyderabad", "hyd": "Hyderabad"}


def question_to_sql(question):
    """Return (metric label, SQL), or None when no known metric is mentioned."""
    q = question.lower()
    metric = next(((label, sql) for words, label, sql in METRICS if re.search(words, q)), None)
    if metric is None:
        return None
    label, expr = metric
    group = next((col for words, col in GROUPS if re.search(words, q)), None)

    where = [] if "before launch" in q or "all 16 weeks" in q else ["is_post_launch"]
    if "before launch" in q:
        where.append("NOT is_post_launch")
    found = sorted({name for word, name in CITIES.items() if re.search(rf"\b{word}\b", q)})
    if found:
        where.append("city IN (" + ", ".join(f"'{c}'" for c in found) + ")")
        if len(found) > 1 and group is None:
            group = "city"
    if group != "is_night":
        if "night" in q or label.startswith("Night"):
            where.append("is_night")
        elif re.search(r"\bday(time)?\b", q):
            where.append("NOT is_night")
    if group != "experiment_group":
        if "free delivery" in q:
            where.append("experiment_group = 'free_delivery'")
        elif "control" in q:
            where.append("experiment_group = 'control'")
    clause = "WHERE " + " AND ".join(where) if where else ""
    select = f"{group}, " if group else ""
    tail = f"GROUP BY {group} ORDER BY {group}" if group else ""

    if expr is None:                              # repeat rate needs one row per customer first
        inner = f"SELECT {select}customer_id, count(*) AS n FROM orders {clause} GROUP BY {select}customer_id"
        return label, f"SELECT {select}100.0 * avg(CAST(n >= 2 AS INT)) AS value\nFROM ({inner})\n{tail}".strip()
    return label, f"SELECT {select}{expr} AS value\nFROM orders\n{clause}\n{tail}".strip()
