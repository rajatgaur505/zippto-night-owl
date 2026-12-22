SELECT count(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';
