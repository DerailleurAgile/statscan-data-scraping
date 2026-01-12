# ./url-collector.py
# This script iterates through report links on the Insolvency and CCAA Statistics
# web page to build a json file that will be consumed by the ontario-monthly-insolvencies.py scraper.

import requests
from bs4 import BeautifulSoup
import json
import re
import time

def follow_highlights_link(url):
    """
    For 'highlights' pages, follow the link to the actual report page
    """
    # Check if this might be a highlights page by various indicators
    is_highlights = '-highlights' in url or 'br0' in url or url.endswith(('-0', '-1', '-2', '-3', '-4', '-5', '-6', '-7', '-8', '-9'))
    
    if not is_highlights:
        return url
    
    try:
        # Add delay to avoid rate limiting - increased to 2 seconds
        time.sleep(2)
        
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Look for link to full report
        all_links = soup.find_all('a', href=True)
        
        for link in all_links:
            href = link.get('href')
            
            # Look for URLs that match the report pattern (without -highlights)
            # Pattern: /insolvency-statistics-MONTH-YEAR or /insolvency-statistics-canada-MONTH-YEAR
            if href and 'insolvency-statistics' in href and '-highlights' not in href:
                # Make sure it contains a month name
                if any(month in href.lower() for month in [
                    'january', 'february', 'march', 'april', 'may', 'june',
                    'july', 'august', 'september', 'october', 'november', 'december'
                ]):
                    if not href.startswith('http'):
                        if href.startswith('/'):
                            href = 'https://ised-isde.canada.ca' + href
                        else:
                            href = 'https://ised-isde.canada.ca/' + href
                    return href
        
        # If we can't find the full report link, return the original
        print(f"Warning: Could not find full report link for {url}")
        return url
        
    except Exception as e:
        print(f"Error following highlights link {url}: {e}")
        return url

def collect_report_urls(main_page_url):
    """
    Collect all monthly insolvency report URLs from the main statistics page
    
    Args:
        main_page_url: URL of the main statistics page
    
    Returns:
        List of dictionaries with year, month, and URL information
    """
    try:
        response = requests.get(main_page_url, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        
        report_urls = []
        
        # Find all h3 tags with text containing "Monthly Reports"
        all_h3 = soup.find_all('h3')
        
        for header in all_h3:
            header_text = header.get_text(strip=True)
            
            # Skip if not a monthly reports header
            if 'Monthly Reports' not in header_text:
                continue
            
            # Extract year from the id attribute (e.g., id="monthly2023")
            header_id = header.get('id', '')
            year_match = re.search(r'monthly(\d{4})', header_id)
            if not year_match:
                continue
            
            year = year_match.group(1)
            
            # Find the next <ul> - could be sibling or further down
            # Sometimes there might be other elements between h3 and ul
            ul = header.find_next('ul')
            if not ul:
                continue
            
            # Make sure we don't go too far - stop if we hit another h3
            next_header = header.find_next('h3')
            if next_header and ul.sourceline and next_header.sourceline:
                if ul.sourceline > next_header.sourceline:
                    continue
            
            # Get all links in this list
            for li in ul.find_all('li'):
                link = li.find('a')
                if not link:
                    continue
                
                href = link.get('href')
                title = link.get_text(strip=True)
                
                # Extract month from title (e.g., "January 2023" -> "january")
                month_match = re.match(r'^(January|February|March|April|May|June|July|August|September|October|November|December)', title, re.IGNORECASE)
                if not month_match:
                    continue
                
                month = month_match.group(1).lower()
                
                # Make sure it's a full URL
                if not href.startswith('http'):
                    # Handle both absolute paths (/site/...) and relative paths
                    if href.startswith('/'):
                        href = 'https://ised-isde.canada.ca' + href
                    else:
                        href = 'https://ised-isde.canada.ca/' + href
                
                # Don't follow highlights links here - we'll do it during scraping
                
                report_urls.append({
                    'year': year,
                    'month': month,
                    'title': title,
                    'url': href
                })
        
        # Remove duplicates (keep first occurrence)
        seen_urls = set()
        unique_urls = []
        for item in report_urls:
            if item['url'] not in seen_urls:
                seen_urls.add(item['url'])
                unique_urls.append(item)
        
        # Sort by year (descending) then month
        month_order = {
            'january': 1, 'february': 2, 'march': 3, 'april': 4,
            'may': 5, 'june': 6, 'july': 7, 'august': 8,
            'september': 9, 'october': 10, 'november': 11, 'december': 12
        }
        
        unique_urls.sort(
            key=lambda x: (int(x['year']), month_order.get(x['month'].lower(), 0)),
            reverse=True
        )
        
        return unique_urls
        
    except Exception as e:
        print(f"Error collecting URLs: {e}")
        import traceback
        traceback.print_exc()
        return []

def save_urls_to_file(urls, filename='report_urls.json'):
    """Save URLs to a JSON file"""
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(urls, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(urls)} URLs to {filename}")

def save_urls_to_text(urls, filename='report_urls.txt'):
    """Save URLs to a plain text file (one per line)"""
    with open(filename, 'w', encoding='utf-8') as f:
        for item in urls:
            f.write(f"{item['url']}\n")
    print(f"Saved {len(urls)} URLs to {filename}")

def main():
    main_page_url = "https://ised-isde.canada.ca/site/office-superintendent-bankruptcy/en/insolvency-and-ccaa-statistics-canada"
    
    print(f"Collecting report URLs from: {main_page_url}")
    urls = collect_report_urls(main_page_url)
    
    if urls:
        print(f"\nFound {len(urls)} monthly report URLs")
        
        # Display summary by year
        by_year = {}
        for url in urls:
            year = url['year']
            if year not in by_year:
                by_year[year] = []
            by_year[year].append(url['month'])
        
        print("\nBreakdown by year:")
        for year in sorted(by_year.keys(), reverse=True):
            print(f"  {year}: {len(by_year[year])} months")
        
        # Save to files
        save_urls_to_file(urls, 'report_urls.json')
        save_urls_to_text(urls, 'report_urls.txt')
        
        print(f"\n✓ URLs collected successfully!")
        print(f"✓ You can now run the scraper script to get the data")
        
    else:
        print("\n✗ No URLs found. Check the page structure.")

if __name__ == "__main__":
    main()