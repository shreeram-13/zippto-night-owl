"""Views with a fixed population and reporting period."""
import json
import pandas as pd
import streamlit as st

LABELS = ["Orders / user","Conversion %","Gross AOV ₹","Before store ₹ / user",
          "Before store adjusted ₹ / user","Allocated ₹ / user","Allocated adjusted ₹ / user"]


def show(index, effects, read, cards, money, chart, table, insight, data):
    if index == 3:
        groups = read("experiment_groups").set_index("experiment_group")
        lift = effects.loc["frequency"]
        cards(("Free delivery users",f"{groups.at['free_delivery','users']:,}"),
              ("Control users",f"{groups.at['control','users']:,}"),
              ("Frequency lift",f"+{lift.lift_pct:.2f}%"),
              ("Before store / user",money(effects.at["variable_per_user","gap"])))
        insight("95% lift interval",f"+{lift.lift_low_pct:.2f}% to +{lift.lift_high_pct:.2f}%. The frequency gap narrowed by week eight. Contribution before store costs was lower every week.")
        st.subheader("Free delivery minus control")
        st.caption("All assigned users, including non-buyers. Conversion gaps are percentage points. Adjusted values reverse commission on refunds.")
        e = effects
        table(pd.DataFrame({"Outcome":LABELS,"Free":e.free_delivery.round(4),"Control":e.control.round(4),
              "Gap":e.gap.round(4),"95% interval":[f"{a:.4f} to {b:.4f}" for a,b in zip(e.low,e.high)],
              "Two-sided p":e.p_two_sided.map(lambda x:f"{x:.3g}")}))
        st.caption("Orders per user was chosen after seeing the result. Intervals use customer-level variation, including the AOV ratio. Secondary tests are exploratory. Store allocations reflect shared expenses.")
        st.subheader("Eight-week comparison")
        weekly = read("experiment_weekly")
        choice = st.selectbox("Weekly outcome",LABELS)
        field = e.index[LABELS.index(choice)]
        weekly["Monday"] = pd.to_datetime(weekly.week).dt.strftime("%d %b")
        pairs = weekly.pivot(index="week",columns="experiment_group",values=field)
        chart(weekly.rename(columns={field:choice,"experiment_group":"Group"}),"Monday",choice,"Group",True)
        pairs["Free − control"] = pairs.free_delivery-pairs.control
        table(pairs.reset_index().round(5))
        st.caption("Weekly AOV divides gross GMV by night deliveries. Conversion divides night buyers by all assigned users in that arm. Other per-user measures also include non-buyers. Weekly buyers can recur. The pattern alone cannot establish novelty.")
        st.subheader("Assignment checks")
        st.write("The assumed 50/50 split gave an exact two-sided p-value of 0.341. Every night fee matched assignment. The assignment mechanism is undocumented. Small baseline differences cannot prove randomisation.")
        st.caption("Pre-launch activity covers 3 Aug – 27 Sep. City shares are fractions. SMD divides the gap by the pooled standard deviation.")
        table(read("experiment_balance").round(5))
    elif index == 4:
        a = json.loads((data/"audit.json").read_text())
        kept = a["raw"]-a["duplicates"]-a["tests"]
        cards(*[(k,f"{v:,}") for k,v in [("Raw rows",a["raw"]),("Duplicate copies",a["duplicates"]),
                                       ("Unique tests",a["tests"]),("Retained",kept)]])
        st.subheader("What stayed in the ledger")
        st.write(f"{a['delivered']:,} deliveries + {a['cancelled']:,} cancellations + {a['refunds']:,} negative refunds = {kept:,} records. Only delivered orders count toward demand.")
        st.markdown(f"""
- **Test overlap.** Of 917 test rows, {a['overlap']} were already removed as duplicate copies. Repeated IDs agreed after normalising city and time.
- **Time and city.** Converted {a['utc']:,} UTC timestamps to IST before grouping. This changed 10,423 dates. Unzoned app times were treated as IST. The store directory resolved 102,359 city spelling differences.
- **Refunds.** Each negative row links to its original delivery. Net GMV adds signed refunds once. Purchases keep their placement hour and incur fulfillment costs only once.
- **Missing data.** Empty promo codes coincided with zero discounts. Missing delivery times occurred only on cancellations and refunds.
""")
        st.subheader("12 business questions · SQLite")
        q = json.loads((data/"queries.json").read_text(encoding="utf8"))
        with st.expander("Shared SQL setup and input definitions"):
            st.write("The local M3 runner loads deliveries and refunds from cleaned Parquet. Raw inputs supply raw_orders, assignments, stores, rates and costs. Run setup once before individual queries.")
            st.code(q["sql"][0],language="sql")
        for i,(question,answer) in enumerate(q["rows"],1):
            with st.expander(f"Q{i} · "+question.replace("**","")):
                st.markdown(answer.replace("<br>","  \n"))
                st.code(q["sql"][i],language="sql")
    else:
        insight("Keep the ₹25 delivery fee", "The extra orders did not replace the fee income lost over eight weeks.")
        st.subheader("01   Separate the fee decision from opening hours")
        st.write("Night service lost ₹631,513.43 across 29,343 deliveries, or ₹21.52 each. Each order generated ₹48.71 before the ₹70.23 average store allocation. All four cities lost money at night.")
        st.subheader("02   Test a minimum basket threshold")
        st.write("Free delivery had 14.85% more orders per assigned user, but contribution before store costs was ₹12.48 lower per user. With commission reversal it was ₹12.73 lower. Compare a threshold offer with the ₹25 fee in a new randomised test. Track contribution per assigned customer, including daytime sales.")
        st.subheader("03   Review city economics before expansion")
        st.write("Bengaluru was closest to break-even at −₹1.77 per night delivery. Hyderabad lost the most per delivery at ₹52.14. Gurugram lost the most in total at ₹265,379.95. Check which costs would actually disappear before shortening hours.")
        st.info("The experiment compared fees at open stores. There was no closed-store comparison. Long-term retention, shifts from daytime and savings from shorter hours remain unknown.")
