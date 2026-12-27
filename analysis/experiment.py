"""Run from the project root after M1–M3. Only aggregates leave memory."""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from economics import RAW, OUT, START, build

ARM = "experiment_group"
ID = "customer_id"
FREE, CONTROL = "free_delivery", "control"
MARGINS = ["variable", "adjusted_variable", "margin", "adjusted_margin"]
SUMS = ["orders", "gmv", "delivery_fee", "store_cost", *MARGINS, "fee_exceptions"]
METRICS = ["frequency", "conversion_pct", "aov", *[m+"_per_user" for m in MARGINS]]
WEEKS = pd.date_range(START, periods=8, freq="W-MON")


def divide(a, b):
    return a/b if b else np.nan


def assignment_checks(deliveries):
    a = pd.read_csv(RAW / "experiment_assignment.csv", parse_dates=["assigned_at"])
    c = pd.read_csv(RAW / "customers.csv", parse_dates=["signup_date"])
    users = a.merge(c, how="outer", validate="one_to_one", on=ID).set_index(ID)
    assert len(users) == len(a) == len(c) == 42000 and not users.index.hasnans
    assert not users.isna().any().any() and users.assigned_at.eq(START).all()
    assert users.signup_date.le(START).all() and deliveries.customer_id.isin(users.index).all()
    sizes = users[ARM].value_counts()
    assert sizes.to_dict() == {FREE: 21098, CONTROL: 20902}
    p = stats.binomtest(sizes[FREE], len(users), .5).pvalue
    pre = deliveries[deliveries.placed_ist.between("2026-08-03", START, inclusive="left")]
    history = pre.groupby(ID).gmv_paise
    baseline = pd.get_dummies(users.city, prefix="share", dtype=float)
    baseline["tenure_days"] = (START-users.signup_date).dt.days
    baseline["pre_orders"] = history.size().reindex(users.index, fill_value=0)
    baseline["pre_gmv"] = history.sum().reindex(users.index, fill_value=0)/100
    t, c = (baseline[users[ARM] == arm] for arm in (FREE, CONTROL))
    gap = t.mean()-c.mean()
    sd = np.sqrt((t.var()+c.var())/2)
    balance = pd.DataFrame({FREE: t.mean(), CONTROL: c.mean(), "gap": gap,
                            "smd": gap/sd.replace(0, np.nan)})
    print("Exact split p", p)
    print(balance.to_string())
    return users[[ARM]], balance.rename_axis("metric")


def make_panel(users, data):
    d = data[data.band == "Night"].copy()
    d["week"] = START + pd.to_timedelta((d.date-START).dt.days//7*7, unit="D")
    d["variable"] = d.margin + d.store_cost
    d["adjusted_variable"] = d.adjusted_margin + d.store_cost
    expected = d.customer_id.map(users[ARM]).map({FREE: 0, CONTROL: 25})
    assert expected.notna().all()
    d["fee_exceptions"] = d.delivery_fee.ne(expected).astype(int)
    weekly = d.groupby([ID, "week"])[SUMS].sum()
    grid = pd.MultiIndex.from_product([users.index, WEEKS], names=[ID, "week"])
    panel = weekly.reindex(grid, fill_value=0).join(users, on=ID)
    assert panel.index.is_unique and len(panel) == 336000
    assert panel.groupby(level="week").size().eq(42000).all()
    full = users.join(panel.groupby(level=ID)[SUMS].sum())
    assert full.orders.eq(0).sum() == 33032 and full.orders.sum() == len(d) == 29343
    assert full.loc[full.orders == 0, SUMS].eq(0).all().all()
    return full, panel


def summarize(g):
    s = g[SUMS].sum().to_dict()
    for field in ["orders", "fee_exceptions"]:
        s[field] = int(s[field])
    s.update(users=len(g), buyers=int(g.orders.gt(0).sum()))
    s["frequency"] = divide(s["orders"], len(g))
    s["conversion_pct"] = 100*divide(s["buyers"], len(g))
    s["aov"] = divide(s["gmv"], s["orders"])
    for m in MARGINS:
        s[m+"_per_user"] = divide(s[m], len(g))
    return s


def summary(frame):
    return pd.DataFrame.from_dict({arm: summarize(g) for arm, g in frame.groupby(ARM)},
                                  orient="index").rename_axis(ARM)


def weekly_table(panel):
    rows = []
    for week, frame in panel.groupby(level="week"):
        table = summary(frame)
        for arm in [FREE, CONTROL]:
            row = table.loc[arm].to_dict()
            for metric in METRICS:
                row["gap_"+metric] = table.at[FREE, metric]-table.at[CONTROL, metric]
            rows.append({"week": week, ARM: arm, **row})
    weekly = pd.DataFrame(rows)
    for col in ["orders", "buyers", "users", "fee_exceptions"]:
        weekly[col] = weekly[col].astype(int)
    return weekly


def variance(g, metric, estimate):
    # AOV is a ratio of totals. Each customer's residual keeps their orders together.
    if metric == "aov":
        if not g.orders.sum():
            return np.nan
        values = (g.gmv-estimate*g.orders)/g.orders.mean()
    elif metric == "conversion_pct":
        values = 100*g.orders.gt(0)
    elif metric == "frequency":
        values = g.orders
    else:
        values = g[metric.removesuffix("_per_user")]
    return values.var(ddof=1)/len(g)


def inference(full, groups):
    rows = []
    for metric in METRICS:
        t, c = (groups.at[arm, metric] for arm in (FREE, CONTROL))
        vt, vc = (variance(full[full[ARM] == arm], metric, groups.at[arm, metric])
                  for arm in (FREE, CONTROL))
        gap = t-c
        se = np.sqrt(vt+vc)
        z = stats.norm.ppf(.975)
        p = 2*stats.norm.sf(abs(divide(gap, se)))
        row = dict(metric=metric, free_delivery=t, control=c, gap=gap, se=se,
                   low=gap-z*se, high=gap+z*se, p_two_sided=p,
                   lift_pct=100*divide(gap, c) if c > 0 else np.nan)
        if metric == "frequency" and t > 0 and c > 0:
            width = z*np.sqrt(vt/t**2 + vc/c**2)
            row["lift_low_pct"], row["lift_high_pct"] = 100*((t/c)*np.exp([-width, width])-1)
        rows.append(row)
    return pd.DataFrame(rows).set_index("metric")


def bootstrap(full, effects):
    # Resampling the histogram of counts is equivalent to resampling customers.
    rng = np.random.default_rng(20260928)
    means = []
    for arm in [FREE, CONTROL]:
        orders = full.loc[full[ARM] == arm, "orders"]
        hist = np.bincount(orders)
        draws = rng.multinomial(len(orders), hist/len(orders), size=20000)
        means.append(draws @ np.arange(len(hist))/len(orders))
    for values, cols, tolerance in [
        (means[0]-means[1], ["low", "high"], .003),
        (100*(means[0]/means[1]-1), ["lift_low_pct", "lift_high_pct"], .5)
    ]:
        bounds = np.quantile(values, [.025, .975])
        print("Bootstrap", cols, bounds)
        np.testing.assert_allclose(bounds, effects.loc["frequency", cols], atol=tolerance, rtol=0)


def validate(users, deliveries, refunds, groups, weekly, effects):
    with sqlite3.connect(":memory:") as db:
        cols = "order_id customer_id store_id placed_ist gmv_paise discount_paise delivery_fee_paise"
        deliveries[cols.split()].to_sql("deliveries", db, index=False)
        refunds[["original_order_id", "gmv_paise"]].to_sql("refunds", db, index=False)
        users.to_sql("assignments", db)
        query = Path(__file__).with_name("check_experiment.sql").read_text()
        check = pd.read_sql(query, db, index_col=ARM)
    pd.testing.assert_frame_equal(groups[check.columns], check, atol=1e-6, rtol=0)
    pd.testing.assert_frame_equal(weekly.groupby(ARM)[SUMS].sum(), groups[SUMS],
                                  atol=1e-6, rtol=0)
    assert weekly.users.eq(weekly[ARM].map(groups.users)).all()
    for frame in [weekly, groups]:
        for metric, num, den, scale in [("frequency","orders","users",1),
                                         ("conversion_pct","buyers","users",100),
                                         ("aov","gmv","orders",1),
                                         *[(m+"_per_user",m,"users",1) for m in MARGINS]]:
            np.testing.assert_allclose(frame[metric], scale*frame[num]/frame[den], rtol=1e-12)
    total = groups.sum()
    assert total.users == 42000 and total.buyers == 8968
    assert groups.orders.to_dict() == {FREE:15754, CONTROL:13589}
    assert [round(total[k], 2) for k in ["gmv","store_cost","margin","adjusted_margin"]] == [
        13940154.26, 2060800, -631513.43, -714893.05]
    m2 = pd.read_csv(OUT / "economics_band.csv", index_col="band").loc["Night"]
    cols = ["orders","gmv","store_cost","margin","adjusted_margin"]
    np.testing.assert_allclose(total[cols], m2[cols], atol=1e-6, rtol=0)
    m3 = pd.read_csv(OUT / "business_answers.csv").query("question == 'Q12'").set_index("metric")
    assert abs(effects.at["frequency","lift_pct"]-float(m3.at["lift_pct","value"])) < 1e-10


def main():
    data, ledger, deliveries, refunds = build()
    assert ledger.empty_cost.sum() == 0
    users, balance = assignment_checks(deliveries)
    full, panel = make_panel(users, data)
    empty = full[full.orders == 0].head(2)
    assert np.isnan(summarize(empty)["aov"]) and summarize(empty)["frequency"] == 0
    assert np.isnan(summarize(empty.iloc[:0])["conversion_pct"])
    groups = summary(full)
    weekly = weekly_table(panel)
    effects = inference(full, groups)
    validate(users, deliveries, refunds, groups, weekly, effects)
    bootstrap(full, effects)
    for label, frame in [("groups",groups), ("weekly",weekly), ("balance",balance), ("effects",effects)]:
        frame.to_csv(OUT / f"experiment_{label}.csv", index=label != "weekly")
    print(groups.to_string(), effects.to_string(), sep="\n")
    print(weekly[["week", ARM, "buyers", "orders", *METRICS[:4], "margin_per_user",
                  "gap_frequency", "gap_variable_per_user"]].to_string(index=False))
    print("SQL, panel, ratios, zero denominators, bootstrap and M2/M3 checks passed.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O for validation.")
    main()
