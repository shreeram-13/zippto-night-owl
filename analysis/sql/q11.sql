SELECT COUNT(*) AS utc_rows FROM raw_orders WHERE substr(created_at, -1) = 'Z';
