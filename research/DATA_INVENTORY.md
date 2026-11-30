# Data inventory

2026-11-30. research/midday contains two complete selected-basket SIP 1m sessions 2026-10-19/20, QQQ/SOXX/sector ETFs, plus one minute of actual STX trades and quotes. These are exploratory, selected symbols, with no point-in-time S&P membership or historical market cap. research/midday/inputs.sha256 records hashes.

Sibling ClosingBell has one SPY SIP trades/quotes window 2022-09-01 15:30–16:00 ET and a quote-aware simulator. Compute alpha-engine has a small Yahoo 1m cache. TradingView MCP returns chart OHLCV and deep backtests subject to plan and bounded windows, no verified raw entitlement metadata.

Alpaca SIP SPY 1Min raw pages are in literature/spy-sip-2025-01-page1.json and page2.json. Page 1 begins 2025-01-02 14:30Z and ends 2025-01-22 20:23Z. Page 2 starts at the next minute and ends 2025-02-10 14:33Z. Each contains 10,000 rows, mixed regular and extended sessions, and a continuation token. The connector exposed no page-token argument. Boundary continuation needs verification for timestamp ties. Neither page is certified complete or calendar-filtered. Dividends, complete pre-window warmup, exchange calendar, spread and entitlement/availability history are unresolved. Do not claim reproducible SPY performance.
