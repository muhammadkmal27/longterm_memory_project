import time
import base64
from pathlib import Path
from playwright.sync_api import sync_playwright
import sys

sys.path.append(r"c:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_Saham\engine")
from browser import open_chart_context

def main():
    target_url = "https://www.klsescreener.com/v2/charting/chart/0217"
    out_file = r"c:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_Saham\chart_snapshots\pwrwell_loaded.jpg"

    with sync_playwright() as p:
        ctx = open_chart_context(p, headless=True)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        print(f"Opening {target_url}...")
        for attempt in range(3):
            try:
                page.goto(target_url, wait_until="commit", timeout=20000)
                break
            except Exception as e:
                time.sleep(2)

        print("Waiting for #tv_chart_container iframe...")
        page.wait_for_selector("#tv_chart_container iframe", state="visible", timeout=25000)
        print("Chart iframe detected! Giving 5s for candles to draw...")
        time.sleep(5)

        cdp = ctx.new_cdp_session(page)
        res = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 90})
        with open(out_file, "wb") as f:
            f.write(base64.b64decode(res["data"]))
        print(f"Saved chart snapshot: {out_file}")
        ctx.close()

if __name__ == "__main__":
    main()
