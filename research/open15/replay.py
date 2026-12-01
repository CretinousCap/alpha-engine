"""Reconcile the registered STX morning using archived SIP prices and Pine volume."""
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from research.literature.costs import FIXED
from research.literature.exits import time_exit

HERE = Path(__file__).resolve().parent
SIP = HERE.parent / "midday/nov-morning.json"
FLOW = HERE.parent / "midday/plots-retry.json"
START = int(datetime(2026, 11, 30, 9, 30, tzinfo=ZoneInfo("America/New_York")).timestamp())
TICK = 0.01


def indexed(times, rows):
    result = dict(zip(times, rows, strict=True))
    if len(result) != len(times):
        raise ValueError("duplicate timestamps")
    return result


def load():
    sip = json.loads(SIP.read_text())["bars"]["STX"]
    bars = indexed([int(datetime.fromisoformat(b["t"]).timestamp()) for b in sip], sip)
    response = json.loads(FLOW.read_text())["response"]
    if response["symbol"] != "NASDAQ:STX" or response["timeframe"] != "1m":
        raise ValueError("footprint instrument mismatch")
    plots = {p["title"]: p["id"] for p in response["metainfo"]["plots"]}
    data = response["values"]
    values = data["plots"]
    pressure = indexed(data["t"], zip(values[plots["Delta"]], values[plots["Footprint volume"]], strict=True))
    return ([bars[START + 60*i] for i in range(46)],
            [pressure[START + 60*i] for i in range(15)])


def replay(bars, pressure, require_flow):
    if len(bars) != 46 or len(pressure) != 15:
        raise ValueError("incomplete replay window")
    for b in bars:
        if not (all(math.isfinite(b[k]) for k in "ohlc") and
                0 < b["l"] <= min(b["o"], b["c"]) <= max(b["o"], b["c"]) <= b["h"]):
            raise ValueError("invalid price")
    for delta, volume in pressure:
        if (delta is None or volume is None or not math.isfinite(delta) or
                not math.isfinite(volume) or volume <= 0 or abs(delta) > volume):
            raise ValueError("invalid footprint")
    opening = bars[:15]
    last = opening[-1]["c"]
    change = last - opening[0]["o"]
    side = (change > 0) - (change < 0)
    ratio = sum(d for d, v in pressure) / sum(v for d, v in pressure)
    span = max(b["h"] for b in opening) - min(b["l"] for b in opening)
    ticks = math.ceil(round(span / (2 * TICK), 8))
    qty = math.floor(min(248 / (ticks * TICK + 2*TICK + .01), 100000 / (last + TICK)))
    record = dict(flow_ratio=ratio, side=side, opening_range=span, stop_ticks=ticks)
    if not side or not ticks or not qty or (require_flow and side * ratio < .10):
        return dict(record, status="no_signal")
    entry = bars[15]["o"] + side * TICK
    stop = entry - side * ticks * TICK
    for i, b in enumerate(bars[15:]):
        if time_exit(i, 30):
            price, reason = b["o"], "time"
            break
        if (side == 1 and b["l"] <= stop) or (side == -1 and b["h"] >= stop):
            price = min(b["o"], stop) if side == 1 else max(b["o"], stop)
            reason = "stop"
            break
    exit_price = price - side * TICK
    fees = FIXED.order_cost(qty, entry, "BUY" if side == 1 else "SELL")
    fees += FIXED.order_cost(qty, exit_price, "SELL" if side == 1 else "BUY")
    return dict(record, status="filled", quantity=qty, entry=entry, exit=exit_price,
                entry_epoch=START+900, exit_epoch=START+60*(15+i), reason=reason,
                planned_risk_usd=2 + qty*(ticks*TICK + 2*TICK + .01),
                fixed_fees=fees, net_usd=side * qty * (exit_price-entry) - fees)


if __name__ == "__main__":
    bars, pressure = load()
    print(json.dumps({"input_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                      for p in (SIP, FLOW)},
                      "flow": replay(bars, pressure, True),
                      "control": replay(bars, pressure, False)}, indent=2))
