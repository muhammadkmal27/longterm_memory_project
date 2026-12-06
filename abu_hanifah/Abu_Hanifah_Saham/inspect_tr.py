import urllib.request
import re

url = "https://www.klsescreener.com/v2/screener/quote_results?v9=1"
data = b"Shariah=1"
req = urllib.request.Request(url, data=data, headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/x-www-form-urlencoded"})
html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")

# Let's inspect the first <tr>
m = re.search(r'<tr[^>]*>.*?</tr>', html, re.DOTALL)
if m:
    print("Found TR:")
    print(m.group(0)[:500])
else:
    print("No TR found. HTML sample:")
    print(html[:500])
