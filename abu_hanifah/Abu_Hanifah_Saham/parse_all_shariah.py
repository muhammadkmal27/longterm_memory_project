"""Parse all 1,163 Shariah stocks, calculate Drop% from 52-week High, and find candidates."""

import re
import urllib.request

url = "https://www.klsescreener.com/v2/screener/quote_results?v9=1"
data = b"Shariah=1"
req = urllib.request.Request(url, data=data, headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/x-www-form-urlencoded"})
html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")

tbody_m = re.search(r'<tbody[^>]*>(.*?)</tbody>', html, re.DOTALL)
rows = re.findall(r'<tr[^>]*>(.*?)</tr>', tbody_m.group(1), re.DOTALL)

parsed_stocks = []

for r in rows:
    tds = re.findall(r'<td[^>]*>(.*?)</td>', r, re.DOTALL)
    if len(tds) < 7:
        continue
    
    # 1. Name & Ticker
    title_m = re.search(r'title=["\']([^"\']+)["\']', tds[0])
    full_name = title_m.group(1).strip() if title_m else ""
    ticker_m = re.search(r'<a[^>]*class=["\']stock-link["\'][^>]*>(.*?)</a>', tds[0], re.DOTALL)
    ticker = ticker_m.group(1).strip() if ticker_m else ""
    
    # 2. Code
    code = re.sub(r'<[^>]+>', '', tds[1]).strip()
    # Skip warrants / structural warrants (code length > 4 or letters at end like 0217WA)
    if len(code) != 4 or not code.isdigit():
        continue
        
    # 3. Category / Sector
    category = re.sub(r'<[^>]+>', '', tds[2]).strip()
    
    # 4. Price
    price_str = re.sub(r'<[^>]+>', '', tds[3]).replace(",", "").strip()
    try:
        price = float(price_str)
    except Exception:
        continue
        
    if price < 0.10:  # Skip penny / illiquid sub-10-sen
        continue
        
    # 5. 52w Price (column 6)
    w52_str = re.sub(r'<[^>]+>', '', tds[6]).replace(",", "").strip()
    # Format e.g. "0.550 - 1.250" or "0.550-1.250"
    w52_parts = re.findall(r'[0-9]+\.[0-9]+', w52_str)
    if len(w52_parts) >= 2:
        low_52w = float(w52_parts[0])
        high_52w = float(w52_parts[1])
    elif len(w52_parts) == 1:
        low_52w = float(w52_parts[0])
        high_52w = float(w52_parts[0])
    else:
        continue
        
    if high_52w <= 0:
        continue
        
    drop_pct = (price - high_52w) / high_52w * 100
    
    parsed_stocks.append({
        "code": code,
        "ticker": ticker,
        "name": full_name,
        "category": category,
        "price": price,
        "high_52w": high_52w,
        "low_52w": low_52w,
        "drop_pct": round(drop_pct, 1),
    })

print(f"Total main-market/ACE stocks parsed: {len(parsed_stocks)}")

# Filter heavy drops between -30% and -55%
heavy_drops = [s for s in parsed_stocks if -55.0 <= s["drop_pct"] <= -30.0]
# Sort by drop percentage
heavy_drops.sort(key=lambda x: x["drop_pct"])

print(f"Total stocks with heavy drop (-30% to -55%): {len(heavy_drops)}")
print("\nTop 15 Heavy Drops in Shariah Bursa:")
print(f"{'KOD':<6} {'TICKER':<10} {'HARGA':<8} {'52W HIGH':<10} {'DROP %':<8} {'SEKTOR'}")
print("-" * 65)
for s in heavy_drops[:20]:
    print(f"{s['code']:<6} {s['ticker']:<10} RM{s['price']:<6.3f} RM{s['high_52w']:<8.3f} {s['drop_pct']:<7}% {s['category']}")
