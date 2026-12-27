# Night Owl | Unit economics

28 September through 22 November 2026 · IST · 173,726 deliveries

**Night service lost ₹631,513.43 over eight weeks.** The average night delivery contributed ₹48.71 after rider and packaging costs. Keeping stores open cost ₹70.23 per delivery. All four cities fell short of covering this cost. This comparison describes the observed order mix. The causal effect of free delivery requires the experiment analysis.

| Band | Deliveries | Net revenue | Rider | Packaging | Store | Contribution | Per order | Per order with refunds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Night | 29,343 | ₹3,336,581.57 | ₹1,701,894 | ₹205,401 | ₹2,060,800 | −₹631,513.43 | −₹21.52 | −₹24.36 |
| Day | 144,383 | ₹20,067,264.76 | ₹5,026,270 | ₹1,010,681 | ₹0 | ₹14,030,313.76 | ₹97.17 | ₹94.88 |

## Where volume matters

Each city incurred ₹515,200 across 224 enabled store-nights. Bengaluru spread this over nearly twice as many deliveries as Hyderabad. Hyderabad lost the most per delivery, while Gurugram had the largest total night loss.

| City | Night orders | Night contribution | Night per order | Night per order with refunds | Day orders | Day per order |
|---|---:|---:|---:|---:|---:|---:|
| Bengaluru | 10,070 | −₹17,815.72 | −₹1.77 | −₹4.69 | 48,679 | ₹96.98 |
| Mumbai | 8,973 | −₹84,421.58 | −₹9.41 | −₹12.34 | 44,353 | ₹97.14 |
| Gurugram | 5,239 | −₹265,379.95 | −₹50.65 | −₹53.49 | 25,770 | ₹97.63 |
| Hyderabad | 5,061 | −₹263,896.17 | −₹52.14 | −₹54.67 | 25,581 | ₹97.14 |

| IST hour starting | Night deliveries | Contribution |
|---|---:|---:|
| 00:00 | 12,281 | −₹260,846.40 |
| 01:00 | 8,796 | −₹192,128.45 |
| 02:00 | 5,303 | −₹114,295.30 |
| 03:00 | 2,963 | −₹64,243.27 |

The entire ₹2,300 is charged per store-night. Closing one hour earlier cannot be assumed to save that hour's allocated cost.

## Calculation and assumptions

- Use original placement time from M1. Night runs from midnight inclusive to 04:00 exclusive. Of 316,981 deliveries, 143,255 preceded launch. Keep all 173,726 since launch. Convert integer paise to rupees once.
- Primary margin follows the cost sheet and Q6. Calculate 22% × (delivered GMV − discount) + delivery fee, then subtract the supplied IST hourly rider rate, ₹7 packaging and the store allocation. Divide total margin by total deliveries for each group. The model includes only supplied costs.
- The brief specifies refunds for net GMV and refund rate but leaves commission reversal unspecified. Sum signed refunds per original order before joining, even for later refund events. The sensitivity adds 22% × signed refunds to margin, leaving fees and costs unchanged. Night refunds of ₹378,998.28 reduce margin by ₹83,379.62 to −₹714,893.05. Day refunds of ₹1,503,782.75 reduce margin to ₹13,699,481.55. No delivery is counted or charged twice.
- Cross 16 enabled stores with 56 dates. Divide each occupied night's cost equally among that store's deliveries. Deduct empty costs separately at city and overall night level. All 896 nights had deliveries. A synthetic two-store test confirmed ₹4,600 total cost even with one empty store and no artificial orders.

## Reproduce and verify

After [M1 setup](source_audit.md), run `python analysis/economics.py` from the project root. [SQLite](../analysis/check_economics.sql) independently reads the M1 fields through the script, recomputes revenue in integer units before division, counts orders by store and night with a window function and applies the v1.1 rates. All 88 occupied city-hours, eight city-band groups and both bands matched within ₹0.000001 before export. Launch, 04:00 and end boundaries passed.

The [hourly file](economics_city_hour.csv) covers 96 city-hours. No deliveries occurred during hours 04 and 05. Per-order values are blank where volume is zero. The [city](economics_city_band.csv) and [overall](economics_band.csv) files separate allocated store_cost from empty_cost. The local M2 rebuild generates a store ledger for authorized analysts. The public package omits store identifiers. In the local ledger, orders × share + empty_cost equals ₹2,300 before rounding. CSV amounts use six decimal places. Displayed figures are rounded independently.
