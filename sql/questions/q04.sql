SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(avg(gmv), 2) AS aov
FROM clean_orders WHERE is_post_launch GROUP BY 1 ORDER BY 1 DESC;
