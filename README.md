# Zippto Night Owl

[Final report](reports/final_report.md) | [Bonus findings](reports/bonus_findings.md)

Explore late-night delivery economics across four cities for 28 September–22 November 2026. The interactive dashboard compares order volume, service, refunds, contribution and the free-delivery experiment. All times are IST.

## Run the dashboard

From the project root in a Python 3.13 environment, run

```shell
python -m pip install -r dashboard/requirements.txt
python -m streamlit run dashboard/app.py
```

Open the local URL printed by Streamlit. No credentials or private source files are required. Keep the repository structure for the theme and downloadable bonus report. Keep its data directory alongside the Python files. The root requirements are for analysis. For deployment use the dashboard requirements. Hosting and public access have not been verified.

Open the sidebar using the upper-left arrow on a narrow screen. Select a section or use arrow keys while the section selector has focus. The first three sections share city, week, hour, assignment and refund controls. Use **Reset filters** to restore all cities, dates, hours and the supplied cost-sheet formula. Tables can scroll horizontally.

- **Executive Overview** compares day and night. Night includes 00:00 through 03:59 IST. Night share uses the current selection as denominator.
- **Demand Analytics** includes hourly and weekly detail tables. Repeat buying is fixed to the full eight weeks because buyers can recur across weeks.
- **Profitability Explorer** ranks cities by total and per-delivery contribution. Select a city, then a Monday, then an hour. The refund option reverses 22% of linked refunds. Fixed costs keep their original allocations. An empty night has no specific delivery hour.
- **Experiment Lab** retains every assigned customer, including non-buyers. Weekly gaps compare free delivery with control. Individual outcomes are never exported.
- **Data Quality** covers all 16 weeks. Expand a question to read the answer and executed SQL. SQL column names describe the schema and contain no individual ID values.
- **Business Recommendations** distinguishes fee evidence from decisions about opening hours. Download the bonus report here.
- **Customer Habits** compares daytime activity in two eight-week periods. **Night Forecast** predicts four network weeks. **Ask the Data** accepts supported questions in plain language. These pages ignore sidebar filters. Experiment Lab highlights an assignment while retaining full-study comparisons. The simulator in Profitability Explorer uses independent city and refund controls.

## Rebuild locally with the supplied v1.1 inputs

Only analysts rebuilding the outputs need all nine source files in data/raw/. Preserve the supplied files unchanged. Run these commands from the root in order.

```shell
python -m pip install -r analysis/requirements-experiment.txt
python analysis/clean.py
python analysis/economics.py
python analysis/business_answers.py
python analysis/experiment.py
python analysis/build_dashboard_data.py
python analysis/customer_habits.py
python analysis/forecast.py
```

The [builder](analysis/build_dashboard_data.py) reuses the M2 order calculations. It saves 768 additive city-week-hour rows and 32 city-week empty-cost rows, audit counts, M3 question text with SQL and four M4 summary files. The assignment split adds 1,536 rows, preserving existing cost allocations. Both groups reconcile to each original cell. The two bonus scripts export four additional dashboard summaries. The app sums numerators and denominators before dividing. A dash indicates a zero denominator. The builder checks the release against city-hour economics and screens for individual identifiers and local paths. Narrative conclusions and audit explanations are reviewed for v1.1. Recheck them before changing the dataset.

## Validate

Install the dashboard dependencies and run

```shell
python -m unittest discover -s tests -v
```

The tests cover nine views, all seven weekly outcomes, combined filters, original SQL and answers, cohorts, forecast cutoffs, natural language queries and break-even. Only the direct M1 slice check skips without private data. Run from the repository root with the reports present.

For the final browser check, the clean copy ran with

```shell
python -m streamlit run dashboard/app.py --server.address 127.0.0.1 --server.port 8597 --server.headless true --browser.gatherUsageStats false
```

Local preview required no login. Checked keyboard navigation and overview layouts at 1280 × 850 and 390 × 844. Tested with Python 3.13.5, Streamlit 1.45.1, Pandas 2.2.3 and Altair 5.5.0. Streamlit can emit an Altair theme deprecation warning during tests. The charts rendered successfully.

## CFO memo

Open the [one-page PDF](reports/cfo_memo.pdf) or edit its [Markdown source](reports/cfo_memo.md). The exporter supports this memo's layout, including its two tables. Keep each paragraph on one line with a blank line between blocks. Preserve the spacing between the two masthead labels.

From the project root, install the PDF tools locally, separate from the Streamlit environment. The numerical checker also requires Pandas, PyArrow and the local M1–M5 outputs described above. Export alone needs only the Markdown, fonts and PDF tools.

```shell
python -m pip install --target .deps/memo reportlab==4.4.3 pymupdf==1.26.4
python -X utf8 analysis/check_cfo_memo.py
python -X utf8 analysis/export_cfo_memo.py
```

Use Arial regular and bold with rupee and minus glyphs. The exporter defaults to the Windows Fonts directory on the C drive. For another location set MEMO_FONTS to a directory containing licensed arial.ttf and arialbd.ttf. The exporter checks character coverage, embedded fonts, page size, margins and extracted text. Inspect .deps/cfo_preview.png after changes, especially table spacing. The scripts require Python assertions enabled. The numerical checks target this v1.1 release.

## Analysis references

[AI usage, analytical decisions and validation evidence](reports/ai_usage_and_validation.md)

[Cleaning and validation](reports/source_audit.md) · [Unit economics](reports/unit_economics.md) · [12 SQL answers](reports/business_answers.md) · [Experiment](reports/experiment.md)
