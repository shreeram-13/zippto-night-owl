# Night Owl | 12 business answers

Unless stated otherwise, results cover deliveries placed from 28 September through 22 November 2026.
Night starts at 00:00 IST and ends just before 04:00. Q1 covers 16 weeks. Q10 and Q11 use all raw transactions before exclusions.

| SQL | Question | Answer |
|---|---|---|
| [Q1](#q1) | How many **delivered orders** are there after cleaning (all 16 weeks)? | 316,981 deliveries |
| [Q2](#q2) | What is the **net GMV** (GMV minus refunds) by city since launch? Rank the cities. | 1. Bengaluru ₹32,123,771.74<br>2. Mumbai ₹29,164,027.49<br>3. Gurugram ₹17,017,372.66<br>4. Hyderabad ₹16,815,852.52 |
| [Q3](#q3) | What **share of orders** since launch are night orders (%)? | 16.89% (29,343 of 173,726) |
| [Q4](#q4) | What is the **average order value** (GMV) of night orders and of day orders since launch? | Day ₹575.30<br>Night ₹475.08 |
| [Q5](#q5) | What is the **on-time %** (delivered within the promised minutes) for night and for day orders since launch? | Day 66.58% (96,136 of 144,383)<br>Night 80.31% (23,566 of 29,343) |
| [Q6](#q6) | What is the **contribution margin per order** for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)? | Day ₹97.17 (adjusted ₹94.88)<br>Night −₹21.52 (adjusted −₹24.36) |
| [Q7](#q7) | Which **city** has the most negative contribution margin per night order? | Hyderabad −₹52.14 per order. Gurugram had the largest total loss at ₹265,379.95. |
| [Q8](#q8) | What is the **night repeat rate**: of customers with at least one night order since launch, what % placed 2 or more? | 85.72% (7,687 of 8,968) |
| [Q9](#q9) | What is the **refund rate** (refunded GMV as % of GMV) for night and for day orders since launch? | Day 1.81% (₹1,503,782.75 of ₹83,063,651.18)<br>Night 2.72% (₹378,998.28 of ₹13,940,154.26) |
| [Q10](#q10) | How many **duplicate order rows** did you remove? | 3,702 extra rows |
| [Q11](#q11) | How many **raw rows** have timestamps stamped in UTC? | 102,224 raw rows |
| [Q12](#q12) | Experiment: how many **night orders per assigned user** did the free-delivery group and the control group place since launch, and what is the % lift? | Free delivery 0.746706 (15,754/21,098)<br>Control 0.650129 (13,589/20,902)<br>Relative lift +14.85% |

## Interpretation

Refunds follow the original purchase, even when processed after the reporting window.
Q2 adds signed refunds to gross merchandise value. Q4 uses gross value. Q9 measures rupees refunded per ₹100 of gross value.
Q6 and Q7 use 22% of GMV after discounts plus fees, less hourly rider cost, ₹7 packaging and ₹2,300 per enabled store-night.
Charging each city directly for its full calendar gives the same city totals as allocating costs to deliveries plus any empty nights.
Adjusted margin also reverses 22% of refunded GMV because the supplied formula leaves that treatment open.
Q5 counts deliveries exactly on the promise as on time. Q8 covers repeat purchases within eight weeks among night buyers.
Q12 includes all assigned users, including those with zero orders. Lift uses unrounded frequencies. Significance and profitability of the offer remain open for M4.

## Reproduction

After [M1](source_audit.md) and [M2](unit_economics.md), run `python analysis/business_answers.py` from the project root.
The runner loads deliveries and refunds from M1 Parquet, raw_orders from orders.csv, assignments from experiment_assignment.csv,
stores from stores.csv, rates from cost_rider_by_hour.csv and costs from cost_sheet.json into SQLite.
Run setup once before the numbered queries in the same session. The exclusions ledger and M2 exports serve only as checks.
Pandas independently checks the results before publication.

[CSV](business_answers.csv) fields use rupees, counts, percentages on a 0–100 scale and orders per assigned user.
Each record gives a question, result row, metric and value. Read rows together by question and row number.

## Setup

```sql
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
```

## Q1

```sql
SELECT COUNT(DISTINCT order_id) AS deliveries FROM deliveries;
```

## Q2

```sql
WITH totals AS (
    SELECT city, SUM(gmv_paise + refund) AS net FROM launched GROUP BY city
)
SELECT RANK() OVER (ORDER BY net DESC) AS position, city, net / 100.0 AS net_gmv
FROM totals ORDER BY position, city;
```

## Q3

```sql
SELECT SUM(band = 'Night') AS night_orders, COUNT(*) AS deliveries,
       100.0 * SUM(band = 'Night') / NULLIF(COUNT(*), 0) AS night_pct
FROM launched;
```

## Q4

```sql
SELECT band, COUNT(*) AS deliveries, AVG(gmv_paise) / 100.0 AS aov
FROM launched GROUP BY band ORDER BY band;
```

## Q5

```sql
SELECT band, SUM(delivered_minutes <= promised_minutes) AS on_time,
       COUNT(*) AS deliveries,
       100.0 * SUM(delivered_minutes <= promised_minutes) / NULLIF(COUNT(*), 0) AS on_time_pct
FROM launched GROUP BY band ORDER BY band;
```

## Q6

```sql
SELECT band, SUM(orders) AS deliveries, SUM(nights) AS store_nights,
       SUM(fixed_cost) AS fixed_cost, SUM(margin) AS margin,
       SUM(margin) / NULLIF(SUM(orders), 0) AS margin_per_order,
       SUM(adjusted) / NULLIF(SUM(orders), 0) AS adjusted_per_order
FROM economics GROUP BY band ORDER BY band;
```

## Q7

```sql
WITH cities AS (
    SELECT city, orders, margin, margin / NULLIF(orders, 0) AS margin_per_order,
           adjusted / NULLIF(orders, 0) AS adjusted_per_order
    FROM economics WHERE band = 'Night' AND orders > 0
)
SELECT RANK() OVER (ORDER BY margin_per_order) AS position, cities.*
FROM cities ORDER BY position, city;
```

## Q8

```sql
SELECT SUM(orders >= 2) AS repeaters, COUNT(*) AS buyers,
       100.0 * SUM(orders >= 2) / NULLIF(COUNT(*), 0) AS repeat_pct
FROM night_counts;
```

## Q9

```sql
SELECT band, ABS(SUM(refund)) / 100.0 AS refunded, SUM(gmv_paise) / 100.0 AS gross,
       100.0 * ABS(SUM(refund)) / NULLIF(SUM(gmv_paise), 0) AS refund_pct
FROM launched GROUP BY band ORDER BY band;
```

## Q10

```sql
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicates FROM raw_orders;
```

## Q11

```sql
SELECT COUNT(*) AS utc_rows FROM raw_orders WHERE substr(created_at, -1) = 'Z';
```

## Q12

```sql
WITH groups AS (
    SELECT experiment_group, COUNT(*) AS users, SUM(orders) AS night_orders,
           AVG(orders) AS frequency
    FROM assigned_counts GROUP BY experiment_group
)
SELECT t.users AS free_users, t.night_orders AS free_orders, t.frequency AS free_frequency,
       c.users AS control_users, c.night_orders AS control_orders, c.frequency AS control_frequency,
       100.0 * (t.frequency / NULLIF(c.frequency, 0) - 1) AS lift_pct
FROM groups t CROSS JOIN groups c
WHERE t.experiment_group = 'free_delivery' AND c.experiment_group = 'control';
```
