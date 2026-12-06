"""TradingView Paper Trading ('Stock Paper Trade BBMTF') execution & sync controller."""

from __future__ import annotations

import argparse
from datetime import datetime
import re
import sys
from pathlib import Path
from typing import Any
import urllib.parse

BASE_DIR = Path(__file__).resolve().parent
ENGINE_DIR = BASE_DIR / "engine"
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from browser import open_tv_context
from config import PAPER_ACCOUNT_NAME, TV_CHART_URL
from paper_trade_store import load_paper_trades, load_setup_beli_config, save_paper_trades, upsert_paper_trade
from tv_order_dom import ensure_paper_account_ui, is_tv_logged_in, submit_market_bracket_buy_ui

TV_TICKER_RE = re.compile(r"^[A-Z0-9&._-]{1,20}$")


def build_tv_chart_url(ticker: str, exchange: str = "MYX") -> str:
    """Build safe URL-encoded TradingView chart link for a Bursa Malaysia stock."""
    sym = str(ticker or "").strip().upper()
    if not TV_TICKER_RE.match(sym):
        raise ValueError(f"Invalid TradingView ticker: {ticker!r}")
    ex = str(exchange or "MYX").strip().upper()
    encoded = urllib.parse.quote(f"{ex}:{sym}", safe="")
    return f"{TV_CHART_URL}?symbol={encoded}"


def parse_paper_account_metrics(panel_text: str) -> dict[str, float]:
    """Extract Equity, Realized PnL, Unrealized PnL, and Available funds from TradingView panel text."""
    patterns = {
        "unrealized_pnl": r"\bUnrealized\s*PnL\s*([-+]?[0-9,]+(?:\.[0-9]+)?)",
        "realized_pnl": r"\bRealized\s*PnL\s*([-+]?[0-9,]+(?:\.[0-9]+)?)",
        "equity": r"\bEquity\s*([-+]?[0-9,]+(?:\.[0-9]+)?)",
        "available_funds": r"\bAvailable\s*funds\s*([-+]?[0-9,]+(?:\.[0-9]+)?)",
    }
    out: dict[str, float] = {}
    for key, pat in patterns.items():
        m = re.search(pat, panel_text or "", re.I)
        if m:
            out[key] = float(m.group(1).replace(",", ""))
    return out


def _is_logged_in(page: Any) -> bool:
    """Delegate TradingView login state verification."""
    return is_tv_logged_in(page)


def _ensure_paper_account(page: Any, account_name: str = PAPER_ACCOUNT_NAME) -> tuple[bool, str]:
    """Delegate connecting Paper Trading panel and selecting the target sub-account."""
    return ensure_paper_account_ui(page, account_name)


def _submit_bracket_buy(
    page: Any,
    units: int,
    sl_price: float,
    tp_price: float,
    account_name: str = PAPER_ACCOUNT_NAME,
    submit: bool = True,
) -> tuple[bool, str]:
    """Delegate verified TradingView Order Ticket bracket buy execution."""
    return submit_market_bracket_buy_ui(page, account_name, units, sl_price, tp_price, submit=submit)


def execute_paper_buy(
    ticker: str,
    code: str,
    level: str,
    decision: dict[str, Any],
    headless: bool = True,
    c1_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Record simulated or execute real TradingView Paper Trading Market Buy with TP & SL brackets."""
    plan = decision["plan"]
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    trade_id = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{code}"
    trade_rec: dict[str, Any] = {
        "id": trade_id,
        "code": code,
        "ticker": ticker,
        "level": level,
        "entry_time": now_str,
        "entry_price": plan["entry_price"],
        "units": plan["units"],
        "est_value_rm": plan["est_value_rm"],
        "sl_price": plan["sl_price"],
        "tp_price": plan["tp_price"],
        "sl_pct": plan["sl_pct"],
        "tp_pct": plan["tp_pct"],
        "rr_ratio": plan["rr_ratio"],
        "account_name": decision["account_name"],
        "status": "SIMULATED" if decision["dry_run"] else "OPEN",
        "note": "; ".join(decision["reasons"]) if decision["reasons"] else "Auto-Buy diluluskan setup_beli.md",
    }
    if c1_info:
        trade_rec["c1_time"] = c1_info.get("c1_time_str", "")
        trade_rec["c1_lower_wick"] = c1_info.get("lower_wick", 0.0)
        trade_rec["c1_wick_pct"] = c1_info.get("wick_pct", 0.0)

    if decision["dry_run"]:
        store = load_paper_trades()
        upsert_paper_trade(store, trade_rec)
        save_paper_trades(store)
        return {"ok": True, "mode": "dry_run", "trade": trade_rec}

    from playwright.sync_api import sync_playwright

    url = build_tv_chart_url(ticker)
    with sync_playwright() as p:
        ctx = open_tv_context(p, headless=headless, viewport_size=(1440, 900))
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=35000)
            page.wait_for_timeout(4500)
            if not _is_logged_in(page):
                return {"ok": False, "error": "Sesi TradingView belum log masuk. Jalankan BUKA_TRADINGVIEW_LOGIN.bat."}
            acc_ok, acc_msg = _ensure_paper_account(page, decision["account_name"])
            if not acc_ok:
                return {"ok": False, "error": acc_msg}
            ord_ok, ord_msg = _submit_bracket_buy(
                page,
                plan["units"],
                plan["sl_price"],
                plan["tp_price"],
                account_name=decision["account_name"],
                submit=True,
            )
            if not ord_ok:
                return {"ok": False, "error": ord_msg}
            store = load_paper_trades()
            trade_rec["note"] = ord_msg
            upsert_paper_trade(store, trade_rec)
            save_paper_trades(store)
            return {"ok": True, "mode": "live_paper", "trade": trade_rec, "message": ord_msg}
        finally:
            ctx.close()


def sync_tv_paper_session(headless: bool = False, keep_open: bool = False) -> dict[str, Any]:
    """Open TradingView Paper Trading ('Stock Paper Trade BBMTF') and sync metrics into paper_trades.json."""
    from playwright.sync_api import sync_playwright

    cfg = load_setup_beli_config()
    acc_name = cfg.get("paper_account", PAPER_ACCOUNT_NAME)
    url = build_tv_chart_url("SIME")
    store = load_paper_trades()

    with sync_playwright() as p:
        ctx = open_tv_context(p, headless=headless, viewport_size=(1440, 900))
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=35000)
            page.wait_for_timeout(4500)
            if not _is_logged_in(page):
                return {"ok": False, "error": "Belum log masuk TradingView. Sila jalankan BUKA_TRADINGVIEW_LOGIN.bat."}
            acc_ok, acc_msg = _ensure_paper_account(page, acc_name)
            txt = page.locator("body").inner_text(timeout=4000)
            metrics = parse_paper_account_metrics(txt)
            if metrics:
                store.update(metrics)
                save_paper_trades(store)
            if keep_open:
                print(f"[*] TradingView '{acc_name}' dibuka & sedia! Tekan Ctrl+C bila mahu tutup.")
                try:
                    while True:
                        page.wait_for_timeout(5000)
                except KeyboardInterrupt:
                    pass
            return {"ok": acc_ok, "message": acc_msg, "metrics": metrics}
        finally:
            ctx.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="TradingView Paper Trading BBMTF Controller")
    parser.add_argument("--open-ui", action="store_true", help="Open TradingView Stock Paper Trade BBMTF visually")
    parser.add_argument("--sync", action="store_true", help="Sync account metrics from TradingView into paper_trades.json")
    parser.add_argument("--headless", action="store_true", help="Run browser headless during sync")
    args = parser.parse_args()

    if args.open_ui:
        print(sync_tv_paper_session(headless=False, keep_open=True))
    elif args.sync:
        print(sync_tv_paper_session(headless=args.headless, keep_open=False))
    else:
        cfg = load_setup_beli_config()
        print(f"Akaun: {cfg['paper_account']} | Auto-Trade: {cfg['auto_trade_enabled']} | Dry-Run: {cfg['dry_run_only']}")


if __name__ == "__main__":
    main()
