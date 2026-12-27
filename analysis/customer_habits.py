"""Customer-level day orders before and after launch, with paired changes."""
import sqlite3
from pathlib import Path
import pandas as pd
from statistics import NormalDist
from economics import CLEAN, RAW, ROOT, OUT, START, END, period

def counts(a,d):
    assert a.customer_id.is_unique and d.customer_id.isin(a.customer_id).all()
    after, night = period(d.placed_ist)
    before = d.placed_ist.between(START-pd.Timedelta(weeks=8),START,inclusive="left")
    events = pd.DataFrame(dict(pre=before & ~night, post=after & ~night, night=after & night))
    users = events.groupby(d.customer_id).sum().reindex(a.customer_id,fill_value=0)
    users["change"] = users.post-users.pre
    users["cohort"] = users.night.gt(0).map({True:"Night buyers",False:"No night purchases"})
    return users

def main():
    a = pd.read_csv(RAW/"experiment_assignment.csv",usecols=["customer_id"])
    d = pd.read_parquet(CLEAN/"deliveries.parquet",columns=["customer_id","placed_ist"])
    u = counts(a,d)
    assert len(u)==42000 and u.night.gt(0).sum()==8968
    assert (u.pre.sum(),u.post.sum(),u.night.sum())==(143255,144383,29343)
    rows, effects = [], []
    for sample,frame in [("All",u),("Prior active",u[u.pre>0])]:
        groups = list(frame.groupby("cohort",sort=True))
        for name,g in groups:
            row = dict(sample=sample,cohort=name,users=len(g),nights=g.night.sum(),change=g.change.mean())
            for col in ["pre","post"]:
                x=g[col]
                for key,value in dict(orders=x.sum(),mean=x.mean(),median=x.median(),
                                      active=x.gt(0).sum(),pct=100*x.gt(0).mean()).items():
                    row[col+"_"+key]=value
            rows.append(row)
        for metric in ["post","change"]:
            x,y=[g[metric] for _,g in groups]
            gap=x.mean()-y.mean()
            radius=NormalDist().inv_cdf(.975)*(x.var()/len(x)+y.var()/len(y))**.5
            effects.append(dict(sample=sample,metric=metric,gap=gap,low=gap-radius,high=gap+radius))
    summary=pd.DataFrame(rows)
    with sqlite3.connect(":memory:") as db:
        a.to_sql("assignments",db,index=False)
        d.to_sql("deliveries",db,index=False)
        db.execute("CREATE INDEX buyer ON deliveries(customer_id)")
        check=pd.read_sql(Path(__file__).with_name("check_habits.sql").read_text(),db)
    pd.testing.assert_frame_equal(summary[check.columns],check,atol=1e-10,rtol=0)
    for name,table in [("habits",summary),("habit_effects",pd.DataFrame(effects))]:
        print(table.round(5).to_string(index=False))
        for folder in [OUT,ROOT/"dashboard/data"]:
            table.to_csv(folder/(name+".csv"),index=False)

if __name__=="__main__":
    main()
