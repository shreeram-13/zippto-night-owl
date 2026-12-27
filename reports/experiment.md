# Night Owl | Should Zippto waive night delivery fees?

**Keep the ₹25 fee as the default.** Over eight weeks, the free-delivery group placed **14.85% more night orders per assigned customer**. Yet each assigned customer contributed **₹12.48 less before shared store costs**. The extra order volume did not pay for the waived fees. A targeted follow-up could test a minimum basket threshold against the current fee.

Control earned ₹16.25 in fees per assigned customer. Free delivery earned ₹3.78 more per customer from goods after discounts, riders and packaging, covering only part of that gap. The conclusion holds if refunds reverse commission. This comparison informs the fee decision. Whether to open stores overnight requires a separate comparison with keeping them closed.

## Eight-week results

28 September–22 November 2026. All differences are free delivery minus control. Each user stays in the assigned arm, including those with no purchases. The primary measure follows Q12. Its observed lift was known before M4, so this is a retrospective analysis.

| Outcome | Free delivery | Control | Difference | 95% interval for difference | Two-sided p |
|---|---:|---:|---:|---:|---:|
| Night orders per user | 0.746706 | 0.650129 | +0.09658 | +0.06696 to +0.12619 | 1.64 × 10⁻¹⁰ |
| Buyers per 100 users | 21.53 | 21.18 | +0.35 pp | −0.43 to +1.14 pp | 0.377 |
| Gross ₹ per order | 475.54 | 474.54 | +0.99 | −4.21 to +6.19 | 0.708 |
| ₹ per user before store costs | 27.82 | 40.30 | −12.48 | −14.16 to −10.80 | <0.001 |
| Same with refund reversal | 25.71 | 38.44 | −12.73 | −14.35 to −11.12 | <0.001 |
| ₹ per user after allocated store costs | −24.58 | −5.41 | −19.17 | −20.50 to −17.84 | <0.001 |
| Same with refund reversal | −26.69 | −7.26 | −19.43 | −20.81 to −18.05 | <0.001 |

The relative frequency lift has a **95% interval of +10.09% to +19.83%**. Conversion and average order value remain uncertain. The data are consistent with both small gains and small declines. Conversion rose 1.67% in relative terms, AOV rose 0.21% and pre-store contribution fell 30.96% (33.13% with refunds). Percentage-point differences use the original conversion scale. For negative margins we report only rupee gaps. Figures are rounded independently.

- Free delivery had 4,542 buyers and 15,754 deliveries among 21,098 users. Control had 4,426 buyers and 13,589 deliveries among 20,902 users.
- Buyers averaged 3.47 and 3.07 orders respectively. This helps explain higher frequency alongside similar conversion. Buying is itself an outcome, so comparing buyers alone cannot isolate an effect on existing buyers.
- Net revenue is 22% of gross value less discounts, plus fees. Subtract ₹58 per night rider and ₹7 packaging per delivery. The alternative reverses 22% of linked refunded value without repeating fulfillment costs. Refunds follow the original order.
- The ₹2,060,800 store bill covers 16 enabled stores × 56 nights. Each occupied store-night splits ₹2,300 equally across its deliveries. All were occupied. The free arm absorbed ₹1,105,490.53 and control ₹955,309.47. More volume draws a larger allocation without increasing the fixed bill. Post-allocation intervals condition on observed shares and are accounting comparisons only.

## Assignment checks

All 42,000 unique assignments matched customers one-to-one on 28 September. Under an **assumed** equal independent split, the exact two-sided binomial p-value was 0.341. All delivered night orders matched the expected fee, ₹0 in free delivery and ₹25 in control. No customers were reassigned.

| Baseline measure | Free delivery | Control | Standardized difference |
|---|---:|---:|---:|
| Bengaluru share | 34.39% | 34.06% | +0.0069 |
| Gurugram share | 17.67% | 18.17% | −0.0129 |
| Hyderabad share | 17.67% | 17.85% | −0.0048 |
| Mumbai share | 30.27% | 29.92% | +0.0077 |
| Days since signup | 253.62 | 256.57 | −0.0255 |
| Deliveries per user | 3.408 | 3.414 | −0.0021 |
| Gross spend per user | ₹1,961.78 | ₹1,972.91 | −0.0061 |

Baseline deliveries and spend cover 3 August–27 September, including zeros. Tenure is measured at launch. Each standardized difference divides the difference in means by the square root of the average arm variance, using indicators for cities. Observed imbalances are small. Neither balance nor fee compliance proves random assignment. The assignment mechanism is undocumented.

## Weekly pattern

Each Monday–Sunday comparison retains 21,098 free and 20,902 control users. Orders per user are shown by arm. Other columns show free minus control. Contribution is per assigned user. The [weekly CSV](experiment_weekly.csv) gives both arm levels and gaps for all measures, including both refund scenarios.

| Week starting | Free | Control | Frequency gap | Conversion gap (pp) | AOV gap ₹ | Before store ₹ | Allocated ₹ |
|---|---:|---:|---:|---:|---:|---:|---:|
| 28 Sep | 0.1084 | 0.0794 | +0.0290 | +1.96 | +9.41 | −0.77 | −2.77 |
| 5 Oct | 0.1003 | 0.0789 | +0.0214 | +1.40 | −2.01 | −1.18 | −2.63 |
| 12 Oct | 0.0954 | 0.0851 | +0.0103 | +0.58 | −2.24 | −1.76 | −2.48 |
| 19 Oct | 0.0904 | 0.0790 | +0.0114 | +0.74 | +3.18 | −1.50 | −2.20 |
| 26 Oct | 0.0883 | 0.0801 | +0.0082 | +0.53 | +2.00 | −1.65 | −2.32 |
| 2 Nov | 0.0917 | 0.0815 | +0.0102 | +0.65 | +1.78 | −1.63 | −2.30 |
| 9 Nov | 0.0880 | 0.0819 | +0.0061 | +0.42 | −1.39 | −1.83 | −2.28 |
| 16 Nov | 0.0842 | 0.0843 | −0.00002 | −0.24 | −2.37 | −2.17 | −2.19 |

The average weekly frequency gap fell from +0.0180 in weeks 1–4 to +0.0061 in weeks 5–8. It was nearly zero in week eight. Pre-store contribution was lower every week. The same users recur across weeks. This pattern alone cannot establish novelty or predict long-term retention.

## Inference and limits

- Count deliveries placed from midnight inclusive to 04:00 exclusive IST. Use one eight-week observation per assigned customer. Conversion means at least one night delivery. Weekly conversion restarts each Monday. Full-period conversion counts distinct buyers once.
- For independent customers, the variance of each mean is the arm sample variance divided by arm size. Add the two variances for the gap. Use large-sample normal intervals (gap ± 1.96 standard errors) and two-sided tests against zero. For relative lift, sum each arm's mean variance divided by its squared mean, take the square root, construct the interval on the log frequency ratio, exponentiate and subtract one.
- AOV divides total gross GMV by total deliveries. Estimate its variance from customer residuals (customer GMV − arm AOV × customer orders) divided by mean orders per user, using the same variance-of-mean rule. This keeps each person's purchases together.
- At 5%, the primary gap excludes zero. Secondary intervals and p-values are exploratory and unadjusted for multiple comparisons. Weekly gaps are descriptive. Shared capacity, spillovers, other promotions or unmeasured assignment differences could affect interpretation. The estimates cover night orders in four cities for eight weeks, excluding potential shifts from daytime and later customer value.

## Validation and reproduction

After M1–M3, run `python -m pip install -r analysis/requirements-experiment.txt` if needed, then `python analysis/experiment.py`. This regenerates the four aggregate CSVs underlying this report. No individual records are exported.

[Independent SQL](../analysis/check_experiment.sql) recomputed arm totals from M1. Checks covered 336,000 user-weeks, 8,968 unique buyers, 29,343 deliveries, ₹13,940,154.26 gross value and M2 margins of −₹631,513.43 and −₹714,893.05. Weekly sums reconciled, ratios were checked against their denominators, and undefined ratios remain blank. Two reruns reproduced all four CSVs byte for byte.

Resampling whole customers within each arm 20,000 times using their order-count histogram (seed 20260928) gave percentile intervals of +0.06747 to +0.12623 orders per user and +10.16% to +19.84% lift. Both closely match the analytic intervals.

[Baseline balance](experiment_balance.csv) · [Group totals](experiment_groups.csv) · [Effects and uncertainty](experiment_effects.csv) · [Weekly comparisons](experiment_weekly.csv)
