"""Deterministic, dependency-free baseline indicators. Completed bars only."""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, timedelta
from math import isfinite
from typing import Sequence

TIMEFRAMES = {"M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440}

@dataclass(frozen=True)
class Candle:
    time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float = 0

    def __post_init__(self):
        if self.time.tzinfo is None or self.time.utcoffset() != timedelta(0):
            raise ValueError("UTC timestamps required")
        if not all(isfinite(x) for x in (self.open, self.high, self.low, self.close, self.volume)):
            raise ValueError("Nonfinite candle")
        if self.low > min(self.open, self.close) or self.high < max(self.open, self.close) or self.low <= 0 or self.volume < 0:
            raise ValueError("Invalid candle")

    def json(self):
        return {**asdict(self), "time": self.time.isoformat()}

def normalize(bars: Sequence[Candle], tf: str, as_of: datetime) -> list[Candle]:
    if tf not in TIMEFRAMES or as_of.tzinfo is None:
        raise ValueError("Invalid timeframe or timestamp")
    duration = timedelta(minutes=TIMEFRAMES[tf])
    unique = {}
    for b in bars:
        if b.time + duration <= as_of:
            if b.time in unique and unique[b.time] != b:
                raise ValueError("Conflicting duplicate candle")
            unique[b.time] = b
    return sorted(unique.values(), key=lambda b: b.time)

def smooth(values, n, alpha):
    if n <= 0 or len(values) < n:
        return []
    output = [sum(values[:n]) / n]
    for value in values[n:]:
        output.append(output[-1] + alpha * (value - output[-1]))
    return output

def ema(values, n):
    return smooth(values, n, 2/(n+1))

def wilder(values, n):
    return smooth(values, n, 1/n)

def rsi(values, n=14):
    changes = [b-a for a,b in zip(values, values[1:])]
    up = wilder([max(0,x) for x in changes], n)
    down = wilder([max(0,-x) for x in changes], n)
    if not up: return None
    return 50.0 if up[-1] == down[-1] == 0 else 100.0 if down[-1] == 0 else 100 - 100 / (1 + up[-1]/down[-1])

def directional(bars, n=14):
    tr, plus, minus = [], [], []
    for a,b in zip(bars, bars[1:]):
        tr.append(max(b.high-b.low, abs(b.high-a.close), abs(b.low-a.close)))
        u, d = b.high-a.high, a.low-b.low
        plus.append(u if u > max(d,0) else 0)
        minus.append(d if d > max(u,0) else 0)
    atr, ps, ms = (wilder(x,n) for x in (tr,plus,minus))
    dx = []
    for t,p,m in zip(atr,ps,ms):
        p,m = (100*p/t,100*m/t) if t else (0,0)
        dx.append(100*abs(p-m)/(p+m) if p+m else 0)
    adx = wilder(dx,n)
    return (atr[-1] if atr else None, adx[-1] if adx else None)

def levels(bars, width=2):
    highs, lows = [], []
    for i in range(width,len(bars)-width):
        b=bars[i]; neighbors=bars[i-width:i]+bars[i+1:i+width+1]
        if all(b.high > x.high for x in neighbors): highs.append(b.high)
        if all(b.low < x.low for x in neighbors): lows.append(b.low)
    if not bars: return None,None
    p=bars[-1].close
    return max((x for x in lows if x<p),default=None), min((x for x in highs if x>p),default=None)

def analyze(bars, tf):
    if len(bars) < 50:
        return {"timeframe":tf,"trend":"unavailable","count":len(bars),"reason":"At least 50 completed bars required"}
    c=[b.close for b in bars]
    e20,e50=ema(c,20)[-1],ema(c,50)[-1]
    atr,adx=directional(bars)
    trend="bullish" if c[-1]>e20>e50 else "bearish" if c[-1]<e20<e50 else "neutral"
    s,r=levels(bars[-120:])
    def rounded(v): return round(v,4) if v is not None else None
    return {"timeframe":tf,"trend":trend,"count":len(bars),"bar_time":bars[-1].time.isoformat(),
            "close":rounded(c[-1]),"ema20":rounded(e20),"ema50":rounded(e50),"rsi14":rounded(rsi(c)),
            "atr14":rounded(atr),"adx14":rounded(adx),"support":rounded(s),"resistance":rounded(r)}
