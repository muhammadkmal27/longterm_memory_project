"""Pure rule evaluators and 5m Candle Rejection validator for setup_beli.md."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from paper_trade_store import (
    calculate_position_plan,
    has_active_position,
    load_paper_trades,
    load_setup_beli_config,
)


def is_within_trading_window(now_dt: datetime, cfg: dict[str, Any]) -> bool:
    """Return True if now_dt falls inside any allowed trading session window."""
    windows = cfg.get("trading_windows") or []
    if not windows:
        return True
    hm = now_dt.strftime("%H:%M")
    for win in windows:
        if isinstance(win, (list, tuple)) and len(win) == 2:
            if str(win[0]) <= hm <= str(win[1]):
                return True
    return False


def count_open_and_today_trades(store: dict[str, Any], now_dt: datetime) -> tuple[int, int]:
    """Return (open_count, trades_today_count) from paper trading store."""
    today = now_dt.strftime("%Y-%m-%d")
    open_cnt = sum(1 for tr in store.get("trades", []) if tr.get("status") in ("OPEN", "PENDING"))
    today_cnt = sum(1 for tr in store.get("trades", []) if str(tr.get("entry_time", "")).startswith(today))
    return open_cnt, today_cnt


def evaluate_setup_beli(
    counter: dict[str, Any],
    current_price: float,
    lulus_kajian_keys: set[tuple[str, str]] | None = None,
    cfg: dict[str, Any] | None = None,
    store: dict[str, Any] | None = None,
    now_dt: datetime | None = None,
    check_session: bool = True,
) -> dict[str, Any]:
    """Validate whether a triggered watchlist target passes setup_beli.md and R:R sizing."""
    config = cfg if cfg is not None else load_setup_beli_config()
    ledger = store if store is not None else load_paper_trades()
    dt = now_dt or datetime.now()

    code = str(counter.get("code", "")).strip()
    symbol = str(counter.get("symbol", "")).strip().upper()
    level = str(counter.get("level", "")).strip()
    reasons: list[str] = []

    if float(current_price) < float(config.get("min_entry_price_rm", 0.20)):
        reasons.append(f"Harga RM{current_price:.3f} < minimum RM{config.get('min_entry_price_rm', 0.20):.2f}")

    allow_levels = config.get("allow_levels") or []
    if allow_levels and level not in allow_levels:
        reasons.append(f"Aras '{level}' tidak termasuk dalam allow_levels")

    is_lulus = counter.get("kajian_lulus")
    if is_lulus is None and lulus_kajian_keys is not None:
        is_lulus = (code, level) in lulus_kajian_keys
    if config.get("require_kajian_lulus", False) and not is_lulus:
        reasons.append("Tidak lulus Kriteria Kajian Abu Hanifah")

    if check_session and not is_within_trading_window(dt, config):
        reasons.append(f"Di luar waktu dagangan dibenarkan ({dt.strftime('%H:%M')})")

    if has_active_position(ledger, symbol, code=code):
        reasons.append(f"Sudah ada posisi aktif / rekod hari ini bagi {symbol}")

    open_cnt, today_cnt = count_open_and_today_trades(ledger, dt)
    max_open = int(config.get("max_open_positions", 5))
    max_day = int(config.get("max_trades_per_day", 5))
    if open_cnt >= max_open:
        reasons.append(f"Had posisi terbuka penuh ({open_cnt}/{max_open})")
    if today_cnt >= max_day:
        reasons.append(f"Had dagangan harian penuh ({today_cnt}/{max_day})")

    plan = calculate_position_plan(current_price, config)
    if not plan.get("valid"):
        reasons.append(str(plan.get("reason", "Pelan saiz/SL/TP tidak sah")))
    else:
        avail = float(ledger.get("available_funds", config.get("initial_capital_rm", 100000.0)))
        if avail < float(plan.get("est_value_rm", 0)):
            reasons.append(f"Baki dana tidak mencukupi (RM{avail:.2f} < RM{plan['est_value_rm']:.2f})")

    eligible = len(reasons) == 0
    auto_on = bool(config.get("auto_trade_enabled", False))
    dry_run = bool(config.get("dry_run_only", True))
    if not auto_on:
        reasons.append("auto_trade_enabled=false dalam setup_beli.md")

    return {
        "ticker": symbol,
        "code": code,
        "level": level,
        "eligible": eligible,
        "should_execute": eligible and auto_on and not dry_run,
        "dry_run": dry_run or not auto_on,
        "reasons": reasons,
        "plan": plan,
        "account_name": config.get("paper_account", "Stock Paper Trade BBMTF"),
    }


def calc_c1_block_ts(epoch_ts: int, tf_seconds: int = 300) -> int:
    """Return opening epoch timestamp of the 5m candle block containing epoch_ts."""
    return (int(epoch_ts) // int(tf_seconds)) * int(tf_seconds)


def check_5m_candle_rejection(
    candle: dict[str, Any],
    support_line: float | None = None,
    require_close_above_line: bool = True,
) -> dict[str, Any]:
    """Validate that closed 5m C1 has a lower shadow and closes at or above support_line."""
    o = float(candle["o"])
    h = float(candle["h"])
    l = float(candle["l"])
    c = float(candle["c"])
    t = int(candle.get("t", 0))
    body_bottom = min(o, c)
    lower_wick = round(body_bottom - l, 6)
    has_lower_shadow = lower_wick > 0
    line_px = float(support_line) if (support_line is not None and float(support_line) > 0) else None
    # Reject candles that pierce and close below the BB support line even with a lower wick.
    closed_above_line = True if (line_px is None or not require_close_above_line) else (c + 1e-6 >= line_px)
    rejected = has_lower_shadow and closed_above_line
    span = max(h - l, 1e-6)
    wick_pct = round((lower_wick / span) * 100.0, 2)
    fail_reason = ""
    if not has_lower_shadow and not closed_above_line and line_px is not None:
        fail_reason = f"Tiada lower shadow & tutup di bawah garisan BB RM{line_px:.3f} (C={c:.3f}, L={l:.3f})"
    elif not has_lower_shadow:
        fail_reason = f"Tiada lower shadow (C={c:.3f}, L={l:.3f})"
    elif not closed_above_line and line_px is not None:
        fail_reason = f"Tembus & tutup di bawah garisan BB RM{line_px:.3f} (C={c:.3f})"
    return {
        "rejected": rejected,
        "has_lower_shadow": has_lower_shadow,
        "closed_above_line": closed_above_line,
        "support_line": line_px,
        "fail_reason": fail_reason,
        "o": o,
        "h": h,
        "l": l,
        "c": c,
        "t": t,
        "c1_time_str": datetime.fromtimestamp(t).strftime("%H:%M") if t > 0 else "",
        "lower_wick": lower_wick,
        "wick_pct": wick_pct,
    }


def find_5m_candle(candles: dict[str, Any] | None, target_ts: int) -> dict[str, Any] | None:
    """Locate the exact OHLC candle bar matching target_ts from TV history dictionary."""
    if not candles or not candles.get("t"):
        return None
    for idx, ts in enumerate(candles["t"]):
        if int(ts) == int(target_ts):
            return {
                "t": int(ts),
                "o": float(candles["o"][idx]),
                "h": float(candles["h"][idx]),
                "l": float(candles["l"][idx]),
                "c": float(candles["c"][idx]),
            }
    return None


def has_earlier_touch_5m(
    candles: dict[str, Any] | None,
    c1_block_ts: int,
    max_touch_price: float,
) -> dict[str, Any] | None:
    """Return first earlier same-day 5m bar before c1_block_ts whose low already touched max_touch_price."""
    if not candles or not candles.get("t") or float(max_touch_price) <= 0:
        return None
    target_day = datetime.fromtimestamp(int(c1_block_ts)).strftime("%Y-%m-%d")
    threshold = float(max_touch_price) + 1e-6
    for idx, ts_raw in enumerate(candles["t"]):
        ts = int(ts_raw)
        if ts >= int(c1_block_ts):
            continue
        if datetime.fromtimestamp(ts).strftime("%Y-%m-%d") != target_day:
            continue
        bar_low = float(candles["l"][idx])
        if bar_low <= threshold:
            return {
                "t": ts,
                "time_str": datetime.fromtimestamp(ts).strftime("%H:%M"),
                "l": bar_low,
                "c": float(candles["c"][idx]),
            }
    return None
