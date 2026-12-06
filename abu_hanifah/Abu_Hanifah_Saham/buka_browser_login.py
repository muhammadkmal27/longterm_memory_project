"""Helper script to launch or reuse the persistent Chrome browser visually."""

import argparse
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
ENGINE_DIR = BASE_DIR / "engine"
sys.path.append(str(ENGINE_DIR))

from config import PROFILE_DIR, KLSE_BASE_URL
from browser import launch_or_reuse_browser


def launch_login_browser(target_url: str | None = None) -> None:
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    has_explicit_url = bool(target_url and target_url.strip())
    resolved_url = target_url.strip() if has_explicit_url else f"{KLSE_BASE_URL}/v2/members/login"

    print("=" * 65)
    print("      ABU HANIFAH SAHAM: PELANCAR PROFIL PELAYAR CHROME")
    print("=" * 65)
    print(f"[*] Lokasi Profil Browser: {PROFILE_DIR}")
    print(f"[*] Sasaran URL          : {resolved_url}")

    try:
        with sync_playwright() as p:
            reused = launch_or_reuse_browser(
                p,
                target_url=resolved_url,
                open_new_tab_when_reused=has_explicit_url,
            )
            if not reused:
                print("\n[+] Profil Chrome berjaya disimpan di browser_profile/!")
    except Exception as e:
        print(f"[!] Ralat melancarkan pelayar: {e}")
        time.sleep(5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Buka atau kawal pelayar Chrome Playwright KLSE")
    parser.add_argument("--url", default="", help="URL pilihan untuk dibuka dalam tab")
    args = parser.parse_args()
    launch_login_browser(args.url)
