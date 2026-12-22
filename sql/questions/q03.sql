SELECT round(100.0 * count(*) FILTER (WHERE is_night) / count(*), 2) AS night_share_pct
FROM clean_orders WHERE is_post_launch;
