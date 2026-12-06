import time
from playwright.sync_api import sync_playwright
import sys

sys.path.append(r"c:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_Saham\engine")
from browser import open_chart_context

def main():
    target_url = "https://www.klsescreener.com/v2/charting/chart/0217"
    with sync_playwright() as p:
        ctx = open_chart_context(p, headless=True)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        page.on("console", lambda msg: print(f"[Console {msg.type}]: {msg.text[:120]}"))
        page.on("pageerror", lambda err: print(f"[PageError]: {err}"))

        print(f"Opening {target_url}...")
        page.goto(target_url, wait_until="commit", timeout=25000)
        time.sleep(6)

        # Check containers
        html = page.content()
        print("Page HTML length:", len(html))
        has_tv = "tv_chart_container" in html
        print("Contains tv_chart_container:", has_tv)

        ctx.close()

if __name__ == "__main__":
    main()
