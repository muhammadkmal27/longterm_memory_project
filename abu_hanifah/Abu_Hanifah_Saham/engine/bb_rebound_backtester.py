"""Historical Mid & Lower BB (Weekly & Monthly) rebound & drawdown backtester."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from price_adjustment import fetch_tv_history
from study_indicators import aggregate_ohlc_tf, compute_rolling_bb_bars
from sync_bb_lines import solve_exact_touch_price


def _forward_trade_stats(days: list[dict[str, Any]], d_idx: int, entry: float) -> tuple[float, float, int | None, int | None, bool]:
    """Simulate 30-day forward rebound %, drawdown before TP, and clean TP vs SL outcome."""
    sl_px, tp_px = round(entry * 0.95, 3), round(entry * 1.10, 3)
    fw_end = min(len(days), d_idx + 30)
    raw_max = max([days[d_idx]["c"]] + [days[k]["h"] for k in range(d_idx + 1, fw_end)])
    reb_pct = round((raw_max - entry) / entry * 100.0, 2)
    hit_tp = hit_sl = None
    min_l = days[d_idx]["l"]

    for fw in range(d_idx, fw_end):
        fb = days[fw]
        if hit_tp is None:
            min_l = min(min_l, fb["l"])
        if fw == d_idx:
            if fb["l"] <= sl_px and hit_sl is None:
                hit_sl = 0
            if fb["c"] >= tp_px and hit_tp is None:
                hit_tp = 0
        else:
            if fb["l"] <= sl_px and hit_sl is None and hit_tp is None:
                hit_sl = fw - d_idx
            if fb["h"] >= tp_px and hit_tp is None:
                hit_tp = fw - d_idx

    is_clean = hit_tp is not None and (hit_sl is None or hit_tp < hit_sl)
    dd_pct = round((min_l - entry) / entry * 100.0, 2)
    return reb_pct, dd_pct, hit_tp, hit_sl, is_clean


def backtest_bb_rebounds(code: str, since_date: str = "2024-01-01", d1_data: dict | None = None) -> dict[str, Any]:
    """Compute 2024-now and 1-year Mid/Lower BB (Weekly & Monthly) >=10% rebound stats & events."""
    d1 = d1_data if d1_data is not None else fetch_tv_history(code, "D", 2200, adjusted=True, retries=2, timeout=15)
    if not d1 or not d1.get("t"):
        return {
            "waves": 0, "reb10": 0, "clean_tp": 0, "rate10": 0.0,
            "waves_1y": 0, "reb10_1y": 0, "clean_1y": 0, "rate10_1y": 0.0,
            "last_px": 0.0, "events": [],
        }

    weekly_map, monthly_map = aggregate_ohlc_tf(d1)
    w_bars = compute_rolling_bb_bars(weekly_map)
    m_bars = compute_rolling_bb_bars(monthly_map)
    w_lookup = {b["key"]: (i, b) for i, b in enumerate(w_bars)}
    m_lookup = {b["key"]: (i, b) for i, b in enumerate(m_bars)}

    days = [
        {"dt": datetime.fromtimestamp(t), "ds": datetime.fromtimestamp(t).strftime("%Y-%m-%d"), "o": o, "h": h, "l": l, "c": c}
        for t, o, h, l, c in zip(d1["t"], d1["o"], d1["h"], d1["l"], d1["c"])
    ]
    cutoff_1y = (days[-1]["dt"] - timedelta(days=366)).strftime("%Y-%m-%d")
    waves = reb10 = clean_tp = waves_1y = reb10_1y = clean_1y = 0
    events: list[dict[str, Any]] = []
    cutoff_idx = max(0, len(days) - 2)

    for tf, band, lookup, tf_bars in [
        ("Weekly", "Mid BB", w_lookup, w_bars),
        ("Weekly", "Lower BB", w_lookup, w_bars),
        ("Monthly", "Mid BB", m_lookup, m_bars),
        ("Monthly", "Lower BB", m_lookup, m_bars),
    ]:
        in_wave, last_idx = False, -999
        lvl_label = f"{band} {tf}"
        for d_idx, bar in enumerate(days):
            if bar["ds"] < since_date or d_idx >= cutoff_idx:
                continue
            tf_key = bar["dt"].isocalendar()[:2] if tf == "Weekly" else (bar["dt"].year, bar["dt"].month)
            if tf_key not in lookup:
                continue
            idx, tf_bar = lookup[tf_key]
            if idx < 16:
                continue
            exact_p = round(solve_exact_touch_price(tf_bar["prev19_closes"], band), 3)
            if exact_p <= 0.05:
                continue
            if bar["l"] > exact_p * 1.003:
                if in_wave and bar["c"] >= exact_p * 1.04:
                    in_wave = False
                continue
            if in_wave or (d_idx - last_idx) < 5:
                continue
            in_wave, last_idx = True, d_idx
            entry = round(min(exact_p, bar["o"]) if bar["o"] < exact_p else exact_p, 3)
            reb_pct, dd_pct, hit_tp, hit_sl, is_clean = _forward_trade_stats(days, d_idx, entry)
            prior_t = sum(
                1 for k in range(max(16, idx - 15), idx)
                if tf_bars[k]["low"] <= (tf_bars[k]["mid_bb"] if band == "Mid BB" else tf_bars[k]["lower_bb"]) * 1.002
            )
            is_1y = bar["ds"] >= cutoff_1y
            waves += 1
            if reb_pct >= 10.0:
                reb10 += 1
            if is_clean:
                clean_tp += 1
            if is_1y:
                waves_1y += 1
                if reb_pct >= 10.0:
                    reb10_1y += 1
                if is_clean:
                    clean_1y += 1
            events.append({
                "date": bar["ds"], "level": lvl_label, "entry": entry, "fresh": prior_t == 0,
                "reb_pct": reb_pct, "dd_pct": dd_pct, "hit_tp_day": hit_tp, "hit_sl_day": hit_sl,
                "clean_tp": is_clean, "is_1y": is_1y,
            })

    events.sort(key=lambda e: e["date"])
    return {
        "waves": waves, "reb10": reb10, "clean_tp": clean_tp,
        "rate10": round(reb10 / waves * 100.0, 1) if waves else 0.0,
        "waves_1y": waves_1y, "reb10_1y": reb10_1y, "clean_1y": clean_1y,
        "rate10_1y": round(reb10_1y / waves_1y * 100.0, 1) if waves_1y else 0.0,
        "last_px": days[-1]["c"], "events": events,
    }
