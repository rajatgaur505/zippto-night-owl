-- Raw rows -> one clean row per delivered order. Input: raw_orders (all columns text) + the dimension tables.

-- 1. Standardise. Nothing is dropped yet, so every issue can still be counted.
CREATE OR REPLACE TABLE stg_orders AS
SELECT
    r.row_no,
    r.order_id,
    r.customer_id,
    r.store_id,
    r.rider_id,
    r.city AS raw_city,
    s.city AS city,                       -- a store sits in exactly one city, so use the store's city
    r.source_system,
    r.created_at LIKE '%Z' AS is_utc,     -- a trailing Z marks a UTC timestamp
    CASE WHEN r.created_at LIKE '%Z'
         THEN CAST(replace(replace(r.created_at, 'T', ' '), 'Z', '') AS TIMESTAMP) + INTERVAL 330 MINUTE
         ELSE CAST(r.created_at AS TIMESTAMP)
    END AS ordered_at,                    -- always IST (UTC + 5h30m)
    r.status,
    CAST(r.gmv AS DOUBLE) AS gmv,
    CAST(r.discount AS DOUBLE) AS discount,
    CAST(r.delivery_fee AS DOUBLE) AS delivery_fee,
    r.promo_code,
    CAST(r.promised_minutes AS DOUBLE) AS promised_minutes,
    CAST(r.delivered_minutes AS DOUBLE) AS delivered_minutes,
    r.is_test = 'True' AS is_test
FROM raw_orders r
JOIN stores s USING (store_id);

-- 2. Remove duplicates: keep the first row seen for each order_id.
CREATE OR REPLACE TABLE dedup_orders AS
SELECT * FROM stg_orders
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY row_no) = 1;

-- 3. Refunds are separate negative rows named '<order_id>-R'. Turn them into a positive amount per order.
CREATE OR REPLACE TABLE refunds AS
SELECT replace(order_id, '-R', '') AS order_id, sum(-gmv) AS refund_amount
FROM dedup_orders
WHERE status = 'REFUNDED' AND NOT is_test
GROUP BY 1;

-- 4. Final table: delivered, non-test orders with refund and time labels attached.
CREATE OR REPLACE TABLE clean_orders AS
SELECT
    o.order_id, o.customer_id, o.store_id, o.city, o.ordered_at,
    CAST(o.ordered_at AS DATE) AS order_date,
    hour(o.ordered_at) AS order_hour,
    hour(o.ordered_at) < 4 AS is_night,
    o.ordered_at >= TIMESTAMP '2026-09-28 00:00:00' AS is_post_launch,
    -- Weeks count from 3 Aug 2026 (week 1). Launch is the first day of week 9.
    date_diff('day', DATE '2026-08-03', CAST(o.ordered_at AS DATE)) // 7 + 1 AS week_no,
    CASE WHEN hour(o.ordered_at) < 4  THEN '1 Night 00-04'
         WHEN hour(o.ordered_at) < 12 THEN '2 Morning 04-12'
         WHEN hour(o.ordered_at) < 18 THEN '3 Afternoon 12-18'
         WHEN hour(o.ordered_at) < 22 THEN '4 Evening 18-22'
         ELSE '5 Late 22-24' END AS hour_band,
    o.gmv, o.discount, o.delivery_fee, o.promo_code,
    coalesce(r.refund_amount, 0) AS refund_amount,
    o.promised_minutes, o.delivered_minutes,
    o.delivered_minutes <= o.promised_minutes AS is_on_time,
    e.experiment_group
FROM dedup_orders o
LEFT JOIN refunds r USING (order_id)
LEFT JOIN experiment_assignment e USING (customer_id)
WHERE o.status = 'DELIVERED' AND NOT o.is_test;
