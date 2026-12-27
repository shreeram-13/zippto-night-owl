WITH totals AS (
    SELECT city, SUM(gmv_paise + refund) AS net FROM launched GROUP BY city
)
SELECT RANK() OVER (ORDER BY net DESC) AS position, city, net / 100.0 AS net_gmv
FROM totals ORDER BY position, city;
