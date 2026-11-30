"""Tiny, cold-start long/short execution sensitivity on actual SIP trades/NBBO."""
from datetime import datetime
import bisect
import hashlib
import json
import math
import subprocess
from pathlib import Path
from replay import FX, read


def ns(t):
    whole, frac = t.rstrip("Z").split(".")
    return int(datetime.fromisoformat(whole+"+00:00").timestamp())*10**9+int(frac.ljust(9,"0"))


data = read("ticks-trades.json")["data"]
quotes = read("ticks-quotes.json")["data"]
assert data["next_page_token"] is None and quotes["next_page_token"] is None
q = sorted(quotes["quotes"]["STX"],key=lambda r: ns(r["t"]))
qt = [ns(r["t"]) for r in q]
tr = sorted((r for r in data["trades"]["STX"] if set(r["c"])<={"@"," ","F"}),key=lambda r: ns(r["t"]))
end = ns("2026-10-19T15:01:00.000000000Z")
for interval in ("30s","15s","5s","1T","10T"):
    n=int(interval[:-1])
    bars={}
    for i,r in enumerate(tr):
        t=ns(r["t"])
        if interval.endswith("T"):
            if (i+1)%n: continue
            close=t
        else:
            close=(t//(10**9*n)+1)*10**9*n
        bars[close]=r["p"]
    position=None
    previous=ema=None
    trades=[]
    missed=0
    next_decision=0
    for t,price in sorted(bars.items()):
        ret=10000*math.log(price/previous) if previous else None
        previous=price
        if ret is None:continue
        ema=ret if ema is None else (ema+ret)/2
        if t<next_decision:continue
        desired=1 if ema>1 else -1 if ema< -1 else 0
        if position and desired==position[0] or not position and not desired:continue
        arrival=t+600_000_000
        idx=bisect.bisect_right(qt,arrival)-1
        if arrival>=end or idx<0 or arrival-qt[idx]>250_000_000:
            missed+=1
            continue
        row=q[idx]
        if row["c"]!=["R"] or not 0<row["bp"]<=row["ap"]:
            missed+=1
            continue
        side=-position[0] if position else desired
        fill=row["ap"] if side==1 else row["bp"]
        size=row["as"] if side==1 else row["bs"]
        if position:
            d,qty,entry,start=position
            if qty>size*.1:
                missed+=1
                continue
            gross=d*(fill-entry)*qty/FX
            commission=.0003*(entry+fill)*qty/FX
            trades.append(dict(side=d,qty=qty,entry_ns=start,exit_ns=arrival,gross=gross,
                               net=gross-commission,commission=commission))
            next_decision=arrival
            position=None
        else:
            qty=math.floor(min(.1*size,250*FX/(price*.005),50000*FX/price))
            if qty>0:
                position=side,qty,fill,arrival
                next_decision=arrival
    print(json.dumps(dict(experiment_id="sip-stx-sequence-"+interval,git_commit=subprocess.check_output(
        ["git","rev-parse","HEAD"],text=True).strip(),script_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        symbol="STX",timeframe=interval,actual_range=[tr[0]["t"],tr[-1]["t"]],inputs={"EMA":3,"deadband_bps":1},
        execution=dict(latency_ms=600,max_quote_age_ms=250,participation=.1,risk_eur=250,cap_eur=50000,fx=FX,
                       fee=.0003,short_locate="hypothetical"),results_currency="EUR",trades=trades,trade_count=len(trades),
        gross=sum(t["gross"] for t in trades),commission=sum(t["commission"] for t in trades),
        net=sum(t["net"] for t in trades),unresolved_position=position,unfillable_events=missed)))
