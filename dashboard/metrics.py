"""Pure aggregate calculations used by Streamlit and tests."""
from pathlib import Path
import pandas as pd

DATA = Path(__file__).parent / "data"
HOURS = {"All hours":list(range(24)), "Night · 00–03":list(range(4)),
         "Day · 04–23":list(range(4,24)), **{f"{h:02}:00":[h] for h in range(24)}}


def select(grid, ledger, cities, weeks, hours, arm="All"):
    if arm != "All":
        grid = grid[grid.experiment_group.eq(arm)]
    rows = grid[grid.city.isin(cities) & grid.week.isin(weeks) & grid.hour.isin(hours)].copy()
    extra = ledger[ledger.city.isin(cities) & ledger.week.isin(weeks) & ledger.empty_cost.gt(0)].copy()
    outside = extra.empty_cost.sum()
    rows["empty_cost"] = 0.
    if arm=="All" and set(range(4)).issubset(hours) and len(extra):
        # A separate row avoids attributing a night without orders to an invented hour.
        extra["hour"] = -1
        extra["margin"] = extra["adjusted_margin"] = -extra.empty_cost
        rows = pd.concat([rows, extra], ignore_index=True).fillna(0)
        outside = 0
    rows["band"] = rows.hour.lt(4).map({True:"Night",False:"Day"})
    return rows, outside


def rollup(rows, key=None, adjusted=False):
    if key:
        s = rows.groupby(key).sum(numeric_only=True)
    else:
        s = rows.sum(numeric_only=True).to_frame().T
    orders = s.orders.where(s.orders.gt(0))
    s["net_gmv"] = s.gmv+s.signed_refund
    s["aov"] = s.gmv/orders
    s["on_time_pct"] = 100*s.on_time/orders
    s["refund_pct"] = -100*s.signed_refund/s.gmv.where(s.gmv.gt(0))
    s["contribution"] = s.adjusted_margin if adjusted else s.margin
    s["per_order"] = s.contribution/orders
    return s if key else s.iloc[0]
