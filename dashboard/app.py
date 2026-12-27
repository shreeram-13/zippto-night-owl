"""Aggregate-only Night Owl dashboard. Run with streamlit run dashboard/app.py."""
import sys
from pathlib import Path
import altair as alt
import pandas as pd
import streamlit as st
if str(Path(__file__).parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).parent))
from metrics import DATA, HOURS, select, rollup
import bonus

st.set_page_config(page_title="Night Owl · Zippto", page_icon="🌙", layout="wide")
st.html("""<style>
.brand{font-size:1.45rem;font-weight:800;letter-spacing:.07em}
.tag{color:inherit;opacity:.8;letter-spacing:.15em;font-size:.77rem;font-weight:750}
h1{font-size:2.05rem!important;letter-spacing:-.035em;padding:.1rem 0!important}
h3{font-size:1.13rem!important;letter-spacing:-.015em}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(185px,100%),1fr));gap:12px}
.k{background:#182939;border:1px solid #8295a54d;border-radius:13px;padding:15px 17px}
.k b{font-size:clamp(1.32rem,2vw,1.9rem);letter-spacing:-.04em;display:block}
.k small{font-size:.82rem;opacity:.88}
.insight{padding:17px 20px;background:#112e43;color:white;border-radius:13px;line-height:1.55}
.insight b{color:#7de2ca}
@media(max-width:600px){.cards{grid-template-columns:1fr 1fr}.k{padding:10px}.k b{overflow-wrap:anywhere;font-size:1.15rem}}
</style>""")
PAGES = ["Executive Overview", "Demand Analytics", "Profitability Explorer",
         "Experiment Lab", "Data Quality", "Business Recommendations",
         "Customer Habits","Night Forecast","Ask the Data"]


def read(name):
    return pd.read_csv(DATA/f"{name}.csv")


def money(x, digits=2):
    if pd.isna(x):
        return "—"
    amount=f"{abs(x):,.{digits}f}"
    return ("−" if x < 0 and amount.strip("0.") else "")+"₹"+amount


def pct(x):
    return "—" if pd.isna(x) else f"{x+0:.2f}%"


def cards(*items):
    st.html('<div class="cards">'+''.join(
        f'<div class="k"><small>{label}</small><b>{value}</b></div>' for label,value in items)+'</div>')


def insight(heading, body):
    st.html(f'<div class="insight"><b>{heading}</b> &nbsp; {body}</div>')


def table(df):
    st.dataframe(df, hide_index=True, use_container_width=True)


def chart(df, x, y, group=None, line=False):
    df=df.copy()
    df["Scope"]=window+" · "+", ".join(chosen)+" · "+hours+" · "+arm if not line else "Night · 28 Sep–22 Nov 2026 · both arms"
    tips=["Scope:N",x+":N",*([group+":N"] if group else []),alt.Tooltip(y+":Q",format=",.4f" if line else ",.0f")]
    if line:
        denominator="Night deliveries" if y=="Gross AOV ₹" else "Assigned users"
        tips.append(alt.Tooltip("orders:Q" if denominator=="Night deliveries" else "users:Q",
                                title=denominator,format=",d"))
        if y=="Conversion %":
            tips.append(alt.Tooltip("buyers:Q",title="Night buyers",format=",d"))
    base = alt.Chart(df).encode(
        x=alt.X(x+":N", sort=None, axis=alt.Axis(labelAngle=0, labelOverlap=True)),
        y=alt.Y(y+":Q", scale=alt.Scale(zero=True), title=None,
                axis=alt.Axis(format="~s" if not line else "~g",tickCount=5)),
        tooltip=tips)
    if group:
        domain=["control","free_delivery"] if line else ["Day","Night"]
        base = base.encode(color=alt.Color(group+":N",scale=alt.Scale(domain=domain,range=["#54d8bd","#f8ba62"]),
                                            legend=alt.Legend(orient="top",title=None)))
    graph = base.mark_line(point=True,strokeWidth=3) if line else base.mark_bar(
        color="#54d8bd",cornerRadiusEnd=3)
    st.altair_chart(graph.properties(height=235,padding={"left":22,"right":8,"top":5,"bottom":5}),use_container_width=True)


def details(s):
    return pd.DataFrame({"Deliveries":s.orders.astype(int),"Gross AOV":s.aov.map(money),
        "On time":s.on_time_pct.map(pct),"Refund rate":s.refund_pct.map(pct),
        "Contribution":s.contribution.map(money),"Per delivery":s.per_order.map(money)}).reset_index()


def timeline(rows, key, adjusted):
    s = rollup(rows[rows.hour >= 0], key, adjusted) if key == "hour" else rollup(rows,key,adjusted)
    s.index = [f"{h:02}" for h in s.index] if key=="hour" else pd.to_datetime(s.index).strftime("%d %b")
    label = "Hour IST" if key=="hour" else "Week starting"
    s.index.name = label
    return s


grid, ledger = read("operations"), read("empty")
cities = sorted(grid.city.unique())
weeks = sorted(grid.week.unique())
effects = read("experiment_effects").set_index("metric")
lift = effects.loc["frequency"]
gap = effects.loc["variable_per_user","gap"]


def reset():
    st.session_state.update(cities=cities, week="All weeks", hours="All hours", adjusted=False,arm="All")


def independent_panel():
    if page==PAGES[1]:
        st.info("Full eight weeks · All cities · Both arms · 7,687 of 8,968 night buyers ordered at least twice (85.72%). Distinct buyers cannot be added across time periods.")
        bonus.habits(read,table)
    elif page==PAGES[2]:
        with st.expander("CFO simulator · change fee, demand or costs"):
            bonus.simulator(grid,ledger,cities,money,table)


with st.sidebar:
    st.html('<div class="brand">☾ NIGHT OWL</div><div class="tag">ZIPPTO · OPERATIONS</div>')
    page = st.radio("Workspace",PAGES,label_visibility="collapsed",key="page")
    st.divider()
    st.caption("Operational charts and tables only. Assignment also highlights Experiment Lab. Repeat rate, habits and simulator use separate scopes.")
    st.button("Reset filters",on_click=reset,use_container_width=True)
    chosen = st.multiselect("Cities", cities, default=cities, key="cities")
    week = st.selectbox("Week starting Monday", ["All weeks",*weeks], key="week")
    hours = st.selectbox("Placement hour · IST",list(HOURS),key="hours")
    adjusted = st.toggle("Reverse commission on refunds",key="adjusted")
    arm = st.selectbox("Assignment",["All","free_delivery","control"],key="arm",
                       format_func=lambda x:x.replace("_"," ").capitalize())

st.html('<div class="tag">ZIPPTO &nbsp; / &nbsp; NIGHT OPERATIONS &nbsp; / &nbsp; 2026</div>')
st.title(page)
if page in PAGES[:3]:
    dates = weeks if week=="All weeks" else [week]
    window = pd.Timestamp(dates[0]).strftime("%d %b")+" – "+(pd.Timestamp(dates[-1])+pd.Timedelta(days=6)).strftime("%d %b %Y")
    st.caption(f"{window} · {', '.join(chosen) or 'No cities'} · {hours} IST · {arm.replace('_',' ')} · "+
               ("22% refund reversal" if adjusted else "Delivered GMV basis"))
    if not chosen:
        st.warning("Select a city or reset filters to see results for operations.")
        independent_panel()
        st.stop()
    rows, outside = select(grid if arm=="All" else read("operations_arm"),ledger,chosen,dates,HOURS[hours],arm)
    total = rollup(rows,adjusted=adjusted)
    if outside:
        st.warning(f"{money(outside)} in empty-night costs cannot be assigned to these hours or groups.")
    if not total.orders:
        st.info("Zero deliveries in this selection. A dash means there is no denominator.")
    if page == PAGES[0]:
        insight("Keep the ₹25 fee · full study",f"Night service lost ₹631,513.43 (₹21.52 per delivery) versus a ₹97.17 daytime gain per delivery. Free delivery had {lift.lift_pct:.2f}% more orders per assigned user but {money(-gap)} less contribution per user before store costs.")
        st.subheader("Your selection")
        night = rows.loc[rows.hour < 4,"orders"].sum()
        cards(("Deliveries",f"{total.orders:,.0f}"),("Night share",pct(100*night/total.orders if total.orders else None)),
              ("Total contribution",money(total.contribution,0)),("Per delivery",money(total.per_order)))
        if total.orders:
            st.caption(f"After allocated costs this selection {'lost' if total.contribution<0 else 'earned'} {money(abs(total.per_order))} per delivery. Night share uses selected deliveries only.")
        left,right = st.columns([1.5,1])
        with left:
            st.subheader("Delivery mix by week")
            mix = rows.groupby(["week","band"]).orders.sum().reset_index()
            mix.week = pd.to_datetime(mix.week).dt.strftime("%d %b")
            chart(mix.rename(columns={"week":"Week starting","band":"Period","orders":"Deliveries"}),
                  "Week starting","Deliveries","Period")
        with right:
            st.subheader("Contribution per delivery")
            bands = rollup(rows,"band",adjusted)
            for name,b in bands.iterrows():
                st.metric(f"{name} · {int(b.orders):,} deliveries",money(b.per_order))
            st.caption("Night covers midnight to just before 04:00 IST. All other hours are day.")
        st.subheader("City comparison")
        table(details(rollup(rows,"city",adjusted).rename_axis("City")))
    elif page == PAGES[1]:
        cards(("Net GMV",money(total.net_gmv,0)),("Gross AOV",money(total.aov)),
              ("On time",pct(total.on_time_pct)),("Refunded GMV",pct(total.refund_pct)))
        st.caption("On time includes delivery at the promised minute. Refund rate divides refunded value by gross GMV. AOV uses gross value per delivery.")
        for key,title in [("hour","Hourly demand"),("week","Weekly demand")]:
            s = timeline(rows,key,adjusted)
            st.subheader(title)
            chart(details(s),s.index.name,"Deliveries")
            with st.expander(title+" · service and basket metrics"):
                table(details(s))
        independent_panel()
    else:
        cards(("Net revenue",money(total.net_revenue)),("Contribution",money(total.contribution)),
              ("Delivered basis / order",money(total.margin/total.orders if total.orders else None)),
              ("Refund reversal / order",money(total.adjusted_margin/total.orders if total.orders else None)))
        st.caption("Net revenue = 22% × (gross GMV − discounts) + fees. Refund reversal removes 22% of refunded GMV. Fees and fulfillment costs remain unchanged.")
        independent_panel()
        st.subheader("From revenue to contribution")
        components = {"Net revenue":total.net_revenue,"Riders":-total.rider,"Packaging":-total.packaging,
                      "Allocated store":-total.store_cost,"Empty nights":-total.empty_cost,
                      "Delivered basis":total.margin,"Refund reversal":total.refund_effect,
                      "After reversal":total.adjusted_margin}
        table(pd.DataFrame({"Component":components.keys(),"Amount":[money(x) for x in components.values()]}))
        st.caption("Each enabled store incurs ₹2,300 per night, even with zero orders. Hour filters retain the original allocations. Closing an hour earlier may leave the bill unchanged.")
        city = rollup(rows,"city",adjusted)
        for col,title in zip(["contribution","per_order"],["Total contribution","Contribution per delivery"]):
            st.subheader(title+" · lowest first")
            ranking = city.sort_values(col).rename_axis("City")
            table(details(ranking)[["City","Deliveries","Per delivery" if col=="per_order" else "Contribution"]])
        for key in ["week","hour"]:
            s = timeline(rows,key,adjusted)
            st.subheader("By "+s.index.name.lower())
            table(details(s))
        st.caption("Hourly rows exclude empty-night costs because they have no delivery hour.")
    st.caption("Delivered orders only · Original placement time in IST · Refunds linked to original purchases · — means undefined.")
elif page==PAGES[6]:
    bonus.habits(read,table)
elif page==PAGES[7]:
    bonus.forecast(read,table,cards,grid)
elif page==PAGES[8]:
    bonus.ask()
else:
    st.caption(("Full audit · 3 Aug – 22 Nov 2026" if page==PAGES[4] else "Full study · 28 Sep – 22 Nov 2026")+
               " · All cities · Operational filters do not apply")
    from study import show
    if page==PAGES[3] and arm!="All":
        g=read("experiment_groups").set_index("experiment_group").loc[arm]
        st.info(f"Highlighted group · {arm.replace('_',' ')} · {g.orders:,.0f} night deliveries / {g.users:,.0f} assigned = {g.frequency:.4f} per user · {g.conversion_pct:.2f}% conversion · {money(g.variable_per_user)} before store per user. Comparisons retain both groups.")
    show(PAGES.index(page), effects, read, cards, money, chart, table, insight, DATA)
    if page==PAGES[5]:
        report=DATA.parents[1]/"reports/bonus_findings.md"
        if report.exists():
            st.download_button("Download bonus findings · Markdown",report.read_bytes(),file_name=report.name)
