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


def duration_to_minutes(d):
    """Convert duration string (HH:MM:SS or MM:SS) to minutes."""
    if pd.isna(d):
        return 0
    if ':' in str(d):
        parts = str(d).split(':')
        if len(parts) == 3:
            return int(parts[0]) * 60 + int(parts[1]) + int(parts[2]) / 60
        elif len(parts) == 2:
            return int(parts[0]) + int(parts[1]) / 60
    return 0


# ============================================================================
# ANALYSIS METHODS
# ============================================================================


def analyze_by_phone(df):
    """Analyze overview by phone number.
    
    Excludes internet traffic entries to count only actual phone calls.
    """
    # Filter out internet traffic to count only actual calls
    calls_df = df[~df['Service Type'].str.contains('Internet', case=False, na=False) &
                  ~df['Service Type'].str.contains('adatforgalom', case=False, na=False)]
    
    phone_summary = calls_df.groupby(['Caller Phone', 'Package']).agg({
        'Cost (Ft)': ['sum', 'count', 'mean'],
        'Called Number': 'nunique'
    }).round(2)
    phone_summary.columns = ['Total Cost', 'Total Calls', 'Avg Cost/Call', 'Unique Numbers Called']
    phone_summary = phone_summary.sort_values('Total Cost', ascending=False)
    return phone_summary


def analyze_by_network(df):
    """Analyze cost by network for calls that cost money."""
    costly_df = df[df['Cost (Ft)'] > 0]
    
    if len(costly_df) == 0:
        return None, None, 0
    
    network_summary = costly_df.groupby('Network').agg({
        'Cost (Ft)': ['sum', 'count', 'mean'],
        'Caller Phone': 'nunique'
    }).round(2)
    network_summary.columns = ['Total Cost', 'Total Calls', 'Avg Cost/Call', 'Phones Involved']
    network_summary = network_summary.sort_values('Total Cost', ascending=False)
    
    total_cost = costly_df['Cost (Ft)'].sum()
    network_pct = costly_df.groupby('Network')['Cost (Ft)'].sum() / total_cost * 100
    
    return network_summary, network_pct, total_cost


def analyze_top_called_numbers(df, total_cost, top_n=20):
    """Analyze top expensive called numbers."""
    costly_df = df[df['Cost (Ft)'] > 0]
    
    if len(costly_df) == 0:
        return None
    
    called_summary = costly_df.groupby('Called Number').agg({
        'Cost (Ft)': ['sum', 'count'],
        'Network': 'first',
        'Service Type': 'first'
    }).round(2)
    called_summary.columns = ['Total Cost', 'Call Count', 'Network', 'Service Type']
    called_summary = called_summary.sort_values('Total Cost', ascending=False).head(top_n)
    called_summary['% of Total'] = (called_summary['Total Cost'] / total_cost * 100).round(1)
    
    return called_summary


def analyze_by_service_type(df):
    """Analyze cost by service type."""
    costly_df = df[df['Cost (Ft)'] > 0]
    
    if len(costly_df) == 0:
        return None
    
    service_summary = costly_df.groupby('Service Type').agg({
        'Cost (Ft)': ['sum', 'count', 'mean']
    }).round(2)
    service_summary.columns = ['Total Cost', 'Total Calls', 'Avg Cost/Call']
    service_summary = service_summary.sort_values('Total Cost', ascending=False)
    
    return service_summary


def analyze_biggest_cost_driver(df):
    """Detailed analysis of the biggest cost driver."""
    costly_df = df[df['Cost (Ft)'] > 0]
    
    if len(costly_df) == 0:
        return None
    
    # Find the most expensive called number
    top_called = costly_df.groupby('Called Number')['Cost (Ft)'].sum().idxmax()
    top_called_df = costly_df[costly_df['Called Number'] == top_called]
    
    result = {
        'number': top_called,
        'total_cost': top_called_df['Cost (Ft)'].sum(),
        'total_calls': len(top_called_df),
        'caller_breakdown': None,
        'date_breakdown': None,
        'total_minutes': 0,
        'avg_minutes': 0
    }
    
    # Breakdown by caller
    caller_breakdown = top_called_df.groupby('Caller Phone').agg({
        'Cost (Ft)': 'sum',
        'Called Number': 'count'
    }).round(2)
    caller_breakdown.columns = ['Cost', 'Calls']
    result['caller_breakdown'] = caller_breakdown
    
    # Breakdown by date (top 10 days)
    date_breakdown = top_called_df.groupby('Date').agg({
        'Cost (Ft)': 'sum',
        'Called Number': 'count'
    }).round(2).sort_values('Cost (Ft)', ascending=False).head(10)
    date_breakdown.columns = ['Cost', 'Calls']
    result['date_breakdown'] = date_breakdown
    
    # Duration analysis
    time_duration_df = top_called_df[top_called_df['Duration'].str.contains(':')]
    if len(time_duration_df) > 0:
        time_duration_df['Minutes'] = time_duration_df['Duration'].apply(duration_to_minutes)
        total_minutes = time_duration_df['Minutes'].sum()
        result['total_minutes'] = total_minutes
        result['avg_minutes'] = time_duration_df['Minutes'].mean()
    
    return result


def analyze_cost_by_date(df, top_n=10):
    """Analyze cost by date."""
    costly_df = df[df['Cost (Ft)'] > 0]
    
    if len(costly_df) == 0:
        return None
    
    date_costs = costly_df.groupby('Date').agg({
        'Cost (Ft)': 'sum',
        'Called Number': 'count'
    }).round(2).sort_values('Cost (Ft)', ascending=False).head(top_n)
    date_costs.columns = ['Cost', 'Calls']
    
    return date_costs


def analyze_free_vs_paid(df):
    """Analyze free vs paid calls."""
    free_df = df[df['Cost (Ft)'] == 0]
    paid_df = df[df['Cost (Ft)'] > 0]
    
    total = len(df)
    return {
        'free_count': len(free_df),
        'free_pct': 100 * len(free_df) / total if total > 0 else 0,
        'paid_count': len(paid_df),
        'paid_pct': 100 * len(paid_df) / total if total > 0 else 0,
        'total_extra_cost': paid_df['Cost (Ft)'].sum()
    }


def generate_insights(df):
    """Generate key insights and recommendations."""
    costly_df = df[df['Cost (Ft)'] > 0]
    
    if len(costly_df) == 0:
        return None
    
    total_extra_cost = costly_df['Cost (Ft)'].sum()
    
    # Find top network
    top_network = costly_df.groupby('Network')['Cost (Ft)'].sum().idxmax()
    top_network_cost = costly_df.groupby('Network')['Cost (Ft)'].sum().max()
    top_network_pct = top_network_cost / total_extra_cost * 100
    
    # Find top called number
    top_called = costly_df.groupby('Called Number')['Cost (Ft)'].sum().idxmax()
    top_called_cost = costly_df.groupby('Called Number')['Cost (Ft)'].sum().max()
    top_called_pct = top_called_cost / total_extra_cost * 100
    top_called_count = len(costly_df[costly_df['Called Number'] == top_called])
    
    # Find top service type
    top_service = costly_df.groupby('Service Type')['Cost (Ft)'].sum().idxmax()
    top_service_cost = costly_df.groupby('Service Type')['Cost (Ft)'].sum().max()
    top_service_pct = top_service_cost / total_extra_cost * 100
    
    # Identify phone with highest cost
    top_phone = costly_df.groupby('Caller Phone')['Cost (Ft)'].sum().idxmax()
    top_phone_cost = costly_df.groupby('Caller Phone')['Cost (Ft)'].sum().max()
    top_phone_pct = top_phone_cost / total_extra_cost * 100
    
    insights = []
    insights.append(f"{top_network_pct:.1f}% of extra charges came from calls to {top_network} network")
    insights.append(
        f"{top_called_pct:.1f}% of ALL extra charges ({top_called_cost:,.2f} Ft) came from "
        f"{top_called_count} calls to a single number: {top_called}"
    )
    insights.append(f"{top_service_pct:.1f}% of extra charges came from {top_service}")
    insights.append(
        f"Phone {top_phone} was responsible for {top_phone_pct:.1f}% of all extra charges "
        f"(Ft {top_phone_cost:,.2f} out of Ft {total_extra_cost:,.2f})"
    )
    
    recommendations = [
        f"- Monitor calls to {top_called} from phone {top_phone}",
        f"- Consider changing plan to include {top_network} calls",
        f"- Use messaging apps for cross-network calls to save ~Ft {total_extra_cost:,.0f}/month"
    ]
    
    return {
        'insights': insights,
        'recommendations': recommendations,
        'total_extra_cost': total_extra_cost
    }


# ============================================================================
# OUTPUT METHODS
# ============================================================================


def print_section(title):
    """Print a formatted section header."""
    print("=" * 80)
    print(title)
    print("=" * 80)
    print()


def print_dataframe(df, title=None):
    """Print a dataframe with optional title."""
    if df is not None:
        if title:
            print(title)
        print(df.to_string())
        print()


def print_phone_summary(summary):
    """Print phone number analysis summary."""
    print_dataframe(summary)


def print_network_analysis(summary, pct_series, total_cost):
    """Print network analysis with percentage breakdown."""
    print_dataframe(summary)
    if pct_series is not None:
        print("Percentage of total extra cost by network:")
        for network, pct in pct_series.sort_values(ascending=False).items():
            print(f"  {network}: {pct:.1f}%")
        print()


def print_free_vs_paid(stats):
    """Print free vs paid calls statistics."""
    print(f"Free calls: {stats['free_count']:,} ({stats['free_pct']:.1f}%)")
    print(f"Paid calls: {stats['paid_count']:,} ({stats['paid_pct']:.1f}%)")
    print(f"Total extra cost: Ft {stats['total_extra_cost']:,.2f}")
    print()


def print_biggest_cost_driver(driver):
    """Print detailed analysis of the biggest cost driver."""
    if driver is None:
        print("No costly calls found!")
        print()
        return
    
    print(f"Most expensive number: {driver['number']}")
    print(f"Total cost: Ft {driver['total_cost']:,.2f}")
    print(f"Total calls: {driver['total_calls']}")
    print()
    
    print("Breakdown by caller phone:")
    print_dataframe(driver['caller_breakdown'])
    
    print("Breakdown by date (top 10 days):")
    print_dataframe(driver['date_breakdown'])
    
    print("Duration analysis:")
    if driver['total_minutes'] > 0:
        print(f"  Calls with time duration: {len(driver['date_breakdown'])}")
        print(f"  Total call duration: {driver['total_minutes']:.1f} minutes ({driver['total_minutes']/60:.1f} hours)")
        print(f"  Avg duration per call: {driver['avg_minutes']:.1f} minutes")
    print()


def print_insights(insights_data):
    """Print insights and recommendations."""
    if insights_data is None:
        print("No insights available (no costly calls).")
        print()
        return
    
    for i, insight in enumerate(insights_data['insights'], 1):
        print(f"{i}. {insight}")
        print()
    
    print("RECOMMENDATIONS:")
    for rec in insights_data['recommendations']:
        print(f"  {rec}")
    print()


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
    print_section("1. OVERVIEW BY PHONE NUMBER")
    phone_summary = analyze_by_phone(combined_df)
    print_phone_summary(phone_summary)
    
    # ========================================================================
    # 2. COST BY NETWORK
    # ========================================================================
    print_section("2. COST BY NETWORK (calls that cost money)")
    network_summary, network_pct, total_cost = analyze_by_network(combined_df)
    print_network_analysis(network_summary, network_pct, total_cost)
    
    # ========================================================================
    # 3. TOP EXPENSIVE CALLED NUMBERS
    # ========================================================================
    print_section("3. TOP 20 MOST EXPENSIVE CALLED NUMBERS")
    called_summary = analyze_top_called_numbers(combined_df, total_cost)
    print_dataframe(called_summary)
    
    # ========================================================================
    # 4. COST BY SERVICE TYPE
    # ========================================================================
    print_section("4. COST BY SERVICE TYPE")
    service_summary = analyze_by_service_type(combined_df)
    print_dataframe(service_summary)
    
    # ========================================================================
    # 5. DETAILED ANALYSIS OF THE BIGGEST COST DRIVER
    # ========================================================================
    print_section("5. DETAILED ANALYSIS: BIGGEST COST DRIVER")
    driver = analyze_biggest_cost_driver(combined_df)
    print_biggest_cost_driver(driver)
    
    # ========================================================================
    # 6. COST BY DATE
    # ========================================================================
    print_section("6. COST BY DATE (Top 10 days)")
    date_costs = analyze_cost_by_date(combined_df)
    print_dataframe(date_costs)
    
    # ========================================================================
    # 7. FREE VS PAID CALLS
    # ========================================================================
    print_section("7. FREE VS PAID CALLS")
    free_vs_paid_stats = analyze_free_vs_paid(combined_df)
    print_free_vs_paid(free_vs_paid_stats)
    
    # ========================================================================
    # 8. KEY INSIGHTS AND RECOMMENDATIONS
    # ========================================================================
    print_section("8. KEY INSIGHTS AND RECOMMENDATIONS")
    insights_data = generate_insights(combined_df)
    print_insights(insights_data)
    
    print()
    print("=" * 80)
    print("Analysis complete!")
    print("=" * 80)


if __name__ == '__main__':
    main()
