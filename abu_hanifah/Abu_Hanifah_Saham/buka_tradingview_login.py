"""Launch or reuse unified Chrome browser_profile/ for TradingView."""

import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
ENGINE_DIR = BASE_DIR / "engine"
sys.path.insert(0, str(ENGINE_DIR))

from browser import launch_or_reuse_browser
from config import PAPER_ACCOUNT_NAME, PROFILE_DIR, TV_BASE_URL


def launch_tv_login_browser() -> None:
    """Open TradingView sign-in page using shared Chrome profile (browser_profile/)."""
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    signin_url = f"{TV_BASE_URL}/accounts/signin/"

    print("=" * 70)
    print("      ABU HANIFAH SAHAM: LOG MASUK TRADINGVIEW (PAPER TRADING)")
    print("=" * 70)
    print(f"[*] Profil Kekal  : {PROFILE_DIR}")
    print(f"[*] Akaun Sasaran : {PAPER_ACCOUNT_NAME}")
    print(f"[*] Membuka URL   : {signin_url}\n")

    try:
        with sync_playwright() as p:
            reused = launch_or_reuse_browser(
                p, target_url=signin_url, open_new_tab_when_reused=True
            )
            if not reused:
                print("\n[+] Sesi Google + KLSE Screener + TradingView berjaya disimpan di browser_profile/!")
    except Exception as exc:
        print(f"[!] Ralat melancarkan pelayar TradingView: {exc}")
        time.sleep(5)


if __name__ == "__main__":
    launch_tv_login_browser()
