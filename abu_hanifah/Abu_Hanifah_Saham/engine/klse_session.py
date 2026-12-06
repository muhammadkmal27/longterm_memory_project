"""Read KLSE Screener real-time session cookies once from shared Chrome profile."""

from __future__ import annotations

from typing import Any


def load_klse_session_cookie() -> str:
    """Open unified Chrome profile briefly to read klsescreener.com cookies without locking."""
    try:
        from playwright.sync_api import sync_playwright
        from browser import open_tv_context

        with sync_playwright() as p:
            ctx = open_tv_context(p, headless=True)
            try:
                cookies: list[dict[str, Any]] = ctx.cookies("https://www.klsescreener.com")
            finally:
                ctx.close()
        pairs = [f"{c['name']}={c['value']}" for c in cookies if c.get("name") and c.get("value")]
        return "; ".join(pairs)
    except Exception:
        return ""
