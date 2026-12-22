SELECT rank() OVER (ORDER BY sum(gmv - refund_amount) DESC) AS rank, city,
       round(sum(gmv - refund_amount), 2) AS net_gmv
FROM clean_orders WHERE is_post_launch
GROUP BY city ORDER BY rank;
