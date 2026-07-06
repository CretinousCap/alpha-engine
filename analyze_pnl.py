#!/usr/bin/env python3
"""
Phase 4.1: PnL Analyzer (Bug Fixes)
Summarizes the performance of LLM agents from signals.db.
Applies realistic fees and generates leaderboards.
"""

import os
import sqlite3
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "signals.db")
NON_EXECUTED_OUTCOMES = {"NOT_FILLED", "DATA_MISSING"}

def calculate_net_pnl(row):
    gross_pct = row['pnl_pct']
    if pd.isna(row['exit_price']) or pd.isna(gross_pct):
        return pd.Series([float("nan"), float("nan")])

    market = row['market'].lower() if isinstance(row['market'], str) else ''
    outcome = row['final_outcome']

    # 1. FIX: Do not deduct fees for non-filled or missing data trades
    if outcome in NON_EXECUTED_OUTCOMES:
        net_pct = 0.0
        hl_speculative_net_pct = 0.0
    else:
        if market == 'crypto':
            net_pct = gross_pct - 0.0008
            hl_speculative_net_pct = gross_pct - 0.0008 # Unchanged for crypto
        elif market == 'equities':
            net_pct = gross_pct - 0.0010
            hl_speculative_net_pct = gross_pct - 0.000156
        else:
            net_pct = gross_pct
            hl_speculative_net_pct = gross_pct
        
    # Baseline position: $1000
    net_dollar = 1000 * net_pct
    hl_speculative_net_dollar = 1000 * hl_speculative_net_pct
    
    return pd.Series([net_dollar, hl_speculative_net_dollar])


def add_execution_metrics(df):
    """Mark only rows with complete exit data as executed or eligible wins."""
    has_exit_data = df['exit_price'].notna() & df['pnl_pct'].notna()
    is_terminal_execution = ~df['final_outcome'].isin(NON_EXECUTED_OUTCOMES)

    result = df.copy()
    result['is_executed'] = has_exit_data & is_terminal_execution
    result['is_win'] = result['is_executed'] & (result['final_outcome'] == 'WIN')
    return result


def main():
    if not os.path.exists(DB_FILE):
        print(f"Database not found: {DB_FILE}")
        return
        
    conn = sqlite3.connect(DB_FILE)
    df = pd.read_sql_query("SELECT * FROM signals WHERE status = 'CLOSED'", conn)
    conn.close()
    
    if df.empty:
        print("No CLOSED signals found in the database.")
        return
        
    # Apply fee models
    df[['net_pnl', 'hl_speculative_net_pnl']] = df.apply(calculate_net_pnl, axis=1)
    df = add_execution_metrics(df)
    
    print("\n" + "="*80)
    print("                 ALPHA-ENGINE PNL ANALYZER")
    print("="*80)
    
    def format_group(group_cols, title):
        print(f"\n--- {title} ---")
        # 4. FIX: Use dropna=False to prevent silent row drops
        grp = df.groupby(group_cols, dropna=False).agg(
            Total_Generated=('id', 'count'),
            Executed_Trades=('is_executed', 'sum'),
            Wins=('is_win', 'sum'),
            Net_PnL=('net_pnl', 'sum'),
            HL_Spec_Net_PnL=('hl_speculative_net_pnl', 'sum')
        ).reset_index()
        
        # 2. FIX: Calculate win rate based only on executed trades
        grp['Win_Rate'] = grp.apply(
            lambda x: f"{(x['Wins'] / x['Executed_Trades'] * 100):.1f}%" if x['Executed_Trades'] > 0 else "N/A", axis=1
        )
        grp['Net_PnL'] = grp['Net_PnL'].map("${:.2f}".format)
        return grp

    # 1. Leaderboard by AI Model
    model_group = format_group(['llm_model', 'thinking_effort'], "LEADERBOARD BY AI MODEL & THINKING EFFORT")
    model_group['HL_Spec_Net_PnL'] = model_group['HL_Spec_Net_PnL'].map("${:.2f}".format)
    model_group = model_group[['llm_model', 'thinking_effort', 'Total_Generated', 'Executed_Trades', 'Win_Rate', 'Net_PnL', 'HL_Spec_Net_PnL']]
    print(model_group.to_string(index=False))
    
    # 2. Leaderboard by Asset
    asset_group = format_group(['asset'], "PERFORMANCE BY ASSET")
    asset_group = asset_group[['asset', 'Total_Generated', 'Executed_Trades', 'Win_Rate', 'Net_PnL']]
    print(asset_group.to_string(index=False))
    
    # 3. Leaderboard by Direction
    dir_group = format_group(['direction'], "PERFORMANCE BY DIRECTION")
    dir_group = dir_group[['direction', 'Total_Generated', 'Executed_Trades', 'Win_Rate', 'Net_PnL']]
    print(dir_group.to_string(index=False))
    
    print("\n" + "="*80 + "\n")

if __name__ == "__main__":
    main()
