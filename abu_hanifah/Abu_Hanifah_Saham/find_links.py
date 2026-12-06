import urllib.request
import re

req = urllib.request.Request("https://www.klsescreener.com/v2/", headers={"User-Agent": "Mozilla/5.0"})
html = urllib.request.urlopen(req).read().decode("utf-8")
for match in re.finditer(r'<a\s+[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html, re.DOTALL):
    href, text = match.group(1), re.sub(r'<[^>]+>', '', match.group(2)).strip()
    if text:
        print(f"Text: '{text}' -> Href: '{href}'")
