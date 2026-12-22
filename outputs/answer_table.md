# Answer table

Every query runs on the tables built by `sql/01_clean.sql` and `sql/02_margin.sql`.

## Q1. Delivered orders after cleaning (16 weeks)

**delivered_orders: 316,981**

```sql
SELECT count(*) AS delivered_orders FROM clean_orders;
```

## Q2. Net GMV by city since launch, ranked (Rs)

**rank: 1, Bengaluru, net_gmv: 32,123,771.74; rank: 2, Mumbai, net_gmv: 29,164,027.49; rank: 3, Gurugram, net_gmv: 17,017,372.66; rank: 4, Hyderabad, net_gmv: 16,815,852.52**

```sql
SELECT rank() OVER (ORDER BY sum(gmv - refund_amount) DESC) AS rank, city,
       round(sum(gmv - refund_amount), 2) AS net_gmv
FROM clean_orders WHERE is_post_launch
GROUP BY city ORDER BY rank;
```

## Q3. Night share of orders since launch (%)

**night_share_pct: 16.89**

```sql
SELECT round(100.0 * count(*) FILTER (WHERE is_night) / count(*), 2) AS night_share_pct
FROM clean_orders WHERE is_post_launch;
```

## Q4. Average order value since launch (Rs)

**night, aov: 475.08; day, aov: 575.3**

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, round(avg(gmv), 2) AS aov
FROM clean_orders WHERE is_post_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q5. On-time % since launch

**night, on_time_pct: 80.31; day, on_time_pct: 66.58**

```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       round(100.0 * count(*) FILTER (WHERE is_on_time) / count(*), 2) AS on_time_pct
FROM clean_orders WHERE is_post_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q6. Contribution margin per order since launch (Rs)

**night, margin_per_order: -21.52; day, margin_per_order: 97.17**

```sql
-- Store cost comes from store_nights (every enabled store x every night), so idle nights are included.
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       round((sum(margin_before_store)
              - CASE WHEN is_night THEN (SELECT sum(store_cost) FROM store_nights) ELSE 0 END) / count(*), 2)
         AS margin_per_order
FROM order_margin WHERE is_post_launch GROUP BY is_night ORDER BY 1 DESC;
```

## Q7. City with the most negative margin per night order (Rs)

**Hyderabad, margin_per_night_order: -52.14; Gurugram, margin_per_night_order: -50.65; Mumbai, margin_per_night_order: -9.41; Bengaluru, margin_per_night_order: -1.77**

```sql
WITH cost AS (SELECT city, sum(store_cost) AS store_cost FROM store_nights GROUP BY city)
SELECT m.city, round((sum(margin_before_store) - any_value(cost.store_cost)) / count(*), 2) AS margin_per_night_order
FROM order_margin m JOIN cost USING (city)
WHERE is_post_launch AND is_night
GROUP BY m.city ORDER BY margin_per_night_order;
```

## Q8. Night repeat rate (%)

**night_customers: 8,968, repeat_customers: 7,687, night_repeat_rate_pct: 85.72**

```sql
WITH per_customer AS (
    SELECT customer_id, count(*) AS n FROM clean_orders WHERE is_post_launch AND is_night GROUP BY 1)
SELECT count(*) AS night_customers, count(*) FILTER (WHERE n >= 2) AS repeat_customers,
       round(100.0 * count(*) FILTER (WHERE n >= 2) / count(*), 2) AS night_repeat_rate_pct
FROM per_customer;
```

## Q9. Refund rate since launch (% of GMV)

**night, refund_rate_pct: 2.72; day, refund_rate_pct: 1.81**

```sql
-- A refund belongs to the period of the order it refunds, not the time the refund was booked.
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       round(100.0 * sum(refund_amount) / sum(gmv), 2) AS refund_rate_pct
FROM clean_orders WHERE is_post_launch GROUP BY 1 ORDER BY 1 DESC;
```

## Q10. Duplicate order rows removed

**duplicate_rows_removed: 3,702**

```sql
SELECT count(*) - count(DISTINCT order_id) AS duplicate_rows_removed FROM raw_orders;
```

## Q11. Raw rows stamped in UTC

**utc_rows: 102,224**

```sql
SELECT count(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';
```

## Q12. Night orders per assigned user and lift

**free_delivery: 0.7467, control: 0.6501, lift_pct: 14.85**

```sql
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
```
