"""Build the M3 answer table after clean.py and economics.py."""
import json
import re
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
CLEAN = ROOT / "data/cleaned"
OUT = ROOT / "reports"
SQL = ROOT / "analysis/sql"


def inputs():
    fields = ("order_id customer_id city placed_ist gmv_paise discount_paise "
              "delivery_fee_paise delivered_minutes promised_minutes").split()
    return {
        "deliveries": pd.read_parquet(CLEAN / "deliveries.parquet", columns=fields),
        "refunds": pd.read_parquet(CLEAN / "refunds.parquet",
                                   columns=["original_order_id", "gmv_paise"]),
        "raw_orders": pd.read_csv(RAW / "orders.csv", usecols=["order_id", "created_at", "source_system"]),
        "assignments": pd.read_csv(RAW / "experiment_assignment.csv"),
        "stores": pd.read_csv(RAW / "stores.csv"),
        "rates": pd.read_csv(RAW / "cost_rider_by_hour.csv"),
        "costs": pd.DataFrame([json.loads((RAW / "cost_sheet.json").read_text())]),
    }


def validate(db, tables, results):
    def compare(number, rows):
        actual = results[number]
        expected = pd.DataFrame(rows, columns=actual.columns)
        pd.testing.assert_frame_equal(actual, expected, check_dtype=False,
                                      rtol=0, atol=1e-6, obj=f"Q{number}")
        assert actual.notna().all().all(), number

    all_orders = tables["deliveries"]
    assert all_orders.order_id.is_unique and len(all_orders) == 316981
    compare(1, [(len(all_orders),)])
    d = all_orders.loc[all_orders.placed_ist >= pd.Timestamp("2026-09-28")].copy()
    d["band"] = d.placed_ist.dt.hour.lt(4).map({True: "Night", False: "Day"})
    r = tables["refunds"]
    assert r.gmv_paise.lt(0).all() and r.original_order_id.isin(all_orders.order_id).all()
    d["refund"] = d.order_id.map(r.groupby("original_order_id").gmv_paise.sum()).fillna(0).astype(int)
    members = pd.read_sql("SELECT order_id, customer_id, city, band, refund FROM launched", db)
    pd.testing.assert_frame_equal(members.set_index("order_id").sort_index(),
                                  d[members.columns].set_index("order_id").sort_index())
    net = (d.gmv_paise + d.refund).groupby(d.city).sum().sort_values(ascending=False)
    assert len(net) == 4 and abs(results[2].net_gmv.sum() - net.sum()/100) < 1e-6
    compare(2, [(i, city, value/100) for i, (city, value) in enumerate(net.items(), 1)])
    night = d[d.band == "Night"]
    assert len(night) == 29343 and len(d) == 173726
    compare(3, [(len(night), len(d), 100*len(night)/len(d))])
    assert d.delivered_minutes.notna().all()
    d["timely"] = d.delivered_minutes <= d.promised_minutes
    bands = d.groupby("band")
    compare(4, [(b, len(g), g.gmv_paise.mean()/100) for b, g in bands])
    compare(5, [(b, g.timely.sum(), len(g), 100*g.timely.mean()) for b, g in bands])

    # Rebuild v1.1 costs independently in hundredths of a paise.
    hour = d.placed_ist.dt.hour
    rider = 34 + 8*(~hour.between(6, 21)).astype(int) + 16*(hour < 4).astype(int)
    d["variable"] = (22*(d.gmv_paise-d.discount_paise) + 100*d.delivery_fee_paise
                     - 10000*(rider+7))
    fixed = tables["stores"].query("night_enabled").groupby("city").size()*56
    assert fixed.sum() == 896 and fixed.sum()*2300 == 2060800
    m2 = pd.read_csv(OUT / "economics_band.csv").set_index("band")
    by_city = pd.read_csv(OUT / "economics_city_band.csv").query("band == 'Night'").set_index("city")

    def margins(g, nights, reference):
        total = g.variable.sum()/10000 - nights*2300
        adjusted = total + g.refund.sum()*22/10000
        assert reference.orders == len(g)
        assert abs(reference.margin-total) < 1e-6 and abs(reference.adjusted_margin-adjusted) < 1e-6
        assert abs(reference.signed_refund-g.refund.sum()/100) < 1e-6
        return total, total/len(g), adjusted/len(g)

    rows = []
    for b, g in d.groupby("band"):
        n = fixed.sum() if b == "Night" else 0
        rows.append((b, len(g), n, n*2300, *margins(g, n, m2.loc[b])))
    compare(6, rows)
    cities = [(c, len(g), *margins(g, fixed[c], by_city.loc[c]))
              for c, g in d[d.band == "Night"].groupby("city")]
    cities.sort(key=lambda row: row[3])
    compare(7, [(i, *row) for i, row in enumerate(cities, 1)])
    assert cities[0][0] == "Hyderabad" and round(cities[0][3], 2) == -52.14

    counts = night.customer_id.value_counts()
    compare(8, [((counts >= 2).sum(), len(counts), 100*(counts >= 2).mean())])
    compare(9, [(b, -g.refund.sum()/100, g.gmv_paise.sum()/100,
                  -100*g.refund.sum()/g.gmv_paise.sum()) for b, g in bands])
    raw = tables["raw_orders"]
    dup = raw.order_id.duplicated()
    log = pd.read_parquet(CLEAN / "exclusions.parquet")
    assert set(raw.index[dup]+2) == set(log.loc[log.reason == "duplicate", "source_line"])
    assert dup.sum() == 3702
    compare(10, [(dup.sum(),)])
    utc = raw.source_system == "legacy_pos"
    assert utc.equals(raw.created_at.str.endswith("Z")) and utc.sum() == 102224
    compare(11, [(utc.sum(),)])

    users = tables["assignments"].set_index("customer_id", verify_integrity=True)
    assert counts.index.isin(users.index).all()
    users["orders"] = counts.reindex(users.index, fill_value=0)
    assigned = pd.read_sql("SELECT * FROM assigned_counts", db, index_col="customer_id")
    pd.testing.assert_frame_equal(users[assigned.columns].sort_index(), assigned.sort_index())
    free = users.loc[users.experiment_group == "free_delivery", "orders"]
    control = users.loc[users.experiment_group == "control", "orders"]
    assert (len(users), len(free), free.sum(), len(control), control.sum()) == (
        42000, 21098, 15754, 20902, 13589)
    compare(12, [(len(free), free.sum(), free.mean(), len(control), control.sum(),
                  control.mean(), 100*(free.mean()-control.mean())/control.mean())])


def answers(q):
    a, repeat, exp = (q[i].iloc[0] for i in (3, 8, 12))
    worst = q[7].iloc[0]
    largest = q[7].loc[q[7].margin.idxmin()]

    def band(i, template):
        return "<br>".join(f"{row.band} " + template.format(**row._asdict())
                           for row in q[i].itertuples())

    return [
        f"{q[1].deliveries.item():,} deliveries",
        "<br>".join(f"{r.position}. {r.city} ₹{r.net_gmv:,.2f}" for r in q[2].itertuples()),
        f"{a.night_pct:.2f}% ({a.night_orders:,.0f} of {a.deliveries:,.0f})",
        band(4, "₹{aov:,.2f}"),
        band(5, "{on_time_pct:.2f}% ({on_time:,} of {deliveries:,})"),
        band(6, "₹{margin_per_order:.2f} (adjusted ₹{adjusted_per_order:.2f})"),
        f"{worst.city} ₹{worst.margin_per_order:.2f} per order. "
        f"{largest.city} had the largest total loss at ₹{-largest.margin:,.2f}.",
        f"{repeat.repeat_pct:.2f}% ({repeat.repeaters:,.0f} of {repeat.buyers:,.0f})",
        band(9, "{refund_pct:.2f}% (₹{refunded:,.2f} of ₹{gross:,.2f})"),
        f"{q[10].duplicates.item():,} extra rows",
        f"{q[11].utc_rows.item():,} raw rows",
        f"Free delivery {exp.free_frequency:.6f} ({exp.free_orders:,.0f}/{exp.free_users:,.0f})"
        f"<br>Control {exp.control_frequency:.6f} ({exp.control_orders:,.0f}/{exp.control_users:,.0f})"
        f"<br>Relative lift {exp.lift_pct:+.2f}%",
    ]


def publish(sql, results):
    questions = re.findall(r"^\d+\. (.+)$", (RAW / "questions.md").read_text(encoding="utf8"), re.M)
    lines = ["""# Night Owl | 12 business answers

Unless stated otherwise, results cover deliveries placed from 28 September through 22 November 2026.
Night starts at 00:00 IST and ends just before 04:00. Q1 covers 16 weeks. Q10 and Q11 use all raw transactions before exclusions.

| SQL | Question | Answer |
|---|---|---|"""]
    for i, (question, answer) in enumerate(zip(questions, answers(results), strict=True), 1):
        answer = answer.replace("₹-", "−₹")
        lines.append(f"| [Q{i}](#q{i}) | {question} | {answer} |")
    lines.append("""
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

## Setup""")
    records = []
    for i, statement in enumerate(sql):
        if i:
            lines.append(f"\n## Q{i}")
            for j, row in enumerate(results[i].to_dict("records"), 1):
                records.extend((f"Q{i}", j, key, value) for key, value in row.items())
        lines.append("\n```sql\n" + statement.rstrip() + "\n```")
    (OUT / "business_answers.md").write_text("\n".join(lines)+"\n", encoding="utf8")
    pd.DataFrame(records, columns=["question", "row", "metric", "value"]).to_csv(
        OUT / "business_answers.csv", index=False)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to enable validation.")
    files = ["setup.sql"] + [f"q{i:02}.sql" for i in range(1, 13)]
    sql = [(SQL / file).read_text(encoding="utf8") for file in files]
    tables = inputs()
    with sqlite3.connect(":memory:") as db:
        for name, frame in tables.items():
            frame.to_sql(name, db, index=False)
        db.executescript(sql[0])
        results = {i: pd.read_sql(sql[i], db) for i in range(1, 13)}
        validate(db, tables, results)
    publish(sql, results)
    print("All 12 SQL answers matched Pandas and passed M1/M2 checks.")
