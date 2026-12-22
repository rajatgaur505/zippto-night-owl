WITH cost AS (SELECT city, sum(store_cost) AS store_cost FROM store_nights GROUP BY city)
SELECT m.city, round((sum(margin_before_store) - any_value(cost.store_cost)) / count(*), 2) AS margin_per_night_order
FROM order_margin m JOIN cost USING (city)
WHERE is_post_launch AND is_night
GROUP BY m.city ORDER BY margin_per_night_order;
