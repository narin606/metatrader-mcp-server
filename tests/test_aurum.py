import unittest
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from fastapi.testclient import TestClient
from aurum.core import Candle, normalize, ema, rsi, directional, analyze, TIMEFRAMES
from aurum.providers import ReplayProvider, MT5ReadOnlyAdapter
from aurum.api import app

class TestMath(unittest.TestCase):
    def test_ema(self):
        self.assertEqual(ema([1,2,3,4,5],3),[2,3,4])
    def test_rsi(self):
        self.assertEqual(rsi(list(range(1,20))),100)
        self.assertEqual(rsi(list(range(20,1,-1))),0)
        self.assertEqual(rsi([3]*20),50)
        self.assertIsNone(rsi([3]*4))
    def test_adx_and_atr(self):
        t=datetime(2026,1,1,tzinfo=timezone.utc)
        bars=[Candle(t+timedelta(hours=i),100+i,101+i,99+i,100+i) for i in range(60)]
        atr,adx=directional(bars)
        self.assertAlmostEqual(atr,2)
        self.assertAlmostEqual(adx,100)
    def test_normalize(self):
        t=datetime(2026,1,1,tzinfo=timezone.utc)
        bars=[Candle(t+timedelta(minutes=5*i),10,11,9,10) for i in range(3)]
        self.assertEqual(normalize([bars[2],bars[0],bars[1],bars[0]],"M5",t+timedelta(minutes=10)),bars[:2])
        with self.assertRaises(ValueError): normalize([bars[0],Candle(t,10,12,9,10)],"M5",t+timedelta(minutes=5))
    def test_fixture(self):
        p=ReplayProvider()
        for tf in TIMEFRAMES:
            bars=p.candles(tf)
            self.assertEqual(len(bars),250)
            self.assertEqual(bars[-1].time+timedelta(minutes=TIMEFRAMES[tf]),p.as_of)
            self.assertNotEqual(analyze(bars,tf)["trend"],"unavailable")
    def test_adapter_read_only(self):
        t=datetime(2026,1,1,tzinfo=timezone.utc)
        rows=[dict(time=t+timedelta(minutes=5*i),open=10,high=11,low=9,close=10,tick_volume=2) for i in range(3)]
        class Market:
            def get_candles_latest(self,symbol,tf,count):
                assert (symbol,tf,count)==("XAUUSD.sc","M5",3)
                return SimpleNamespace(to_dict=lambda **kw:list(reversed(rows)))
        adapter=MT5ReadOnlyAdapter(SimpleNamespace(market=Market()))
        self.assertEqual(len(adapter.candles("M5",2,t+timedelta(minutes=20))),2)
        self.assertFalse(hasattr(adapter,"order"))

class TestAPI(unittest.TestCase):
    def setUp(self): self.c=TestClient(app)
    def test_analysis(self):
        r=self.c.get("/api/analysis");self.assertEqual(r.status_code,200)
        data=r.json();self.assertEqual(data["mode"],"synthetic");self.assertFalse(data["execution_enabled"])
        self.assertEqual(sum(data["alignment"].values()),6)
        self.assertEqual(len(data["timeframes"]),6)
    def test_orderflow(self):
        d=self.c.get("/api/orderflow").json()
        self.assertFalse(d["actual_trades_available"]);self.assertEqual(d["mode"],"synthetic")
        self.assertAlmostEqual(d["imbalance"],(d["bid_size"]-d["ask_size"])/(d["bid_size"]+d["ask_size"]))
    def test_read_only(self):
        self.assertEqual(self.c.post("/api/order").status_code,404)
        self.assertEqual(self.c.post("/api/analysis").status_code,405)
        self.assertEqual(self.c.get("/api/candles/invalid").status_code,400)
        self.assertEqual(self.c.get("/api/candles/M5?count=1001").status_code,422)
        self.assertEqual(self.c.get("/api/health",headers={"Host":"example.com"}).status_code,400)
    def test_ui(self):
        self.assertIn("SYNTHETIC",self.c.get("/").text)

if __name__=="__main__": unittest.main()
