# Night Owl | Source audit and verified cleaning rules

27 December 2026 · Zippto v1.1 · All nine files examined

The pipeline produced **316,981 delivered orders** across 16 weeks. Independent SQLite reconstruction matched all 335,647 retained transactions across 19 fields. Every raw line appears once across the four outputs. Raw file hashes stayed unchanged.

## Source inventory

CSV counts exclude headers. Types describe the full Pandas scan. IDs and categories are text. Dates and timestamps arrive as text and were parsed during validation. Use decimal rupees for financial calculations.

| Source | Records | Columns and types |
|---|---:|---|
| orders.csv | 340,249 × 15 | Text — order_id, customer_id, store_id, rider_id, city, created_at (mixed timestamp), source_system, status, promo_code. Float64 — gmv, discount, delivery_fee, delivered_minutes. Int64 — promised_minutes. Boolean — is_test. |
| customers.csv | 42,000 × 3 | Text — customer_id, city, signup_date (ISO date) |
| stores.csv | 28 × 3 | Text — store_id, city. Boolean — night_enabled |
| riders.csv | 240 × 2 | Text — rider_id, city |
| experiment_assignment.csv | 42,000 × 3 | Text — customer_id, experiment_group, assigned_at (ISO date) |
| cost_rider_by_hour.csv | 24 × 2 | Int64 — hour. Float64 — rider_cost_per_order |
| cost_sheet.json | 1 object, 4 fields | Numbers — gross_margin_on_goods (0.22), packaging_cost_per_order (7.0), night_store_cost_per_store_per_night_inr (2300.0). String — notes (formula and allocation guidance) |
| README.md | 11 lines | Markdown text. Version, 16-week scope starting 3 August 2026 and source descriptions |
| questions.md | 22 lines | Markdown text. Definitions and 12 numbered questions requiring an answer and SQL for each |

## How the tables fit together

- Each order joins to one store and one rider via store_id and rider_id. All keys match, and rider city agrees with store city on every raw row. Each city has seven stores and 60 riders.
- Each non-test transaction joins to one customer via customer_id. All customer cities match the store. Signup dates span 30 June 2025 to 3 August 2026. No matched transaction predates signup. The only unmatched customer is C_TEST_QA on all 917 test rows.
- Customers and assignments have exactly the same 42,000 unique IDs, one assignment each on 28 September 2026. Start experiment analysis with all 21,098 free_delivery and 20,902 control users. Left join customer outcomes and keep zero-order users. Assignment counts alone do not establish randomisation.
- Join the IST placement hour to one hourly cost row. All 24 hours are present once. Hours 00–03 cost ₹58, 04–05 and 22–23 cost ₹42, and 06–21 cost ₹34 per order. Apply the JSON constants separately.
- Each delivered order has zero or one refund here. Preserve the refund transaction ID and derive the parent ID by stripping only the final `-R` from REFUNDED rows. Never deduplicate on that derived parent key.

## Reconciliation and implemented rules

Counts below follow the processing order. The last three rows partition the same ledger.

| Step | Before | Affected | After |
|---|---:|---:|---:|
| Convert UTC timestamps to IST | 340,249 | 102,224 | 340,249 |
| Standardize city using store_id | 340,249 | 102,359 | 340,249 |
| Keep one row per verified transaction ID | 340,249 | 3,702 extras | 336,547 |
| Exclude unique is_test rows | 336,547 | 900 | 335,647 |
| Delivered view for order metrics | 335,647 | 18,666 outside view | 316,981 |
| Negative refund ledger | 335,647 | 325,642 outside view | 10,005 |
| Cancellation audit view | 335,647 | 326,986 outside view | 8,661 |

**Time.** All 102,224 legacy_pos rows end in Z (UTC). Convert to Asia/Kolkata, which changes the calendar date on 10,423 raw rows. Treat all 238,025 unzoned app rows as IST. This interpretation makes repeated IDs agree on placement time. All timestamps parse. Preserve original strings and source for traceability. Use 00:00 inclusive to 04:00 exclusive, consistent with the hourly cost change. Launch starts at midnight IST on 28 September. Delivered orders span 3 August to 22 November 2026.

**City.** Each raw spelling maps to exactly one store city. Keep the raw label alongside the canonical value. The other 237,890 labels already match.

| Store city | Raw variants requiring correction, including trailing spaces |
|---|---|
| Bengaluru | `BLR` 11,501 · `Bangalore` 11,578 · `bengaluru ` 11,624 |
| Mumbai | `Bombay` 15,687 · `mumbai` 15,577 |
| Gurugram | `Gurgaon` 9,228 · `gurugram` 9,088 |
| Hyderabad | `Hyd` 9,035 · `hyderabad ` 9,041 |

**Duplicates.** Exact-row matching catches 1,133 extras and misses 2,569. After city and time normalization, excluding source_system from comparison, all business fields agree within each ID. Retain the first input row per ID with its source row number. Stop for review if future copies disagree. The 3,702 extras include 3,477 delivered, 102 cancelled and 123 refund rows. Count raw UTC rows before any exclusions.

**Tests.** The 917 raw flags include 17 extra copies already counted. Exclude the remaining 870 delivered and 30 cancelled tests. All 171 raw rows with discount above positive order GMV are tests. No extra exclusion or discount cap is warranted.

**Missing values.** Blank promo_code occurs on 280,899 rows, all with zero discount. Keep as no promo. All 18,921 missing delivered_minutes belong to cancellations (8,793) or refunds (10,128). Leave blank and evaluate on-time delivery only on delivered rows (321,328 raw). Neither check removes rows. No other CSV fields have missing values.

**Refund timing.** All 10,005 unique negative refunds match delivered parents on customer, store, rider and canonical city. All arrive six hours later. There are 66 full and 9,939 partial refunds. None exceeds original GMV. Refund fees and discounts are zero. Use original placement time for order-based reporting and retain refund time for reconciliation. This matters for 3,845 date changes, including 33 pre-launch purchases refunded after launch and 36 refunds on 23 November. Add signed refunds once to delivered GMV for net GMV. Use their absolute sum over gross delivered GMV for refund rate. Keep the delivered order in volume and AOV. Do not charge fulfillment twice.

## Checks to carry into analysis

- Build the full calendar of 16 enabled stores × 56 nights from 28 September through 22 November. All 896 combinations have delivered orders here. No night delivery falls outside this grid. Expected fixed cost is ₹2,060,800. Test a synthetic empty night separately and retain its ₹2,300 as an unallocated cost. A late refund must not generate an extra store-night.
- Spread each occupied store-night's cost over its delivered orders. Deduct rider and ₹7 packaging once per delivery. The supplied formula is 22% × (GMV − discount) + delivery fee. The brief does not explicitly define refund treatment in contribution margin. Proposed assumption for validation is to reverse 22% of refunded GMV, preserving fees and fulfillment costs. Show the impact separately before finalizing.
- Night fee check on unique deliveries found 15,754 free_delivery orders at ₹0 and 13,589 control orders at ₹25. These counts check fee application only. Check group balance and pre-launch behavior before interpreting any lift.

## Reproduce

Place the nine v1.1 sources under data/raw/. From the project root with Python 3.13.5 and SQLite 3.45.3 (tested), run `python -m pip install -r requirements.txt` if dependencies are missing, then `python analysis/clean.py`. The pipeline runs the audit first. The assertions target this release.

The cleaner stages deliveries.parquet, refunds.parquet, cancellations.parquet and exclusions.parquet in data/cleaned/. It reads them back and compares retained rows with analysis/reconcile.sql before publishing. The SQL reads independently imported raw CSV data, groups by transaction ID, takes the earliest file line and adds 330 minutes to UTC. Comparisons cover IDs, source line, city, status, amounts, promo, service times, event and purchase timestamps, hour, night and launch flags.

Use placed_ist for order reporting and event_ist for transaction timing. Both are local IST values. Monetary columns ending in _paise are integers. Divide by 100 for rupees. The exclusions file records source_line, order_id, is_test, reason and first_source_line. The raw and cleaned directories are ignored by Git. Rebuild locally from the supplied sources.

From the project root run `python analysis/audit_sources.py` with Python 3.13.5 and Pandas 2.2.3 (tested versions). The script compares CSV record counts with physical data lines for these single-line records, prints profiles, checks joins and normalized records, and compares SHA-256 hashes before and after. It writes no data. Assertions are specific to this release.
