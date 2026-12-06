import urllib.request
import re

url = "https://www.klsescreener.com/v2/screener/quote_results?v9=1"
data = b"Shariah=1"
req = urllib.request.Request(url, data=data, headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/x-www-form-urlencoded"})
html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")

# Find tbody
tbody_m = re.search(r'<tbody[^>]*>(.*?)</tbody>', html, re.DOTALL)
if tbody_m:
    rows = re.findall(r'<tr[^>]*>(.*?)</tr>', tbody_m.group(1), re.DOTALL)
    print(f"Total tbody rows: {len(rows)}")
    if rows:
        print("Sample row 1:")
        print(rows[0][:600])
else:
    print("No tbody found")
