WITH cities AS (
    SELECT city, orders, margin, margin / NULLIF(orders, 0) AS margin_per_order,
           adjusted / NULLIF(orders, 0) AS adjusted_per_order
    FROM economics WHERE band = 'Night' AND orders > 0
)
SELECT RANK() OVER (ORDER BY margin_per_order) AS position, cities.*
FROM cities ORDER BY position, city;
