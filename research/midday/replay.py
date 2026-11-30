"""One-account-per-symbol, confirmed-close signals, next-open equity replay."""
import hashlib
import json
import math
import statistics
import subprocess
import sys
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).parent
UNIVERSE = "STX WDC SNDK MU NVDA AMD AVGO MRVL MCHP GOOGL META AMZN AAPL TSLA INTC LRCX".split()
SECTOR = dict(GOOGL="XLC", META="XLC", AMZN="XLY", TSLA="XLY", AAPL="XLK")
FX = 1.12368  # Fixed scenario USD/EUR, prior completed Oct 16 session.
FEE = 0.0003
SLIP = 0.10


def read(name):
    return json.loads((ROOT / name).read_text())


def momentum(bars):
    value = None
    result = [None]
    for prev, bar in zip(bars, bars[1:]):
        ret = 10000 * math.log(bar["c"] / prev["c"])
        value = ret if value is None else (ret + value) / 2  # EMA(3)
        result.append(value)
    return result


def retention(peak, side, value, fraction):
    directed = side * value
    peak = max(peak, directed)
    return peak, peak > 1 and directed < peak * fraction


def replay(sym, data, model, feature, fraction, footprint, slip=SLIP, fee=FEE):
    bars = data[sym]
    bench = data[SECTOR.get(sym, "SOXX")]
    times = [b["t"] for b in bars]
    assert all([b["t"] for b in series] == times for series in (bench, data["QQQ"]))
    epoch = [int(datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp()) for t in times]
    assert all(b-a == 60 for a,b in zip(epoch,epoch[1:]))
    fast, sector, market = map(momentum, (bars, bench, data["QQQ"]))
    trades = []
    position = pending = exit_reason = None
    last_signal = 0
    last_exit = -100
    pnl = 0
    for i in range(1, len(bars)):
        bar = bars[i]
        o,h,l,c = (bar[k] for k in "ohlc")
        if pending:
            side,qty,stop,target = pending
            entry = o + side * slip
            position = (i,side,qty,entry,stop,target)
            pending = None
            peak = adverse = decay = 0
            mfe = mae = 0
        if position:
            j,side,qty,entry,stop,target = position
            high,low = sorted((side*(h-entry),side*(l-entry)), reverse=True)
            at_open = side*(o-entry)
            if exit_reason:
                move = at_open-slip
            elif low <= -stop:
                exit_reason = "stop"
                move = min(-stop,at_open)-slip
            elif high >= target:
                exit_reason = "target"
                move = max(target,at_open)
            else:
                move = None
            if move is None:
                mfe,mae = max(mfe,high),max(mae,-low)
            else:
                mfe,mae = max(mfe,move,at_open),max(mae,-move,-at_open)
                exit_price = entry + side*move
                commission = (entry+exit_price)*qty*fee/FX
                gross = move*qty/FX
                net = gross-commission
                friction = slip*qty/FX*(1+(exit_reason!="target"))
                trades.append(dict(side=side,entry=times[j],exit_bar=times[i],qty=qty,entry_price=entry,
                    exit_price=exit_price,entry_reason=model,exit_reason=exit_reason,
                    holding_bar_minutes=i-j,mfe_eur=mfe*qty/FX,mae_eur=mae*qty/FX,
                    giveback_eur=mfe*qty/FX-gross,realised_return=move/entry,
                    gross=gross,net=net,commission=commission,estimated_slippage_eur=friction))
                pnl += net
                last_exit = i
                position = exit_reason = None
        stock,sec,mkt = fast[i],sector[i],market[i]
        rel = stock-sec
        side = 1 if stock>1 else -1 if stock < -1 else 0
        if model in ("B","C","D") and side*sec<=1 or model in ("C","D") and side*mkt<=0 or model in ("D","E") and side*rel<=0:
            side = 0
        # Session starts at 09:30 ET. Last sample in partial windows is reserved for liquidation.
        window = 15 <= i+1 < 372 and i < len(bars)-2
        signal = side if window else 0
        if position:
            j,d,*_ = position
            val = {"sector":sec,"relative":rel}.get(feature,stock)
            peak,bad = retention(peak,d,val,fraction)
            decay = decay+1 if bad else 0
            adverse = adverse+1 if d*stock<=0 else 0
            if i+1>=374 or i==len(bars)-2:
                exit_reason = "window end"
            elif i-j+1>=15:
                exit_reason = "time"
            elif adverse>=2:
                exit_reason = "stock adverse"
            elif model=="F" and d*sec<=0 and d*sector[i-1]<=0:
                exit_reason = "sector adverse"
            elif feature in ("stock","sector","relative") and decay>=2:
                exit_reason = "peak "+feature
            elif feature=="signed_er" and i>=10:
                closes = [b["c"] for b in bars[i-10:i+1]]
                path = sum(abs(a-b) for a,b in zip(closes,closes[1:]))
                if path and d*(closes[-1]-closes[0])/path < 0:
                    exit_reason = "signed ER adverse"
            elif feature.startswith("fp"):
                v = footprint[epoch[i]][int(feature[2:])]
                if v is not None and d*v<0:
                    exit_reason = feature
        elif signal and signal != last_signal and i>last_exit and pnl>-750:
            stop = math.ceil(c*0.5-1e-10)/100
            target = math.floor(c*2+0.5)/100
            qty = math.floor(min(250*FX/stop,50000*FX/c))
            if qty:
                pending = signal,qty,stop,target
        last_signal = signal
    assert not position and not pending
    return trades


def main():
    out = Path(sys.argv[1])
    prefix = sys.argv[2] if len(sys.argv)>2 else "sip"
    out.mkdir()
    data = {s:read(prefix+"-"+s+".json") for s in set(UNIVERSE+["QQQ","SOXX","XLK","XLY","XLC"])}
    cases = [(m,"none",0.3) for m in "ABCDEF"]
    cases += [("A","signed_er",.3)]
    cases += [("G",f,p/100) for f in ("stock","sector","relative") for p in (20,30,50,70,90)]
    plots = read("plots-retry.json")["response"]["values"]
    fp = {}
    for i,t in enumerate(plots["t"]):
        v = [plots["plots"]["plot_"+str(n)][i] for n in range(9)]
        # Failed buying is bearish, failed selling bullish. Stacks require three rows.
        fp[t] = v[:4]+[-v[4] if v[4] is not None else None,v[5],v[6],
                         int(v[7]>=3)-int(v[8]>=3) if None not in v[7:9] else None]
    nov = read("nov-morning.json")["bars"]
    digest = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    commit = subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    with (out/"registry.jsonl").open("x") as registry:
        for sample,symbols,settings in [(data,UNIVERSE,cases)]:
            for sym in symbols:
                for model,feature,p in settings:
                    for slip,fee in [(0,0),(SLIP,FEE)]:
                        ts = replay(sym,sample,model,feature,p,fp,slip,fee)
                        dates = [sample[sym][i]["t"] for i in (0,-1)]
                        row = dict(experiment_id=f"{dates[0][:10]}-{sym}-{model}-{feature}-{p}-{slip}",git_commit=commit,
                                   script_hash=digest,symbol=sym,actual_range=dates,timeframe="1m",inputs=[model,feature,p],
                                   execution=dict(slip_usd=slip,fee_rate=fee,usd_per_eur=FX,risk_eur=250,cap_eur=50000),
                                   currency="EUR",trades=ts,trade_count=len(ts))
                        for group,d in [("all",0),("long",1),("short",-1)]:
                            row[group]={k:sum(t[k] for t in ts if not d or t["side"]==d) for k in ("gross","net","commission","mfe_eur","mae_eur","giveback_eur")}
                        registry.write(json.dumps(row)+"\n")


if __name__=="__main__":
    main()
