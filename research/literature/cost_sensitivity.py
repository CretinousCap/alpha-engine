"""Reprice fixed Phase 1 trade cohorts with explicit illustrative order fees."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
registry = root / "midday/day2/registry.jsonl"
out = Path(__file__).with_name("cost-sensitivity.jsonl")
if out.exists():
    raise SystemExit("output exists; preserve previous result")
with registry.open() as source, out.open("x") as target:
    for line in source:
        r = json.loads(line)
        if r["execution"]["fee_rate"] != 0.0003:
            continue
        trades = r["trades"]
        fx = r["execution"]["usd_per_eur"]
        for plan, rate, minimum in (("fixed", .005, 1), ("tiered", .0035, .35)):
            fees = sum(2 * max(minimum, rate * t["qty"]) / fx for t in trades)
            gross = sum(t["gross"] for t in trades)
            print(json.dumps({"experiment_id": r["experiment_id"], "scenario": plan,
                  "trade_count": len(trades), "gross_eur": gross, "base_commission_eur": fees,
                  "net_before_unavailable_fees_eur": gross-fees,
                  "limitations": "same fills and original loss-veto path; two complete orders per trade; excludes exchange, regulatory and borrow; slippage remains 10 cents per share"}), file=target)
