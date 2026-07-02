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
No manual setup is required! The parser will automatically create a `signals.db` SQLite database file and initialize the `signals` table with the full 22-column schema on its first run.

The 22 columns are:
`id`, `agent`, `market`, `timestamp`, `market_regime`, `asset`, `direction`, `confidence`, `entry`, `tp_1`, `tp_2`, `sl`, `expires_at`, `expected_move`, `status`, `reasoning`, `exit_price`, `exit_time`, `pnl_pct`, `hit_tp`, `hit_sl`, `final_outcome`

### 2. Run the Ingestion Parser
```bash
cd /path/to/signal-eval
python3 signal_parser.py
```

### 3. Run the Automated Evaluator (Phase 2)
The `evaluator.py` script acts as the referee. It queries the local database for expired `OPEN` signals, fetches historical 5m candle data (via Binance for crypto or Yahoo Finance for equities), and grades them using the "Wick Method" (chronologically checking High/Low against TP/SL).
```bash
# First, ensure you have the Phase 2 dependencies installed:
pip install ccxt yfinance

# Then run the evaluator:
python3 evaluator.py
```

## How to Use with Multiple Agents

1. Run your daily agent task (e.g. Grok, Claude, Gemini).
2. Ensure the `"agent"` field matches the benchmarking naming conventions exactly (e.g., `"grok-build"`).
3. Copy the **entire response** (including the `===START_SIGNAL=== ... ===END_SIGNAL===` block).
4. Save it as a `.txt` file in the `signals/incoming/` folder.
5. Run `signal_parser.py` to log the trades as `OPEN`.
6. Once the signals expire based on their `"expires_at"` timestamp, run `evaluator.py` to fetch the tape and grade the final PnL and Outcomes.

## Notes
- The parser safely extends the 16-item JSON payload into a full 22-column DB row by appending `NULL` values for the evaluation columns (to be updated later during evaluation).
- If a single 5m candle hits both your TP and SL (a "wick collision"), the evaluator conservatively defaults to a `LOSS`.
- Failed files go to `errors/` with logging.

Created for consistent signal tracking and performance analysis.
