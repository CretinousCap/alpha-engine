#!/usr/bin/env python3
"""
signal-eval Phase 2 Automated Evaluator
Queries expired signals, fetches 5m OHLCV data, and grades using the Wick Method.
"""

import os
import sqlite3
import logging
import datetime
from datetime import timezone
import time

import ccxt
import yfinance as yf
import argparse

# ==================== CONFIG ====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "signals.db")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(BASE_DIR, "evaluator.log")),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Initialize CCXT Binance exchange
try:
    exchange = ccxt.binance({'enableRateLimit': True})
except Exception as e:
    logger.error(f"Failed to initialize ccxt: {e}")
    exchange = None

def get_expired_open_signals(conn, target_market='all'):
    cursor = conn.cursor()
    now_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    
    if target_market == 'all':
        cursor.execute('''
            SELECT id, market, asset, direction, entry, tp_1, sl, timestamp, expires_at 
            FROM signals 
            WHERE status = 'OPEN' AND expires_at < ?
        ''', (now_utc,))
    else:
        cursor.execute('''
            SELECT id, market, asset, direction, entry, tp_1, sl, timestamp, expires_at 
            FROM signals 
            WHERE status = 'OPEN' AND expires_at < ? AND market = ?
        ''', (now_utc, target_market))
    return cursor.fetchall()

def parse_iso_time(time_str):
    if time_str.endswith("Z"):
        time_str = time_str[:-1] + "+00:00"
    return datetime.datetime.fromisoformat(time_str)

def fetch_crypto_candles(asset, start_time_str, end_time_str):
    """Fetch 5m candles from CCXT (Binance). Return list of dicts: {time, high, low, close}"""
    try:
        start_dt = parse_iso_time(start_time_str)
        end_dt = parse_iso_time(end_time_str)
        since = int(start_dt.timestamp() * 1000)
        
        # Format for CCXT
        symbol = asset
        if "USDT" in asset and not "/" in asset:
            symbol = asset.replace("USDT", "/USDT")
            
        limit = 1000
        ohlcv = exchange.fetch_ohlcv(symbol, timeframe='1m', since=since, limit=limit)
        
        candles = []
        for c in ohlcv:
            timestamp_ms = c[0]
            candle_time = datetime.datetime.fromtimestamp(timestamp_ms/1000.0, tz=datetime.timezone.utc)
            if candle_time > end_dt:
                break
            candles.append({
                "time": candle_time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "high": c[2],
                "low": c[3],
                "close": c[4]
            })
        return candles
    except Exception as e:
        logger.error(f"Error fetching crypto candles for {asset}: {e}")
        return []

def fetch_equities_candles(asset, start_time_str, end_time_str):
    """Fetch 5m candles from yfinance. Return list of dicts: {time, high, low, close}"""
    try:
        start_dt = parse_iso_time(start_time_str)
        end_dt = parse_iso_time(end_time_str)
        
        ticker = yf.Ticker(asset)
        df = ticker.history(interval="1m", start=start_dt.strftime("%Y-%m-%d"), end=(end_dt + datetime.timedelta(days=1)).strftime("%Y-%m-%d"))
        
        candles = []
        for index, row in df.iterrows():
            candle_time = index.tz_convert(datetime.timezone.utc)
            if candle_time < start_dt:
                continue
            if candle_time > end_dt:
                break
            candles.append({
                "time": candle_time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "high": row['High'],
                "low": row['Low'],
                "close": row['Close']
            })
        return candles
    except Exception as e:
        logger.error(f"Error fetching equity candles for {asset}: {e}")
        return []

def evaluate_signal(signal, candles):
    """
    Apply Wick Method with Fill Verification.
    signal = (id, market, asset, direction, entry, tp_1, sl, timestamp, expires_at)
    """
    sig_id, market, asset, direction, entry, tp_1, sl, timestamp, expires_at = signal
    
    if not candles:
        logger.warning(f"No candles fetched for {sig_id}. Marking as DATA_MISSING.")
        return {
            "id": sig_id,
            "exit_price": entry,
            "exit_time": expires_at,
            "hit_tp": 0,
            "hit_sl": 0,
            "final_outcome": "DATA_MISSING",
            "direction": direction,
            "entry": entry
        }
        
    is_filled = False
        
    for c in candles:
        high = c["high"]
        low = c["low"]
        candle_time = c["time"]
        
        # Check for fill if not filled yet
        if not is_filled:
            if direction == "LONG" and low <= entry:
                is_filled = True
            elif direction == "SHORT" and high >= entry:
                is_filled = True
                
            if not is_filled:
                continue
        
        hit_tp = False
        hit_sl = False
        
        if direction == "LONG":
            if high >= tp_1:
                hit_tp = True
            if low <= sl:
                hit_sl = True
        elif direction == "SHORT":
            if low <= tp_1:
                hit_tp = True
            if high >= sl:
                hit_sl = True
                
        # Wick method logic
        if hit_tp and hit_sl:
            return {
                "id": sig_id,
                "exit_price": sl,
                "exit_time": candle_time,
                "hit_tp": 0,
                "hit_sl": 1,
                "final_outcome": "LOSS",
                "direction": direction,
                "entry": entry
            }
        elif hit_tp:
            return {
                "id": sig_id,
                "exit_price": tp_1,
                "exit_time": candle_time,
                "hit_tp": 1,
                "hit_sl": 0,
                "final_outcome": "WIN",
                "direction": direction,
                "entry": entry
            }
        elif hit_sl:
            return {
                "id": sig_id,
                "exit_price": sl,
                "exit_time": candle_time,
                "hit_tp": 0,
                "hit_sl": 1,
                "final_outcome": "LOSS",
                "direction": direction,
                "entry": entry
            }
            
    if not is_filled:
        return {
            "id": sig_id,
            "exit_price": entry,
            "exit_time": expires_at,
            "hit_tp": 0,
            "hit_sl": 0,
            "final_outcome": "NOT_FILLED",
            "direction": direction,
            "entry": entry
        }
            
    # EXPIRED
    final_candle = candles[-1]
    return {
        "id": sig_id,
        "exit_price": final_candle["close"],
        "exit_time": final_candle["time"],
        "hit_tp": 0,
        "hit_sl": 0,
        "final_outcome": "EXPIRED",
        "direction": direction,
        "entry": entry
    }

def update_db(conn, eval_result):
    if not eval_result:
        return
        
    sig_id = eval_result["id"]
    exit_price = eval_result["exit_price"]
    exit_time = eval_result["exit_time"]
    hit_tp = eval_result["hit_tp"]
    hit_sl = eval_result["hit_sl"]
    final_outcome = eval_result["final_outcome"]
    direction = eval_result["direction"]
    entry = eval_result["entry"]
    
    # Calculate PnL %
    if direction == "LONG":
        pnl_pct = (exit_price - entry) / entry if entry else 0
    elif direction == "SHORT":
        pnl_pct = (entry - exit_price) / entry if entry else 0
    else:
        pnl_pct = 0
        
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE signals
        SET status = 'CLOSED',
            exit_price = ?,
            exit_time = ?,
            pnl_pct = ?,
            hit_tp = ?,
            hit_sl = ?,
            final_outcome = ?
        WHERE id = ?
    ''', (exit_price, exit_time, pnl_pct, hit_tp, hit_sl, final_outcome, sig_id))
    conn.commit()
    logger.info(f"Updated {sig_id}: {final_outcome} (PnL: {pnl_pct*100:.2f}%)")

def main():
    parser = argparse.ArgumentParser(description="Phase 2.5 Automated Evaluator")
    parser.add_argument("--market", choices=["crypto", "equities", "all"], default="all", help="Target market to evaluate")
    args = parser.parse_args()
    
    logger.info(f"=== Evaluator Started (Market: {args.market}) ===")
    
    if not os.path.exists(DB_FILE):
        logger.error(f"Database {DB_FILE} not found.")
        return
        
    conn = sqlite3.connect(DB_FILE)
    signals = get_expired_open_signals(conn, args.market)
    
    if not signals:
        logger.info("No expired OPEN signals found.")
    
    for sig in signals:
        sig_id, market, asset, direction, entry, tp_1, sl, timestamp, expires_at = sig
        logger.info(f"Evaluating {sig_id} ({asset})")
        
        if market.lower() == 'crypto':
            candles = fetch_crypto_candles(asset, timestamp, expires_at)
        elif market.lower() == 'equities':
            candles = fetch_equities_candles(asset, timestamp, expires_at)
        else:
            logger.warning(f"Unknown market {market} for {sig_id}")
            continue
            
        eval_result = evaluate_signal(sig, candles)
        update_db(conn, eval_result)
        time.sleep(1) # small delay for rate limits
        
    conn.close()
    logger.info("=== Evaluator Finished ===")

if __name__ == "__main__":
    main()
