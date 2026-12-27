"""Loopback-only synthetic API; deliberately has no MT5 execution routes."""
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .core import TIMEFRAMES, analyze
from .providers import ReplayProvider
from random import Random
import math

app=FastAPI(title="Aurum AI research prototype",version="0.1.0",docs_url=None,redoc_url=None,openapi_url=None)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=["127.0.0.1","localhost","testserver"])
provider=ReplayProvider()

def provenance():
    return {"symbol":provider.symbol,"source":provider.source,"mode":provider.mode,"as_of":provider.as_of.isoformat(),"live":False,"execution_enabled":False}

@app.get("/")
def index():
    return FileResponse(Path(__file__).parent/"static"/"index.html")

@app.get("/api/health")
def health():
    return {**provenance(),"status":"fixture_ready","mt5":"not_connected","orderflow":"synthetic_demo_only"}

@app.get("/api/analysis")
def analysis():
    rows=[analyze(provider.candles(tf),tf) for tf in TIMEFRAMES]
    counts={k:sum(row["trend"]==k for row in rows) for k in ("bullish","bearish","neutral","unavailable")}
    return {**provenance(),"timeframes":rows,"alignment":counts,"alignment_definition":"Counts of deterministic trend classifications, not probability","calculation":"baseline-v1; EMA SMA-seeded, Wilder RSI/ATR/ADX","decision":"research_only"}

@app.get("/api/candles/{tf}")
def candles(tf:str,count:int=Query(100,ge=1,le=1000)):
    if tf not in TIMEFRAMES: raise HTTPException(400,"Unsupported timeframe")
    return {**provenance(),"timeframe":tf,"candles":[b.json() for b in provider.candles(tf,count)]}

@app.get("/api/orderflow")
def orderflow():
    """Synthetic order-book snapshots for rendering only, NOT price-derived depth."""
    rng=Random(33)
    mid=round(provider.candles("M5",1)[-1].close)
    prices=[mid+i for i in range(-12,13)]
    columns=[]
    for t in range(80):
        center=mid+2*math.sin(t/14)
        row=[]
        for p in prices:
            wall=(500 if p in (mid-6,mid+7) else 0)*(0.7+0.3*math.sin(t/11)**2)
            size=round(10+rng.random()*50+wall+80*math.exp(-abs(p-center)/3))
            row.append(size)
        columns.append({"mid":round(center,2),"sizes":row})
    last=columns[-1]; bids=sum(v for p,v in zip(prices,last["sizes"]) if p<last["mid"]); asks=sum(v for p,v in zip(prices,last["sizes"]) if p>last["mid"])
    return {**provenance(),"source":"Synthetic illustrative order book; no exchange data","prices":prices,"columns":columns,"bid_size":bids,"ask_size":asks,"imbalance":(bids-asks)/(bids+asks),"units":"synthetic quantity","actual_trades_available":False}

if __name__=="__main__":
    import uvicorn
    uvicorn.run(app,host="127.0.0.1",port=8788)
