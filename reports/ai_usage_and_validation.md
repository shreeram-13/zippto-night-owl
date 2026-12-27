# Zippto Night Owl | AI use and validation

Codex assisted with implementation, analysis, tests and drafting. The project instructions supplied the business definitions and cost rules. The table below distinguishes what Codex produced from the checks it ran. Alternative calculations by the same agent can expose implementation errors. They do not establish independent human review. Participant sign-off remains open.

## What changed the recommendation

The [12 SQL answers](business_answers.md) count **316,981 deliveries** over 16 weeks. From 28 September through 22 November 2026, **29,343 deliveries** fell between midnight inclusive and 04:00 exclusive IST. Two different comparisons inform the [CFO memo](cfo_memo.pdf).

| Decision | Evidence | What remains unknown |
|---|---|---|
| Pause overnight expansion | [Night contribution](economics_band.csv) was **−₹21.52 per delivery** after store costs. | An allocated expense may continue after closure. A matched-market hours test should measure full-day contribution, including orders that shift to daytime. |
| Keep the ₹25 fee while testing a minimum basket offer | Across 42,000 assigned customers, free delivery versus control showed **+14.85%** night orders per user (95% interval +10.09% to +19.83%) but **−₹12.48** contribution per user before store costs (95% interval −₹14.16 to −₹10.80). See [effect estimates](experiment_effects.csv). | Assignment mechanics are undocumented. The eight weeks cannot establish long-term retention or predict rollout profitability. |

The first comparison divides total night contribution by deliveries. The second compares assigned groups, including non-buyers. Adding the two rupee amounts would mix different denominators and cost definitions.

## How Codex assisted and checked the work

| Stage and output | Judgment and supporting check | Remaining assumption or limit |
|---|---|---|
| M1 · [Cleaning](../analysis/clean.py) and [audit](source_audit.md) | Converted UTC timestamps to IST before grouping. Treated unzoned app times as local. Repeated transaction IDs agreed after time and city normalization. [SQLite](../analysis/reconcile.sql) separately rebuilt 335,647 retained rows across 19 fields. | The app clock assumption rests on source patterns and agreement between copies. |
| M2 · [Cost allocation](../analysis/economics.py) and [unit economics](unit_economics.md) | Kept each refund ID distinct from its parent. Summed signed refunds by original delivery and used its placement time. This retains late refunds without counting fulfillment twice. Built 16 stores × 56 nights. All 896 had orders, so a synthetic empty night tested the fixed charge. | The brief leaves commission reversal open. Reversing 22% of refunded value takes margin to −₹24.36 per delivery. This is a sensitivity. |
| M3 · [SQL runner](../analysis/business_answers.py) and [answer data](business_answers.csv) | Checked SQL against Pandas, including delivery membership, fee-group denominators and city ranks. Q10 counts redundant transaction IDs before excluding tests. Q11 counts raw UTC rows. | Both calculations use the same supplied records. Agreement cannot detect missing source transactions. |
| M4 · [Experiment](experiment.md) and [analysis](../analysis/experiment.py) | Started from assignments. Compared 15,754 orders among 21,098 free-delivery users with 13,589 among 20,902 controls. A customer bootstrap with 20,000 draws checked frequency intervals. The [balance checks](experiment_balance.csv) found small observed differences. | Frequency was selected after seeing Q12. Secondary comparisons are exploratory. Balance cannot prove random assignment or rule out spillovers. |
| M5 · [Dashboard](../dashboard/app.py) and [aggregate builder](../analysis/build_dashboard_data.py) | Calculated rates from summed counts and values. AppTest checked reset and fixed experiment scope under filtering. Separate tests verified zero denominators and a city, week and hour slice against source records. | A local package test cannot verify anonymous access on a public host. |
| M6 · [Memo source](cfo_memo.md) and [numerical checker](../analysis/check_cfo_memo.py) | Recomputed city costs and customer-level intervals. Compared the figures with the tables and dashboard aggregates. The [exporter](../analysis/export_cfo_memo.py) checks page size, embedded fonts and text agreement. | The proposed rollout rule still requires owner review and a new experiment. |

## Recorded errors and corrections

These incidents occurred during earlier milestones. The M7 review checked the corrected code and available results without recreating the failures.

| Symptom | Diagnosis and correction | Evidence of recovery |
|---|---|---|
| M1 SQL reconciliation ran slowly. | The query plan showed repeated scans of grouped IDs. Codex materialized the events table once. | The full retained-row comparison passed. |
| M2 comparison stopped at the hour index. | Pandas produced 32-bit hours and SQLite returned 64-bit hours. Codex aligned the key widths and kept the financial formulas unchanged. | All 88 occupied city-hours and both overall bands matched. |
| M5 AppTest could not import the metrics module. | The test runner lacked the app directory on its import path. Codex added that directory explicitly. | Both M7 runs below exercised all six views. |
| M5 chart labels were cut off. | Codex shortened the scale labels and increased padding. | Earlier visual checks on a fresh server showed readable labels at 1280 × 850 and 390 × 844. |

## Verification record

Run commands from the project root with assertions enabled. Follow the [README](../README.md) for dependencies and exact rebuild order. The package-only test uses a fresh directory containing only the dashboard and tests folders. The other checks require the inputs stated below.

| Scope and evidence | Command | Expected | Observed | Limit |
|---|---|---|---|---|
| M7 · [Packaged dashboard tests](../tests/test_dashboard.py) | `python -m unittest discover -s tests -v` | Four passes and one skip | Four passed. Only the direct M1 slice check skipped. | Used installed dependencies. No hosting check. |
| M7 · [Full local suite](../tests/test_dashboard.py) | `python -m unittest discover -s tests -v` | Five passes | Five passed, including the Bengaluru midnight slice. | Requires private inputs and cleaned files. |
| M7 · [Memo arithmetic](../analysis/check_cfo_memo.py) | `python -X utf8 analysis/check_cfo_memo.py` | City totals, margins, assignment counts and both intervals agree | Passed on the accepted files. | Requires local analysis inputs. Does not inspect page layout. |
| Earlier M6 · [PDF export](cfo_memo.pdf) | `python -X utf8 analysis/export_cfo_memo.py` | One A4 page matching the source | Earlier export matched byte for byte. Visual review found no clipping. | Requires PDF tools and licensed fonts. Run in a separate copy to preserve the accepted PDF. |

M7 compared the saved audit, SQL results, economics, experiment estimates and memo. It did not rerun the full build or browser inspection. Streamlit emitted nonblocking test-context and Altair theme warnings. Reproducing a result checks implementation consistency. It cannot validate business judgment, establish random assignment or guarantee future profit.

**Before release**, the owner should review the refund convention, experiment limitations, proposed tests and AI disclosure. Confirm which data may be shared, especially the store-level ledger. Public repository access, anonymous dashboard access, report links and submission remain unverified.


## Release 002 local candidate

Codex implemented the [additional analysis](bonus_findings.md), question matching, simulator, filters, interface, reports and [regression tests](../tests/test_bonus.py). The same agent wrote the cross-checks. The cohort SQL separately checks grouped counts and means. The forecast tests vary later observations and check the earlier results, held-out totals and errors. The assignment builder checks every original cell and requires at least five distinct customers per populated split. The minimum observed was ten. This check alone cannot establish permission or guarantee anonymity.

The first interface regression selected the new cohort radio instead of the navigation menu. A named navigation key corrected the test. The local suite passed all 14 tests, including one private slice. The original memo arithmetic passed again. Earlier M7 counts above refer to the previous edition. The question tool uses predefined calculations and requires no model service. The participant still needs to review data rights, the decision and the uncertainty assumptions before publication.
