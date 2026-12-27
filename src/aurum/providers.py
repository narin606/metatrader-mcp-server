"""Price providers. No trading methods; MT5 adapter requires an injected client."""
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from random import Random
from math import sin
from .core import Candle, TIMEFRAMES, normalize

AS_OF=datetime(2026,12,25,0,0,tzinfo=timezone.utc)
SYMBOL="XAUUSD.sc"

@lru_cache(maxsize=1)
def fixture():
    """Synthetic continuous session, not historical gold data."""
    rng=Random(1729)
    t=AS_OF-timedelta(days=320)
    price=4420.0
    rows=[]
    for i in range(320*288):
        p=price+0.0015+0.025*sin(i/180)+rng.gauss(0,0.58)
        hi=max(p,price)+rng.random()*0.5
        lo=min(p,price)-rng.random()*0.5
        rows.append(Candle(t,price,hi,lo,p,rng.randint(20,200)))
        price=p
        t+=timedelta(minutes=5)
    return tuple(rows)

@lru_cache(maxsize=6)
def grouped(tf):
    mins=TIMEFRAMES[tf]
    groups={}
    for b in fixture():
        stamp=int(b.time.timestamp())//(mins*60)*(mins*60)
        groups.setdefault(stamp,[]).append(b)
    rows=[Candle(datetime.fromtimestamp(t,timezone.utc),v[0].open,max(b.high for b in v),min(b.low for b in v),v[-1].close,sum(b.volume for b in v)) for t,v in groups.items()]
    return tuple(normalize(rows,tf,AS_OF))

class ReplayProvider:
    symbol=SYMBOL
    mode="synthetic"
    source="Aurum deterministic fixture"
    as_of=AS_OF
    def candles(self,tf,count=250):
        if tf not in TIMEFRAMES or not 1<=count<=10000: raise ValueError("Invalid timeframe/count")
        return list(grouped(tf)[-count:])

class MT5ReadOnlyAdapter:
    """Wrap the existing client.market interface. Does not connect or send orders.
    Calls must be serialized by the Windows gateway. Latest SDK bar is discarded.
    Not enabled in the synthetic API; requires a separately verified demo terminal."""
    def __init__(self,client,symbol=SYMBOL):
        self.market=client.market
        self.symbol=symbol
    def candles(self,tf,count=250,as_of=None):
        if tf not in TIMEFRAMES or not 1<=count<=10000: raise ValueError("Invalid timeframe/count")
        cutoff=as_of or datetime.now(timezone.utc)
        data=self.market.get_candles_latest(self.symbol,tf,count+1).to_dict(orient="records")
        def convert(row):
            timestamp=row["time"]
            if isinstance(timestamp,str): timestamp=datetime.fromisoformat(timestamp)
            if timestamp.tzinfo is None: raise ValueError("Missing source timezone")
            return Candle(timestamp.astimezone(timezone.utc),float(row["open"]),float(row["high"]),float(row["low"]),float(row["close"]),float(row.get("tick_volume",0)))
        bars=sorted((convert(r) for r in data),key=lambda b:b.time)
        return normalize(bars[:-1],tf,cutoff)[-count:]
