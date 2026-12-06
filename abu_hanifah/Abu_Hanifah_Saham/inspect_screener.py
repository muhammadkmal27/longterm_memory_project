import urllib.request
import re

req = urllib.request.Request("https://www.klsescreener.com/v2/", headers={"User-Agent": "Mozilla/5.0"})
html = urllib.request.urlopen(req).read().decode("utf-8")

# Look for ajax calls in script tags
scripts = re.findall(r'<script[^>]*>(.*?)</script>', html, re.DOTALL)
for s in scripts:
    if "ajax" in s.lower() or "shariah" in s.lower() or "post" in s.lower() or "get" in s.lower():
        # find urls in script
        urls = re.findall(r'[\'"](/v2/[^\'"]+)[\'"]', s)
        if urls:
            print("Found endpoints in script:", urls)

# Look for form inputs
forms = re.findall(r'<form[^>]*action=["\']([^"\']*)["\'][^>]*>(.*?)</form>', html, re.DOTALL)
for action, body in forms:
    print("Form action:", action)
    inputs = re.findall(r'name=["\']([^"\']+)["\']', body)
    print("Inputs:", inputs)
