"""KLSE Screener TradingView data client with Dividend & Corporate-Action Adjustment."""

from __future__ import annotations

from datetime import datetime
import json
import re
import time
import urllib.parse
import urllib.request
from typing import Any

_SESSION_COOKIE: str = ""


def set_session_cookie(cookie_header: str) -> None:
    """Store authenticated KLSE Screener session cookies in memory for real-time fetches."""
    global _SESSION_COOKIE
    _SESSION_COOKIE = str(cookie_header or "").strip()

KLSE_TV_HISTORY_URL = "https://www.klsescreener.com/v2/trading_view/history"
KLSE_TV_MARKS_URL = "https://www.klsescreener.com/v2/trading_view/timescale_marks"

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
DEFAULT_REFERER = "https://www.klsescreener.com/v2/charting/chart/0217"

VALID_RESOLUTIONS = {"1", "5", "15", "30", "60", "240", "D", "W", "M"}
SYMBOL_RE = re.compile(r"^[A-Za-z0-9._-]{1,16}$")

KLSE_ADJUSTED_COOKIES: dict[str, str] = {
    "klse.tradingview.adjusted": "1",
    "klse.tradingview.adjusted_dividend": "1",
    "klse.tradingview.rounded_price": "1",
}

KLSE_UNADJUSTED_COOKIES: dict[str, str] = {
    "klse.tradingview.adjusted": "0",
    "klse.tradingview.adjusted_dividend": "0",
    "klse.tradingview.rounded_price": "1",
}


def validate_tv_params(symbol: str, resolution: str, days: int) -> tuple[str, str, int]:
    """Validate and normalize TradingView history query parameters."""
    sym = str(symbol or "").strip().upper()
    if not SYMBOL_RE.match(sym):
        raise ValueError(f"Invalid symbol: {symbol!r}")
    res = str(resolution or "").strip()
    if res not in VALID_RESOLUTIONS:
        raise ValueError(f"Invalid resolution: {resolution!r}")
    lookback_days = int(days)
    if lookback_days < 1 or lookback_days > 10000:
        raise ValueError(f"Invalid lookback days: {days!r}")
    return sym, res, lookback_days


def build_cookie_header(adjusted: bool = True) -> str:
    """Build Cookie header combining real-time session cookies and Chart Price/Div toggles."""
    cookie_map = KLSE_ADJUSTED_COOKIES if adjusted else KLSE_UNADJUSTED_COOKIES
    adj_part = "; ".join(f"{k}={v}" for k, v in cookie_map.items())
    return f"{_SESSION_COOKIE}; {adj_part}" if _SESSION_COOKIE else adj_part


def build_tv_headers(adjusted: bool = True, referer: str = DEFAULT_REFERER) -> dict[str, str]:
    """Return HTTP headers including adjustment cookies for KLSE Screener requests."""
    return {
        "User-Agent": DEFAULT_USER_AGENT,
        "Referer": referer,
        "Cookie": build_cookie_header(adjusted=adjusted),
    }


def build_tv_history_url(symbol: str, resolution: str, start_ts: int, end_ts: int) -> str:
    """Construct validated URL-encoded TradingView UDF history endpoint."""
    sym, res, _ = validate_tv_params(symbol, resolution, 1)
    query = urllib.parse.urlencode(
        {
            "symbol": sym,
            "resolution": res,
            "from": int(start_ts),
            "to": int(end_ts),
        }
    )
    return f"{KLSE_TV_HISTORY_URL}?{query}"


def fetch_tv_history(
    symbol: str,
    resolution: str,
    days: int,
    adjusted: bool = True,
    retries: int = 3,
    timeout: int = 15,
    now_ts: int | None = None,
    lookback_seconds: int | None = None,
) -> dict[str, Any] | None:
    """Fetch OHLCV candles from KLSE Screener with Dividend/Split adjustment cookies."""
    sym, res, lookback_days = validate_tv_params(symbol, resolution, days)
    end_ts = int(now_ts if now_ts is not None else time.time())
    span = int(lookback_seconds) if lookback_seconds is not None else lookback_days * 24 * 3600
    start_ts = end_ts - max(60, span)
    url = build_tv_history_url(sym, res, start_ts, end_ts)
    headers = build_tv_headers(adjusted=adjusted)

    attempts = max(1, int(retries))
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, dict) and data.get("s") == "ok" and data.get("c"):
                return data
        except Exception:
            if attempt < attempts - 1:
                time.sleep(0.5)
    return None


def fetch_realtime_quote_1m(symbol: str, now_ts: int | None = None) -> tuple[float | None, float | None, int | None]:
    """Return (latest_close, latest_low, latest_bar_ts) for today's real-time 1m bar."""
    ref_ts = int(now_ts if now_ts is not None else time.time())
    today = datetime.fromtimestamp(ref_ts).strftime("%Y-%m-%d")
    d = fetch_tv_history(symbol, "1", 1, adjusted=True, retries=1, timeout=8, now_ts=ref_ts, lookback_seconds=1800)
    if not d or not d.get("t"):
        return None, None, None
    last_t = int(d["t"][-1])
    if datetime.fromtimestamp(last_t).strftime("%Y-%m-%d") != today:
        return None, None, None
    return float(d["c"][-1]), float(d["l"][-1]), last_t


def fetch_timescale_marks(
    symbol: str,
    days: int = 365,
    resolution: str = "D",
    adjusted: bool = True,
    timeout: int = 15,
    now_ts: int | None = None,
) -> list[dict[str, Any]]:
    """Fetch corporate-action timescale marks (dividends/splits) from KLSE Screener."""
    sym, res, lookback_days = validate_tv_params(symbol, resolution, days)
    end_ts = int(now_ts if now_ts is not None else time.time())
    start_ts = end_ts - lookback_days * 24 * 3600
    query = urllib.parse.urlencode(
        {
            "symbol": sym,
            "resolution": res,
            "from": start_ts,
            "to": end_ts,
        }
    )
    url = f"{KLSE_TV_MARKS_URL}?{query}"
    req = urllib.request.Request(url, headers=build_tv_headers(adjusted=adjusted))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        return payload if isinstance(payload, list) else []
    except Exception:
        return []
