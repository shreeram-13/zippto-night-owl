SELECT SUM(band = 'Night') AS night_orders, COUNT(*) AS deliveries,
       100.0 * SUM(band = 'Night') / NULLIF(COUNT(*), 0) AS night_pct
FROM launched;
