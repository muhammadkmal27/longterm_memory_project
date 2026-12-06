import time
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.append(r"c:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_Saham\engine")
from browser import open_chart_context

def main():
    target_url = "https://www.klsescreener.com/v2/charting/chart/0217"
    out_file = r"c:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_Saham\chart_snapshots\test_0217.jpg"

    with sync_playwright() as p:
        ctx = open_chart_context(p, headless=True)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        print(f"Opening {target_url}...")
        page.goto(target_url, wait_until="commit", timeout=25000)
        time.sleep(4)

        # Inspect iframes or chart containers
        iframes = page.frames
        print(f"Frames count: {len(iframes)}")
        for i, f in enumerate(iframes):
            print(f"Frame {i}: {f.url[:60]}")

        # Capture using CDP Page.captureScreenshot directly (instant, bypasses Playwright font/anim wait)
        print("Capturing screenshot via CDP...")
        cdp = ctx.new_cdp_session(page)
        res = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 85})
        import base64
        with open(out_file, "wb") as f:
            f.write(base64.b64decode(res["data"]))
        print(f"CDP screenshot saved to {out_file} successfully!")
        ctx.close()

if __name__ == "__main__":
    main()
