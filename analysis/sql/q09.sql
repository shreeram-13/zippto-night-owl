SELECT band, ABS(SUM(refund)) / 100.0 AS refunded, SUM(gmv_paise) / 100.0 AS gross,
       100.0 * ABS(SUM(refund)) / NULLIF(SUM(gmv_paise), 0) AS refund_pct
FROM launched GROUP BY band ORDER BY band;
