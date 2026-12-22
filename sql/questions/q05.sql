SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       round(100.0 * count(*) FILTER (WHERE is_on_time) / count(*), 2) AS on_time_pct
FROM clean_orders WHERE is_post_launch GROUP BY 1 ORDER BY 1 DESC;
