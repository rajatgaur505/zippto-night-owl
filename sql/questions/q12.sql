-- Start from the assignment table so customers with zero night orders stay in the denominator.
WITH g AS (
    SELECT e.experiment_group, count(DISTINCT e.customer_id) AS users, count(o.order_id) AS night_orders
    FROM experiment_assignment e
    LEFT JOIN clean_orders o ON o.customer_id = e.customer_id AND o.is_night AND o.is_post_launch
    GROUP BY 1)
SELECT round(max(night_orders / users) FILTER (WHERE experiment_group = 'free_delivery'), 4) AS free_delivery,
       round(max(night_orders / users) FILTER (WHERE experiment_group = 'control'), 4) AS control,
       round(100 * (max(night_orders / users) FILTER (WHERE experiment_group = 'free_delivery')
                  / max(night_orders / users) FILTER (WHERE experiment_group = 'control') - 1), 2) AS lift_pct
FROM g;
