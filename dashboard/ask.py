"""Constrained questions. Only complete recognized requests reach aggregate calculations."""
import json
import re
import pandas as pd
from metrics import DATA, HOURS, select, rollup

QA=json.loads((DATA/"queries.json").read_text(encoding="utf8"))
WINDOW="28 Sep – 22 Nov 2026 · IST"
HELP=("Use one metric and one scope per filter. Choose a week from one through eight "
      "and a whole IST hour or day/night. Try 'night orders in Mumbai'. "
      "Personal records, arbitrary dates, subgroup inference and causal claims are unavailable.")

def normalize(s):
    # Split word compounds only. A sign next to a number must survive validation.
    words=re.sub(r"(?<=[a-z])-(?=[a-z])"," ",s.lower().strip().rstrip("?."))
    return re.sub(r"\s+"," ",words).strip()

OFFICIAL={normalize(q):i for i,(q,a) in enumerate(QA["rows"],1)}
OFFICIAL.update({normalize(q.replace("**","")):i for i,(q,a) in enumerate(QA["rows"],1)})
ALIASES=[
    "deliveries after cleaning|how many deliveries across all 16 weeks",
    "rank cities by net gmv|net gmv by city since launch|net gmv by city|rank cities by net gmv since launch",
    "night share|what percentage of orders were at night",
    "compare day and night aov|night vs day basket size",
    "day vs night on time rate|compare night and day punctuality",
    "day vs night margin per order|compare contribution per delivery day vs night",
    "which city lost the most per night delivery|worst night margin per order by city",
    "night repeat rate|how many night buyers came back",
    "compare refund rates|day vs night refund rate",
    "duplicates removed|how many duplicate rows were removed",
    "utc rows|how many timestamps were utc",
    "frequency lift|compare free delivery and control frequency|experiment lift"]
OFFICIAL.update({q:i for i,line in enumerate(ALIASES,1) for q in line.split("|")})

def read(name):
    return pd.read_csv(DATA/(name+".csv"))

def result(intent,scope,value,steps,source,sql=None):
    return dict(ok=True,intent=intent,scope=scope,value=value,steps=steps,source=source,sql=sql)

def answer(text):
    if re.search(r"[-+−–—]\s*\d",text):
        return dict(ok=False,value=HELP)
    q=normalize(text)
    q=re.sub(r"^show (?=net gmv by city\b)","",q)
    if re.fullmatch(r"q\s*(?:[1-9]|1[012])",q):
        q=normalize(QA["rows"][int(q[1:])-1][0])
    if q in OFFICIAL:
        i=OFFICIAL[q]
        title,value=QA["rows"][i-1]
        scope="3 Aug – 22 Nov 2026 · full audit" if i in (1,10,11) else WINDOW
        return result(f"Q{i} · "+title.replace("**",""),scope+" · network · fixed scope",
                      value.replace("<br>","\n"),"See the exact population, inputs and calculation below.",
                      "Business answers · SQLite", [QA["sql"][0],QA["sql"][i]])
    if q in ("forecast","night forecast","how many night orders next four weeks","next four weeks","forecast night orders"):
        x=read("forecast").iloc[-1]
        return result("Forecast · night deliveries","Network · 23 Nov – 20 Dec 2026",
                      f"{x.forecast:,.0f} predicted · approximate 95% range {x.lo95:,.0f}–{x.hi95:,.0f}",
                      "Repeat 3,538 deliveries × 4 weeks. Simulated paths assume stable policy.","forecast.csv")
    if q in ("habits","customer habits","do night buyers order more during the day","daytime habits"):
        x=read("habit_effects").iloc[0]
        a,b=read("habits").iloc[:2].itertuples()
        return result("Day orders per assigned customer · night buyers minus others",WINDOW+" · all assignments",
                      f"Gap {x.gap:+.4f} · 95% interval {x.low:+.4f} to {x.high:+.4f}",
                      f"{a.post_orders}/{a.users} − {b.post_orders}/{b.users}. Observational comparison.",
                      "habits.csv and habit_effects.csv")
    if q in ("experiment contribution","experiment conversion","experiment aov","experiment frequency"):
        metric,unit={"contribution":("variable_per_user","₹ before store / user"),
                     "conversion":("conversion_pct","percentage points"),"aov":("aov","₹ / delivery"),
                     "frequency":("frequency","orders / user")}[q.split()[1]]
        x=read("experiment_effects").set_index("metric").loc[metric]
        return result(q,WINDOW+" · night · full study",f"{x.gap:+.4f} {unit} · 95% interval {x.low:.4f} to {x.high:.4f}",
                      f"Free {x.free_delivery:.5f} − control {x.control:.5f} · all assigned users in both arms",
                      "experiment_effects.csv")
    if q in ("which lost the most in total","which city lost the most in total","largest total night loss"):
        q="rank cities by night contribution"
    if len(q)>160 or re.search(r"[^a-z0-9 :]",q):
        return dict(ok=False,value=HELP)
    q=re.sub(r"\b(orders|deliveries) were placed\b",r"\1",q)
    q=re.sub(r"\b(average order value|aov) for (night|day) (orders|deliveries)\b",r"\1 \2",q)
    grid=read("operations")
    cities=sorted(grid.city.unique())
    weeks=sorted(grid.week.unique())
    aliases={c.lower():c for c in cities}
    aliases.update(bangalore="Bengaluru",gurgaon="Gurugram",bombay="Mumbai")
    def take(pattern):
        nonlocal q
        hits=re.findall(r"\b(?:"+pattern+r")\b",q)
        q=re.sub(r"\b(?:"+pattern+r")\b"," ",q)
        return hits
    rank=take("rank cities by|by city")
    metric=take("margin per order|contribution per delivery|on time rate|refund rate|net gmv|gross gmv|aov|average order value|contribution|total margin|deliveries|orders")
    city=take("|".join(aliases))
    week=take("week [1-8]")
    hour=take("night|day|midnight|(?:[01][0-9]|2[0-3]):00")
    arm=take("free delivery|control")
    adjusted=take("refund adjusted|adjusted")
    take("what is|what was|how many|show|were there|in|for|at|during|the|on|ist|since launch")
    if (q.strip() or len(metric)!=1 or any(len(x)>1 for x in [rank,city,week,hour,arm,adjusted])
        or (rank and city) or (adjusted and metric[0] not in ("margin per order","contribution per delivery","contribution","total margin"))):
        return dict(ok=False,value=HELP)
    group=arm[0].replace(" ","_") if arm else "All"
    if arm:
        grid=read("operations_arm")
    chosen=[aliases[city[0]]] if city else cities
    dates=[weeks[int(week[0][-1])-1]] if week else weeks
    period=hour[0] if hour else "All hours"
    key={"night":"Night · 00–03","day":"Day · 04–23","midnight":"00:00"}.get(period,period)
    rows,extra=select(grid,read("empty"),chosen,dates,HOURS[key],group)
    if rows.empty:
        return dict(ok=False,value=HELP)
    scope=f"{', '.join(chosen)} · {dates[0]} through {(pd.Timestamp(dates[-1])+pd.Timedelta(days=6)).date()} · {key} IST · {group}"
    scope+=" · "+("refund reversal" if adjusted else "delivered basis")
    if extra:
        scope+=f" · ₹{extra:,.2f} unallocated excluded"
    values=[]
    for name,g in (rows.groupby("city") if rank else [("Selection",rows)]):
        x=rollup(g,adjusted=bool(adjusted))
        n=int(x.orders)
        cost=x.rider+x.packaging+x.store_cost+x.empty_cost
        calc=f"₹{x.net_revenue:,.4f} revenue − ₹{cost:,.4f} costs"
        if adjusted:
            calc+=f" + ({x.refund_effect:,.4f} refund effect)"
        m=metric[0]
        if m in ("orders","deliveries"):
            v,u,s=n,"deliveries","Sum delivered counts"
        elif m in ("aov","average order value"):
            v,u,s=x.aov,"₹ / delivery",f"₹{x.gmv:,.2f} gross / {n}"
        elif m=="net gmv":
            v,u,s=x.net_gmv,"₹",f"₹{x.gmv:,.2f} + ({x.signed_refund:,.2f} signed refunds)"
        elif m=="gross gmv":
            v,u,s=x.gmv,"₹","Sum delivered basket values"
        elif m=="on time rate":
            v,u,s=x.on_time_pct,"%",f"100 × {int(x.on_time)} on time / {n}"
        elif m=="refund rate":
            v,u,s=x.refund_pct,"%",f"100 × {-x.signed_refund:.2f} refunded / {x.gmv:.2f} gross"
        elif " per " in m:
            v,u,s=x.per_order,"₹ / delivery",f"({calc}) / {n}"
        else:
            v,u,s=x.contribution,"₹",calc
        label="undefined · zero denominator" if pd.isna(v) else (f"{n:,} deliveries" if u=="deliveries" else f"{v:,.2f} {u}")
        values.append((float("inf") if pd.isna(v) else v,f"{name} · {label}",name+" · "+s))
    descending=bool(rank and m=="net gmv")
    values.sort(reverse=descending)
    order=" · highest first" if descending else " · lowest first"
    return result(m+(order if rank else ""),scope,"\n".join(v[1] for v in values),
                  "\n".join(v[2] for v in values),("operations_arm" if arm else "operations")+".csv and empty.csv")
