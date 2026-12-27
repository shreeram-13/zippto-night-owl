"""Verify M6 against the release tables and independently calculated M1 customer outcomes."""
from pathlib import Path
from math import exp, sqrt, isclose
from statistics import NormalDist
import pandas as pd

root = Path(__file__).resolve().parents[1]
reports = root/"reports"
memo = (reports/"cfo_memo.md").read_text(encoding="utf8")
raw = root/"data/raw"
clean = root/"data/cleaned"


def check(a,b):
    assert isclose(a,b,abs_tol=1e-6,rel_tol=0), (a,b)


def currency(x):
    return ("−" if x<0 else "")+f"₹{abs(x):,.2f}"


d = pd.read_parquet(clean/"deliveries.parquet")
refunds = pd.read_parquet(clean/"refunds.parquet")
orders = d[(d.placed_ist >= "2026-09-28") & (d.placed_ist.dt.hour < 4)].copy()
dates = pd.date_range("2026-09-28","2026-11-22")
assert set(orders.placed_ist.dt.normalize()) == set(dates) and len(dates)==56
assert "28 September–22 November 2026" in memo and "Midnight to 04:00 IST" in memo
stores = pd.read_csv(raw/"stores.csv").query("night_enabled")
assert len(stores)==16 and stores.city.nunique()==4
assert orders.store_id.isin(stores.store_id).all()
# Use hundredths of a paise, with the v1.1 night rider and packaging rates.
orders["earn"] = (22*(orders.gmv_paise-orders.discount_paise)
                  +100*orders.delivery_fee_paise - 10000*(58+7))
cities = pd.read_csv(reports/"economics_city_band.csv").query("band=='Night'").set_index("city")
band = pd.read_csv(reports/"economics_band.csv",index_col="band").loc["Night"]
dashboard = pd.read_csv(root/"dashboard/data/operations.csv").query("hour < 4")
for city,r in [*cities.iterrows(), ("All cities", band)]:
    group = orders if city=="All cities" else orders[orders.city==city]
    enabled = stores if city=="All cities" else stores[stores.city==city]
    bill = len(enabled)*len(dates)*2300
    profit = group.earn.sum()/10000 - bill
    check(bill,r.store_cost+r.empty_cost)
    check(profit,r.margin)
    check(profit,r.net_revenue-r.rider-r.packaging-bill)
    check(len(group),r.orders)
    block = dashboard if city=="All cities" else dashboard[dashboard.city==city]
    check(block.orders.sum(),r.orders)
    check(block.margin.sum(),profit)
    assert f"| {city} | {len(group):,} | {currency(profit/len(group))} | {currency(profit)} |" in memo

assert cities.margin.idxmin()=="Gurugram"
assert (cities.margin/cities.orders).idxmin()=="Hyderabad"
assert (cities.margin/cities.orders).idxmax()=="Bengaluru"
credit = refunds.loc[refunds.original_order_id.isin(orders.order_id),"gmv_paise"].sum()/100
check(credit,band.signed_refund)
check(band.margin+.22*credit,band.adjusted_margin)
for token in [f"{band.orders:,.0f}", currency((band.margin+bill)/band.orders),
              f"₹{bill:,}", f"{bill//2300} store-nights",currency(bill/band.orders),
              "22%", currency(band.adjusted_margin/band.orders)]:
    assert token in memo, token

groups = pd.read_csv(reports/"experiment_groups.csv",index_col="experiment_group")
effects = pd.read_csv(reports/"experiment_effects.csv",index_col="metric")
assign = pd.read_csv(raw/"experiment_assignment.csv").set_index("customer_id",verify_integrity=True)
assert len(assign)==42000 and "42,000" in memo
user = assign.join(orders.groupby("customer_id").earn.agg(["size","sum"])).fillna(0)
user["sum"] /= 10000
means, variances = [], []
for arm, fee in [("free_delivery",0),("control",25)]:
    g = groups.loc[arm]
    u = user.loc[user.experiment_group==arm,["size","sum"]]
    check(len(u),g.users)
    check(u["size"].sum(),g.orders)
    check(u["sum"].sum(),g.variable)
    check(g.delivery_fee/g.orders,fee)
    means.append((g.orders/g.users,g.variable/g.users))
    variances.append(u.var().to_numpy()/len(u))

z = NormalDist().inv_cdf(.975)
(t,mt),(c,mc) = means
vt,vc = variances
w = z*sqrt(vt[0]/t**2+vc[0]/c**2)
lift = [100*(t/c*exp(x)-1) for x in [0,-w,w]]
delta = z*sqrt(vt[1]+vc[1])
gap = [mt-mc+x for x in [0,-delta,delta]]
for row,fields,values,fmt in [
    ("frequency",["lift_pct","lift_low_pct","lift_high_pct"],lift,lambda x:f"{x:+.2f}%"),
    ("variable_per_user",["gap","low","high"],gap,currency)]:
    for key,value in zip(fields,values):
        check(effects.at[row,key],value)
    a,b,c = map(fmt,values)
    assert f"| {a} | {b} to {c} |" in memo
q = (reports/"business_answers.md").read_text(encoding="utf8")
for token in ["−₹21.52","−₹24.36","−₹52.14","₹265,379.95","+14.85%"]:
    assert token in q and token in memo
assert f"₹{fee}" in memo
assert "95% confidence interval" in memo
print("PASS: period, city and network totals, store costs, refund scenario, assigned users, effects and both confidence intervals.")
