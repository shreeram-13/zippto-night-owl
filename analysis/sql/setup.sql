-- One row per delivery. Refund event dates do not restrict the parent cohort.
CREATE TEMP TABLE launched AS
WITH credits AS (
    SELECT original_order_id, SUM(gmv_paise) AS refund
    FROM refunds GROUP BY original_order_id
)
SELECT d.*, COALESCE(r.refund, 0) AS refund,
       CAST(strftime('%H', placed_ist) AS INTEGER) AS hour,
       CASE WHEN time(placed_ist) < '04:00:00' THEN 'Night' ELSE 'Day' END AS band
FROM deliveries d LEFT JOIN credits r ON d.order_id = r.original_order_id
WHERE placed_ist >= '2026-09-28 00:00:00';

-- Append fixed costs separately so zero-delivery nights still count.
CREATE TEMP VIEW economics AS
WITH RECURSIVE calendar(dt) AS (
    SELECT '2026-09-28'
    UNION ALL SELECT date(dt, '+1 day') FROM calendar WHERE dt < '2026-11-22'
), entries AS (
    SELECT city, band, COUNT(*) AS orders, 0 AS nights, 0 AS fixed_cost,
           (SUM(gmv_paise - discount_paise) * gross_margin_on_goods
            + SUM(delivery_fee_paise)) / 100.0
            - SUM(rider_cost_per_order) - COUNT(*) * packaging_cost_per_order AS margin,
           SUM(refund) * gross_margin_on_goods / 100.0 AS reversal
    FROM launched JOIN rates USING(hour) CROSS JOIN costs
    GROUP BY city, band
    UNION ALL
    SELECT city, 'Night', 0, 1, night_store_cost_per_store_per_night_inr,
           -night_store_cost_per_store_per_night_inr, 0
    FROM stores CROSS JOIN calendar CROSS JOIN costs WHERE night_enabled = 1
)
SELECT city, band, SUM(orders) AS orders, SUM(nights) AS nights,
       SUM(fixed_cost) AS fixed_cost, SUM(margin) AS margin,
       SUM(margin) + SUM(reversal) AS adjusted
FROM entries GROUP BY city, band;

CREATE TEMP VIEW night_counts AS
SELECT customer_id, COUNT(*) AS orders FROM launched
WHERE band = 'Night' GROUP BY customer_id;

CREATE TEMP VIEW assigned_counts AS
SELECT customer_id, experiment_group, COALESCE(orders, 0) AS orders
FROM assignments LEFT JOIN night_counts USING(customer_id);
