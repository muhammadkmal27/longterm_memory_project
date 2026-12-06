"""Inspect 5m, Daily, and Weekly indicators around Fresh Touch for CBHB (Nov 4-5) and PWRWELL (Nov 23-24)."""

import json
import time
import math
import urllib.request
from datetime import datetime


def fetch_tv(symbol: str, resolution: str, days: int):
    now = int(time.time())
    start = now - days * 24 * 3600
    url = (
        f"https://www.klsescreener.com/v2/trading_view/history"
        f"?symbol={symbol}&resolution={resolution}&from={start}&to={now}"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))


def calc_rsi(closes, period=14):
    if len(closes) < period + 1:
        return None
    gains, losses = [], []
    for i in range(1, len(closes)):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def calc_mfi(highs, lows, closes, vols, period=14):
    if len(closes) < period + 1:
        return None
    tp = [(h + l + c) / 3 for h, l, c in zip(highs, lows, closes)]
    pos_mf, neg_mf = 0.0, 0.0
    for i in range(len(tp) - period, len(tp)):
        rmf = tp[i] * vols[i]
        if tp[i] > tp[i - 1]:
            pos_mf += rmf
        elif tp[i] < tp[i - 1]:
            neg_mf += rmf
    if neg_mf == 0:
        return 100.0
    return 100.0 - (100.0 / (1.0 + pos_mf / neg_mf))


def inspect_5m_window(name, sym, target_date_start, target_date_end, target_line):
    d5 = fetch_tv(sym, "5", 30)
    d1 = fetch_tv(sym, "D", 120)
    
    print(f"\n==================== {name} ({sym}) 5m around {target_date_start}..{target_date_end} (Line ~{target_line}) ====================")
    # Daily context up to target_date_start
    d_dates = [datetime.fromtimestamp(t).strftime("%Y-%m-%d") for t in d1["t"]]
    idx_d = None
    for i, dt_str in enumerate(d_dates):
        if dt_str >= target_date_start:
            idx_d = i
            break
    if idx_d and idx_d >= 20:
        c_slice = d1["c"][:idx_d + 1]
        h_slice = d1["h"][:idx_d + 1]
        l_slice = d1["l"][:idx_d + 1]
        v_slice = d1["v"][:idx_d + 1]
        rsi_d = calc_rsi(c_slice)
        mfi_d = calc_mfi(h_slice, l_slice, c_slice, v_slice)
        vol_sma20 = sum(v_slice[-21:-1]) / 20
        vol_ratio = v_slice[-1] / vol_sma20 if vol_sma20 > 0 else 0
        print(f"Daily ({d_dates[idx_d]}): Close={c_slice[-1]:.3f}, Low={l_slice[-1]:.3f}, Vol={v_slice[-1]:,.0f} ({vol_ratio:.2f}x 20d avg), RSI(14)={rsi_d:.1f}, MFI(14)={mfi_d:.1f}")

    # 5m bars
    bars5 = []
    for t, o, h, l, c, v in zip(d5["t"], d5["o"], d5["h"], d5["l"], d5["c"], d5["v"]):
        dt_str = datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M")
        d_only = dt_str[:10]
        if target_date_start <= d_only <= target_date_end:
            bars5.append((dt_str, o, h, l, c, v))
            
    first_touch_idx = None
    for i, b in enumerate(bars5):
        if b[3] <= target_line:
            first_touch_idx = i
            break
            
    print(f"Total 5m bars in window: {len(bars5)}, First touch idx: {first_touch_idx}")
    if first_touch_idx is not None:
        s = max(0, first_touch_idx - 3)
        e = min(len(bars5), first_touch_idx + 12)
        for i in range(s, e):
            dt_str, o, h, l, c, v = bars5[i]
            tag = " <-- FIRST TOUCH" if i == first_touch_idx else ""
            print(f"  {dt_str} | O:{o:.3f} H:{h:.3f} L:{l:.3f} C:{c:.3f} V:{v:>8,.0f}{tag}")
        
        after = bars5[first_touch_idx:]
        max_h = max(x[2] for x in after)
        min_l = min(x[3] for x in after)
        rebound_from_line = (max_h - target_line) / target_line * 100
        rebound_from_min = (max_h - min_l) / min_l * 100
        print(f"  => Max High after touch: {max_h:.3f} | Min Low: {min_l:.3f} | Rebound from line: +{rebound_from_line:.2f}% | From min low: +{rebound_from_min:.2f}%")


if __name__ == "__main__":
    inspect_5m_window("CBHB", "0339", "2026-11-04", "2026-11-09", 0.865)
    inspect_5m_window("PWRWELL", "0217", "2026-11-23", "2026-11-25", 0.750)
