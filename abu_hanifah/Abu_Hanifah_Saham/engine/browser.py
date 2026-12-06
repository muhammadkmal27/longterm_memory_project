"""Playwright persistent Chrome context manager for KLSE Screener and TradingView."""

import socket
from playwright.sync_api import BrowserContext

from config import PROFILE_DIR, VIEWPORT_HEIGHT, VIEWPORT_WIDTH

DEFAULT_CDP_PORT = 9222


def is_cdp_ready(port: int = DEFAULT_CDP_PORT) -> bool:
    """Return True when local Chrome remote debugging port is accepting connections."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.35):
            return True
    except OSError:
        return False


def get_browser_args(debug_port: int | None = None) -> list[str]:
    """Return stealth arguments to prevent bot detection and ensure crisp rendering."""
    args = [
        "--disable-blink-features=AutomationControlled",
        "--start-maximized",
        "--no-sandbox",
        "--disable-infobars",
    ]
    if debug_port is not None:
        args.extend([
            f"--remote-debugging-port={debug_port}",
            "--remote-debugging-address=127.0.0.1",
        ])
    return args


def open_chart_context(
    p,
    headless: bool = True,
    viewport_size: tuple[int, int] | None = None,
    cdp_port: int | None = None,
) -> BrowserContext:
    """Launch or resume persistent Google Chrome profile (browser_profile/)."""
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    resolved_port = cdp_port
    if not headless and resolved_port is None and not is_cdp_ready(DEFAULT_CDP_PORT):
        resolved_port = DEFAULT_CDP_PORT
    kwargs: dict = {
        "user_data_dir": str(PROFILE_DIR),
        "headless": headless,
        "channel": "chrome",
        "args": get_browser_args(debug_port=resolved_port),
    }
    if not headless and viewport_size is None:
        # Avoid 1.0000000149 DPR fractional-pixel smear on Windows DPI scaling.
        kwargs["no_viewport"] = True
        kwargs["ignore_default_args"] = ["--enable-unsafe-swiftshader"]
    else:
        w, h = viewport_size or (VIEWPORT_WIDTH, VIEWPORT_HEIGHT)
        kwargs["viewport"] = {"width": w, "height": h}
    return p.chromium.launch_persistent_context(**kwargs)


def open_tv_context(
    p,
    headless: bool = False,
    viewport_size: tuple[int, int] | None = None,
    cdp_port: int | None = None,
) -> BrowserContext:
    """Launch unified persistent Chrome profile (shared with BUKA_BROWSER_LOGIN.bat) for TradingView."""
    return open_chart_context(p, headless=headless, viewport_size=viewport_size, cdp_port=cdp_port)


def launch_or_reuse_browser(
    p,
    target_url: str,
    open_new_tab_when_reused: bool = True,
    cdp_port: int = DEFAULT_CDP_PORT,
) -> bool:
    """Open URL in running CDP Chrome window if active, else launch and hold Chrome open."""
    if not target_url.startswith(("http://", "https://")):
        raise ValueError(f"Unsupported browser URL scheme: {target_url}")

    if is_cdp_ready(cdp_port):
        browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}")
        ctx = browser.contexts[0] if browser.contexts else browser.new_context()
        if open_new_tab_when_reused or not ctx.pages:
            page = ctx.new_page()
            try:
                page.goto(target_url, wait_until="domcontentloaded", timeout=35000)
            except Exception as exc:
                print(f"[!] Info navigasi: {exc}")
        else:
            page = ctx.pages[-1]
        page.bring_to_front()
        print("[+] Tab dibuka dan difokuskan pada tetingkap Chrome Playwright sedia ada.")
        browser.close()
        return True

    ctx = open_tv_context(p, headless=False, viewport_size=None, cdp_port=cdp_port)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    try:
        page.goto(target_url, wait_until="domcontentloaded", timeout=35000)
    except Exception as exc:
        print(f"[!] Info navigasi: {exc}")
    page.bring_to_front()
    print("[+] Pelayar Chrome telah dibuka. Tutup tetingkap Chrome apabila selesai.")
    try:
        hold_browser_open_until_closed(ctx)
    finally:
        try:
            ctx.close()
        except Exception:
            pass
    return False


def hold_browser_open_until_closed(ctx: BrowserContext) -> None:
    """Keep persistent Playwright Chrome open until the user closes all Chrome windows."""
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
