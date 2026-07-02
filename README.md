# signal-eval - Phase 1.5 Ingestion & Evaluation Engine

Lightweight Python system that extracts structured trading signals from AI chat outputs and appends them to Google Sheets. Phase 1.5 introduces automated evaluation formulas and a multi-agent leaderboard.

## Directory Structure
```
/signal-eval/
├── signal_parser.py          # Main parser script
├── service_account.json      # Google Service Account key (you must add this)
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

### 1. Google Sheets Setup (Phase 1.5)
1. Create a new Google Sheet named exactly: **signal-eval**
2. Create a tab/sheet named exactly: **signals**
3. Add the following **22 column headers** in row 1 (Columns A through V):
   
   **Ingested by Python (A-P):**
   `id`, `agent`, `market`, `timestamp`, `market_regime`, `asset`, `direction`, `confidence`, `entry`, `tp_1`, `tp_2`, `sl`, `expires_at`, `expected_move`, `status`, `reasoning`
   
   **Manual/Evaluated (Q-V):**
   `Exit Price`, `Exit Time`, `PnL %`, `Hit TP_1?`, `Hit SL?`, `Final Outcome`

4. Add the evaluation formulas to row 2 in Columns S, T, U, V and drag them down:
   - **S (PnL %):** `=IF(ISBLANK(Q2), "", IF(G2="LONG", (Q2-I2)/I2, IF(G2="SHORT", (I2-Q2)/I2, 0)))`
   - **T (Hit TP_1?):** `=IF(ISBLANK(Q2), FALSE, IF(G2="LONG", Q2>=J2, IF(G2="SHORT", Q2<=J2, FALSE)))`
   - **U (Hit SL?):** `=IF(ISBLANK(Q2), FALSE, IF(G2="LONG", Q2<=L2, IF(G2="SHORT", Q2>=L2, FALSE)))`
   - **V (Final Outcome):** `=IF(ISBLANK(Q2), O2, IF(T2=TRUE, "WIN", IF(U2=TRUE, "LOSS", "EXPIRED/CLOSED")))`

### 2. Google Service Account
1. Go to Google Cloud Console → IAM & Admin → Service Accounts
2. Create a new service account
3. Download the JSON key file
4. Rename it to `service_account.json` and place it in the `/signal-eval/` folder
5. Share the Google Sheet with the service account email (Editor access)

### 3. Install Dependencies
```bash
pip install gspread oauth2client
```

### 4. Run the Parser
```bash
cd /path/to/signal-eval
python3 signal_parser.py
```

## How to Use with Multiple Agents

1. Run your daily agent task (e.g. Grok, Claude, Gemini).
2. Ensure the `"agent"` field matches the benchmarking naming conventions exactly (e.g., `"grok-build"`).
3. Copy the **entire response** (including the `===START_SIGNAL=== ... ===END_SIGNAL===` block).
4. Save it as a `.txt` file in the `signals/incoming/` folder.
5. Run `signal_parser.py`.
6. Data will dynamically map and log into your Google Sheet, preserving all Q-V formulas!

## Notes
- The parser determines the next row by strictly counting the `id` column (Column A).
- Only Columns A:P are modified, keeping your evaluation formulas perfectly safe.
- Failed files go to `errors/` with logging.

Created for consistent signal tracking and performance analysis.
