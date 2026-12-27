SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicates FROM raw_orders;
