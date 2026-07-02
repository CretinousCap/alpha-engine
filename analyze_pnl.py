#!/usr/bin/env python3
"""
Phase 4: PnL Analyzer
Summarizes the performance of LLM agents from signals.db.
Applies realistic fees and generates leaderboards.
"""

import os
import sqlite3
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "signals.db")

def calculate_net_pnl(row):
    gross_pct = row['pnl_pct']
    if gross_pct is None:
        gross_pct = 0.0
        
    market = row['market'].lower() if isinstance(row['market'], str) else ''
    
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
    df['is_win'] = df['final_outcome'] == 'WIN'
    
    print("\n" + "="*70)
    print("                 ALPHA-ENGINE PNL ANALYZER")
    print("="*70)
    
    # 1. Leaderboard by AI Model
    print("\n--- LEADERBOARD BY AI MODEL & THINKING EFFORT ---")
    model_group = df.groupby(['llm_model', 'thinking_effort']).agg(
        Total_Trades=('id', 'count'),
        Wins=('is_win', 'sum'),
        Net_PnL=('net_pnl', 'sum'),
        HL_Spec_Net_PnL=('hl_speculative_net_pnl', 'sum')
    ).reset_index()
    model_group['Win_Rate'] = (model_group['Wins'] / model_group['Total_Trades'] * 100).map("{:.1f}%".format)
    model_group['Net_PnL'] = model_group['Net_PnL'].map("${:.2f}".format)
    model_group['HL_Spec_Net_PnL'] = model_group['HL_Spec_Net_PnL'].map("${:.2f}".format)
    model_group = model_group[['llm_model', 'thinking_effort', 'Total_Trades', 'Win_Rate', 'Net_PnL', 'HL_Spec_Net_PnL']]
    print(model_group.to_string(index=False))
    
    # 2. Leaderboard by Asset
    print("\n--- PERFORMANCE BY ASSET ---")
    asset_group = df.groupby(['asset']).agg(
        Total_Trades=('id', 'count'),
        Wins=('is_win', 'sum'),
        Net_PnL=('net_pnl', 'sum')
    ).reset_index()
    asset_group['Win_Rate'] = (asset_group['Wins'] / asset_group['Total_Trades'] * 100).map("{:.1f}%".format)
    asset_group['Net_PnL'] = asset_group['Net_PnL'].map("${:.2f}".format)
    asset_group = asset_group[['asset', 'Total_Trades', 'Win_Rate', 'Net_PnL']]
    print(asset_group.to_string(index=False))
    
    # 3. Leaderboard by Direction
    print("\n--- PERFORMANCE BY DIRECTION ---")
    dir_group = df.groupby(['direction']).agg(
        Total_Trades=('id', 'count'),
        Wins=('is_win', 'sum'),
        Net_PnL=('net_pnl', 'sum')
    ).reset_index()
    dir_group['Win_Rate'] = (dir_group['Wins'] / dir_group['Total_Trades'] * 100).map("{:.1f}%".format)
    dir_group['Net_PnL'] = dir_group['Net_PnL'].map("${:.2f}".format)
    dir_group = dir_group[['direction', 'Total_Trades', 'Win_Rate', 'Net_PnL']]
    print(dir_group.to_string(index=False))
    
    print("\n" + "="*70 + "\n")

if __name__ == "__main__":
    main()
