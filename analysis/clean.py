"""Build and verify M1 from the nine v1.1 sources. Run python analysis/clean.py."""
import csv
import sqlite3
import tempfile
from pathlib import Path

import pandas as pd

from audit_sources import RAW, LAUNCH, audit, fingerprints

OUTPUT = RAW.parent / "cleaned"
PARTS = {"DELIVERED": "deliveries", "REFUNDED": "refunds", "CANCELLED": "cancellations"}


def clean():
    df = pd.read_csv(RAW / "orders.csv", low_memory=False, keep_default_na=False,
                     na_values=[""])
    df["source_line"] = df.index + 2
    df["raw_city"] = df.city
    stores = pd.read_csv(RAW / "stores.csv").set_index("store_id")
    df["city"] = df.store_id.map(stores.city)
    utc = df.created_at.str.endswith("Z")
    local = pd.to_datetime(df.created_at[~utc], format="%Y-%m-%d %H:%M:%S")
    converted = pd.to_datetime(df.created_at[utc], utc=True).dt.tz_convert("Asia/Kolkata")
    df["event_ist"] = pd.concat([local, converted.dt.tz_localize(None)])

    # audit() has checked that repeated IDs agree on every business field.
    duplicate = df.order_id.duplicated()
    excluded = df.loc[duplicate | df.is_test, ["source_line", "order_id", "is_test"]].copy()
    excluded["reason"] = duplicate.loc[excluded.index].map({True: "duplicate", False: "test"})
    excluded["first_source_line"] = df.groupby("order_id").source_line.transform("min")
    df = df.loc[~duplicate & ~df.is_test].copy()
    for field in ["gmv", "discount", "delivery_fee"]:
        scaled = df.pop(field) * 100
        assert (scaled - scaled.round()).abs().max() < 1e-6
        df[field + "_paise"] = scaled.round().astype("int64")

    refund = df.status.eq("REFUNDED")
    df["original_order_id"] = df.order_id
    df.loc[refund, "original_order_id"] = df.loc[refund, "order_id"].str.removesuffix("-R")
    placements = df.loc[~refund].set_index("order_id").event_ist
    df["placed_ist"] = df.original_order_id.map(placements)
    assert df.placed_ist.notna().all()
    df["hour_ist"] = df.placed_ist.dt.hour
    df["is_night"] = df.hour_ist.lt(4)
    df["since_launch"] = df.placed_ist.ge(LAUNCH)
    return df, excluded


def verify(folder):
    # Read back the actual files. Compare sorted rows, so offsetting mistakes cannot cancel.
    actual = pd.concat([pd.read_parquet(folder / f"{name}.parquet")
                        for name in PARTS.values()]).sort_values("order_id", ignore_index=True)
    excluded = pd.read_parquet(folder / "exclusions.parquet")
    assert excluded.reason.value_counts().to_dict() == {"duplicate": 3702, "test": 900}
    lines = pd.concat([actual.source_line, excluded.source_line])
    assert sorted(lines) == list(range(2, 340251))
    for col in ["event_ist", "placed_ist"]:
        actual[col] = actual[col].dt.strftime("%Y-%m-%d %H:%M:%S")
    actual["promo_code"] = actual.promo_code.fillna("")
    db = sqlite3.connect(":memory:")
    try:
        for name, filename in [("raw", "orders"), ("stores", "stores")]:
            with (RAW / f"{filename}.csv").open(encoding="utf-8", newline="") as src:
                reader = csv.reader(src)
                fields = next(reader)
                assert all(field.isidentifier() for field in fields)
                db.execute(f"CREATE TABLE {name} ({','.join(fields)})")
                db.executemany(f"INSERT INTO {name} VALUES ({','.join('?' for _ in fields)})", reader)
        sql = Path(__file__).with_name("reconcile.sql").read_text(encoding="utf-8")
        offset = 0
        for expected in pd.read_sql_query(sql, db, chunksize=20000):
            batch = actual.iloc[offset:offset + len(expected)][expected.columns]
            pd.testing.assert_frame_equal(batch.reset_index(drop=True), expected,
                                          check_dtype=False, check_exact=True)
            offset += len(expected)
        assert offset == len(actual) == 335647
        print("SQL matched", offset, "transactions across", len(expected.columns), "fields.")
    finally:
        db.close()


def main():
    if not __debug__:
        raise RuntimeError("Run without Python optimization to enable validation.")
    before = fingerprints()
    audit()
    OUTPUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUTPUT) as temp:
        folder = Path(temp)
        df, excluded = clean()
        for status, name in PARTS.items():
            rows = df[df.status.eq(status)]
            rows.to_parquet(folder / f"{name}.parquet", index=False)
            print(name, len(rows))
        excluded.to_parquet(folder / "exclusions.parquet", index=False)
        del df, rows, excluded
        verify(folder)
        assert fingerprints() == before
        for path in folder.glob("*.parquet"):
            path.replace(OUTPUT / path.name)
    print("Verified files saved in", OUTPUT)


if __name__ == "__main__":
    main()
