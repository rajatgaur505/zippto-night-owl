-- Contribution margin per order, following cost_sheet.json:
--   net revenue = 22% x (GMV - discount) + delivery fee
--   margin      = net revenue - rider - packaging - night store cost

-- Every night-enabled store costs Rs 2,300 for every night since launch, with or without orders.
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id, s.city, CAST(d.night_date AS DATE) AS night_date,
       2300.0 AS store_cost,
       count(o.order_id) AS night_orders
FROM stores s
CROSS JOIN generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY) AS d(night_date)
LEFT JOIN clean_orders o
       ON o.store_id = s.store_id AND o.order_date = CAST(d.night_date AS DATE) AND o.is_night
WHERE s.night_enabled
GROUP BY ALL;

CREATE OR REPLACE TABLE order_margin AS
SELECT
    o.*,
    0.22 * (o.gmv - o.discount) AS goods_margin,
    c.rider_cost_per_order AS rider_cost,
    7.0 AS packaging_cost,
    -- Spread the store-night's Rs 2,300 over that store-night's orders.
    CASE WHEN o.is_night THEN n.store_cost / n.night_orders ELSE 0 END AS store_cost,
    0.22 * (o.gmv - o.discount) + o.delivery_fee - c.rider_cost_per_order - 7.0 AS margin_before_store,
    0.22 * (o.gmv - o.discount) + o.delivery_fee - c.rider_cost_per_order - 7.0
      - CASE WHEN o.is_night THEN n.store_cost / n.night_orders ELSE 0 END AS margin
FROM clean_orders o
JOIN rider_cost c ON c.hour = o.order_hour
LEFT JOIN store_nights n
       ON o.is_night AND n.store_id = o.store_id AND n.night_date = o.order_date;
