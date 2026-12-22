WITH per_customer AS (
    SELECT customer_id, count(*) AS n FROM clean_orders WHERE is_post_launch AND is_night GROUP BY 1)
SELECT count(*) AS night_customers, count(*) FILTER (WHERE n >= 2) AS repeat_customers,
       round(100.0 * count(*) FILTER (WHERE n >= 2) / count(*), 2) AS night_repeat_rate_pct
FROM per_customer;
