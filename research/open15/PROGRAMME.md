# Open15 Adaptive Order Flow v0.2

Independent sleeve on Becky, CretinousCap/alpha-engine, research/open15-order-flow, /home/becky/pcc/dev/trading/alpha-engine-open15. Baseline d33527d. This tracker covers only Open15. The inherited programme and its findings remain in research/.

## Mandate received

Begin evaluating entries 30 seconds after the regular-session open. Stop initiating positions after five minutes. Maximum planned monetary risk is USD 250 per trade. Use TradingView MCP and Pine v6. The operator's referenced comprehensive specification has not arrived. Exact decision cadence, boundary-fill convention, signal, adaptation, exits, universe and promotion criteria await that specification.

| Work package | State | Acceptance evidence needed |
|---|---|---|
| Preserve feasibility | Checkpoint 6f473c3, classified in DECISIONS.md | Source, arguments, full responses and retry error retained in evidence/. |
| Opening-window data | Latest-session diagnostic passed on two symbols | For research coverage, validate all expected child timestamps and footprint availability per session over each declared sample. Record exclusions. |
| Intended entry and exits | Awaiting full rules | Register exact rules before inspecting outcomes. Demonstrate causal decisions from 09:30:30 ET, veto late fills, handle incomplete windows, exercise both directions and all exits. |
| Risk and economics | Preliminary replay only | Verify whole-share size from conservative entry, stop, fill costs and account limits with planned USD loss <=250. Report realised gap losses, missed fills, spread, latency, participation, fees and borrow separately. |
| Empirical validation | No intended-strategy backtest | Compare on the same eligible sessions with realistic execution. Register chronological development, validation and untouched holdout and account for all trials before promotion. |
| Decision | Research only | Obtain operator's final acceptance criteria; require reproducible after-cost evidence and independent execution reconciliation. |

These are working engineering and evidence gates pending the complete mandate. Experiments and reclassifications are ordered in experiments.jsonl. Run subsequent backtests sequentially.
