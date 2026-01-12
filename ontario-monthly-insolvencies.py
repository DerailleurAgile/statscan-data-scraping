# ./ontario-monthly-insolvencies.py
# This script uses the report_urls.json file created by url-collector.py
# to scrape Ontario monthly insolvency data from each report page.

import requests
from bs4 import BeautifulSoup
import csv
from datetime import datetime
import re
import json
import time

# Track URLs where we couldn't find data
failed_urls = []

def parse_month_year_from_url(url):
    """Extract month and year from URL"""
    # Try different URL patterns
    patterns = [
        r'insolvency-statistics-canada-(\w+)-(\d{4})',
        r'insolvency-statistics-(\w+)-(\d{4})',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            month = match.group(1)
            year = match.group(2)
            # Convert month name to abbreviated format
            month_map = {
                'january': 'Jan', 'february': 'Feb', 'march': 'Mar',
                'april': 'Apr', 'may': 'May', 'june': 'Jun',
                'july': 'Jul', 'august': 'Aug', 'september': 'Sep',
                'october': 'Oct', 'november': 'Nov', 'december': 'Dec'
            }
            return f"{month_map.get(month.lower(), month)}-{year}"
    return None

def find_report_link(soup, current_url):
    """
    Look for a link to the full report on a highlights page.
    Returns the URL of the full report, or None if not found.
    """
    # Look for links that might lead to the full report
    for link in soup.find_all('a', href=True):
        href = link.get('href')
        link_text = link.get_text(strip=True)
        
        # Check if this looks like a "Read the report" link
        # Various patterns we might encounter:
        if any(phrase in link_text.lower() for phrase in [
            'read the report',
            'insolvency statistics in canada',
            'insolvency statistics—',
            'insolvency statistics canada'
        ]):
            # Make sure it's not just linking back to the highlights page or current page
            if '-highlights' in href or 'br0' in href or href == current_url:
                continue
                
            # Make sure it's a full URL
            if not href.startswith('http'):
                if href.startswith('/'):
                    href = 'https://ised-isde.canada.ca' + href
                else:
                    href = 'https://ised-isde.canada.ca/' + href
            
            # Check if this looks like a report URL and is different from current
            if 'insolvency-statistics' in href and href != current_url:
                # Make sure it doesn't have the problematic patterns
                if not any(pattern in href for pattern in ['-highlights', 'br0']):
                    return href
    
    return None

def scrape_ontario_insolvency(url):
    """Scrape Ontario total insolvencies from a single report page"""
    try:
        # Add delay to avoid rate limiting
        time.sleep(2)
        
        print(f"  Fetching: {url}")
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Debug: Check page title and basic content
        page_title = soup.find('title')
        if page_title:
            print(f"  Page title: {page_title.get_text(strip=True)[:80]}")
        
        # Check if page has "Highlights" in it
        h2_tags = soup.find_all('h2')
        for h2 in h2_tags:
            if 'highlight' in h2.get_text(strip=True).lower():
                print(f"  Found H2: {h2.get_text(strip=True)}")
        
        # Check if this page has a "Read the report" link to a different URL
        # Inline implementation to avoid function caching issues
        print(f"  → Searching for 'Read the report' link...")
        
        report_url = None
        all_links = soup.find_all('a', href=True)
        print(f"  → Found {len(all_links)} links on page")
        
        for i, link in enumerate(all_links):
            href = link.get('href', '')
            link_text = link.get_text(strip=True)
            link_text_lower = link_text.lower()
            
            # Show first few links for debugging
            if i < 3:
                print(f"    Link {i}: '{link_text[:40]}...' -> {href[:50]}...")
            
            # Look for "Read the report" links
            if 'read' in link_text_lower and ('report' in link_text_lower or 'statistics' in link_text_lower):
                print(f"  ★ Found potential report link: '{link_text[:60]}'")
                print(f"    href: {href}")
                
                # Skip if it's a highlights link
                if '-highlights' in href:
                    print(f"    Skipping: contains '-highlights'")
                    continue
                
                # Make full URL if needed
                if not href.startswith('http'):
                    if href.startswith('/'):
                        href = 'https://ised-isde.canada.ca' + href
                    else:
                        href = 'https://ised-isde.canada.ca/' + href
                
                # Check if it's different from current URL and is an insolvency-statistics link
                if 'insolvency-statistics' in href and href != url:
                    print(f"  ✓ ACCEPTING: {href}")
                    report_url = href
                    break
        
        if report_url:
            print(f"  → Following link to full report: {report_url}")
            time.sleep(2)
            response = requests.get(report_url, timeout=30)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
        else:
            print(f"  → No report link found, attempting to scrape current page")
        
        # Try to find Ontario data
        ontario_value = None
        
        # Method 1: Look for rows with class='bold' (newer format)
        rows = soup.find_all('tr', class_='bold')
        for row in rows:
            th = row.find('th', scope='rowgroup')
            if th and 'Ontario' in th.get_text(strip=True):
                tds = row.find_all('td')
                if tds:
                    value = tds[0].get_text(strip=True).replace(',', '')
                    try:
                        ontario_value = int(value)
                        print(f"  ✓ Found Ontario value: {ontario_value}")
                        break
                    except ValueError:
                        pass
        
        # Method 2: Look for Ontario in any table row (older format 2017-2019)
        if ontario_value is None:
            print(f"  → Trying Method 2 (older table format)...")
            all_rows = soup.find_all('tr')
            for i, row in enumerate(all_rows):
                # Check if row contains "Ontario" text
                cells = row.find_all(['td', 'th'])
                if not cells:
                    continue
                    
                first_cell_text = cells[0].get_text(strip=True)
                
                if first_cell_text == 'Ontario':
                    print(f"  → Found Ontario row at index {i}")
                    print(f"  → Row has {len(cells)} cells")
                    
                    # Found Ontario row, now look for the first numeric value
                    for j, cell in enumerate(cells[1:], 1):  # Skip first cell (province name)
                        value = cell.get_text(strip=True).replace(',', '').replace('**', '').replace('*', '')
                        print(f"  → Cell {j}: '{value}'")
                        try:
                            ontario_value = int(value)
                            print(f"  ✓ Found Ontario value (older format): {ontario_value}")
                            break
                        except ValueError:
                            continue
                    if ontario_value is not None:
                        break
                    else:
                        print(f"  ✗ Found Ontario row but couldn't extract numeric value")
        
        if ontario_value is None:
            print(f"  ✗ Ontario data not found")
            failed_urls.append(url)
            return None
        
        return ontario_value
        
    except Exception as e:
        print(f"  ✗ Error scraping {url}: {e}")
        failed_urls.append(url)
        return None

def load_urls_from_file(filename='report_urls.json'):
    """Load URLs from JSON file created by url_collector.py"""
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            report_data = json.load(f)
        return [item['url'] for item in report_data]
    except FileNotFoundError:
        print(f"Warning: {filename} not found. Using sample URLs.")
        return [
            "https://ised-isde.canada.ca/site/office-superintendent-bankruptcy/en/statistics-and-research/insolvency-statistics-canada-november-2025",
            "https://ised-isde.canada.ca/site/office-superintendent-bankruptcy/en/statistics-and-research/insolvency-statistics-canada-january-2025",
            "https://ised-isde.canada.ca/site/office-superintendent-bankruptcy/en/statistics-and-research/insolvency-statistics-canada-december-2024",
        ]

def save_failed_urls(filename='failed_urls.log'):
    """Save URLs where data couldn't be found to a log file"""
    if failed_urls:
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(f"Failed to scrape data from {len(failed_urls)} URLs:\n")
            f.write(f"Logged at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            for url in failed_urls:
                f.write(f"{url}\n")
        print(f"\n⚠ {len(failed_urls)} failed URLs logged to {filename}")

def load_failed_urls(filename='failed_urls.log'):
    """Load URLs from the failed URLs log file"""
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            lines = f.readlines()
            # Skip header lines and empty lines
            urls = []
            for line in lines:
                line = line.strip()
                if line and line.startswith('http'):
                    urls.append(line)
            return urls
    except FileNotFoundError:
        return []

def load_existing_data(filename='ontario_insolvencies.csv'):
    """Load existing data from CSV file"""
    existing_data = {}
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            next(reader)  # Skip header
            for row in reader:
                if len(row) >= 2:
                    existing_data[row[0]] = int(row[1])
    except FileNotFoundError:
        pass
    return existing_data

def main():
    import sys
    
    # Check if user wants to retry failed URLs only
    retry_mode = '--retry-failed' in sys.argv or '-r' in sys.argv
    
    if retry_mode:
        urls = load_failed_urls()
        if not urls:
            print("No failed URLs found in failed_urls.log")
            print("Run without --retry-failed to process all URLs first")
            return
        print(f"RETRY MODE: Processing {len(urls)} previously failed URLs...\n")
    else:
        # Load URLs from the collected file, or use sample URLs if file doesn't exist
        urls = load_urls_from_file()
        print(f"Processing {len(urls)} report URLs...\n")
    
    # Collect data
    data = []
    for i, url in enumerate(urls, 1):
        print(f"[{i}/{len(urls)}] Processing: {url}")
        date_str = parse_month_year_from_url(url)
        value = scrape_ontario_insolvency(url)
        
        if date_str and value is not None:
            data.append({'date': date_str, 'value': value})
        print()  # blank line for readability
    
    # Sort by date (convert to datetime for proper sorting)
    def sort_key(item):
        return datetime.strptime(item['date'], '%b-%Y')
    
    data.sort(key=sort_key)
    
    # If in retry mode, merge with existing data
    if retry_mode:
        existing_data = load_existing_data()
        print(f"\nLoaded {len(existing_data)} existing records from CSV")
        
        # Add new data to existing
        for item in data:
            existing_data[item['date']] = item['value']
        
        # Convert back to list format
        data = [{'date': date, 'value': value} for date, value in existing_data.items()]
        data.sort(key=sort_key)
        
        print(f"Merged to {len(data)} total records")
    
    # Write to CSV
    output_file = 'ontario_insolvencies.csv'
    with open(output_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['date', 'StatsCan: Ontario - Total Insolvencies'])
        for item in data:
            writer.writerow([item['date'], item['value']])
    
    print(f"\n{'='*60}")
    print(f"✓ Data saved to {output_file}")
    print(f"✓ Total records: {len(data)}")
    print(f"✗ Failed records: {len(failed_urls)}")
    print(f"{'='*60}")
    
    # Save failed URLs to log
    if failed_urls:
        save_failed_urls()
    
    # Display summary of results
    if data:
        print(f"\nFirst few records:")
        for item in data[:5]:
            print(f"  {item['date']}: {item['value']}")
        
        if len(data) > 5:
            print(f"  ...")
            print(f"  {data[-1]['date']}: {data[-1]['value']}")

if __name__ == "__main__":
    main()