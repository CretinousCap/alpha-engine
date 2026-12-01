# Open15 evidence checkpoint, 2026-12-01

## Actual opening-window engineering

On a one-minute parent chart, Pine v6 request.security_lower_tf with "30S" retrieved ten consecutive positive-volume OHLCV bars for the 09:30–09:35 ET window on December 1 for both NASDAQ:STX and AMEX:SPY. First child close was 14:30:30 UTC. A separate nested request.footprint(10,70,300) recovered the first child's delta and volume. These are historical observations made after the parent bar closed.

| Symbol | First 30s delta | First 30s footprint volume |
|---|---:|---:|
| NASDAQ:STX | −61,865 | 83,523 |
| AMEX:SPY | +228,251 | 378,043 |

Sources are opening_clock.pine, opening_footprint.pine and evidence/T01-*.json and T02-*.json. Each script passed mcp_tv_validate_pine_script without warnings and ran via mcp_tv_run_pine_indicator. Replay by passing the matching source as code plus the recorded args. Latest-bar probes move with time; the dated responses are frozen. Only the first child's footprint was verified. The timing probe checked all ten children's OHLCV. Footprint direction uses intrabar price classification. [TradingView methodology](https://www.tradingview.com/support/solutions/43000726164-volume-footprint-charts-a-complete-guide/)

## Preliminary feasibility only

O15-D01 used independent USD 100,000 accounts, half-range relative stop, one tick per simulated fill and USD 0.005/share/side. Requested Nov 2–30; the returned ranges ended Nov 27 at 17:59 UTC. Control required the same valid footprint coverage as the filtered arm. Entry was 09:45 ET. No holdout or calibrated execution.

| Symbol | Arm | Distinct entries | Closed trade records | Net USD |
|---|---|---:|---:|---:|
| SPY | Flow | 6 | 7 | +1,796.69 |
| SPY | Control | 19 | 22 | +1,021.97 |
| STX | Flow | 7 | 7 | −761.63 |
| STX | Control | 19 | 19 | −1,179.69 |

SPY had one partial margin liquidation in the filtered arm and three in control. These counts come from distinct entry timestamps and the full returned trade lists. Liquidity and borrow are unverified. These figures are included solely to identify the preserved runs.

For O15-R01 on Nov 30, the archived STX footprint gave delta/volume −0.05839 against an upward first-15-minute move. Both implementations skipped the filtered trade. Both controls bought 16 at 565.52 at 09:45 ET and exited at 10:15. SIP exit was 559.065 versus TV 559.07. Order-level Fixed base commissions were USD 2.00 versus TV USD 0.16. Net was −105.28 versus −103.36. Planned risk was USD 236.88. SIP uses literature/costs.py and exits.py; this one comparison checks a time exit only. Reproduce with python3 -m research.open15.replay. Input digests are in evidence/R01.json.

## MCP and provenance

The advertised inventory is in evidence/mcp-tools.json. Relevant tools include unsaved Pine source validation, indicator evaluation, dated deep strategy backtests and chart OHLCV. The inventory includes script, alert and watchlist mutation operations. The two-run backtest concurrency rejection and the failed arguments are in evidence/capacity-retry.json. The retry succeeded. Existing direct second/tick interval rejection records are in ../midday/{30s,15s,5s,1T,10T}.json. No repeated direct interval checks were needed.

Feasibility source at 6f473c3: open15.pine. Each raw backtest report stores the arguments excluding code. Supply this source and those args to mcp_tv_run_pine_backtest. evidence/validation.json stores its quick validation. Initial branch point, host and path are in PROGRAMME.md. T01/T02 used the same host and branch after 6f473c3. Tests: python3 -m unittest -v research.open15.test_checkpoint (3 passed); ../alpha-engine/venv/bin/python -m unittest discover -s tests (12 passed).
