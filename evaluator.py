#!/usr/bin/env python3
"""
Automated evaluator for open trading positions.

An OPEN signal can finish at TP, SL, time expiry, or without being filled.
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

def get_open_signals(conn, target_market="all"):
    """Return all OPEN positions for the requested market."""
    cursor = conn.cursor()
    if target_market == "all":
        cursor.execute('''
            SELECT id, market, asset, direction, entry, tp_1, sl, timestamp, expires_at
            FROM signals
            WHERE status = 'OPEN'
        ''')
    else:
        cursor.execute('''
            SELECT id, market, asset, direction, entry, tp_1, sl, timestamp, expires_at
            FROM signals
            WHERE status = 'OPEN' AND market = ?
        ''', (target_market,))
    return cursor.fetchall()


def parse_iso_time(time_str):
    """Parse a timezone-aware ISO-8601 timestamp and normalize it to UTC."""
    if not isinstance(time_str, str) or not time_str.strip():
        raise ValueError("timestamp must be a non-empty ISO-8601 string")

    time_str = time_str.strip()
    if time_str.endswith("Z"):
        time_str = time_str[:-1] + "+00:00"
    parsed = datetime.datetime.fromisoformat(time_str)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamp must include a UTC offset or Z suffix")
    return parsed.astimezone(timezone.utc)


def get_due_open_signals(conn, target_market="all", now=None):
    """Return OPEN positions whose expiry is equal to or earlier than ``now``."""
    now = now or datetime.datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("current time must be timezone-aware")
    now = now.astimezone(timezone.utc)

    due_signals = []
    for signal in get_open_signals(conn, target_market):
        try:
            expires_at = parse_iso_time(signal[8])
        except (TypeError, ValueError) as exc:
            logger.error(
                "Cannot evaluate expiry for OPEN position %s: %s",
                signal[0],
                exc,
            )
            continue

        if now >= expires_at:
            due_signals.append(signal)

    return due_signals


def fetch_crypto_candles(asset, start_time_str, end_time_str):
    """Fetch 1m candles from CCXT (Binance)."""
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
            # A candle stamped at the expiry boundary contains price action from
            # after the position must already be closed.
            if candle_time >= end_dt:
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
    """Fetch 1m candles from yfinance."""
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
            if candle_time >= end_dt:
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

def expired_result(signal, candles):
    """Build the unconditional time-expiry result for a due position."""
    sig_id, market, asset, direction, entry, tp_1, sl, timestamp, expires_at = signal
    exit_price = candles[-1].get("close") if candles else None
    if exit_price is None:
        logger.warning(
            "No expiry price available for %s; closing as EXPIRED with unknown PnL.",
            sig_id,
        )

    return {
        "id": sig_id,
        "exit_price": exit_price,
        "exit_time": expires_at,
        "hit_tp": 0,
        "hit_sl": 0,
        "final_outcome": "EXPIRED",
        "direction": direction,
        "entry": entry,
    }


def not_filled_result(signal):
    """Build the result for a limit order whose entry was never touched."""
    sig_id, market, asset, direction, entry, tp_1, sl, timestamp, expires_at = signal
    return {
        "id": sig_id,
        "exit_price": entry,
        "exit_time": expires_at,
        "hit_tp": 0,
        "hit_sl": 0,
        "final_outcome": "NOT_FILLED",
        "direction": direction,
        "entry": entry,
    }


def evaluate_signal(signal, candles):
    """
    Apply the conservative Wick Method after verifying the limit-order fill.

    This function is called only after the position is due. If neither barrier
    was touched after entry, the filled position expires. If valid candles never
    touch entry, the order closes as NOT_FILLED. Missing data remains EXPIRED
    with unknown PnL because it cannot prove that entry was never touched.
    signal = (id, market, asset, direction, entry, tp_1, sl, timestamp, expires_at)
    """
    sig_id, market, asset, direction, entry, tp_1, sl, timestamp, expires_at = signal

    if not candles:
        return expired_result(signal, candles)

    is_filled = False
    try:
        for c in candles:
            high = c["high"]
            low = c["low"]
            candle_time = c["time"]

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
                hit_tp = high >= tp_1
                hit_sl = low <= sl
            elif direction == "SHORT":
                hit_tp = low <= tp_1
                hit_sl = high >= sl

            # If one candle touches both barriers, assume the stop hit first.
            if hit_tp and hit_sl:
                return {
                    "id": sig_id,
                    "exit_price": sl,
                    "exit_time": candle_time,
                    "hit_tp": 0,
                    "hit_sl": 1,
                    "final_outcome": "LOSS",
                    "direction": direction,
                    "entry": entry,
                }
            if hit_tp:
                return {
                    "id": sig_id,
                    "exit_price": tp_1,
                    "exit_time": candle_time,
                    "hit_tp": 1,
                    "hit_sl": 0,
                    "final_outcome": "WIN",
                    "direction": direction,
                    "entry": entry,
                }
            if hit_sl:
                return {
                    "id": sig_id,
                    "exit_price": sl,
                    "exit_time": candle_time,
                    "hit_tp": 0,
                    "hit_sl": 1,
                    "final_outcome": "LOSS",
                    "direction": direction,
                    "entry": entry,
                }
    except (KeyError, TypeError, ValueError) as exc:
        logger.error(
            "Invalid price data for due position %s: %s. Applying time expiry.",
            sig_id,
            exc,
        )
        return expired_result(signal, [])

    if not is_filled:
        return not_filled_result(signal)

    return expired_result(signal, candles)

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
    
    # An expired position can still close when its exit price is unavailable.
    # Preserve that uncertainty instead of manufacturing a zero return.
    if exit_price is None or entry is None:
        pnl_pct = None
    elif direction == "LONG":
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
        WHERE id = ? AND status = 'OPEN'
    ''', (exit_price, exit_time, pnl_pct, hit_tp, hit_sl, final_outcome, sig_id))
    conn.commit()
    if cursor.rowcount == 0:
        logger.warning("Skipped %s because it is no longer OPEN.", sig_id)
        return

    pnl_display = "unknown" if pnl_pct is None else f"{pnl_pct * 100:.2f}%"
    logger.info("Updated %s: %s (PnL: %s)", sig_id, final_outcome, pnl_display)

def main():
    parser = argparse.ArgumentParser(description="Phase 2.5 Automated Evaluator")
    parser.add_argument("--market", choices=["crypto", "equities", "all"], default="all", help="Target market to evaluate")
    args = parser.parse_args()
    
    logger.info(f"=== Evaluator Started (Market: {args.market}) ===")
    
    if not os.path.exists(DB_FILE):
        logger.error(f"Database {DB_FILE} not found.")
        return
        
    conn = sqlite3.connect(DB_FILE, timeout=30)
    try:
        now = datetime.datetime.now(timezone.utc)
        signals = get_due_open_signals(conn, args.market, now=now)

        if not signals:
            logger.info("No OPEN positions are due for expiry.")

        for sig in signals:
            sig_id, market, asset, direction, entry, tp_1, sl, timestamp, expires_at = sig
            logger.info("Evaluating due position %s (%s)", sig_id, asset)

            normalized_market = market.lower() if isinstance(market, str) else ""
            if normalized_market == 'crypto':
                candles = fetch_crypto_candles(asset, timestamp, expires_at)
            elif normalized_market == 'equities':
                candles = fetch_equities_candles(asset, timestamp, expires_at)
            else:
                logger.warning(
                    "Unknown market %s for %s; closing by time without price data.",
                    market,
                    sig_id,
                )
                candles = []

            eval_result = evaluate_signal(sig, candles)
            update_db(conn, eval_result)
            time.sleep(1)  # small delay for rate limits
    finally:
        conn.close()

    logger.info("=== Evaluator Finished ===")

if __name__ == "__main__":
    main()
