#!/usr/bin/env python3
"""
Find missing months by comparing report_urls.json with ontario_insolvencies.csv
"""

import json
import csv
from datetime import datetime

# Load expected months from JSON
with open('report_urls.json', 'r') as f:
    expected = json.load(f)

# Convert to set of "Mon-YYYY" format
expected_dates = set()
month_map = {
    'january': 'Jan', 'february': 'Feb', 'march': 'Mar',
    'april': 'Apr', 'may': 'May', 'june': 'Jun',
    'july': 'Jul', 'august': 'Aug', 'september': 'Sep',
    'october': 'Oct', 'november': 'Nov', 'december': 'Dec'
}

for entry in expected:
    month_abbr = month_map.get(entry['month'].lower(), entry['month'])
    date_str = f"{month_abbr}-{entry['year']}"
    expected_dates.add(date_str)

print(f"Expected months from JSON: {len(expected_dates)}")

# Load actual months from CSV
actual_dates = set()
with open('ontario_insolvencies.csv', 'r') as f:
    reader = csv.reader(f)
    next(reader)  # Skip header
    for row in reader:
        if row:
            actual_dates.add(row[0])

print(f"Actual months in CSV: {len(actual_dates)}")

# Find missing
missing = expected_dates - actual_dates

if missing:
    print(f"\n⚠ Missing {len(missing)} month(s):")
    for date in sorted(missing, key=lambda x: datetime.strptime(x, '%b-%Y')):
        print(f"  - {date}")
        
        # Find the URL for this missing month
        for entry in expected:
            month_abbr = month_map.get(entry['month'].lower())
            if f"{month_abbr}-{entry['year']}" == date:
                print(f"    URL: {entry['url']}")
                break
else:
    print("\n✓ No missing months! All 167 months are present.")