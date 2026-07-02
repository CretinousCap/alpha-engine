#!/usr/bin/env python3
"""
signal-eval Phase 1 Ingestion Engine
Parses AI-generated trading signals from text files and appends to Google Sheets.
"""

import os
import re
import json
import shutil
import logging
from datetime import datetime

import gspread
from oauth2client.service_account import ServiceAccountCredentials

# ==================== CONFIG ====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INCOMING_DIR = os.path.join(BASE_DIR, "signals", "incoming")
PROCESSED_DIR = os.path.join(BASE_DIR, "signals", "processed")
ERRORS_DIR = os.path.join(BASE_DIR, "signals", "errors")

# Google Sheets
SPREADSHEET_NAME = "signal-eval"
WORKSHEET_NAME = "signals"

# Service Account Key (place your JSON key file here)
SERVICE_ACCOUNT_FILE = os.path.join(BASE_DIR, "service_account.json")

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(BASE_DIR, "signal_parser.log")),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ==================== GOOGLE SHEETS SETUP ====================
def get_gspread_client():
    """Authenticate and return gspread client."""
    if not os.path.exists(SERVICE_ACCOUNT_FILE):
        raise FileNotFoundError(f"Service account key not found at: {SERVICE_ACCOUNT_FILE}")
    
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive"
    ]
    creds = ServiceAccountCredentials.from_json_keyfile_name(SERVICE_ACCOUNT_FILE, scope)
    return gspread.authorize(creds)

def append_to_sheet(client, flattened_rows):
    """Append rows to the signals worksheet."""
    try:
        spreadsheet = client.open(SPREADSHEET_NAME)
        worksheet = spreadsheet.worksheet(WORKSHEET_NAME)
        
        # 1. Find the first empty row by checking the length of ONLY Column A
        next_row = len(worksheet.col_values(1)) + 1
        
        # 2. Update the specific cell range to preserve formulas in Columns Q-V
        end_row = next_row + len(flattened_rows) - 1
        cell_range = f"A{next_row}:P{end_row}"
        
        try:
            # For gspread < 6.0
            worksheet.update(cell_range, flattened_rows, value_input_option="USER_ENTERED")
        except TypeError:
            # For gspread >= 6.0, where argument order changed to update(values, range_name, ...)
            worksheet.update(flattened_rows, cell_range, value_input_option="USER_ENTERED")
            
        logger.info(f"Successfully appended {len(flattened_rows)} rows to Google Sheet starting at row {next_row}.")
    except Exception as e:
        logger.error(f"Failed to append to Google Sheet: {e}")
        raise

# ==================== SIGNAL EXTRACTION ====================
DELIMITER_START = "===START_SIGNAL==="
DELIMITER_END = "===END_SIGNAL==="

def extract_signal_block(text: str) -> str:
    """Extract content strictly between delimiters."""
    pattern = re.compile(
        rf"{re.escape(DELIMITER_START)}\s*(.*?)\s*{re.escape(DELIMITER_END)}",
        re.DOTALL
    )
    match = pattern.search(text)
    if match:
        return match.group(1).strip()
    return None

def clean_json_string(raw_json: str) -> str:
    """Remove markdown code fences and clean the JSON string."""
    cleaned = re.sub(r"```(?:json)?\s*", "", raw_json)
    cleaned = re.sub(r"\s*```", "", cleaned)
    return cleaned.strip()

def parse_signal_file(filepath: str):
    """Read file, extract and parse JSON signal."""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        signal_block = extract_signal_block(content)
        if not signal_block:
            logger.warning(f"No signal delimiters found in {filepath}")
            return None

        cleaned = clean_json_string(signal_block)
        signal_data = json.loads(cleaned)
        return signal_data

    except json.JSONDecodeError as e:
        logger.error(f"JSON parsing failed for {filepath}: {e}")
        return None
    except Exception as e:
        logger.error(f"Error processing {filepath}: {e}")
        return None

# ==================== DATA FLATTENING ====================
def flatten_signal(signal_data: dict, source_file: str = "") -> list:
    """
    Flatten the signal JSON into rows matching the required column order.
    Column order: [id, agent, market, timestamp, market_regime, asset, direction, confidence, entry, tp_1, tp_2, sl, expires_at, expected_move, status, reasoning]
    """
    rows = []
    agent = signal_data.get("agent", "unknown")
    market = signal_data.get("market", "unknown")
    timestamp = signal_data.get("timestamp", datetime.utcnow().isoformat() + "Z")
    market_regime = signal_data.get("market_regime", "")

    for sig in signal_data.get("signals", []):
        row = [
            sig.get("id", f"{agent}_{market}_{timestamp}_{sig.get('asset', 'UNKNOWN')}"),
            agent,
            market,
            timestamp,
            market_regime,
            sig.get("asset", ""),
            sig.get("direction", ""),
            sig.get("confidence", ""),
            sig.get("entry", ""),
            sig.get("tp_1", ""),
            sig.get("tp_2", ""),
            sig.get("sl", ""),
            sig.get("expires_at", ""),
            sig.get("expected_move", ""),
            "OPEN",  # Hardcoded status
            sig.get("reasoning", "")
        ]
        rows.append(row)
    
    return rows

# ==================== MAIN PROCESSING ====================
def process_incoming_files():
    """Main loop: scan incoming, parse, append to sheet, move files."""
    if not os.path.exists(INCOMING_DIR):
        os.makedirs(INCOMING_DIR, exist_ok=True)
        logger.info("Created incoming directory.")
        return

    files = [f for f in os.listdir(INCOMING_DIR) if f.endswith((".txt", ".json", ".md"))]
    
    if not files:
        logger.info("No files found in incoming directory. Exiting.")
        return

    try:
        client = get_gspread_client()
    except Exception as e:
        logger.error(f"Google Sheets authentication failed: {e}")
        return

    for filename in files:
        filepath = os.path.join(INCOMING_DIR, filename)
        logger.info(f"Processing: {filename}")

        signal_data = parse_signal_file(filepath)

        if signal_data is None:
            # Move to errors
            shutil.move(filepath, os.path.join(ERRORS_DIR, filename))
            logger.warning(f"Moved {filename} to errors folder.")
            continue

        try:
            flattened_rows = flatten_signal(signal_data, filename)
            if flattened_rows:
                append_to_sheet(client, flattened_rows)
                # Move to processed
                shutil.move(filepath, os.path.join(PROCESSED_DIR, filename))
                logger.info(f"Successfully processed and moved {filename} to processed.")
            else:
                shutil.move(filepath, os.path.join(ERRORS_DIR, filename))
                logger.warning(f"No valid signals found in {filename}. Moved to errors.")
        except Exception as e:
            logger.error(f"Failed to process {filename}: {e}")
            shutil.move(filepath, os.path.join(ERRORS_DIR, filename))

if __name__ == "__main__":
    logger.info("=== signal-eval Parser Started ===")
    process_incoming_files()
    logger.info("=== signal-eval Parser Finished ===")