"""One-minute engineering check using actual timestamped SIP prints and quotes."""
from bisect import bisect_right
from collections import defaultdict
from replay import read
import json


def probe():
    streams = {}
    for key in ("trades", "quotes"):
        data = read("ticks-"+key+".json")["data"]
        assert data["next_page_token"] is None
        streams[key] = sorted(data[key]["STX"],key=lambda r:r["t"])
    q = streams["quotes"]
    clocks = [x["t"] for x in q]
    # Document conservative eligible sales. No synthetic ticks or quote interpolation.
    trades = [r for r in streams["trades"] if set(r["c"]) <= {"@", " ", "F"}]
    bars = defaultdict(list)
    for r in trades:
        for period in (5,15,30):
            bars[period,int(r["t"][17:19])//period].append(r["p"])
    touches = []
    for r in trades:
        idx = bisect_right(clocks,r["t"])-1
        if idx>=0 and 0<q[idx]["bp"]<=q[idx]["ap"]:
            touches.append(q[idx]["ap"]-q[idx]["bp"])
    return dict(raw_trades=len(streams["trades"]),raw_quotes=len(q),eligible=len(trades),
        asof_quote_matches=len(touches),mean_observed_spread_usd=sum(touches)/len(touches) if touches else None,
        populated_buckets={n:sum(k[0]==n for k in bars) for n in (5,15,30)},
        complete_ten_transaction_bars=len(trades)//10)
if __name__=="__main__":
    print(json.dumps(probe()))
