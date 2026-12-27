-- Independent v1.1 reconstruction from M1 paise, local timestamps and assignments.
WITH credits AS (
    SELECT original_order_id, SUM(gmv_paise) AS credit
    FROM refunds GROUP BY original_order_id
), night AS (
    SELECT customer_id, gmv_paise, delivery_fee_paise,
           (22*(gmv_paise-discount_paise)+100*delivery_fee_paise)/10000.0-58-7 AS variable,
           22*COALESCE(credit,0)/10000.0 AS reversal,
           2300.0/COUNT(*) OVER (PARTITION BY store_id, date(placed_ist)) AS fixed
    FROM deliveries LEFT JOIN credits ON order_id = original_order_id
    WHERE date(placed_ist) BETWEEN '2026-09-28' AND '2026-11-22'
      AND time(placed_ist) < '04:00:00'
)
SELECT experiment_group, COUNT(DISTINCT a.customer_id) AS users,
       COUNT(DISTINCT n.customer_id) AS buyers, COUNT(gmv_paise) AS orders,
       SUM(gmv_paise)/100.0 AS gmv, SUM(delivery_fee_paise)/100.0 AS delivery_fee,
       SUM(fixed) AS store_cost, SUM(variable) AS variable,
       SUM(variable+reversal) AS adjusted_variable,
       SUM(variable-fixed) AS margin, SUM(variable-fixed+reversal) AS adjusted_margin
FROM assignments a LEFT JOIN night n ON a.customer_id=n.customer_id
GROUP BY experiment_group ORDER BY experiment_group;
