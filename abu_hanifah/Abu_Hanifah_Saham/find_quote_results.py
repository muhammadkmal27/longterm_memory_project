import urllib.request
import re

req = urllib.request.Request("https://www.klsescreener.com/v2/", headers={"User-Agent": "Mozilla/5.0"})
html = urllib.request.urlopen(req).read().decode("utf-8")
idx = html.find("quote_results")
if idx != -1:
    print(html[idx-100:idx+400])
else:
    print("quote_results not found in main html")
