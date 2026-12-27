"""Local release build. Never import this module from the public app."""
import json
import re
from pathlib import Path

import pandas as pd
from economics import ROOT, RAW, CLEAN, OUT, START, MONEY, build

DEST = ROOT / "dashboard/data"


def make_data():
    d, ledger, deliveries, refunds = build()
    for frame in [d, ledger]:
        frame["week"] = START + pd.to_timedelta((frame.date-START).dt.days//7*7, unit="D")
    d["on_time"] = (d.delivered_minutes <= d.promised_minutes).astype(int)
    keys = ["city", "week", "hour"]
    fields = ["orders", "on_time"] + [c for c in MONEY if c != "empty_cost"]
    grid = pd.MultiIndex.from_product([sorted(d.city.unique()), pd.date_range(START, periods=8,
                                        freq="7D"), range(24)], names=keys)
    agg = d.groupby(keys)[fields].sum().reindex(grid, fill_value=0).reset_index()
    arms = ["control", "free_delivery"]
    assignments = pd.read_csv(RAW/"experiment_assignment.csv",usecols=["customer_id","experiment_group"])
    linked = d.merge(assignments,on="customer_id",validate="many_to_one",how="left")
    assert linked.experiment_group.isin(arms).all() and len(assignments)==42000
    dims = keys+["experiment_group"]
    groups = linked.groupby(dims)
    minimum = groups.customer_id.nunique().min()
    print("Minimum customers in a populated cell", minimum)
    assert minimum >= 5
    full = pd.MultiIndex.from_product([*grid.levels,arms],names=dims)
    split = groups[fields].sum().reindex(full,fill_value=0).reset_index()
    assert len(split)==1536 and len(ledger)==896
    pd.testing.assert_frame_equal(split.groupby(keys)[fields].sum(),agg.set_index(keys),
                                  check_dtype=False,atol=1e-6,rtol=0)
    assert split.query("hour < 4").groupby("experiment_group").orders.sum().tolist()==[13589,15754]
    assert ledger.groupby("city").size().eq(224).all()
    empty = ledger.groupby(keys[:2], as_index=False).empty_cost.sum()
    assert len(agg) == 768 and len(empty) == 32 and agg.orders.sum() == 173726
    assert agg.orders.between(1, 1).sum() == 0
    ref = pd.read_csv(OUT/"economics_city_hour.csv").set_index(["city", "hour"])
    cols = [c for c in fields if c != "on_time"]
    pd.testing.assert_frame_equal(agg.groupby(["city","hour"])[cols].sum(), ref[cols],
                                  check_dtype=False, atol=1e-6, rtol=0)
    assert abs(agg.store_cost.sum()+empty.empty_cost.sum()-2060800) < 1e-6
    raw = pd.read_csv(RAW/"orders.csv", usecols=["created_at","is_test"])
    exclusions = pd.read_parquet(CLEAN/"exclusions.parquet")
    dup = exclusions.reason.eq("duplicate")
    audit = dict(raw=len(raw), duplicates=int(dup.sum()), tests=int((~dup).sum()),
                 overlap=int(exclusions.loc[dup, "is_test"].sum()), delivered=len(deliveries),
                 cancelled=len(pd.read_parquet(CLEAN/"cancellations.parquet",columns=["order_id"])),
                 refunds=len(refunds), utc=int(raw.created_at.str.endswith("Z").sum()))
    assert audit["raw"]-audit["duplicates"]-audit["tests"] == sum(
        audit[k] for k in ["delivered","cancelled","refunds"])
    assert audit["tests"]+audit["overlap"] == raw.is_test.sum()
    files = {"operations_arm.csv":split.to_csv(index=False),
             "operations.csv":agg.to_csv(index=False), "empty.csv":empty.to_csv(index=False),
             "audit.json":json.dumps(audit, indent=2)}
    # Numeric experiment summaries with a small set of allowed dimension values.
    for name, count in [("balance",7),("groups",2),("effects",7),("weekly",16)]:
        filename = f"experiment_{name}.csv"
        table = pd.read_csv(OUT/filename)
        assert len(table) == count
        assert set(table.select_dtypes("object")) <= {"metric","experiment_group","week"}
        files[filename] = (OUT/filename).read_text(encoding="utf8")
    report = (OUT/"business_answers.md").read_text(encoding="utf8")
    rows = [line.split("|")[2:4] for line in report.splitlines() if line.startswith("| [Q")]
    sql = re.findall(r"`{3}sql\n(.*?)\n`{3}", report, re.S)
    assert len(rows) == 12 and len(sql) == 13
    files["queries.json"] = json.dumps(dict(rows=rows, sql=sql), ensure_ascii=False)
    for name, body in files.items():
        assert not re.search(r"(?i)\b(?:C\d{6}|O\d{7}|R\d{3}|S[A-Z]{3}\d{2})\b|[A-Z]:[\\/]|/Users/|password|token|secret|api_key",body), name
    DEST.mkdir(exist_ok=True,parents=True)
    for name, body in files.items():
        (DEST/name).write_text(body, encoding="utf8",newline="\n")
    print("Verified", len(files), "assets.", audit)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    make_data()
