#!/usr/bin/env python3
"""
Phase 3.1: Equities 1m Data Lake Archiver
Downloads 7 days of 1-minute historical data from Yahoo Finance,
partitions it by month (YYYY-MM), and merges into Parquet files with deduplication.
"""

import os
import logging
import argparse
import pandas as pd
import yfinance as yf

# ==================== CONFIG ====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data", "equities", "1m")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def fetch_and_archive(ticker):
    logger.info(f"Fetching 7d of 1m data for {ticker}...")
    try:
        t = yf.Ticker(ticker)
        df = t.history(period="7d", interval="1m")
        
        if df.empty:
            logger.warning(f"No data returned for {ticker}.")
            return
            
        # Timezone Enforcement
        if df.index.tz is None:
            df.index = df.index.tz_localize('UTC')
        else:
            df.index = df.index.tz_convert('UTC')
            
        # Monthly Partitioning
        df['year_month'] = df.index.strftime('%Y-%m')
        
        ticker_dir = os.path.join(DATA_DIR, ticker)
        os.makedirs(ticker_dir, exist_ok=True)
        
        for ym, group_df in df.groupby('year_month'):
            group_df = group_df.drop(columns=['year_month'])
            
            parquet_path = os.path.join(ticker_dir, f"{ym}.parquet")
            
            if os.path.exists(parquet_path):
                # Read existing data
                existing_df = pd.read_parquet(parquet_path)
                original_len = len(existing_df)
                
                # Merge & Deduplicate
                merged_df = pd.concat([existing_df, group_df])
                merged_df = merged_df.sort_index()
                merged_df = merged_df[~merged_df.index.duplicated(keep='last')]
                
                added_rows = len(merged_df) - original_len
                logger.info(f"[{ticker}] {ym}: Updated existing file. Added {added_rows} new rows (Total: {len(merged_df)}).")
            else:
                merged_df = group_df.sort_index()
                logger.info(f"[{ticker}] {ym}: Created new partition file with {len(merged_df)} rows.")
                
            # Save
            merged_df.to_parquet(parquet_path, engine='pyarrow', compression='snappy')
            
    except Exception as e:
        logger.error(f"Failed to archive data for {ticker}: {e}")

def main():
    parser = argparse.ArgumentParser(description="Archive 1m Equities Data to Data Lake")
    parser.add_argument("--tickers", nargs='+', default=["AAPL", "MSFT", "NVDA", "TSLA"], help="List of tickers to archive")
    args = parser.parse_args()
    
    logger.info(f"=== Equities 1m Archiver Started ===")
    logger.info(f"Target Tickers: {args.tickers}")
    
    for ticker in args.tickers:
        fetch_and_archive(ticker.upper())
        
    logger.info(f"=== Archiver Finished ===")

if __name__ == "__main__":
    main()
