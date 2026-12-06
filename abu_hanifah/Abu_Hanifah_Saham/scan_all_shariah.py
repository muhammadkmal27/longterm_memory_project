"""Scan all Shariah-compliant Bursa stocks for Heavy Drops (-30% to -55%+) and Bollinger Band setups."""

import re
import math
import time
import json
import urllib.request
from datetime import datetime

def get_all_shariah_stocks():
    url = "https://www.klsescreener.com/v2/screener/quote_results?v9=1"
    # Form data: Shariah=1
    data = b"Shariah=1"
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Content-Type": "application/x-www-form-urlencoded",
        }
    )
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
    
    # Each row is in <tr>
    rows = re.findall(r'<tr[^>]*data-code=["\']([0-9]{4})["\'][^>]*>(.*?)</tr>', html, re.DOTALL)
    if not rows:
        # Fallback regex for tr
        rows = re.findall(r'<tr[^>]*>(.*?)</tr>', html, re.DOTALL)
    
    stocks = []
    for r in rows:
        # Extract code, ticker, name, price, 52w_high, 52w_low
        code_m = re.search(r'data-code=["\']([0-9]{4})["\']|/stocks/view/([0-9]{4})', r if isinstance(r, str) else r[1])
        if not code_m:
            continue
        code = code_m.group(1) or code_m.group(2)
        
        # Ticker & Name
        name_m = re.search(r'<a\s+[^>]*title=["\']([^"\']+)["\'][^>]*>([^<]+)</a>', r if isinstance(r, str) else r[1])
        full_name = name_m.group(1) if name_m else ""
        ticker = name_m.group(2).strip() if name_m else ""
        
        # Extract all <td> text
        tds = [re.sub(r'<[^>]+>', '', td).strip() for td in re.findall(r'<td[^>]*>(.*?)</td>', r if isinstance(r, str) else r[1], re.DOTALL)]
        if len(tds) >= 8:
            try:
                # Typically tds: [Name/Code, Category, Price, Change, Change%, Volume, PE, ...]
                price_str = tds[2].replace(",", "")
                price = float(price_str) if price_str and price_str != "-" else 0.0
                stocks.append({
                    "code": code,
                    "ticker": ticker,
                    "name": full_name,
                    "price": price,
                    "tds": tds,
                })
            except Exception:
                pass
                
    return stocks

stocks = get_all_shariah_stocks()
print(f"Total Shariah stocks parsed: {len(stocks)}")
if stocks:
    print("Sample 3:", stocks[:3])
