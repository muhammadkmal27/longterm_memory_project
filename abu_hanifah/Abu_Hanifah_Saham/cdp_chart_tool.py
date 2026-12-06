"""CDP Playwright stock chart controller: open KLSE/TradingView charts & draw lines."""

import argparse
import re
import sys
from pathlib import Path
import urllib.parse
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
ENGINE_DIR = BASE_DIR / "engine"
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from browser import DEFAULT_CDP_PORT, is_cdp_ready, launch_or_reuse_browser
from chart_grabber import switch_timeframe
from config import KLSE_BASE_URL, KLSE_CHART_URL, TV_CHART_URL
from watchlist_targets import DEFAULT_TARGETS

BURSA_CODE_MAP: dict[str, tuple[str, str]] = {
    "NESTLE": ("4707", "NESTLE"),
    "MAYBANK": ("1155", "MAYBANK"),
    "PBBANK": ("1295", "PBBANK"),
    "PUBLIC BANK": ("1295", "PBBANK"),
    "TENAGA": ("5347", "TENAGA"),
    "TNB": ("5347", "TENAGA"),
    "CIMB": ("1023", "CIMB"),
    "IHH": ("5225", "IHH"),
    "PMETAL": ("8869", "PMETAL"),
    "PRESS METAL": ("8869", "PMETAL"),
    "HLBANK": ("5819", "HLBANK"),
    "CELCOMDIGI": ("6947", "CDB"),
    "MAXIS": ("6012", "MAXIS"),
    "PETGAS": ("6033", "PETGAS"),
    "MISC": ("3816", "MISC"),
    "TM": ("4863", "TM"),
    "GAMUDA": ("5398", "GAMUDA"),
    "SUNWAY": ("5211", "SUNWAY"),
    "YTL": ("4677", "YTL"),
    "YTLPOWR": ("6742", "YTLPOWR"),
    "YTL POWER": ("6742", "YTLPOWR"),
    "INARI": ("0166", "INARI"),
    "TOPGLOV": ("7113", "TOPGLOV"),
    "TOP GLOVE": ("7113", "TOPGLOV"),
    "HARTA": ("5168", "HARTA"),
    "HARTALEGA": ("5168", "HARTA"),
    "SUPERMX": ("7106", "SUPERMX"),
    "SIME": ("4197", "SIME"),
    "PWRWELL": ("0217", "PWRWELL"),
    "POWERWELL": ("0217", "PWRWELL"),
}
for _item in DEFAULT_TARGETS:
    BURSA_CODE_MAP.setdefault(_item["symbol"].upper(), (_item["code"], _item["symbol"].upper()))


def resolve_stock_identity(query: str) -> tuple[str | None, str]:
    """Return (4-digit KLSE code or None, normalized symbol) using local map + live KLSE lookup."""
    cleaned = re.sub(r"[^A-Za-z0-9 &_-]", "", (query or "")).strip().upper()
    if not cleaned:
        return None, ""
    if re.fullmatch(r"\d{4}", cleaned):
        for _key, (code, sym) in BURSA_CODE_MAP.items():
            if code == cleaned:
                return code, sym
        return cleaned, cleaned
    if cleaned in BURSA_CODE_MAP:
        return BURSA_CODE_MAP[cleaned]
    for key, pair in BURSA_CODE_MAP.items():
        if key in cleaned or cleaned in key:
            return pair
    oi_dir = str(BASE_DIR.parent / "Abu_Hanifah_Open_Interpreter")
    if oi_dir not in sys.path:
        sys.path.append(oi_dir)
    try:
        from stock_lookup import lookup_bursa_stock

        live_found = lookup_bursa_stock(query)
        if live_found:
            return live_found
    except Exception:
        pass
    return None, cleaned.replace(" ", "")


def build_chart_url(site: str, query: str) -> str:
    """Build verified KLSE Screener charting URL or TradingView chart URL."""
    code, symbol = resolve_stock_identity(query)
    if site == "tv":
        if not symbol or not re.fullmatch(r"[A-Z0-9&._-]{1,20}", symbol):
            return TV_CHART_URL
        return f"{TV_CHART_URL}?symbol={urllib.parse.quote(f'MYX:{symbol}', safe='')}"
    if code:
        return f"{KLSE_CHART_URL}/{code}"
    q = urllib.parse.quote(query.strip(), safe="")
    return f"{KLSE_BASE_URL}/v2/stocks?q={q}" if q else f"{KLSE_BASE_URL}/v2/screener"


def open_chart_tab(site: str, query: str, timeframe: str = "", cdp_port: int = DEFAULT_CDP_PORT) -> str:
    """Open stock chart tab in existing CDP Chrome (or launch persistent Chrome) and bring to front."""
    url = build_chart_url(site, query)
    with sync_playwright() as p:
        reused = launch_or_reuse_browser(p, target_url=url, open_new_tab_when_reused=True, cdp_port=cdp_port)
        if reused and timeframe and is_cdp_ready(cdp_port):
            browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}")
            ctx = browser.contexts[0]
            if ctx.pages:
                switch_timeframe(ctx.pages[-1], timeframe)
                ctx.pages[-1].bring_to_front()
            browser.close()
    return url


def _pick_chart_page(pages: list, site: str = "auto"):
    """Select matching TradingView or KLSE charting tab over ad/blank tabs."""
    for p_item in reversed(pages):
        u = (getattr(p_item, "url", "") or "").lower()
        if site == "tv" and "tradingview.com/chart" in u:
            return p_item
        if site == "klse" and "klsescreener.com/v2/charting" in u:
            return p_item
    for marker in ("tradingview.com/chart", "klsescreener.com/v2/charting"):
        for p_item in reversed(pages):
            if marker in (getattr(p_item, "url", "") or "").lower():
                return p_item
    return pages[-1]


def draw_chart_line(
    x1_pct: float = 0.25, y1_pct: float = 0.55, x2_pct: float = 0.75, y2_pct: float = 0.45,
    mode: str = "trendline", cdp_port: int = DEFAULT_CDP_PORT, site: str = "auto",
) -> str:
    """Activate drawing tool and plot line across largest visible chart canvas (page or iframe) via CDP."""
    if not is_cdp_ready(cdp_port):
        return "Pelayar Chrome Playwright CDP belum terbuka, Tuan."
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}")
        ctx = browser.contexts[0]
        if not ctx.pages:
            browser.close()
            return "Tiada tab carta dibuka dalam pelayar."
        page = _pick_chart_page(ctx.pages, site=site)
        page.bring_to_front()
        best_box = None
        frames = getattr(page, "frames", None) or [page]
        for frame in frames:
            try:
                canvases = frame.locator("canvas").all()
            except Exception:
                continue
            for el in canvases:
                try:
                    box = el.bounding_box()
                except Exception:
                    continue
                if box and (not best_box or (box["width"] * box["height"]) > (best_box["width"] * best_box["height"])):
                    best_box = box
        if not best_box or best_box["width"] < 150:
            browser.close()
            return f"Kanvas carta tidak dijumpai di tab semasa ({page.url})."
        hotkey = "Alt+h" if mode == "hline" else "Alt+t"
        page.keyboard.press(hotkey)
        page.wait_for_timeout(250)
        p1x = best_box["x"] + best_box["width"] * min(max(x1_pct, 0.08), 0.92)
        p1y = best_box["y"] + best_box["height"] * min(max(y1_pct, 0.08), 0.92)
        p2x = best_box["x"] + best_box["width"] * min(max(x2_pct, 0.08), 0.92)
        p2y = best_box["y"] + best_box["height"] * min(max(y2_pct, 0.08), 0.92)
        page.mouse.click(p1x, p1y)
        if mode != "hline":
            page.wait_for_timeout(150)
            page.mouse.click(p2x, p2y)
        page.wait_for_timeout(300)
        title = page.title()
        browser.close()
        return f"Garisan {mode} dilukis pada kanvas carta '{title}'."


def get_price(query: str, cdp_port: int = DEFAULT_CDP_PORT) -> str:
    """Fetch real-time KLSE 1m or latest daily quote and read live CDP chart title if open."""
    code, sym = resolve_stock_identity(query)
    if not code:
        return f"Kaunter '{query}' tidak dijumpai di KLSE."
    parts, cookie = [], ""
    if is_cdp_ready(cdp_port):
        try:
            with sync_playwright() as p:
                br = p.chromium.connect_over_cdp(f"http://127.0.0.1:{cdp_port}")
                ctx = br.contexts[0]
                cks = ctx.cookies("https://www.klsescreener.com")
                cookie = "; ".join(f"{c['name']}={c['value']}" for c in cks if c.get("name") and c.get("value"))
                for pg in ctx.pages:
                    u = (pg.url or "").lower()
                    if code in u or sym.lower() in u:
                        parts.append(f"Tab CDP: {pg.title()}")
                        break
                br.close()
        except Exception:
            pass
    try:
        from klse_session import load_klse_session_cookie
        from price_adjustment import fetch_realtime_quote_1m, fetch_tv_history, set_session_cookie

        cookie = cookie or load_klse_session_cookie()
        if cookie:
            set_session_cookie(cookie)
        close_1m, _, _ = fetch_realtime_quote_1m(code)
        if close_1m is not None:
            parts.insert(0, f"{sym} ({code}): RM{float(close_1m):.3f} (Masa nyata 1m)")
        else:
            d = fetch_tv_history(code, "D", 7, retries=1, timeout=8)
            if d and d.get("c"):
                vol = int(d["v"][-1]) if d.get("v") else 0
                parts.insert(0, f"{sym} ({code}): RM{float(d['c'][-1]):.3f} (Terkini/Tutup, Vol {vol:,})")
    except Exception:
        pass
    return " | ".join(parts) if parts else f"Tiada data harga masa nyata untuk {sym} ({code})."


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Kawalan Carta Saham CDP Playwright")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_open = sub.add_parser("open")
    p_open.add_argument("--site", choices=["klse", "tv"], default="klse")
    p_open.add_argument("--query", required=True)
    p_open.add_argument("--tf", default="")
    p_draw = sub.add_parser("draw")
    p_draw.add_argument("--site", choices=["auto", "klse", "tv"], default="auto")
    p_draw.add_argument("--mode", choices=["trendline", "hline"], default="trendline")
    p_draw.add_argument("--x1", type=float, default=0.25)
    p_draw.add_argument("--y1", type=float, default=0.55)
    p_draw.add_argument("--x2", type=float, default=0.75)
    p_draw.add_argument("--y2", type=float, default=0.45)
    p_price = sub.add_parser("price")
    p_price.add_argument("--query", required=True)
    ns = ap.parse_args()
    if ns.cmd == "open":
        print("OPENED_CHART_URL:", open_chart_tab(ns.site, ns.query, timeframe=ns.tf))
    elif ns.cmd == "draw":
        print(draw_chart_line(ns.x1, ns.y1, ns.x2, ns.y2, mode=ns.mode, site=ns.site))
    elif ns.cmd == "price":
        print(get_price(ns.query))
