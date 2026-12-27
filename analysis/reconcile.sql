-- SQLite. Independently reconstruct each included transaction from raw CSV fields.
-- rowid 1 is CSV line 2. The first occurrence is retained after the conflict audit.
WITH first_rows AS (
    SELECT order_id, min(rowid) AS first_row
    FROM raw GROUP BY order_id
), events AS MATERIALIZED (
    SELECT r.rowid + 1 AS source_line, r.order_id, r.customer_id, r.store_id,
           r.rider_id, s.city, r.status,
           CASE WHEN r.source_system = 'legacy_pos'
                THEN datetime(r.created_at, '+330 minutes')
                ELSE datetime(r.created_at) END AS event_ist,
           CASE WHEN r.status = 'REFUNDED'
                THEN substr(r.order_id, 1, length(r.order_id)-2)
                ELSE r.order_id END AS original_order_id,
           CAST(round(r.gmv * 100) AS INTEGER) AS gmv_paise,
           CAST(round(r.discount * 100) AS INTEGER) AS discount_paise,
           CAST(round(r.delivery_fee * 100) AS INTEGER) AS delivery_fee_paise,
           r.promo_code, CAST(r.promised_minutes AS INTEGER) AS promised_minutes,
           CAST(nullif(r.delivered_minutes,'') AS REAL) AS delivered_minutes
    FROM first_rows f JOIN raw r ON r.rowid = f.first_row
    JOIN stores s ON s.store_id = r.store_id
    WHERE r.is_test = 'False'
)
SELECT e.*, o.event_ist AS placed_ist,
       CAST(strftime('%H',o.event_ist) AS INTEGER) AS hour_ist,
       time(o.event_ist) < '04:00:00' AS is_night,
       o.event_ist >= '2026-09-28 00:00:00' AS since_launch
FROM events e JOIN events o ON e.original_order_id = o.order_id
ORDER BY e.order_id;
