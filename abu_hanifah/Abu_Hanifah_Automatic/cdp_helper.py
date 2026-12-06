"""CDP Chrome helper for Threads persistent profile (port 9223) supporting MCP reuse."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from playwright.sync_api import BrowserContext

from config import PROFILE_DIR, THREADS_URL

DEFAULT_THREADS_CDP_PORT = 9223


def is_cdp_ready(port: int = DEFAULT_THREADS_CDP_PORT) -> bool:
    """Return True when Threads persistent Chrome CDP port is accepting connections."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.35):
            return True
    except OSError:
        return False


def is_safe_threads_url(url: str) -> bool:
    """Validate public http/https URL blocking private/loopback/metadata SSRF targets."""
    try:
        parsed = urlparse((url or "").strip())
    except ValueError:
        return False
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return False
    host = (parsed.hostname or "").lower()
    if not host or host == "localhost":
        return False
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return False
    except ValueError:
        pass
    return True


def open_threads_context(p, headless: bool = False, cdp_port: int | None = None) -> BrowserContext:
    """Launch persistent Chrome profile (threads_profile/) with native DPI and CDP port."""
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    port = cdp_port
    if not headless and port is None and not is_cdp_ready(DEFAULT_THREADS_CDP_PORT):
        port = DEFAULT_THREADS_CDP_PORT
    args = [
        "--disable-blink-features=AutomationControlled",
        "--start-maximized",
        "--no-sandbox",
        "--disable-infobars",
    ]
    if port is not None:
        args.extend([f"--remote-debugging-port={port}", "--remote-debugging-address=127.0.0.1"])
    kwargs: dict = {
        "user_data_dir": str(PROFILE_DIR),
        "headless": headless,
        "channel": "chrome",
        "args": args,
    }
    if not headless:
        kwargs["no_viewport"] = True
        kwargs["ignore_default_args"] = ["--enable-unsafe-swiftshader"]
    else:
        kwargs["viewport"] = {"width": 1280, "height": 800}
    return p.chromium.launch_persistent_context(**kwargs)


def hold_until_closed(ctx) -> None:
    """Keep Chrome Playwright window open until user closes all tabs."""
    while True:
        try:
            pages = list(ctx.pages)
            if not pages:
                break
            pages[0].wait_for_timeout(500)
        except KeyboardInterrupt:
            break
        except Exception as exc:
            msg = str(exc).lower()
            if "closed" in msg or "exit" in msg:
                try:
                    if not ctx.pages:
                        break
                except Exception:
                    break
            else:
                break


def launch_or_reuse_threads(p, target_url: str = THREADS_URL, cdp_port: int = DEFAULT_THREADS_CDP_PORT) -> bool:
    """Open URL in running Threads CDP Chrome window if active, else launch and hold open."""
    if not is_safe_threads_url(target_url):
        raise ValueError(f"Unsupported or unsafe Threads URL: {target_url}")
    if is_cdp_ready(cdp_port):
        browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}")
        ctx = browser.contexts[0] if browser.contexts else browser.new_context()
        page = ctx.new_page()
        try:
            page.goto(target_url, wait_until="domcontentloaded", timeout=35000)
        except Exception as exc:
            print(f"[!] Info navigasi: {exc}")
        page.bring_to_front()
        print("[+] Tab dibuka dan difokuskan pada Chrome Playwright Threads sedia ada.")
        browser.close()
        return True
    ctx = open_threads_context(p, headless=False, cdp_port=cdp_port)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    try:
        page.goto(target_url, wait_until="domcontentloaded", timeout=35000)
    except Exception as exc:
        print(f"[!] Info navigasi: {exc}")
    print("[+] Pelayar Threads dibuka dengan port CDP. Tutup tetingkap Chrome apabila selesai.")
    try:
        hold_until_closed(ctx)
    finally:
        try:
            ctx.close()
        except Exception:
            pass
    return False
