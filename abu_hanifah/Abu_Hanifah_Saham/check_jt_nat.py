"""Script to inspect JTGROUP (0292) and NATGATE (0270) on Weekly and Monthly timeframes."""

import time
import base64
from pathlib import Path
from playwright.sync_api import sync_playwright

SNAPSHOT_DIR = Path(r"c:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_Saham\chart_snapshots")
SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)


def capture_cdp_screenshot(page, file_path: Path):
    cdp = page.context.new_cdp_session(page)
    res = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 85})
    file_path.write_bytes(base64.b64decode(res["data"]))
    print(f"[+] Tangkapan skrin disimpan: {file_path}")


def inspect_counter(page, code: str, name: str):
    url = f"https://www.klsescreener.com/v2/charting/chart/{code}"
    print(f"\n[*] Membuka {name} ({code}) di: {url}")
    page.goto(url, wait_until="commit", timeout=30000)
    time.sleep(5)

    # 1. Weekly (W)
    print(f"[*] Menukar ke Weekly (W) untuk {name}...")
    try:
        w_btn = page.locator('div[role="button"]:has-text("W"), button:has-text("W")').first
        if w_btn.is_visible(timeout=3000):
            w_btn.click(force=True)
            time.sleep(3)
    except Exception as e:
        print(f"[!] Gagal klik W: {e}")

    capture_cdp_screenshot(page, SNAPSHOT_DIR / f"{name.lower()}_{code}_weekly.jpg")

    # 2. Monthly (M)
    print(f"[*] Menukar ke Monthly (M) untuk {name}...")
    try:
        m_btn = page.locator('div[role="button"]:has-text("M"), button:has-text("M")').first
        if m_btn.is_visible(timeout=3000):
            m_btn.click(force=True)
            time.sleep(3)
    except Exception as e:
        print(f"[!] Gagal klik M: {e}")

    capture_cdp_screenshot(page, SNAPSHOT_DIR / f"{name.lower()}_{code}_monthly.jpg")


def main():
    profile_dir = Path(r"c:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_Saham\browser_profile")
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            headless=True,
            channel="chrome",
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
            viewport={"width": 1920, "height": 1080},
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        # Route out ads
        page.route(
            "**/*",
            lambda route, req: route.abort() if any(
                ad in req.url.lower() for ad in ["doubleclick", "googlesyndication", "adservice", "tiktok", "criteo", "amazon-adsystem"]
            ) else route.continue_()
        )

        inspect_counter(page, "0292", "JTGROUP")
        inspect_counter(page, "0270", "NATGATE")
        ctx.close()


if __name__ == "__main__":
    main()
