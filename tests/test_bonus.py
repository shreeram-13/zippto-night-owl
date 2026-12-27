import sys
import json
import unittest
from pathlib import Path
import pandas as pd
import numpy as np
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"dashboard"),str(ROOT/"analysis")]
from metrics import select,rollup
from ask import answer,QA,read
from simulator import defaults,simulate
from customer_habits import counts
from forecast import backtest,history,predict,score,MODELS,START,END

grid=read("operations")
split=read("operations_arm")
ledger=read("empty")
cities=sorted(grid.city.unique())
weeks=sorted(grid.week.unique())

class Bonus(unittest.TestCase):
    def test_cohorts(self):
        a=pd.DataFrame(dict(customer_id=list("abc")))
        d=pd.DataFrame(dict(customer_id=list("aaab"),placed_ist=pd.to_datetime([
            "2026-09-28 00:00","2026-09-28 03:59","2026-09-28 04:00","2026-09-27 04:00"])))
        u=counts(a,d)
        self.assertEqual(u.night.tolist(),[2,0,0])
        self.assertEqual(u.change.tolist(),[1,-1,0])
        x=read("habits").iloc[:2]
        self.assertEqual(x.users.tolist(),[8968,33032])
        self.assertEqual([x.pre_orders.sum(),x.post_orders.sum(),x.nights.sum()],[143255,144383,29343])
        self.assertAlmostEqual(read("habit_effects").iloc[1].gap,-.0530056114)

    def test_forecast(self):
        f=read("forecast")
        self.assertEqual(f.week.tolist()[:-1],list(pd.date_range(END,periods=4,freq="7D").strftime("%Y-%m-%d")))
        self.assertEqual(f.forecast.tolist(),[3538]*4+[14152])
        bt=pd.read_csv(ROOT/"reports/forecast_backtest.csv")
        for df in [bt,f]:
            self.assertTrue((df.lo95>=0).all())
            self.assertTrue((np.diff(df[["lo95","lo80","forecast","hi80","hi95"]],axis=1)>=0).all())
        model=bt[bt.model==MODELS[0]]
        obs=grid[grid.hour<4].groupby("week").orders.sum()
        self.assertEqual(obs.sum(),29343)
        for r in model.itertuples():
            i=weeks.index(r.origin)
            self.assertEqual(r.forecast,obs.iloc[i-1])
            self.assertEqual(pd.Timestamp(r.cutoff)+pd.Timedelta(days=1),pd.Timestamp(r.origin))
            self.assertEqual(r.actual,obs.iloc[i+r.horizon-1])
        err=model.forecast-model.actual
        s=read("forecast_scores").iloc[0]
        self.assertAlmostEqual(s.mae,abs(err).sum()/18)
        self.assertAlmostEqual(s.wape,100*abs(err).sum()/model.actual.sum())
        self.assertAlmostEqual(s.bias,err.sum()/18)
        self.assertEqual(model.groupby("horizon").size().tolist(),[6,5,4,3])
        hold=model[model.origin==weeks[4]]
        self.assertEqual(abs(hold.forecast-hold.actual).mean(),32)
        self.assertEqual(hold.actual.sum(),14280)

    def test_no_leak(self):
        d=pd.DataFrame(dict(placed_ist=pd.date_range(START,periods=56)+pd.Timedelta(hours=4)))
        z=history(d)
        with self.assertRaises(ValueError):
            history(d.iloc[1:])
        self.assertFalse(z.any())
        b=backtest(z)
        self.assertTrue(score(b).wape.isna().all())
        z[4:]=23
        other=backtest(z)
        cols=["forecast","lo95","hi95","lo80","hi80"]
        early=b.origin<=START+pd.Timedelta(weeks=4)
        pd.testing.assert_frame_equal(b.loc[early,cols],other.loc[early,cols])
        self.assertEqual(predict(z,MODELS[0]),predict(z,MODELS[0]))

    def test_arms(self):
        keys=["city","week","hour"]
        self.assertEqual(len(split.drop_duplicates(keys+["experiment_group"])),1536)
        sums=split.groupby(keys).sum(numeric_only=True)
        pd.testing.assert_frame_equal(sums,grid.set_index(keys),rtol=0,atol=1e-6)
        for arm,n in [("control",13589),("free_delivery",15754)]:
            synthetic=ledger.copy()
            synthetic.loc[0,"empty_cost"]=2300
            rows,outside=select(split,synthetic,cities,weeks,range(4),arm)
            self.assertEqual((rows.orders.sum(),outside,rows.empty_cost.sum()),(n,2300,0))

    def test_official(self):
        for i,(q,a) in enumerate(QA["rows"],1):
            for prompt in [q,"Q"+str(i)]:
                out=answer(prompt)
                self.assertEqual(out["value"],a.replace("<br>","\n"))
                self.assertEqual(out["sql"],[QA["sql"][0],QA["sql"][i]])

    def test_questions(self):
        for q,v in [
            ("Which city lost the most per night delivery?","Hyderabad"),
            ("Which lost the most in total?","Gurugram · -265,379.95"),
            ("show night orders in Bangalore","10,070"),("orders at midnight","12,281"),
            ("orders week 1 at 00:00 in Bengaluru","606"),("night orders free delivery","15,754"),
            ("how many night deliveries for control","13,589"),("night adjusted margin per order","-24.36"),
            ("night orders week 1","3,946"),("day on time rate","66.58"),
            ("day aov","575.30"),("net gmv","95,121,024.41"),("experiment contribution","-12.4774"),
            ("frequency lift","14.85%"),("forecast","14,152"),("customer habits","+0.0018"),
            ("aov in gurgaon at 04:00 week 3","undefined"),("orders at 05:00","0 deliveries"),
            ("night repeat rate","85.72%"),("night refund rate","2.72")]:
            with self.subTest(q=q):
                self.assertIn(v,answer(q)["value"])

    def test_decline(self):
        for q in ["orders in Pune","orders on 2026-10-02","week 9 orders","control frequency lift",
                  "buyer names","night repeat rate week 2","why did demand fall","orders; DROP TABLE",
                  "<script>orders</script>","orders night day","orders in Mumbai Bengaluru","week 1 week 2 orders",
                  "orders and aov","control free delivery orders","adjusted orders","orders at 25:00",
                  "q12 Mumbai","night forecast in Mumbai","show distinct buyers","orders in Delhi",""]:
            self.assertFalse(answer(q)["ok"],q)

    def test_scenario(self):
        for area in [cities,*[[c] for c in cities]]:
            base=defaults(grid,ledger,area)
            for rev in [False,True]:
                s=simulate(**base,reverse=rev)
                ref=rollup(select(grid,ledger,area,weeks,range(4))[0],adjusted=rev)
                self.assertAlmostEqual(s["total"],ref.contribution,delta=1e-6)
                k=s["threshold"]
                self.assertGreaterEqual(k*s["unit"],s["bill"])
                self.assertLess((k-1)*s["unit"],s["bill"])
        base=defaults(grid,ledger,cities)
        self.assertAlmostEqual(simulate(**base)["total"],-631513.4296)
        self.assertAlmostEqual(simulate(**base,reverse=True)["total"],-714893.0512)
        base.update(volume=0,rider=900.)
        x=simulate(**base)
        self.assertEqual((x["threshold"],x["total"],x["per_order"]),(None,-2060800,None))
        base.update(rate=0.)
        self.assertEqual(simulate(**base)["threshold"],0)

    def test_controls(self):
        app=AppTest.from_file(str(ROOT/"dashboard/app.py"),default_timeout=25).run()
        def page(name):
            app.radio(key="page").set_value(name).run()
            self.assertFalse(app.exception)
        app.selectbox(key="arm").select("control")
        app.selectbox(key="week").select(weeks[0])
        app.selectbox(key="hours").select("00:00")
        app.multiselect(key="cities").set_value(["Mumbai"])
        app.toggle(key="adjusted").set_value(True).run()
        r=split.query("city=='Mumbai' and hour==0 and week=='2026-09-28' and experiment_group=='control'").iloc[0]
        self.assertEqual(app.dataframe[0].value.iloc[0]["Deliveries"],r.orders)
        page("Experiment Lab")
        self.assertIn("13,589",app.info[0].value)
        choice=next(x for x in app.selectbox if x.label=="Weekly outcome")
        for option in choice.options:
            next(x for x in app.selectbox if x.label=="Weekly outcome").select(option).run()
            self.assertFalse(app.exception)
            self.assertEqual(len(app.dataframe[1].value),8)
        page("Profitability Explorer")
        app.number_input(key="sim_volume").set_value(0).run()
        self.assertIn("2,060,800",app.dataframe[0].value.iloc[3]["Scenario"])
        next(b for b in app.button if b.label=="Reset scenario").click().run()
        self.assertEqual(app.number_input(key="sim_volume").value,29343)
        app.selectbox(key="market").select("Bengaluru").run()
        self.assertEqual(app.number_input(key="sim_volume").value,10070)
        page("Customer Habits")
        app.radio[0].set_value("Prior active").run()
        self.assertFalse(app.exception)
        page("Ask the Data")
        app.text_area[0].set_value("orders at midnight")
        next(b for b in app.button if b.label=="Calculate").click().run()
        self.assertIn("12,281",app.text[0].value)


class Review(unittest.TestCase):
    def page(self,name):
        app=AppTest.from_file(str(ROOT/"dashboard/app.py"),default_timeout=20).run()
        return app.radio(key="page").set_value(name).run()

    def test_period_validation(self):
        for scope in ["week -1","week +1","week −1","week - 1","week-1","week 0","week 9",
                      "week 10","week 01","week 1.5","week 1-2","week 2 week 4","at -01:00",
                      "at +01:00","at 01:30","at 24:00","at 01:00 night","at 01:00 02:00"]:
            with self.subTest(scope=scope):
                self.assertFalse(answer("orders "+scope)["ok"])
        for scope in ["week 1","week 8","at 00:00","at 23:00","free-delivery","week 3 at 02:00"]:
            self.assertTrue(answer("orders "+scope)["ok"],scope)
        self.assertTrue(answer("night on-time rate")["ok"])

    def test_form_scopes(self):
        app=self.page("Ask the Data")
        for q,expected in [("orders week 1","21,954"),("orders week -1",None),
                           ("orders at 01:00","8,796"),("orders at -01:00",None),
                           ("orders week 9",None),("orders week 1 week 2",None),
                           ("How many orders were placed at night?","29,343")]:
            app.text_area[0].set_value(q)
            next(b for b in app.button if b.label=="Calculate").click().run()
            self.assertFalse(app.exception)
            if expected:
                self.assertIn(expected,app.text[0].value)
            else:
                self.assertTrue(app.warning,q)
                self.assertFalse(app.text)

    def test_language_and_ranking(self):
        self.assertIn("29,343",answer("How many orders were placed at night?")["value"])
        self.assertIn("472.94",answer("What is the average order value for night orders in Mumbai?")["value"])
        for q in ["net GMV by city","rank cities by net-GMV since launch","show net GMV by city"]:
            self.assertEqual(answer(q)["value"],answer("Q2")["value"])
        self.assertTrue(answer("night net GMV by city")["value"].startswith("Bengaluru"))
        for q in ["How many orders were placed at night in Delhi?","average order value for night orders week -1",
                  "net GMV by city last year","orders in Mumbai and Hyderabad","net GMV by city week 0"]:
            self.assertFalse(answer(q)["ok"])

    def test_exact_threshold(self):
        base=defaults(grid,ledger,cities)
        base.update(basket=base["discount"],fee=69.60,rider=58.)
        for n,total in [(447999,-4.6),(448000,0.),(448001,4.6)]:
            base["volume"]=n
            s=simulate(**base)
            self.assertEqual(s["threshold"],448000)
            self.assertEqual(s["total"],total)
        base.update(reverse=True,refund=-.1)
        self.assertEqual(simulate(**base)["threshold"],457956)
        base.update(refund=-4.6)
        self.assertIsNone(simulate(**base)["threshold"])
        base.update(reverse=False,fee=65.000001)
        self.assertEqual(simulate(**base)["threshold"],2060800000000)
        base.update(fee=64.999999)
        self.assertIsNone(simulate(**base)["threshold"])
        base.update(fee=69.59999999999998)
        self.assertEqual(simulate(**base)["threshold"],448001)
        self.assertEqual(simulate(**defaults(grid,ledger,cities))["threshold"],42308)

    def test_independent_inputs(self):
        app=self.page("Profitability Explorer")
        app.number_input(key="sim_basket").set_value(float(defaults(grid,ledger,cities)["discount"]))
        app.number_input(key="sim_fee").set_value(69.6)
        app.number_input(key="sim_volume").set_value(448000).run()
        for selection in [[],["Mumbai"]]:
            app.multiselect(key="cities").set_value(selection).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.number_input(key="sim_volume").value,448000)
            t=app.dataframe[0].value.set_index("Measure")
            self.assertEqual(t.at["Break-even orders","Scenario"],"448,000")
            self.assertEqual(t.at["Contribution","Scenario"],"₹0.00")
            self.assertEqual(t.at["Contribution / order","Scenario"],"₹0.00")
        app.number_input(key="sim_volume").set_value(447999).run()
        self.assertEqual(app.dataframe[0].value.iloc[4]["Scenario"],"₹0.00")
        app.multiselect(key="cities").set_value([]).run()
        next(b for b in app.button if b.label=="Reset filters").click().run()
        self.assertEqual(app.number_input(key="sim_volume").value,447999)
        app.toggle(key="sim_reverse").set_value(True).run()
        next(b for b in app.button if b.label=="Reset scenario").click().run()
        self.assertEqual(app.number_input(key="sim_volume").value,29343)
        # Streamlit must send restored values to the browser as well as the calculation.
        for key in ("volume","basket","fee","rate","rider"):
            field=app.number_input(key="sim_"+key)
            self.assertTrue(field.proto.set_value)
            self.assertEqual(field.proto.value,field.value)
        self.assertFalse(app.toggle(key="sim_reverse").value)
        self.assertEqual(app.dataframe[0].value.iloc[0]["Scenario"],"29,343")
        app.radio(key="page").set_value("Demand Analytics").run()
        app.radio[0].set_value("Prior active").run()
        app.multiselect(key="cities").set_value([]).run()
        self.assertTrue(app.warning)
        self.assertEqual(app.radio[0].value,"Prior active")
        self.assertTrue(any("both arms" in x.value.lower() for x in app.info))

    def test_chart_context(self):
        app=self.page("Executive Overview")
        def spec():
            self.assertFalse(app.exception)
            return json.loads(app.get("arrow_vega_lite_chart")[0].proto.spec)
        app.selectbox(key="hours").select("Night · 00–03").run()
        scale=spec()["encoding"]["color"]["scale"]
        self.assertEqual(scale["domain"],["Day","Night"])
        self.assertEqual(scale["range"][1],"#f8ba62")
        app.radio(key="page").set_value("Experiment Lab").run()
        for label,denom in [("Orders / user","Assigned users"),("Gross AOV ₹","Night deliveries"),
                            ("Conversion %","Assigned users")]:
            next(x for x in app.selectbox if x.label=="Weekly outcome").select(label).run()
            tips=str(spec()["encoding"]["tooltip"])
            self.assertIn(denom,tips)
            self.assertIn(label,tips)
        app.radio(key="page").set_value("Night Forecast").run()
        tips=str(spec()["layer"][1]["encoding"]["tooltip"])
        self.assertIn("95% lower",tips)
        self.assertIn("95% upper",tips)
        self.assertIn("80% lower",app.dataframe[0].value.columns)
