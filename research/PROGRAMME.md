# Programme tracker

Status as of 2026-11-30. Completion requires acceptance evidence, including reproducible results. Phase 1 remains preserved.

| Mandate | Status and evidence | Dependencies / acceptance / next action |
|---|---|---|
| 1 Preserve | Complete, commits 6a80a40–bc201df | Retain artefacts and negative findings. |
| 2 Literature | Partial, literature/README.md and sources.tsv | Retrieve/check full papers and author code versions; replicate SPY before adapted methods. |
| 3 Economics | Partial, literature/costs.py and ibkr-aggregate.json | Confirm account tariff, venue, historical regulatory/borrow rates; quote spread, impact and latency; match fills then full replay. |
| 4 Data | Partial, DATA_INVENTORY.md | Complete paginated SIP coverage, calendar, dividends, point-in-time universe and eligibility; hash validated inputs. |
| 5 Sleeves S01–S08 | Phase 1 RME only; others not complete | Faithful SPY first; independent predictive evidence for each sleeve and post-cost validation. |
| 6 Screeners | Not started | 10 preceding sessions, market cap, index membership, ADX and relative volume definitions; both hard and ranked cohort reports. |
| 7 Alpha library | Not started | Reusable causal features, horizons, uncertainty, turnover and economic value. |
| 8 Exits | Partial, literature/exits.py | Match entry cohorts, explicit intrabar execution; implement remaining exits and evaluate. |
| 9 Ensemble and portfolio | Not started | Independently viable signals, common forecasts, shared capital, no-trade band and exposure accounting. |
| 10 Automation | Not started | Configuration-driven CLI, cached inputs, reproducible registry, tests and reports. |
| 11 Validation | Not started | Session-separated untouched holdout, trial correction and net metrics under cost stresses. |
| 12 Sprint | In progress | Complete data audit and costs, published SPY reproduction, screener and individual signal tests, exit comparisons and recommendation. |

All work packages require provenance, limitations and a checkpoint. Highest priority is sufficient SPY minute history and the exact published/reference rule comparison.
