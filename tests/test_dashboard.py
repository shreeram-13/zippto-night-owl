import json
from pathlib import Path
import sys
import unittest

import pandas as pd
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"dashboard"))
from metrics import DATA, select, rollup

GRID = pd.read_csv(DATA/"operations.csv")
LEDGER = pd.read_csv(DATA/"empty.csv")
CITIES = sorted(GRID.city.unique())
WEEKS = sorted(GRID.week.unique())


class Dashboard(unittest.TestCase):
    def test_release(self):
        self.assertEqual(len(GRID.drop_duplicates(["city","week","hour"])),768)
        self.assertEqual(len(LEDGER),32)
        self.assertEqual(len(list(DATA.iterdir())),13)
        for path in DATA.iterdir():
            self.assertNotRegex(path.read_text(encoding="utf8"),
                r"(?i)\b(?:C\d{6}|O\d{7}|S[A-Z]{3}\d{2}|R\d{3})\b|[A-Z]:[\\/]|/Users/|password|api_key|secret|token")
        self.assertEqual(json.loads((DATA/"audit.json").read_text())["delivered"],316981)
        self.assertEqual(len(json.loads((DATA/"queries.json").read_text())["sql"]),13)

    def test_reference(self):
        rows,_ = select(GRID,LEDGER,CITIES,WEEKS,range(24))
        self.assertEqual(rollup(rows).orders,173726)
        self.assertAlmostEqual(rollup(rows).net_gmv,95121024.41)
        self.assertEqual(rollup(rows[rows.hour==0]).orders,12281)
        bands = rollup(rows,"band")
        self.assertEqual(bands.at["Night","orders"],29343)
        self.assertEqual(bands.per_order.round(2).to_dict(),{"Night":-21.52,"Day":97.17})
        self.assertEqual(bands.on_time.astype(int).to_dict(),{"Day":96136,"Night":23566})
        night = rows[rows.band=="Night"]
        self.assertEqual(round(rollup(night, adjusted=True).per_order,2),-24.36)
        city = rollup(night,"city")
        self.assertEqual(city.at["Bengaluru","orders"],10070)
        self.assertEqual(round(city.at["Hyderabad","per_order"],2),-52.14)
        for hour in [4,5]:
            zero = rollup(rows[rows.hour==hour])
            self.assertEqual(zero.orders,0)
            self.assertTrue(pd.isna(zero.aov) and pd.isna(zero.per_order))

    def test_empty_night(self):
        extra = LEDGER.copy()
        extra.loc[0,"empty_cost"] = 2300
        rows,excluded = select(GRID,extra,CITIES,WEEKS,range(4))
        self.assertEqual(excluded,0)
        self.assertAlmostEqual(rollup(rows).contribution,-631513.4296-2300)
        self.assertAlmostEqual(rollup(rows,adjusted=True).contribution,-714893.0512-2300)
        single,excluded = select(GRID,extra,CITIES,WEEKS,[0])
        self.assertEqual(excluded,2300)
        self.assertEqual(rollup(single).empty_cost,0)

    @unittest.skipUnless((ROOT/"data/cleaned/deliveries.parquet").exists(),"local M1 check")
    def test_slice(self):
        sys.path.insert(0,str(ROOT/"analysis"))
        import economics
        d,_,m1,_ = economics.build()
        rows,_ = select(GRID,LEDGER,["Bengaluru"],[WEEKS[0]],[0])
        result = rollup(rows)
        base = m1[(m1.city=="Bengaluru") & m1.placed_ist.between(WEEKS[0],WEEKS[1],inclusive="left")
                  & (m1.placed_ist.dt.hour==0)]
        self.assertEqual(result.orders,len(base))
        self.assertAlmostEqual(result.gmv,base.gmv_paise.sum()/100)
        for col in ["margin","adjusted_margin","store_cost"]:
            self.assertAlmostEqual(result[col],d.loc[d.order_id.isin(base.order_id),col].sum())

    def test_views(self):
        app = AppTest.from_file(str(ROOT/"dashboard/app.py"),default_timeout=15).run()
        def html():
            self.assertFalse(app.exception)
            return "".join(x.proto.body for x in app.get("html"))
        self.assertIn("173,726",html())
        pages = app.radio(key='page').options
        self.assertEqual(len(pages),9)
        for page in pages:
            app.radio(key='page').set_value(page).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.title[0].value,page)
            if page=="Experiment Lab":
                self.assertIn("+14.85%",html())
                self.assertIn("−₹12.48",html())
                self.assertEqual(len(app.dataframe[1].value),8)
            if page=="Data Quality":
                self.assertEqual(len(app.code),13)
        app.radio(key='page').set_value(pages[0]).run()
        app.multiselect[0].set_value([]).run()
        self.assertTrue(app.warning)
        app.button[0].click().run()
        self.assertIn("173,726",html())
        app.selectbox(key="hours").select("Night · 00–03").run()
        self.assertIn("−₹21.52",html())
        app.toggle[0].set_value(True).run()
        self.assertIn("−₹24.36",html())
        app.selectbox(key="hours").select("04:00").run()
        self.assertIn("—",html())
        app.multiselect[0].set_value(["Mumbai"]).run()
        app.selectbox(key="week").select(WEEKS[0]).run()
        app.radio(key='page').set_value("Experiment Lab").run()
        self.assertIn("+14.85%",html())
        self.assertIn("−₹12.48",html())
        app.button[0].click().run()
        self.assertFalse(app.toggle[0].value)
        self.assertEqual(app.selectbox(key="week").value,"All weeks")
        self.assertEqual(app.selectbox(key="hours").value,"All hours")
        self.assertEqual(app.multiselect[0].value,CITIES)
