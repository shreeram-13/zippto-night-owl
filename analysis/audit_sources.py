"""Read-only regression checks for the v1.1 source audit. Run without -O."""
import hashlib
import json
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
LAUNCH = pd.Timestamp("2026-09-28")


def fingerprints():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(RAW.iterdir()) if p.is_file()}


def audit():
    before = fingerprints()
    frames = {}
    for path in sorted(RAW.glob("*.csv")):
        df = pd.read_csv(path, low_memory=False, keep_default_na=False, na_values=[""])
        frames[path.stem] = df
        print(path.name, df.shape)
        print(pd.DataFrame({"type": df.dtypes, "missing": df.isna().sum(),
                            "distinct": df.nunique()}))
        assert len(df) == sum(1 for _ in path.open(encoding="utf-8")) - 1
    for name in ("README.md", "questions.md"):
        lines = (RAW / name).read_text(encoding="utf-8").splitlines()
        print(name, len(lines), "lines", lines[0])
    costs = json.loads((RAW / "cost_sheet.json").read_text(encoding="utf-8"))
    print(costs)
    assert costs["gross_margin_on_goods"] == .22
    assert costs["packaging_cost_per_order"] == 7
    assert costs["night_store_cost_per_store_per_night_inr"] == 2300

    def dimension(name, key, size):
        table = frames[name]
        assert len(table) == size and not table.isna().any().any()
        return table.set_index(key, verify_integrity=True)

    stores = dimension("stores", "store_id", 28)
    riders = dimension("riders", "rider_id", 240)
    users = dimension("customers", "customer_id", 42000)
    groups = dimension("experiment_assignment", "customer_id", 42000)
    hours = dimension("cost_rider_by_hour", "hour", 24)
    assert hours.sort_index().rider_cost_per_order.tolist() == [58]*4 + [42]*2 + [34]*16 + [42]*2
    assert set(groups.index) == set(users.index)
    assert pd.to_datetime(groups.assigned_at).eq(LAUNCH).all()
    assert groups.experiment_group.value_counts().to_dict() == {"free_delivery": 21098, "control": 20902}
    signup = pd.to_datetime(users.signup_date)
    print("Signups", signup.min(), signup.max())

    raw = frames["orders"]
    assert len(raw) == 340249 and raw.duplicated().sum() == 1133
    assert not raw.drop(columns=["promo_code", "delivered_minutes"]).isna().any().any()
    assert raw.delivered_minutes.isna().equals(raw.status.ne("DELIVERED"))
    assert raw.promo_code.notna().equals(raw.discount.gt(0))
    assert raw.gmv.lt(0).equals(raw.status.eq("REFUNDED")) and raw.gmv.ne(0).all()
    over = raw.discount.gt(raw.gmv.clip(lower=0))
    assert over.sum() == 171 and raw.is_test[over].all()
    city = raw.store_id.map(stores.city)
    print(pd.crosstab(raw.city, city))
    assert city.notna().all() and city.eq(raw.rider_id.map(riders.city)).all()
    assert city.groupby(raw.city).nunique().eq(1).all()
    print("City corrections", city.ne(raw.city).sum())
    assert raw.customer_id.eq("C_TEST_QA").equals(raw.is_test)
    assert (~raw.customer_id.isin(users.index)).equals(raw.is_test)
    assert city.eq(raw.customer_id.map(users.city)).equals(~raw.is_test)
    utc = raw.created_at.str.endswith("Z")
    assert utc.equals(raw.source_system.eq("legacy_pos")) and utc.sum() == 102224
    assert raw.source_system[~utc].eq("app").all()
    local = pd.to_datetime(raw.created_at[~utc], format="%Y-%m-%d %H:%M:%S")
    converted = pd.to_datetime(raw.created_at[utc], utc=True).dt.tz_convert("Asia/Kolkata")
    ist = pd.concat([local, converted.dt.tz_localize(None)]).reindex(raw.index)
    assert ist.notna().all()
    assert ist[~raw.is_test].ge(raw.customer_id.map(signup)[~raw.is_test]).all()
    print("UTC dates changed", converted.dt.date.ne(converted.dt.tz_convert("UTC").dt.date).sum())
    print("Raw", pd.crosstab(raw.status, raw.is_test))
    x = raw.assign(city=city, created_at=ist).drop(columns="source_system")
    # Compare every normalized business field before accepting ID deduplication.
    unique = x.drop_duplicates()
    assert unique.order_id.is_unique and len(unique) == 336547
    print("Unique", pd.crosstab(unique.status, unique.is_test))
    ledger = unique[~unique.is_test].set_index("order_id")
    print(ledger.groupby("status").created_at.agg(["size", "min", "max"]))
    assert ledger.status.value_counts().to_dict() == dict(DELIVERED=316981, CANCELLED=8661, REFUNDED=10005)
    sales = ledger[ledger.status.eq("DELIVERED")]
    refunds = ledger[ledger.status.eq("REFUNDED")].copy()
    assert refunds.index.str.endswith("-R").all()
    refunds.index = refunds.index.str.removesuffix("-R")
    original = sales.loc[refunds.index]
    for key in ["customer_id", "store_id", "rider_id", "city"]:
        assert original[key].equals(refunds[key])
    assert refunds.created_at.sub(original.created_at).eq(pd.Timedelta(hours=6)).all()
    assert refunds.gmv.abs().le(original.gmv).all()
    assert refunds[["discount", "delivery_fee"]].eq(0).all().all()
    print("Full refunds", refunds.gmv.abs().eq(original.gmv).sum(),
          "date changes", refunds.created_at.dt.date.ne(original.created_at.dt.date).sum(),
          "cross launch", (refunds.created_at.ge(LAUNCH) & original.created_at.lt(LAUNCH)).sum(),
          "after week 16", refunds.created_at.ge(LAUNCH + pd.Timedelta(weeks=8)).sum())
    night = sales[sales.created_at.dt.hour.lt(4)]
    enabled = stores.index[stores.night_enabled]
    dates = pd.date_range(LAUNCH, periods=56)
    grid = pd.MultiIndex.from_product([enabled, dates])
    counts = night.groupby(["store_id", night.created_at.dt.normalize()]).size()
    assert counts.index.difference(grid).empty and len(grid) == 896
    print("Empty store-nights", counts.reindex(grid, fill_value=0).eq(0).sum())
    print(pd.crosstab(night.customer_id.map(groups.experiment_group), night.delivery_fee))
    assert before == fingerprints()
    print("Checks passed. Source hashes unchanged.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run Python without optimization so assertions execute.")
    audit()
