SELECT band, SUM(delivered_minutes <= promised_minutes) AS on_time,
       COUNT(*) AS deliveries,
       100.0 * SUM(delivered_minutes <= promised_minutes) / NULLIF(COUNT(*), 0) AS on_time_pct
FROM launched GROUP BY band ORDER BY band;
