# Decisions

- Retain O15-D01 and O15-R01 at 6f473c3 as preliminary feasibility research. The frozen open15.pine submits after the first 15 minutes. Its filename and internal version label predate the timing correction. Its performance has no bearing on the intended strategy.
- Discontinue the proposed feasibility cash-reserve variant. Preserve the observed partial margin exits as an execution finding.
- Use opening_clock.pine and opening_footprint.pine as timing and data probes for the actual window. Child timestamps establish observational availability. Historical minute-chart strategy orders cannot be assumed executable at the child close.
- Keep the partial SPY SIP pages outside performance evaluation. The STX replay uses a single previously selected morning and shares its footprint source with TradingView. Independent footprint reconstruction and execution parity remain open.
- No promotion or deployment. Exact strategy implementation is pending receipt of the remaining specification.
