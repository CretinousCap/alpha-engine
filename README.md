# signal-eval - Phase 1 Ingestion Engine

Lightweight Python system that extracts structured trading signals from AI chat outputs and appends them to Google Sheets.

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

## Setup Instructions

### 1. Google Sheets Setup
1. Create a new Google Sheet named exactly: **signal-eval**
2. Create a tab/sheet named exactly: **signals**
3. Add these column headers in row 1 (exact order):
   ```
   id, agent, market, timestamp, market_regime, asset, direction, confidence, entry, tp_1, tp_2, sl, expires_at, expected_move, status, reasoning
   ```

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

You can run this via cron job for automation.

## How to Use with Grok (or other AIs)

1. Run your daily Grok task (Crypto or Equities).
2. Copy the **entire response** (including the `===START_SIGNAL=== ... ===END_SIGNAL===` block).
3. Save it as a `.txt` file in the `signals/incoming/` folder.
4. Run `signal_parser.py`.
5. Data appears automatically in your Google Sheet.

## Notes
- The parser is robust to markdown code fences.
- Status is hardcoded to "OPEN" on ingestion.
- Failed files go to `errors/` with logging.
- Designed to be run daily or on-demand.

Created for consistent signal tracking and performance analysis.
