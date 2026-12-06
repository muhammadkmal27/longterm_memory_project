"""Module to grab high-resolution stock charts from KLSE Screener for AI Vision."""

import time
from pathlib import Path
from playwright.sync_api import sync_playwright, Page
from config import KLSE_CHART_URL, SNAPSHOT_DIR, PAGE_TIMEOUT_MS, CHART_RENDER_WAIT_SEC
from browser import open_chart_context

def switch_timeframe(page: Page, timeframe: str) -> None:
    """Switch chart timeframe on KLSE Screener (e.g. 1m, 5m, 15m, D, W, M)."""
    tf = timeframe.upper().strip()
    try:
        # Check if button with exact timeframe text is clickable
        btn = page.locator(f'div[role="button"]:has-text("{tf}"), button:has-text("{tf}")').first
        if btn.is_visible(timeout=2000):
            btn.click(force=True)
            time.sleep(1.5)
    except Exception:
        pass

def capture_stock_chart(ticker_code: str, timeframe: str = "D", headless: bool = True) -> str:
    """Open KLSE Screener chart for a ticker and capture high-res snapshot for AI analysis."""
    clean_ticker = str(ticker_code).zfill(4)
    target_url = f"{KLSE_CHART_URL}/{clean_ticker}"
    out_file = SNAPSHOT_DIR / f"{clean_ticker}_{timeframe.lower()}.png"

    with sync_playwright() as p:
        ctx = open_chart_context(p, headless=headless)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.set_default_timeout(PAGE_TIMEOUT_MS)

        # Block ads and video trackers that cause screenshot timeouts
        try:
            page.route(
                "**/*",
                lambda route, req: route.abort() if any(
                    ad in req.url.lower() for ad in ["doubleclick", "googlesyndication", "adservice", "tiktok", "criteo", "amazon-adsystem"]
                ) else route.continue_()
            )
        except Exception:
            pass

        print(f"[*] Membuka carta KLSE Screener bagi kaunter [{clean_ticker}]...")
        for attempt in range(3):
            try:
                page.goto(target_url, wait_until="commit", timeout=25000)
                break
            except Exception as e:
                if attempt == 2:
                    ctx.close()
                    raise e
                time.sleep(2)

        # Allow chart canvas to hydrate and render indicators
        time.sleep(CHART_RENDER_WAIT_SEC)

        if timeframe != "D":
            print(f"[*] Menukar tempoh masa (timeframe) ke: {timeframe}...")
            switch_timeframe(page, timeframe)
            time.sleep(2)

        print(f"[*] Menangkap gambar carta resolusi tinggi: {out_file.name}...")
        page.screenshot(path=str(out_file), full_page=False, animations="disabled", timeout=15000)
        ctx.close()

    return str(out_file)

if __name__ == "__main__":
    import sys
    code = sys.argv[1] if len(sys.argv) > 1 else "0217"
    tf = sys.argv[2] if len(sys.argv) > 2 else "1m"
    img = capture_stock_chart(code, timeframe=tf, headless=True)
    print(f"[+] Carta berjaya disimpan: {img}")
