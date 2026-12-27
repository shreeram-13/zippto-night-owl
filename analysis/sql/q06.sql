SELECT band, SUM(orders) AS deliveries, SUM(nights) AS store_nights,
       SUM(fixed_cost) AS fixed_cost, SUM(margin) AS margin,
       SUM(margin) / NULLIF(SUM(orders), 0) AS margin_per_order,
       SUM(adjusted) / NULLIF(SUM(orders), 0) AS adjusted_per_order
FROM economics GROUP BY band ORDER BY band;
