SELECT band, COUNT(*) AS deliveries, AVG(gmv_paise) / 100.0 AS aov
FROM launched GROUP BY band ORDER BY band;
