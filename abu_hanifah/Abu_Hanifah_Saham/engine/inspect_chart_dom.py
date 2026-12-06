import time
import sys
from playwright.sync_api import sync_playwright

sys.path.append(r"c:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_Saham\engine")
from browser import open_chart_context

def main():
    target_url = "https://www.klsescreener.com/v2/charting/chart/0217"
    with sync_playwright() as p:
        ctx = open_chart_context(p, headless=True)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        print(f"Opening {target_url}...")
        page.goto(target_url, wait_until="commit", timeout=25000)
        
        # Wait up to 20 seconds to see what appears
        for sec in range(20):
            time.sleep(1)
            canvases = page.locator("canvas").count()
            iframes = page.locator("iframe").count()
            print(f"Sec {sec+1}: canvases={canvases}, iframes={iframes}")
            if canvases > 0:
                print("Canvas chart elements found!")
                break
                
        time.sleep(3)
        cdp = ctx.new_cdp_session(page)
        res = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 85})
        import base64
        with open(r"c:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_Saham\chart_snapshots\test_0217_loaded.jpg", "wb") as f:
            f.write(base64.b64decode(res["data"]))
        ctx.close()

if __name__ == "__main__":
    main()
