"""Collect historical Fresh Touch events across ~908 Shariah stocks and extract 5m/Daily/BB features."""

import json
import math
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from parse_all_shariah import parsed_stocks
from price_adjustment import fetch_tv_history
from study_indicators import (
    calc_atr_pct,
    calc_cmf,
    calc_ema_series,
    calc_macd_hist_pct,
    calc_mfi,
    calc_obv_series,
    calc_rsi,
    calc_sma,
    calc_stochastic,
    compute_rolling_bb_bars,
)

# Study window: 2026-06-05 (when 5m history starts) to 2026-11-23 (allow >=2-3 days outcome)
STUDY_START_TS = int(datetime(2026, 6, 8, 0, 0).timestamp())
STUDY_END_TS = int(datetime(2026, 11, 24, 23, 59).timestamp())


def fetch_tv(symbol: str, resolution: str, days: int):
    return fetch_tv_history(symbol, resolution, days, adjusted=True, retries=2, timeout=12)


def aggregate_tf(d):
    weekly, monthly = {}, {}
    for t, o, h, l, c, v in zip(d["t"], d["o"], d["h"], d["l"], d["c"], d["v"]):
        dt = datetime.fromtimestamp(t)
        wk = dt.isocalendar()[:2]
        if wk not in weekly:
            weekly[wk] = {"open": o, "high": h, "low": l, "close": c, "vol": v, "start_ts": t, "end_ts": t}
        else:
            weekly[wk]["high"] = max(weekly[wk]["high"], h)
            weekly[wk]["low"] = min(weekly[wk]["low"], l)
            weekly[wk]["close"] = c
            weekly[wk]["vol"] += v
            weekly[wk]["end_ts"] = t

        mk = (dt.year, dt.month)
        if mk not in monthly:
            monthly[mk] = {"open": o, "high": h, "low": l, "close": c, "vol": v, "start_ts": t, "end_ts": t}
        else:
            monthly[mk]["high"] = max(monthly[mk]["high"], h)
            monthly[mk]["low"] = min(monthly[mk]["low"], l)
            monthly[mk]["close"] = c
            monthly[mk]["vol"] += v
            monthly[mk]["end_ts"] = t
    return weekly, monthly


def dynamic_bb_with_price(prev19, price):
    win = prev19 + [price]
    sma = sum(win) / 20.0
    std = math.sqrt(sum((x - sma) ** 2 for x in win) / 20.0)
    return sma, sma - 2.0 * std, sma + 2.0 * std


def find_fresh_touch_events(bars, timeframe: str, other_bars=None):
    """Detect clean historical Fresh Touch events in [STUDY_START_TS, STUDY_END_TS]."""
    events = []
    used_indices = set()

    min_idx = 2 if timeframe == "Monthly" else 13
    min_back = 1 if timeframe == "Monthly" else 2
    for idx in range(min_idx, len(bars)):
        bar = bars[idx]
        if bar["end_ts"] < STUDY_START_TS or bar["start_ts"] > STUDY_END_TS:
            continue
        if bar["lower_bb"] <= 0.05:
            continue

        # Check Kitaran B: Mid BB -> Lower BB
        if bar["low"] <= bar["lower_bb"] * 1.003:
            break_idx = None
            for back in range(min_back, min(13, idx)):
                if bars[idx - back]["high"] >= bars[idx - back]["mid_bb"] * 0.98:
                    break_idx = idx - back
                    break
            if break_idx is not None and (idx - break_idx) >= min_back:
                # Zero past shadow touches of Lower BB(k) from break_idx to idx-1
                clean = True
                peak_price = 0.0
                for k in range(break_idx, idx):
                    peak_price = max(peak_price, bars[k]["high"])
                    if bars[k]["low"] <= bars[k]["lower_bb"] * 1.005:
                        clean = False
                        break
                if clean and idx not in used_indices:
                    used_indices.add(idx)
                    _, live_low, _ = dynamic_bb_with_price(bar["prev19_closes"], bar["lower_bb"])
                    line_val = round((bar["lower_bb"] + live_low) / 2.0, 4)
                    events.append(build_event_meta(bars, idx, break_idx, peak_price, "Lower BB", timeframe, "Kitaran B", line_val, other_bars))

        # Check Kitaran A: Upper BB -> Mid BB
        if bar["low"] <= bar["mid_bb"] * 1.003:
            peak_idx = None
            for back in range(min_back, min(10, idx)):
                if bars[idx - back]["high"] >= bars[idx - back]["upper_bb"] * 0.95:
                    peak_idx = idx - back
                    break
            if peak_idx is not None and (idx - peak_idx) >= min_back:
                clean = True
                peak_price = 0.0
                for k in range(peak_idx, idx):
                    peak_price = max(peak_price, bars[k]["high"])
                    if bars[k]["low"] <= bars[k]["mid_bb"] * 1.002:
                        clean = False
                        break
                # Avoid double counting same bar if already Lower BB
                if clean and idx not in used_indices:
                    used_indices.add(idx)
                    live_mid, _, _ = dynamic_bb_with_price(bar["prev19_closes"], bar["mid_bb"])
                    line_val = round((bar["mid_bb"] + live_mid) / 2.0, 4)
                    events.append(build_event_meta(bars, idx, peak_idx, peak_price, "Mid BB", timeframe, "Kitaran A", line_val, other_bars))
    return events


def build_event_meta(bars, idx, start_idx, peak_price, band_target, timeframe, kitaran, line_val, other_bars):
    bar = bars[idx]
    prev_bar = bars[idx - 1]
    prev3_bar = bars[max(0, idx - 3)]
    ref_line = prev_bar["lower_bb"] if band_target == "Lower BB" else prev_bar["mid_bb"]
    ref3_line = prev3_bar["lower_bb"] if band_target == "Lower BB" else prev3_bar["mid_bb"]
    bb_slope_1bar = (line_val - ref_line) / ref_line * 100.0 if ref_line > 0 else 0.0
    bb_slope_3bar = (line_val - ref3_line) / ref3_line * 100.0 if ref3_line > 0 else 0.0
    drop_from_peak = (line_val - peak_price) / peak_price * 100.0 if peak_price > 0 else 0.0
    bb_width = (prev_bar["upper_bb"] - prev_bar["lower_bb"]) / prev_bar["mid_bb"] * 100.0 if prev_bar["mid_bb"] > 0 else 0.0
    room_to_mid = (prev_bar["mid_bb"] - line_val) / line_val * 100.0 if (band_target == "Lower BB" and line_val > 0) else (prev_bar["upper_bb"] - line_val) / line_val * 100.0

    tf_closes = [b["close"] for b in bars[:idx]]
    rsi_tf = calc_rsi(tf_closes, 14)

    # Check if other timeframe (Monthly vs Weekly) has another BB line within 5%
    confluence_bb = False
    if other_bars:
        for ob in other_bars:
            if ob["start_ts"] <= bar["end_ts"] <= ob["end_ts"] + 86400 * 31:
                for lvl in (ob["mid_bb"], ob["lower_bb"]):
                    if lvl > 0 and abs(lvl - line_val) / line_val <= 0.05:
                        confluence_bb = True
                        break

    return {
        "tf": timeframe,
        "band_target": band_target,
        "setup_type": f"{band_target} {timeframe}",
        "kitaran": kitaran,
        "bar_start_ts": bar["start_ts"],
        "bar_end_ts": bar["end_ts"],
        "line_val": round(line_val, 4),
        "bars_since_peak": idx - start_idx,
        "peak_price": round(peak_price, 4),
        "drop_from_peak_pct": round(drop_from_peak, 2),
        "bb_slope_1bar_pct": round(bb_slope_1bar, 2),
        "bb_slope_3bar_pct": round(bb_slope_3bar, 2),
        "bb_width_pct": round(bb_width, 2),
        "room_to_next_band_pct": round(room_to_mid, 2),
        "rsi_tf": round(rsi_tf, 1) if rsi_tf is not None else None,
        "confluence_bb": confluence_bb,
    }
