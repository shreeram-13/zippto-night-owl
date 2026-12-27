# Night Owl | Demand and break-even

**Keep the ₹25 fee while testing a targeted offer.** The extra frequency under free delivery came with ₹12.48 less contribution per assigned user before store costs. The experiment compared fee policies at open stores. It cannot answer whether stores should close. See the [CFO memo](cfo_memo.pdf) and [experiment](experiment.md).

## Do night buyers also order more during the day?

Almost no difference appeared after launch. Count daytime deliveries from 04:00 up to midnight IST per assigned customer, including zeros. Compare 3 Aug–27 Sep with 28 Sep–22 Nov 2026. A night buyer received at least one delivery ordered from midnight to before 04:00 in the second period. Use placement time, exclude cancellations and tests, and count no refunds as purchases.

| Cohort | Customers | Day orders before → after | Mean before → after | Median | Any day delivery | Mean change |
|---|---:|---:|---:|---:|---:|---:|
| Night buyers | 8,968 | 30,975 → 30,842 | 3.454 → 3.439 | 3 → 3 | 86.70% → 86.31% | −0.0148 |
| No night purchases | 33,032 | 112,280 → 113,541 | 3.399 → 3.437 | 3 → 3 | 86.19% → 86.62% | +0.0382 |

Night buyers already ordered slightly more before launch. Their post-launch gap was +0.0018 deliveries per customer (95% interval −0.0694 to +0.0731). Their change minus the other group's change was −0.0530 (−0.1141 to +0.0081). For customers active during the earlier daytime period only, the groups shrink to 7,775 and 28,469. The post gap was −0.0024 (−0.0799 to +0.0752) and the change gap −0.0424 (−0.1101 to +0.0254).

For each gap, add the two sample variances divided by their respective customer counts. Take the square root and multiply by 1.96 for the approximate 95% half-width. For changes, subtract within each customer first. All four intervals include zero. Customers chose whether and when to buy at night. Some daytime purchases precede their first night order. This cannot rule in or rule out substitution.

[Counts](habits.csv) · [Intervals](habit_effects.csv) · [Python](../analysis/customer_habits.py) · [SQLite check](../analysis/check_habits.sql)

## Four-week forecast as of 22 November 2026

Network night deliveries across 56 IST dates totaled 29,343. The weekly totals were 3,946, 3,766, 3,791, 3,560, 3,538, 3,637, 3,567 and 3,538. A day with daytime coverage and no night deliveries counts as zero. Missing daytime coverage stops the build. This check cannot detect every partial outage.

| Monday–Sunday | Predicted deliveries | Approximate 80% range | Approximate 95% range |
|---|---:|---:|---:|
| 23–29 Nov | 3,538 | 3,400–3,678 | 3,300–3,778 |
| 30 Nov–6 Dec | 3,538 | 3,398–3,677 | 3,292–3,782 |
| 7–13 Dec | 3,538 | 3,400–3,678 | 3,294–3,778 |
| 14–20 Dec | 3,538 | 3,401–3,677 | 3,298–3,777 |
| **Total** | **14,152** | **13,858–14,452** | **13,665–14,635** |

Repeat the last observed count for each weekday. A two-week weekday average needed a 5% reduction in mean absolute error to replace this baseline. After two weeks of training, expand the training sample every Monday. Horizons one to four have 6, 5, 4 and 3 completed comparisons. Across 18 overlapping weekly errors, the baseline averaged 105.78 deliveries of absolute error against 132.39 for the challenger. Baseline absolute error summed over actual volume was 2.95%. Forecast minus actual averaged +79.44 deliveries.

**Fixed baseline check.** Using data only through 25 Oct, the four predictions were 3,560 each against 3,538, 3,637, 3,567 and 3,538. Absolute errors averaged 32. The total was 14,240 against 14,280. This window also contributes to the rolling comparison and is no independent test of model selection.

Prediction ranges use 20,000 paths with independent weekly Student t shocks (5 degrees of freedom, seed 20261122). Scale shocks to the root mean square change in training weekly totals, floor demand at zero, then take quantiles of each week and of path sums. Baseline 80% and 95% ranges covered 13 and 18 of 18 weekly observations with average widths of 353 and 613 orders. Calibration is uncertain. Eight weeks provide little evidence about holidays, persistent shocks or changing fees. Assume the same network and fee mix.

[Forecast](forecast.csv) · [Errors and coverage by horizon](forecast_scores.csv) · [Backtests](forecast_backtest.csv) · [Method](../analysis/forecast.py)

## Ask the Data

The [question interpreter](../dashboard/ask.py) reads fixed results or combines allowed aggregates. Each question stands alone. The sidebar stays separate. Q1–Q12 show the SQL and inputs. For operational questions use a single city, week, hour or band and assignment. Unsupported questions return guidance.

- “Which city lost the most per night delivery?” Hyderabad lost ₹52.14 per delivery. Divide city night contribution by delivered orders.
- “Which lost the most in total?” Gurugram lost ₹265,379.95. Rank total night contribution without dividing.
- “Night orders free delivery” sums 15,754 deliveries. The [experiment](experiment_groups.csv) divides by all 21,098 assigned customers for frequency. A filtered sum cannot identify unique buyers or give a subgroup confidence interval.
- “AOV in Mumbai at 04:00” has no denominator. Zero orders leave basket value undefined.

## CFO simulator

The [scenario model](../dashboard/simulator.py) uses [city economics](economics_city_band.csv) over all eight launch weeks. Select one city or the network. Hold the mean discount, ₹7 packaging, observed mix and optional signed commission reversal per order constant. Unit contribution equals 22% of mean gross basket less mean discount, plus collected fee, minus rider and packaging costs, plus optional refund effect. Multiply by volume and subtract the full fixed bill once.

At ₹48.7096265 before stores per delivery, 896 enabled store-nights × ₹2,300 cost ₹2,060,800. At 29,343 deliveries that leaves −₹631,513.43 or −₹714,893.05 with reversal. Break-even at the original mix requires 42,308 deliveries, or 47.22 per enabled store-night versus 32.75 observed. Divide the bill by unrounded positive unit contribution and round up. Zero volume leaves the bill unpaid. A positive bill cannot be covered by nonpositive unit contribution. Zero fixed cost breaks even at zero deliveries. The simulator assumes no change in demand from changing a fee. Its eight-week scenarios and the four-week forecast have different horizons.
