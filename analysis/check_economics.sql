-- Recompute from M1 inputs, independently of Pandas joins and cost allocation.
WITH credits AS (
    SELECT original_order_id, SUM(gmv_paise) AS credit
    FROM refunds GROUP BY original_order_id
), base AS (
    SELECT city, CAST(strftime('%H', placed_ist) AS INTEGER) AS hour,
           gmv_paise, discount_paise, delivery_fee_paise, COALESCE(credit,0) AS refund,
           COUNT(*) OVER (PARTITION BY store_id, date(placed_ist),
                          time(placed_ist) < '04:00:00') AS volume
    FROM orders LEFT JOIN credits ON order_id = original_order_id
    WHERE date(placed_ist) BETWEEN '2026-09-28' AND '2026-11-22'
), grouped AS (
    SELECT city, hour, COUNT(*) AS orders, SUM(gmv_paise)/100.0 AS gmv,
           SUM(discount_paise)/100.0 AS discount, SUM(delivery_fee_paise)/100.0 AS delivery_fee,
           SUM(refund)/100.0 AS signed_refund,
           SUM(22*(gmv_paise-discount_paise)+100*delivery_fee_paise)/10000.0 AS net_revenue,
           SUM(CASE WHEN hour < 4 THEN 58 WHEN hour BETWEEN 6 AND 21 THEN 34 ELSE 42 END) AS rider,
           COUNT(*)*7 AS packaging,
           SUM(CASE WHEN hour < 4 THEN 2300.0/volume ELSE 0 END) AS store_cost,
           0 AS empty_cost, SUM(22*refund)/10000.0 AS refund_effect
    FROM base GROUP BY city, hour
), margins AS (
    SELECT *, net_revenue-rider-packaging-store_cost AS margin FROM grouped
)
SELECT *, margin+refund_effect AS adjusted_margin FROM margins;
