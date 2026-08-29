#!/usr/bin/env python3
"""
Mobile Bill Analyzer using pypdfium2
===================================

Pure Python solution using pypdfium2 for PDF text extraction.
Already installed in ~/Projects/scripts/.venv

Usage:
    source ~/Projects/scripts/.venv/bin/activate
    python mobile_bill_analyser/analyze_bill.py

Output:
    - CSV files for each phone number: bill_<phonenumber>.csv
    - Combined CSV: bill_combined.csv
"""

import sys
import os
import re
import csv
from collections import defaultdict

# Use the venv's packages
venv_site = '/home/peterm/Projects/scripts/.venv/lib/python3.10/site-packages'
if os.path.exists(venv_site) and venv_site not in sys.path:
    sys.path.insert(0, venv_site)

try:
    import pypdfium2 as pdfium
    print(f"Using pypdfium2 from venv")
except ImportError as e:
    print(f"Error: {e}")
    print("Please activate venv: source ~/Projects/scripts/.venv/bin/activate")
    sys.exit(1)


def parse_hungarian_number(num_str):
    """Parse Hungarian number format."""
    if not num_str or num_str in ('0,00', '0', '0,0', '-', ' '):
        return 0.0
    cleaned = num_str.replace('.', '').replace(',', '.')
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def extract_text_from_pdf(pdf_path):
    """Extract text from PDF using pypdfium2."""
    pdf = pdfium.PdfDocument(pdf_path)
    text = ""
    for page in pdf:
        textpage = page.get_textpage()
        text += textpage.get_text_range(0, textpage.count_chars())
        text += "\n"
    pdf.close()
    return text


def parse_bill_text(text):
    """
    Parse bill text and group by phone number.
    Only creates new section when phone number CHANGES.
    """
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    
    phone_sections = []
    current_phone = None
    current_package = None
    current_data_rows = []
    in_data = False
    
    for line in lines:
        # Check for phone number change
        phone_match = re.search(r'Telefonszám:\s*(\d{11})', line)
        if phone_match:
            new_phone = phone_match.group(1)
            
            if current_phone is None:
                current_phone = new_phone
                current_package = None
                current_data_rows = []
                in_data = False
            elif new_phone != current_phone:
                # Phone changed - save previous section
                if current_data_rows:
                    phone_sections.append((current_phone, current_package, current_data_rows))
                current_phone = new_phone
                current_package = None
                current_data_rows = []
                in_data = False
            # If same phone, just continue (header repeated)
            continue
        
        # Check for package
        pkg_match = re.search(r'Tarifacsomag:\s*(.+)', line)
        if pkg_match:
            current_package = pkg_match.group(1).strip()
            continue
        
        # Check for data header
        if 'Hívott szám' in line and 'Irány' in line:
            in_data = True
            continue
        
        # Collect data rows
        if in_data and current_phone and re.search(r'2026\.', line):
            current_data_rows.append(line)
    
    # Save last section
    if current_phone and current_data_rows:
        phone_sections.append((current_phone, current_package, current_data_rows))
    
    return phone_sections


def parse_row(line):
    """
    Parse a data row using pattern matching.
    
    Example: Internet One Internet 2026.07.14. 02:33:20 12,57 Internet forgalom 10 KB 0,0195 0,00 0,00 0,00
    """
    # Find date and time
    date_match = re.search(r'(\d{4}\.\d{2}\.\d{2}\.)', line)
    if not date_match:
        return None
    date = date_match.group(1)
    
    time_match = re.search(r'(\d{2}:\d{2}:\d{2})', line[date_match.end():])
    if not time_match:
        return None
    time = time_match.group(1)
    
    # Text before date = Called + Network
    before = line[:date_match.start()].strip()
    
    # Text after time = Duration + Service + BillingUnit + BilledUnit + UnitPrice + NetAmount + NetPaid
    after = line[date_match.end() + time_match.start() + len(time):].strip()
    
    # Split after by spaces
    after_parts = after.split()
    
    if len(after_parts) < 7:
        return None
    
    duration = after_parts[0]
    
    # The rest: we need to find Billing Unit which is short (10 KB, db, 60mp)
    # Everything before Billing Unit is Service Type
    billing_unit = None
    billing_idx = None
    
    for i, part in enumerate(after_parts):
        if i == 0:  # Skip duration
            continue
        # Check if this is a billing unit
        if part in ('10', 'KB', 'kB', 'db', '60mp', 'mp', 'min'):
            billing_idx = i
            break
        elif part == '10' and i + 1 < len(after_parts) and after_parts[i+1] in ('KB', 'kB'):
            billing_idx = i
            break
    
    if billing_idx is None or billing_idx < 2:
        return None
    
    service_type = ' '.join(after_parts[1:billing_idx])
    
    # Get billing unit (may span 2 parts like "10 KB")
    if billing_idx + 1 < len(after_parts) and after_parts[billing_idx + 1] in ('KB', 'kB'):
        billing_unit = after_parts[billing_idx] + ' ' + after_parts[billing_idx + 1]
        remaining_start = billing_idx + 2
    else:
        billing_unit = after_parts[billing_idx]
        remaining_start = billing_idx + 1
    
    # Get remaining fields (should be 4: BilledUnit, UnitPrice, NetAmount, NetPaid)
    remaining = after_parts[remaining_start:]
    
    if len(remaining) < 4:
        return None
    
    billed_unit = remaining[0]
    unit_price = remaining[1]
    net_amount = remaining[2]
    net_paid = remaining[3] if len(remaining) > 3 else '0,00'
    
    # Parse called and network from "before"
    before_parts = before.split()
    if before_parts and before_parts[0][0].isdigit():
        # Phone number
        called = before_parts[0]
        network = ' '.join(before_parts[1:])
    else:
        # Internet usage
        called = before_parts[0] if before_parts else ''
        network = ' '.join(before_parts[1:]) if len(before_parts) > 1 else ''
    
    cost = parse_hungarian_number(net_amount) + parse_hungarian_number(net_paid)
    
    return {
        'Called Number': called,
        'Network': network,
        'Date': date,
        'Start Time': time,
        'Duration': duration,
        'Service Type': service_type,
        'Billing Unit': billing_unit,
        'Billed Unit': billed_unit,
        'Unit Price': unit_price,
        'Net Amount (Ft)': net_amount,
        'Net Paid Amount (Ft)': net_paid,
        'Cost (Ft)': f"{cost:.2f}"
    }


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    pdf_path = os.path.join(script_dir, 'bill.pdf')
    
    if not os.path.exists(pdf_path):
        print(f"Error: PDF not found at {pdf_path}")
        sys.exit(1)
    
    print("=" * 80)
    print("Mobile Bill Analyzer (pypdfium2)")
    print("=" * 80)
    print()
    
    print("Extracting text...")
    text = extract_text_from_pdf(pdf_path)
    
    print("Parsing data...")
    phone_sections = parse_bill_text(text)
    
    if not phone_sections:
        print("No phone data found!")
        sys.exit(1)
    
    print(f"Found {len(phone_sections)} phone number(s)")
    print()
    
    all_rows = []
    phone_totals = {}
    
    for phone, package, rows in phone_sections:
        print(f"Processing {phone} ({package})...")
        parsed_rows = []
        
        for line in rows:
            parsed = parse_row(line)
            if parsed:
                parsed['Caller Phone'] = phone
                parsed['Package'] = package
                parsed_rows.append(parsed)
                all_rows.append(parsed)
        
        if parsed_rows:
            csv_path = os.path.join(script_dir, f'bill_{phone}.csv')
            with open(csv_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=parsed_rows[0].keys())
                writer.writeheader()
                writer.writerows(parsed_rows)
            
            total_cost = sum(
                parse_hungarian_number(r['Net Amount (Ft)']) + 
                parse_hungarian_number(r['Net Paid Amount (Ft)'])
                for r in parsed_rows
            )
            phone_totals[phone] = (len(parsed_rows), total_cost)
            print(f"  -> {len(parsed_rows)} rows, Ft {total_cost:,.2f}")
    
    if all_rows:
        combined_path = os.path.join(script_dir, 'bill_combined.csv')
        with open(combined_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=all_rows[0].keys())
            writer.writeheader()
            writer.writerows(all_rows)
        print(f"  -> Combined: {len(all_rows)} rows")
    
    print()
    print("=" * 80)
    print("SUMMARY")
    print("=" * 80)
    for phone, (count, cost) in phone_totals.items():
        print(f"  {phone}: {count} calls, Ft {cost:,.2f}")
    
    total_calls = sum(c for _, (c, _) in phone_totals.items())
    total_cost = sum(c for _, (_, c) in phone_totals.items())
    print(f"\n  TOTAL: {total_calls} calls, Ft {total_cost:,.2f}")
    print("=" * 80)


if __name__ == '__main__':
    main()
