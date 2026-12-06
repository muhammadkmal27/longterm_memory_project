import urllib.request
import re

req = urllib.request.Request("https://www.klsescreener.com/v2/", headers={"User-Agent": "Mozilla/5.0"})
html = urllib.request.urlopen(req).read().decode("utf-8")

# Look for shariah filter element
shariah_matches = re.findall(r'<input[^>]*name=["\']([^"\']*shariah[^"\']*)["\'][^>]*>|<select[^>]*name=["\']([^"\']*shariah[^"\']*)["\'][^>]*>', html, re.IGNORECASE)
print("Shariah form inputs:", shariah_matches)

# Look for all form inputs in screener
inputs = re.findall(r'<(?:input|select)[^>]*name=["\']([^"\']+)["\'][^>]*>', html)
print("All inputs count:", len(inputs), "Sample:", inputs[:20])

# Let's test a POST to /v2/screener/quote_results?v9=1
post_req = urllib.request.Request(
    "https://www.klsescreener.com/v2/screener/quote_results?v9=1",
    data=b"shariah=1",
    headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/x-www-form-urlencoded"}
)
try:
    res = urllib.request.urlopen(post_req).read().decode("utf-8")
    print("quote_results POST response length:", len(res))
    # Check if html table returned
    codes = re.findall(r'data-code=["\']([^"\']+)["\']|/stocks/view/([0-9]{4})', res)
    flat_codes = [c[0] or c[1] for c in codes if c[0] or c[1]]
    print("Total stock codes returned with shariah=1:", len(set(flat_codes)))
except Exception as e:
    print("POST error:", e)
