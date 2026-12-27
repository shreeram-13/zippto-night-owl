from pathlib import Path
import altair as alt
import pandas as pd
import streamlit as st
from ask import answer
from simulator import defaults, simulate

def habits(read,table):
    st.subheader("Do night buyers also buy more during the day?")
    st.caption("Fixed cohorts · all cities · both arms · day 04:00–23:59 IST · 3 Aug–27 Sep vs 28 Sep–22 Nov 2026")
    sample=st.radio("Assigned customers",["All","Prior active"],horizontal=True,
                    help="Prior active requires a daytime delivery before launch.")
    h=read("habits").query("sample == @sample")
    e=read("habit_effects").query("sample == @sample")
    st.write("Night buyers had at least one delivered night order after launch. Everyone else stays in the comparison, including zero daytime orders.")
    for row in h.itertuples():
        st.markdown(f"**{row.cohort}** · {row.users:,} customers")
        st.write(f"{row.pre_mean:.3f} → {row.post_mean:.3f} daytime deliveries per customer ({row.change:+.3f}). "
                 f"Daytime participation {row.pre_pct:.2f}% → {row.post_pct:.2f}%. Median {row.pre_median:g} → {row.post_median:g}.")
    for title,x in zip(["Post-launch gap","Difference in changes"],e.itertuples()):
        st.write(f"{title} · {x.gap:+.4f} orders per customer · 95% interval {x.low:+.4f} to {x.high:+.4f}")
    st.info("Daytime demand was similar after launch. Both intervals include zero. Night buyers selected themselves at different times, so we cannot infer that nights replaced or created daytime demand.")
    with st.expander("Cohort counts and method"):
        table(h.round(4))
        st.write("Night buyers minus others. Normal intervals use customer variance in levels or each person's paired change. Prior active excludes customers with no pre-launch day orders.")

def forecast(read,table,cards,grid):
    f=read("forecast")
    t=f.iloc[-1]
    st.caption("Network · night deliveries · as of 22 Nov 2026 · no sidebar filters")
    cards(("23 Nov – 20 Dec",f"{t.forecast:,.0f}"),("80% prediction range",f"{t.lo80:,.0f}–{t.hi80:,.0f}"),
          ("95% prediction range",f"{t.lo95:,.0f}–{t.hi95:,.0f}"))
    st.subheader("Weekly deliveries · Monday starts")
    history=grid[grid.hour<4].groupby("week").orders.sum().reset_index()
    history["Series"]="Observed"
    future=f.iloc[:4].rename(columns={"forecast":"orders"}).copy()
    future["Series"]="Forecast"
    df=pd.concat([history,future],ignore_index=True)
    df["Monday"]=pd.to_datetime(df.week).dt.strftime("%d %b")
    base=alt.Chart(df).encode(x=alt.X("Monday:N",sort=None,axis=alt.Axis(labelAngle=-52,title=None)))
    bars=base.mark_bar().encode(y=alt.Y("orders:Q",title="Deliveries"),
        color=alt.Color("Series:N",scale=alt.Scale(domain=["Observed","Forecast"],range=["#54d8bd","#f8ba62"]),
                        legend=alt.Legend(orient="top",title=None)),tooltip=["Monday","Series",
                        alt.Tooltip("orders:Q",title="Night deliveries",format=",.0f")])
    whiskers=base.transform_filter("datum.Series === 'Forecast'").mark_rule(color="white",strokeWidth=3).encode(
        y="lo95:Q",y2="hi95:Q",tooltip=["Monday",alt.Tooltip("lo95:Q",title="95% lower · deliveries",format=",.0f"),
                                       alt.Tooltip("hi95:Q",title="95% upper · deliveries",format=",.0f")])
    st.altair_chart((bars+whiskers).properties(height=280),use_container_width=True)
    st.caption("White lines show approximate 95% prediction ranges. Repeating the last weekday gives 3,538 per week. Only eight weeks of history are available. Fee policy is held constant and unusual holidays are unmodeled.")
    table(f.drop(columns="model").rename(columns={"week":"Week starting","forecast":"Predicted deliveries",
        "lo95":"95% lower","lo80":"80% lower","hi80":"80% upper","hi95":"95% upper"}).round(0))
    st.subheader("Backtest · shorter errors are better")
    st.write("Mean absolute error was 106 deliveries versus 132 for the two-week weekday mean. Only three origins reached four weeks. Overlapping weeks limit confidence in coverage.")
    st.caption("MAE, bias and widths in orders. Positive bias means overprediction. WAPE and coverage in percent. Each forecast uses only earlier weeks.")
    table(read("forecast_scores").round(2))

def ask():
    st.caption("Uses only the scope typed here. Sidebar filters do not apply. Default operations cover all launch weeks, cities, groups and hours.")
    st.write("Try **Which city lost the most per night delivery?** or **Which lost the most in total?** Both refer to nights. Each question stands alone.")
    with st.expander("Supported questions"):
        st.write("Enter Q1 to Q12, night repeat rate, frequency lift, experiment conversion, experiment contribution, customer habits or night forecast.")
        st.write("Combine orders, AOV, net GMV, on time rate, refund rate, contribution or margin per order with one city, week 1–8, night, day or HH:00 IST and control or free delivery. Try ‘rank cities by adjusted night contribution’ or ‘orders in Mumbai week 2 at 00:00 control’.")
    with st.form("question"):
        text=st.text_area("Ask a question about the study",max_chars=350,height=112)
        submit=st.form_submit_button("Calculate")
    if submit:
        out=answer(text)
        if not out["ok"]:
            st.warning(out["value"])
            return
        st.subheader(out["intent"])
        st.caption(out["scope"])
        st.text(out["value"])
        st.write(out["steps"])
        st.caption("Source · "+out["source"])
        if out["sql"]:
            with st.expander("SQL setup and calculation"):
                for sql in out["sql"]:
                    st.code(sql,language="sql")

def simulator(grid,ledger,cities,money,table):
    st.subheader("CFO simulator · eight-week night scenario")
    st.caption("28 Sep – 22 Nov 2026 · independent of sidebar filters and forecast. Fee changes do not predict demand.")
    area=st.selectbox("Scenario market",["Network",*cities],key="market")
    base=defaults(grid,ledger,cities if area=="Network" else [area])
    case=base.copy()
    if st.button("Reset scenario") or st.session_state.get("scenario_area")!=area or "sim_volume" not in st.session_state:
        # Explicit assignments refresh the browser inputs as well as the model.
        st.session_state.scenario_area=area
        for key in ("volume","basket","fee","rate","rider"):
            st.session_state["sim_"+key]=base[key]
        st.session_state.sim_reverse=False
    st.caption(f"{base['nights']} enabled store-nights including empty nights · fixed per delivery at observed mix · discount {money(base['discount'],4)}, packaging ₹7, optional refund effect {money(base['refund'],4)}.")
    cols=st.columns(2)
    for i,(key,label,cap) in enumerate([("volume","Night deliveries",500000),("fee","Average fee collected ₹",500.),
                    ("basket","Average gross basket ₹",10000.),("rider","Rider cost per delivery ₹",1000.),("rate","Cost per store-night ₹",20000.)]):
        low=0 if not i else (float(base["discount"]) if key=="basket" else 0.)
        with cols[i%2]:
            case[key]=st.number_input(label,min_value=low,max_value=cap,key="sim_"+key,
                format="%d" if not i else "%.6f",step=1 if not i else 1.,help=f"Range {low:.2f} to {cap:,}")
    reverse=st.toggle("Apply observed commission reversal to both columns",key="sim_reverse")
    a,b=[simulate(**x,reverse=reverse) for x in (base,case)]
    labels=["Deliveries","Before store / order","Fixed bill","Contribution","Contribution / order",
            "Break-even orders","Orders / store-night","Required / store-night"]
    def fmt(x):
        return ["—" if v is None else money(v) if k in ("unit","bill","total","per_order")
                else f"{v:,}" if k in ("volume","threshold") else f"{v:.3f}" for k,v in x.items()]
    table(pd.DataFrame({"Measure":labels,"Actual":fmt(a),"Scenario":fmt(b)}))
    st.write("22% × (basket − discount) + fee − rider − ₹7 plus optional reversal gives unit contribution. Multiply by orders and subtract the full fixed bill once.")
    if not b["bill"]:
        st.info("Zero fixed bill breaks even at zero orders. A negative unit earns a loss on every additional delivery.")
    elif b["threshold"] is None:
        st.warning("No finite break-even volume. Each order contributes zero or less before fixed costs.")
    else:
        st.info(f"Break-even needs {b['threshold']:,} deliveries, rounding the bill divided by unit contribution up to a whole order.")
    if not b["volume"]:
        st.caption("No deliveries. The fixed bill remains and contribution per delivery is undefined.")
