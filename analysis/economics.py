"""Run after clean.py. All monetary results are INR, rounded only for presentation."""
import json
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
CLEAN = ROOT / "data/cleaned"
OUT = ROOT / "reports"
START = pd.Timestamp("2026-09-28")
END = START + pd.Timedelta(weeks=8)
KEY = ["city", "store_id", "date"]
MONEY = ["gmv", "discount", "delivery_fee", "signed_refund", "net_revenue",
         "rider", "packaging", "store_cost", "empty_cost", "margin",
         "refund_effect", "adjusted_margin"]


def period(times):
    active = (times >= START) & (times < END)
    return active, times.dt.hour < 4


def allocate(night, grid, cost):
    counts = night.groupby(KEY).size().rename("orders")
    ledger = grid.join(counts, on=KEY, how="left").fillna({"orders": 0})
    ledger["orders"] = ledger.orders.astype(int)
    assert ledger.orders.sum() == len(night)
    ledger["empty_cost"] = (ledger.orders == 0) * cost
    shares = cost / ledger.orders.where(ledger.orders > 0)
    ledger["share"] = shares.fillna(0)
    assert ((ledger.orders * ledger.share + ledger.empty_cost - cost).abs() < 1e-8).all()
    return ledger


def totals(rows, groups, ledger=None):
    result = rows.groupby(groups)[["orders", *MONEY]].sum()
    if ledger is not None:
        # No hour can be inferred for an empty night.
        extra = ledger.assign(band="Night").groupby(groups).empty_cost.sum()
        result = result.reindex(result.index.union(extra.index), fill_value=0)
        result["empty_cost"] = extra.reindex(result.index, fill_value=0)
        for col in ["margin", "adjusted_margin"]:
            result[col] -= result.empty_cost
    for name in ["margin", "adjusted_margin"]:
        result[name + "_per_order"] = result[name] / result.orders.where(result.orders > 0)
    return result.sort_index()


def edge_checks():
    timestamps = pd.Series(pd.to_datetime(["2026-09-27 23:59:59", "2026-09-28 00:00:00",
                                          "2026-09-28 03:59:59", "2026-09-28 04:00:00",
                                          "2026-11-23 00:00:00"]))
    active, night = period(timestamps)
    assert active.tolist() == [False, True, True, True, False]
    assert night.tolist() == [False, True, True, False, True]
    grid = pd.DataFrame({"city": ["A", "B"], "store_id": ["x", "y"], "date": [START]*2})
    sample = grid.iloc[[0, 0]].copy()
    ledger = allocate(sample, grid, 2300)
    assert ledger.share.tolist() == [1150, 0]
    sample[MONEY] = 0
    sample = sample.assign(band="Night", orders=1, margin=-1150, adjusted_margin=-1150,
                           store_cost=1150)
    result = totals(sample, ["city", "band"], ledger)
    assert result.margin.sum() == -4600 and result.empty_cost.sum() == 2300
    assert pd.isna(result.loc[("B", "Night"), "margin_per_order"])
    assert totals(sample, ["band"], ledger).margin_per_order.item() == -2300


def build():
    deliveries = pd.read_parquet(CLEAN / "deliveries.parquet")
    refunds = pd.read_parquet(CLEAN / "refunds.parquet")
    stores = pd.read_csv(RAW / "stores.csv")
    rates = pd.read_csv(RAW / "cost_rider_by_hour.csv").set_index("hour", verify_integrity=True)
    costs = json.loads((RAW / "cost_sheet.json").read_text(encoding="utf8"))
    assert len(deliveries) == 316981 and deliveries.order_id.is_unique
    assert len(refunds) == 10005 and refunds.gmv_paise.lt(0).all()
    assert refunds.original_order_id.isin(deliveries.order_id).all()
    active, night = period(deliveries.placed_ist)
    assert (active == deliveries.since_launch).all() and (night == deliveries.is_night).all()
    d = deliveries.loc[active].copy()
    d["date"] = d.placed_ist.dt.normalize()
    d["hour"] = d.placed_ist.dt.hour.astype("int64")
    d["band"] = d.hour.lt(4).map({True: "Night", False: "Day"})
    d["orders"] = 1
    for col in ["gmv", "discount", "delivery_fee"]:
        d[col] = d[col + "_paise"] / 100
    signed = refunds.groupby("original_order_id").gmv_paise.sum()
    d["signed_refund"] = d.order_id.map(signed).fillna(0) / 100
    rate = costs["gross_margin_on_goods"]
    d["net_revenue"] = rate * (d.gmv - d.discount) + d.delivery_fee
    d["refund_effect"] = rate * d.signed_refund
    d["rider"] = d.hour.map(rates.rider_cost_per_order)
    d["packaging"] = costs["packaging_cost_per_order"]
    enabled = stores.loc[stores.night_enabled, ["city", "store_id"]]
    dates = pd.DataFrame({"date": pd.date_range(START, END, inclusive="left")})
    grid = enabled.merge(dates, how="cross")
    assert len(enabled) == 16 and len(grid) == 896 and not grid.duplicated(KEY).any()
    ledger = allocate(d[d.band == "Night"], grid, costs["night_store_cost_per_store_per_night_inr"])
    d = d.join(ledger.set_index(KEY).share, on=KEY, validate="many_to_one")
    d["store_cost"] = d.share.where(d.band == "Night", 0)
    d["empty_cost"] = 0.
    d["margin"] = d.net_revenue - d.rider - d.packaging - d.store_cost
    d["adjusted_margin"] = d.margin + d.refund_effect
    assert not d[MONEY].isna().any().any()
    assert abs(d.store_cost.sum() + ledger.empty_cost.sum() - 2060800) < 1e-6
    return d, ledger, deliveries, refunds


def validate(deliveries, refunds, hourly, city, bands):
    # Independent aggregation from M1 fields, using integer paise and fixed v1.1 rates.
    with sqlite3.connect(":memory:") as db:
        cols = ["order_id", "store_id", "city", "placed_ist", "gmv_paise",
                "discount_paise", "delivery_fee_paise"]
        deliveries[cols].to_sql("orders", db, index=False)
        refunds[["original_order_id", "gmv_paise"]].to_sql("refunds", db, index=False)
        sql = Path(__file__).with_name("check_economics.sql").read_text(encoding="utf8")
        check = pd.read_sql_query(sql, db)
    check["band"] = check.hour.lt(4).map({True: "Night", False: "Day"})
    for result in [hourly, city, bands]:
        expected = check.groupby(result.index.names)[["orders", *MONEY]].sum()
        if "hour" not in result.index.names:
            # Fixed cost still applies when the SQL delivery stream has no rows.
            expected = expected.reindex(result.index.union(expected.index), fill_value=0)
            fixed = 2300 * 56 * (4 if "city" in result.index.names else 16)
            empty = fixed - expected.loc[expected.index.get_level_values("band") == "Night", "store_cost"]
            expected.loc[empty.index, "empty_cost"] = empty.round(6)
            for col in ["margin", "adjusted_margin"]:
                expected[col] -= expected.empty_cost
        pd.testing.assert_frame_equal(result[expected.columns], expected, check_dtype=False,
                                      check_exact=False, atol=0.000001, rtol=0)
    # Four enabled stores per city incur the full cost independent of volume.
    nights = city.xs("Night", level="band")
    assert ((nights.store_cost + nights.empty_cost - 4*56*2300).abs() < 1e-6).all()


if __name__ == "__main__":
    edge_checks()
    data, ledger, deliveries, refunds = build()
    hourly = totals(data, ["city", "hour", "band"])
    city = totals(data, ["city", "band"], ledger)
    bands = totals(data, ["band"], ledger)
    validate(deliveries, refunds, hourly, city, bands)
    # Display all hours, including hours with no observed deliveries.
    slots = pd.MultiIndex.from_tuples(
        [(c, h, "Night" if h < 4 else "Day") for c in sorted(data.city.unique()) for h in range(24)],
        names=hourly.index.names)
    hourly = hourly.reindex(slots)
    hourly.loc[hourly.orders.isna(), ["orders", *MONEY]] = 0
    hourly["orders"] = hourly.orders.astype(int)
    for label, frame in [("city_hour", hourly), ("city_band", city), ("band", bands),
                         ("store_nights", ledger.set_index(KEY))]:
        frame.to_csv(OUT / f"economics_{label}.csv", float_format="%.6f")
    print(bands.round(2).to_string())
    print(city.round(2).to_string())
    print("City-hour groups:", len(hourly), "Empty nights:", ledger.orders.eq(0).sum())
    print("Boundary, empty-night and independent SQL checks passed.")

