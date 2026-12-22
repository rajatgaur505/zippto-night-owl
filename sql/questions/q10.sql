SELECT count(*) - count(DISTINCT order_id) AS duplicate_rows_removed FROM raw_orders;
