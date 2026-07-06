# signal-eval - Phase 1.5 Ingestion & Evaluation Engine

Lightweight Python system that extracts structured trading signals from AI chat outputs and inserts them into a local SQLite database (`signals.db`). Phase 1.5 introduces automated evaluation formulas and a multi-agent leaderboard.

## Directory Structure
```
/signal-eval/
├── signal_parser.py          # Main parser script
├── signals.db                # Auto-generated SQLite database
├── signals/
│   ├── incoming/             # Drop raw text/JSON files here
│   ├── processed/            # Successfully parsed files move here
│   └── errors/               # Failed files move here
├── signal_parser.log         # Log file
└── README.md
```

## Multi-Agent Benchmark League
We run a multi-agent leaderboard to benchmark the trading edges of various LLMs. Ensure that the JSON payload uses one of the following exact string values in the `"agent"` field. The payload format must be identical across all agents.

1. **`grok-ui`**: Manual paste from Grok Web App
2. **`grok-build`**: Signals run through xAI's Grok Build terminal agent
3. **`claude`**: Anthropic Claude Code or UI
4. **`chatgpt`**: OpenAI GPT-4o variants
5. **`gemini`**: Google Gemini Pro/Ultra

## Setup Instructions

### 1. Database Setup
No manual setup is required! The parser will automatically create a `signals.db` SQLite database file and initialize the `signals` table with the full 24-column schema on its first run.

The 24 columns are:
`id`, `agent`, `llm_model`, `thinking_effort`, `market`, `timestamp`, `market_regime`, `asset`, `direction`, `confidence`, `entry`, `tp_1`, `tp_2`, `sl`, `expires_at`, `expected_move`, `status`, `reasoning`, `exit_price`, `exit_time`, `pnl_pct`, `hit_tp`, `hit_sl`, `final_outcome`

### 2. Run the Ingestion Parser
```bash
cd /path/to/signal-eval
python3 signal_parser.py
```

### 3. Run the Automated Evaluator (Phase 2.5)
The `evaluator.py` script acts as the referee. On every run it checks all `OPEN` positions against their `expires_at` timestamps. Once the current UTC time is equal to or later than `expires_at`, it fetches historical 1m candle data (via Binance for crypto or Yahoo Finance for equities) and applies the conservative "Wick Method" chronologically. Limit orders must touch their entry before TP/SL evaluation. Terminal paths are TP (`WIN`), SL (`LOSS`), time expiry (`EXPIRED`), or `NOT_FILLED`; a due position still closes when market data is unavailable, but its exit price and PnL remain unknown.
```bash
# First, ensure you have the Phase 2.5 dependencies installed:
pip install ccxt yfinance

# Then run the evaluator. You can specify a market to route evaluating logic:
python3 evaluator.py --market all
python3 evaluator.py --market crypto
python3 evaluator.py --market equities
```

## How to Use with Multiple Agents

1. Run your daily agent task (e.g. Grok, Claude, Gemini).
2. Ensure the `"agent"` field matches the benchmarking naming conventions exactly (e.g., `"grok-build"`), and include `"llm_model"` and `"thinking_effort"`.
Example Payload:
```json
{
  "agent": "grok-ui",
  "llm_model": "grok-3",
  "thinking_effort": "high",
  "market": "crypto",
  "timestamp": "2026-07-02T07:30:00Z"
}
```
3. Copy the **entire response** (including the `===START_SIGNAL=== ... ===END_SIGNAL===` block).
4. Save it as a `.txt` file in the `signals/incoming/` folder.
5. Run `signal_parser.py` to log the trades as `OPEN`.
6. Run `evaluator.py` every minute. Positions remain `OPEN` before `expires_at`; due positions close as TP, SL, `EXPIRED`, or `NOT_FILLED`.

## Cron Job Architecture
On `compute`, run one evaluator every minute for all markets. `flock` prevents overlapping evaluator processes if one run lasts longer than a minute:

```cron
* * * * * /usr/bin/flock -n /tmp/alpha-engine-evaluator.lock /home/galaxy/alpha-engine/venv/bin/python3 /home/galaxy/alpha-engine/evaluator.py --market all >> /home/galaxy/alpha-engine/evaluator-cron.log 2>&1
```

This iteration intentionally has no trailing-stop or partial take-profit behavior.

## Lookahead Bias
**WARNING:** All evaluations must be strict forward-testing. Backdating signals past 7 days will fail due to Yahoo Finance 1m API limits and introduces LLM data contamination into your backtests!

## Notes
- The parser safely extends the 18-item JSON payload into a full 24-column DB row by appending `NULL` values for the evaluation columns (to be updated later during evaluation).
- If a single 1m candle hits both your TP and SL (a "wick collision"), the evaluator conservatively defaults to a `LOSS`.
- Failed files go to `errors/` with logging.

Created for consistent signal tracking and performance analysis.
