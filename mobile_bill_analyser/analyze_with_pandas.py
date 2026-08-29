#!/usr/bin/env python3
"""
Advanced Bill Analysis using pandas
===================================

Analyzes the CSV files created by analyze_bill.py and provides detailed insights.

Usage:
    source ~/Projects/scripts/.venv/bin/activate
    python mobile_bill_analyser/analyze_with_pandas.py
"""

import os
import glob
import pandas as pd
import sys

# Ensure venv packages are available
venv_site = '/home/peterm/Projects/scripts/.venv/lib/python3.10/site-packages'
if os.path.exists(venv_site) and venv_site not in sys.path:
    sys.path.insert(0, venv_site)


def parse_hungarian_number(num_str):
    """Parse Hungarian number format."""
    if pd.isna(num_str) or num_str in ('0,00', '0', '0,0', '-', ' '):
        return 0.0
    cleaned = str(num_str).replace('.', '').replace(',', '.')
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def load_all_data():
    """Load all CSV files from the directory."""
    csv_files = glob.glob(os.path.join(os.path.dirname(__file__), 'bill_*.csv'))
    csv_files = [f for f in csv_files if 'combined' not in f]
    
    if not csv_files:
        print("No CSV files found! Run analyze_bill.py first.")
        sys.exit(1)
    
    # Load all CSVs
    all_dfs = []
    for f in csv_files:
        df = pd.read_csv(f)
        all_dfs.append(df)
    
    combined = pd.concat(all_dfs, ignore_index=True)
    return combined, all_dfs


def main():
    script_dir = os.path.dirname(__file__)
    os.chdir(script_dir)
    
    print("=" * 80)
    print("BILL ANALYSIS WITH PANDAS")
    print("=" * 80)
    print()
    
    # Load data
    print("Loading data...")
    combined_df, individual_dfs = load_all_data()
    
    # Convert Cost column to numeric
    combined_df['Cost (Ft)'] = pd.to_numeric(combined_df['Cost (Ft)'], errors='coerce')
    
    print(f"Total records: {len(combined_df):,}")
    print()
    
    # ========================================================================
    # 1. OVERVIEW BY PHONE NUMBER
    # ========================================================================
    print("=" * 80)
    print("1. OVERVIEW BY PHONE NUMBER")
    print("=" * 80)
    
    phone_summary = combined_df.groupby(['Caller Phone', 'Package']).agg({
        'Cost (Ft)': ['sum', 'count', 'mean'],
        'Called Number': 'nunique'
    }).round(2)
    phone_summary.columns = ['Total Cost', 'Total Calls', 'Avg Cost/Call', 'Unique Numbers Called']
    phone_summary = phone_summary.sort_values('Total Cost', ascending=False)
    
    print(phone_summary.to_string())
    print()
    
    # ========================================================================
    # 2. COST BY NETWORK
    # ========================================================================
    print("=" * 80)
    print("2. COST BY NETWORK (calls that cost money)")
    print("=" * 80)
    
    costly_df = combined_df[combined_df['Cost (Ft)'] > 0]
    
    if len(costly_df) > 0:
        network_summary = costly_df.groupby('Network').agg({
            'Cost (Ft)': ['sum', 'count', 'mean'],
            'Caller Phone': 'nunique'
        }).round(2)
        network_summary.columns = ['Total Cost', 'Total Calls', 'Avg Cost/Call', 'Phones Involved']
        network_summary = network_summary.sort_values('Total Cost', ascending=False)
        
        print(network_summary.to_string())
        print()
        
        # Percentage breakdown
        total_cost = costly_df['Cost (Ft)'].sum()
        network_pct = costly_df.groupby('Network')['Cost (Ft)'].sum() / total_cost * 100
        print("Percentage of total extra cost by network:")
        for network, pct in network_pct.sort_values(ascending=False).items():
            print(f"  {network}: {pct:.1f}%")
        print()
    else:
        print("No costly calls found!")
        print()
    
    # ========================================================================
    # 3. TOP EXPENSIVE CALLED NUMBERS
    # ========================================================================
    print("=" * 80)
    print("3. TOP 20 MOST EXPENSIVE CALLED NUMBERS")
    print("=" * 80)
    
    if len(costly_df) > 0:
        called_summary = costly_df.groupby('Called Number').agg({
            'Cost (Ft)': ['sum', 'count'],
            'Network': 'first',
            'Service Type': 'first'
        }).round(2)
        called_summary.columns = ['Total Cost', 'Call Count', 'Network', 'Service Type']
        called_summary = called_summary.sort_values('Total Cost', ascending=False).head(20)
        
        # Add percentage
        called_summary['% of Total'] = (called_summary['Total Cost'] / total_cost * 100).round(1)
        
        print(called_summary.to_string())
        print()
    
    # ========================================================================
    # 4. COST BY SERVICE TYPE
    # ========================================================================
    print("=" * 80)
    print("4. COST BY SERVICE TYPE")
    print("=" * 80)
    
    if len(costly_df) > 0:
        service_summary = costly_df.groupby('Service Type').agg({
            'Cost (Ft)': ['sum', 'count', 'mean']
        }).round(2)
        service_summary.columns = ['Total Cost', 'Total Calls', 'Avg Cost/Call']
        service_summary = service_summary.sort_values('Total Cost', ascending=False)
        
        print(service_summary.to_string())
        print()
    
    # ========================================================================
    # 5. DETAILED ANALYSIS OF THE BIGGEST COST DRIVER
    # ========================================================================
    print("=" * 80)
    print("5. DETAILED ANALYSIS: BIGGEST COST DRIVER")
    print("=" * 80)
    
    if len(costly_df) > 0:
        # Find the most expensive called number
        top_called = costly_df.groupby('Called Number')['Cost (Ft)'].sum().idxmax()
        top_called_df = costly_df[costly_df['Called Number'] == top_called]
        
        print(f"Most expensive number: {top_called}")
        print(f"Total cost: Ft {top_called_df['Cost (Ft)'].sum():,.2f}")
        print(f"Total calls: {len(top_called_df)}")
        print()
        
        # Breakdown by caller
        print("Breakdown by caller phone:")
        caller_breakdown = top_called_df.groupby('Caller Phone').agg({
            'Cost (Ft)': 'sum',
            'Called Number': 'count'
        }).round(2)
        caller_breakdown.columns = ['Cost', 'Calls']
        print(caller_breakdown.to_string())
        print()
        
        # Breakdown by date
        print("Breakdown by date (top 10 days):")
        date_breakdown = top_called_df.groupby('Date').agg({
            'Cost (Ft)': 'sum',
            'Called Number': 'count'
        }).round(2).sort_values('Cost (Ft)', ascending=False).head(10)
        date_breakdown.columns = ['Cost', 'Calls']
        print(date_breakdown.to_string())
        print()
        
        # Duration analysis
        print("Duration analysis:")
        # Filter for rows with time-based duration (HH:MM:SS)
        time_duration_df = top_called_df[top_called_df['Duration'].str.contains(':')]
        if len(time_duration_df) > 0:
            print(f"  Calls with time duration: {len(time_duration_df)}")
            # Extract total minutes
            def duration_to_minutes(d):
                if pd.isna(d):
                    return 0
                if ':' in str(d):
                    parts = str(d).split(':')
                    if len(parts) == 3:
                        return int(parts[0]) * 60 + int(parts[1]) + int(parts[2]) / 60
                    elif len(parts) == 2:
                        return int(parts[0]) + int(parts[1]) / 60
                return 0
            
            time_duration_df['Minutes'] = time_duration_df['Duration'].apply(duration_to_minutes)
            total_minutes = time_duration_df['Minutes'].sum()
            print(f"  Total call duration: {total_minutes:.1f} minutes ({total_minutes/60:.1f} hours)")
            print(f"  Avg duration per call: {time_duration_df['Minutes'].mean():.1f} minutes")
        print()
    
    # ========================================================================
    # 6. COST BY DATE
    # ========================================================================
    print("=" * 80)
    print("6. COST BY DATE (Top 10 days)")
    print("=" * 80)
    
    if len(costly_df) > 0:
        date_costs = costly_df.groupby('Date').agg({
            'Cost (Ft)': 'sum',
            'Called Number': 'count'
        }).round(2).sort_values('Cost (Ft)', ascending=False).head(10)
        date_costs.columns = ['Cost', 'Calls']
        print(date_costs.to_string())
        print()
    
    # ========================================================================
    # 7. FREE VS PAID CALLS
    # ========================================================================
    print("=" * 80)
    print("7. FREE VS PAID CALLS")
    print("=" * 80)
    
    free_df = combined_df[combined_df['Cost (Ft)'] == 0]
    paid_df = combined_df[combined_df['Cost (Ft)'] > 0]
    
    print(f"Free calls: {len(free_df):,} ({100*len(free_df)/len(combined_df):.1f}%)")
    print(f"Paid calls: {len(paid_df):,} ({100*len(paid_df)/len(combined_df):.1f}%)")
    print(f"Total extra cost: Ft {paid_df['Cost (Ft)'].sum():,.2f}")
    print()
    
    # ========================================================================
    # 8. KEY INSIGHTS AND RECOMMENDATIONS
    # ========================================================================
    print("=" * 80)
    print("8. KEY INSIGHTS AND RECOMMENDATIONS")
    print("=" * 80)
    
    if len(costly_df) > 0:
        total_extra_cost = costly_df['Cost (Ft)'].sum()
        
        # Find the top cost driver
        top_network = costly_df.groupby('Network')['Cost (Ft)'].sum().idxmax()
        top_network_cost = costly_df.groupby('Network')['Cost (Ft)'].sum().max()
        top_network_pct = top_network_cost / total_extra_cost * 100
        
        print(f"1. {top_network_pct:.1f}% of extra charges came from calls to {top_network} network")
        print()
        
        # Find top called number
        top_called = costly_df.groupby('Called Number')['Cost (Ft)'].sum().idxmax()
        top_called_cost = costly_df.groupby('Called Number')['Cost (Ft)'].sum().max()
        top_called_pct = top_called_cost / total_extra_cost * 100
        top_called_count = len(costly_df[costly_df['Called Number'] == top_called])
        
        print(f"2. {top_called_pct:.1f}% of ALL extra charges ({top_called_cost:,.2f} Ft) came from")
        print(f"   {top_called_count} calls to a single number: {top_called}")
        print()
        
        # Find top service type
        top_service = costly_df.groupby('Service Type')['Cost (Ft)'].sum().idxmax()
        top_service_cost = costly_df.groupby('Service Type')['Cost (Ft)'].sum().max()
        top_service_pct = top_service_cost / total_extra_cost * 100
        
        print(f"3. {top_service_pct:.1f}% of extra charges came from {top_service}")
        print()
        
        # Identify the phone with highest cost
        top_phone = costly_df.groupby('Caller Phone')['Cost (Ft)'].sum().idxmax()
        top_phone_cost = costly_df.groupby('Caller Phone')['Cost (Ft)'].sum().max()
        top_phone_pct = top_phone_cost / total_extra_cost * 100
        
        print(f"4. Phone {top_phone} was responsible for {top_phone_pct:.1f}% of all extra charges")
        print(f"   (Ft {top_phone_cost:,.2f} out of Ft {total_extra_cost:,.2f})")
        print()
        
        print("RECOMMENDATIONS:")
        print(f"  - Monitor calls to {top_called} from phone {top_phone}")
        print(f"  - Consider changing plan to include {top_network} calls")
        print(f"  - Use messaging apps for cross-network calls to save ~Ft {total_extra_cost:,.0f}/month")
    
    print()
    print("=" * 80)
    print("Analysis complete!")
    print("=" * 80)


if __name__ == '__main__':
    main()
