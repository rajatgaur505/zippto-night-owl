-- A refund belongs to the period of the order it refunds, not the time the refund was booked.
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       round(100.0 * sum(refund_amount) / sum(gmv), 2) AS refund_rate_pct
FROM clean_orders WHERE is_post_launch GROUP BY 1 ORDER BY 1 DESC;
