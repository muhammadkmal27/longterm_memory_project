"""Helper script to open or reuse the persistent Chrome Playwright browser logged into Threads."""

import argparse
import sys
import time
from playwright.sync_api import sync_playwright

from cdp_helper import DEFAULT_THREADS_CDP_PORT, launch_or_reuse_threads
from config import PROFILE_DIR, THREADS_URL


def launch_threads_browser(target_url: str = THREADS_URL, cdp_port: int = DEFAULT_THREADS_CDP_PORT) -> None:
    """Open or focus Chrome Playwright using Abu_Hanifah_Automatic/threads_profile on CDP 9223."""
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    print("=" * 65)
    print("      ABU HANIFAH AUTOMATIC: PELAYAR PLAYWRIGHT THREADS (CDP)")
    print("=" * 65)
    print(f"[*] Lokasi Profil : {PROFILE_DIR}")
    print(f"[*] Port CDP      : http://127.0.0.1:{cdp_port}")
    print(f"[*] Membuka URL   : {target_url}")
    try:
        with sync_playwright() as p:
            launch_or_reuse_threads(p, target_url=target_url, cdp_port=cdp_port)
    except Exception as exc:
        print(f"[!] Ralat melancarkan pelayar Threads: {exc}")
        time.sleep(5)
        sys.exit(1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Pelayar Chrome Playwright Threads (CDP)")
    ap.add_argument("--url", default=THREADS_URL, help="URL untuk dibuka pada tab")
    ap.add_argument("--cdp-port", type=int, default=DEFAULT_THREADS_CDP_PORT, help="Port CDP Chrome")
    ns = ap.parse_args()
    launch_threads_browser(target_url=ns.url, cdp_port=ns.cdp_port)
