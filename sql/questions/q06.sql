-- Store cost comes from store_nights (every enabled store x every night), so idle nights are included.
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       round((sum(margin_before_store)
              - CASE WHEN is_night THEN (SELECT sum(store_cost) FROM store_nights) ELSE 0 END) / count(*), 2)
         AS margin_per_order
FROM order_margin WHERE is_post_launch GROUP BY is_night ORDER BY 1 DESC;
