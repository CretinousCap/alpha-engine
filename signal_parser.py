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

import sqlite3

# ==================== CONFIG ====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INCOMING_DIR = os.path.join(BASE_DIR, "signals", "incoming")
PROCESSED_DIR = os.path.join(BASE_DIR, "signals", "processed")
ERRORS_DIR = os.path.join(BASE_DIR, "signals", "errors")

# SQLite DB
DB_FILE = os.path.join(BASE_DIR, "signals.db")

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

# ==================== SQLITE DB SETUP ====================
def init_db():
    """Initialize the SQLite database and create table if it doesn't exist."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS signals (
            id TEXT PRIMARY KEY,
            agent TEXT,
            llm_model TEXT,
            thinking_effort TEXT,
            market TEXT,
            timestamp TEXT,
            market_regime TEXT,
            asset TEXT,
            direction TEXT,
            confidence REAL,
            entry REAL,
            tp_1 REAL,
            tp_2 REAL,
            sl REAL,
            expires_at TEXT,
            expected_move TEXT,
            status TEXT,
            reasoning TEXT,
            exit_price REAL,
            exit_time TEXT,
            pnl_pct REAL,
            hit_tp BOOLEAN,
            hit_sl BOOLEAN,
            final_outcome TEXT
        )
    ''')
    conn.commit()
    conn.close()

def insert_into_db(flattened_rows):
    """Insert rows into the SQLite signals table."""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        extended_rows = []
        for row in flattened_rows:
            # Flattened row currently has 18 items. We need 24.
            # Append 6 NULLs for the evaluation columns.
            extended_row = tuple(row) + (None, None, None, None, None, None)
            extended_rows.append(extended_row)
            
        cursor.executemany('''
            INSERT OR REPLACE INTO signals 
            (id, agent, llm_model, thinking_effort, market, timestamp, market_regime, asset, direction, confidence, entry, tp_1, tp_2, sl, expires_at, expected_move, status, reasoning, exit_price, exit_time, pnl_pct, hit_tp, hit_sl, final_outcome)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', extended_rows)
        
        conn.commit()
        conn.close()
        logger.info(f"Successfully inserted {len(flattened_rows)} rows into SQLite DB.")
    except Exception as e:
        logger.error(f"Failed to insert into SQLite DB: {e}")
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
    llm_model = signal_data.get("llm_model", "unknown")
    thinking_effort = signal_data.get("thinking_effort", "unknown")
    market = signal_data.get("market", "unknown")
    timestamp = signal_data.get("timestamp", datetime.utcnow().isoformat() + "Z")
    market_regime = signal_data.get("market_regime", "")

    for sig in signal_data.get("signals", []):
        row = [
            sig.get("id", f"{agent}_{market}_{timestamp}_{sig.get('asset', 'UNKNOWN')}"),
            agent,
            llm_model,
            thinking_effort,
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
    if os.path.exists(DB_FILE):
        os.remove(DB_FILE)
        logger.info("Removed old SQLite DB to apply schema upgrade.")
        
    for d in [INCOMING_DIR, PROCESSED_DIR, ERRORS_DIR]:
        if not os.path.exists(d):
            os.makedirs(d, exist_ok=True)
            logger.info(f"Created directory: {d}")

    files = [f for f in os.listdir(INCOMING_DIR) if f.endswith((".txt", ".json", ".md"))]
    
    if not files:
        logger.info("No files found in incoming directory. Exiting.")
        return

    try:
        init_db()
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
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
                insert_into_db(flattened_rows)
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