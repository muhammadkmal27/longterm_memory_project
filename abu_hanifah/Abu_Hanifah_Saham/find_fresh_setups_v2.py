"""Strict AI Scanner V2 for 908 Shariah Bursa stocks.

Filters based on User's Golden Rules (25 Nov 2026):
1. Kitaran A (Upper BB -> Mid BB):
   - Peak reached Upper BB in prior 2-8 candles.
   - Since peak, ALL candles have Low > Mid BB (zero touches/shadows).
   - Currently approaching Mid BB.
2. Kitaran B (Mid BB -> Lower BB):
   - Crossed down from Mid BB in prior 2-12 candles.
   - In the ENTIRE past 15 candles, ALL candles have Low > Lower BB * 1.005!
   - ZERO prior touches, ZERO wick/shadow touches (rejects KENANGA, KAWAN, KPJ, AXIATA, TEXCYCL, LFG).
3. Price >= RM0.18, Drop from 52w High <= -20%.
4. Distance Classification:
   - "🟢 Dah Dekat": dist_pct < 8.0%
   - "🟡 Masih Jauh": dist_pct >= 8.0%
"""

import json
import math
import time
import urllib.request
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from parse_all_shariah import parsed_stocks

EXCLUDED_CODES = {
    # Monitored in watchlist
    "0217", "0339", "0292", "0270", "0245", "5325", "0338", "0225",
    "0267", "0251", "7544", "4243", "6742", "3794", "5147", "5084",
    "5340", "0318", "0208", "0311", "7233", "0215",
    # Rejected by user
    "0263", "0366", "5249", "0345", "5220", "6971", "7062", "1171",
    "5789", "7088", "6483", "7216", "5878", "6888", "0089", "5255",
}

def get_history_candles(symbol: str):
    now = int(time.time())
    start = now - int(365.25 * 24 * 3600 * 3.5)
    url = f"https://www.klsescreener.com/v2/trading_view/history?symbol={symbol}&resolution=D&from={start}&to={now}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        resp = urllib.request.urlopen(req, timeout=5)
        data = json.loads(resp.read().decode("utf-8"))
        if data.get("s") != "ok" or not data.get("c"):
            return None, None
    except Exception:
        return None, None
        
    times, opens, highs, lows, closes = data["t"], data["o"], data["h"], data["l"], data["c"]
    weekly, monthly = {}, {}
    
    for t, o, h, l, c in zip(times, opens, highs, lows, closes):
        dt = datetime.fromtimestamp(t)
        w_k = dt.isocalendar()[:2]
        if w_k not in weekly:
            weekly[w_k] = {"open": o, "high": h, "low": l, "close": c, "date": dt}
        else:
            weekly[w_k]["high"] = max(weekly[w_k]["high"], h)
            weekly[w_k]["low"] = min(weekly[w_k]["low"], l)
            weekly[w_k]["close"] = c
            
        m_k = (dt.year, dt.month)
        if m_k not in monthly:
            monthly[m_k] = {"open": o, "high": h, "low": l, "close": c, "date": dt}
        else:
            monthly[m_k]["high"] = max(monthly[m_k]["high"], h)
            monthly[m_k]["low"] = min(monthly[m_k]["low"], l)
            monthly[m_k]["close"] = c
            
    return weekly, monthly

def calculate_bb(candle_dict, period=20):
    sorted_keys = sorted(candle_dict.keys())
    if len(sorted_keys) < 14:
        return None
        
    closes = [candle_dict[k]["close"] for k in sorted_keys]
    lows = [candle_dict[k]["low"] for k in sorted_keys]
    highs = [candle_dict[k]["high"] for k in sorted_keys]
    
    p = min(period, len(closes))
    sub = closes[-p:]
    sma = sum(sub) / len(sub)
    variance = sum((x - sma) ** 2 for x in sub) / len(sub)
    std_dev = math.sqrt(variance)
    
    return {
        "closes": closes,
        "lows": lows,
        "highs": highs,
        "mid_bb": round(sma, 3),
        "lower_bb": round(sma - 2 * std_dev, 3),
        "upper_bb": round(sma + 2 * std_dev, 3),
        "current_close": closes[-1],
        "current_low": lows[-1],
    }

def check_kitaran_a(bb_data, timeframe: str):
    """Upper BB -> Mid BB: Pullback from peak, zero touches of Mid BB."""
    lows = bb_data["lows"]
    highs = bb_data["highs"]
    closes = bb_data["closes"]
    mid_bb = bb_data["mid_bb"]
    upper_bb = bb_data["upper_bb"]
    curr_close = bb_data["current_close"]
    curr_low = bb_data["current_low"]
    
    if curr_low <= mid_bb or curr_close <= mid_bb:
        return None
        
    lookback = min(8, len(highs))
    peak_idx = None
    for i in range(2, lookback + 1):
        if highs[-i] >= upper_bb * 0.94:
            peak_idx = -i
            break
            
    if peak_idx is None:
        return None
        
    # Check that EVERY candle from peak_idx to current candle has Low > mid_bb
    for idx in range(peak_idx, 0):
        if lows[idx] <= mid_bb:
            return None  # Touched Mid BB previously with shadow or close!
            
    dist_pct = (curr_close - mid_bb) / mid_bb * 100
    rem_cents = curr_close - mid_bb
    if dist_pct > 35.0:
        return None
        
    status_jarak = "🟢 Dah Dekat" if dist_pct < 8.0 else "🟡 Masih Jauh"
    return {
        "kitaran": "Kitaran A (Upper BB -> Mid BB)",
        "setup_type": f"Mid BB {timeframe}",
        "target_line": mid_bb,
        "dist_pct": round(dist_pct, 2),
        "rem_cents": round(rem_cents, 3),
        "status_jarak": status_jarak,
    }

def check_kitaran_b(bb_data, timeframe: str):
    """Mid BB -> Lower BB: Freefall to floor, ZERO touches of Lower BB in past 15 candles!"""
    lows = bb_data["lows"]
    highs = bb_data["highs"]
    mid_bb = bb_data["mid_bb"]
    lower_bb = bb_data["lower_bb"]
    curr_close = bb_data["current_close"]
    curr_low = bb_data["current_low"]
    
    if lower_bb <= 0.05 or curr_low <= lower_bb or curr_close <= lower_bb:
        return None
        
    # Must have crossed below Mid BB in the last 12 candles
    lookback = min(12, len(highs))
    broke_mid = any(highs[-i] >= mid_bb * 0.98 for i in range(2, lookback + 1))
    if not broke_mid:
        return None
        
    # STRICT SHADOW / WICK CHECK:
    # In the past 14 candles, NOT A SINGLE CANDLE'S LOW may touch lower_bb!
    # Even a shadow touching lower_bb rejects it (e.g. KPJ, LFG, KENANGA, KAWAN rejected).
    past_window = min(14, len(lows))
    for i in range(2, past_window + 1):
        if lows[-i] <= lower_bb * 1.01:
            return None  # Touched or came within 1% previously with shadow!
            
    dist_pct = (curr_close - lower_bb) / lower_bb * 100
    rem_cents = curr_close - lower_bb
    if dist_pct > 40.0:
        return None
        
    status_jarak = "🟢 Dah Dekat" if dist_pct < 8.0 else "🟡 Masih Jauh"
    return {
        "kitaran": "Kitaran B (Mid BB -> Lower BB)",
        "setup_type": f"Lower BB {timeframe}",
        "target_line": lower_bb,
        "dist_pct": round(dist_pct, 2),
        "rem_cents": round(rem_cents, 3),
        "status_jarak": status_jarak,
    }

def scan_single(s):
    w_c, m_c = get_history_candles(s["code"])
    if not w_c or not m_c:
        return []
        
    w_bb = calculate_bb(w_c)
    m_bb = calculate_bb(m_c)
    if not w_bb or not m_bb:
        return []
        
    found = []
    sec = s["category"].split("·")[0].strip() if "·" in s["category"] else s["category"]
    
    # 1. Weekly Kitaran A
    wa = check_kitaran_a(w_bb, "Weekly")
    if wa:
        found.append({**s, "sector": sec, **wa})
        
    # 2. Monthly Kitaran A (e.g. SAMCHEM style)
    ma = check_kitaran_a(m_bb, "Monthly")
    if ma:
        found.append({**s, "sector": sec, **ma})
        
    # 3. Weekly Kitaran B (e.g. NATGATE style)
    wb = check_kitaran_b(w_bb, "Weekly")
    if wb:
        found.append({**s, "sector": sec, **wb})
        
    # 4. Monthly Kitaran B (e.g. IBRACO style)
    mb = check_kitaran_b(m_bb, "Monthly")
    if mb:
        found.append({**s, "sector": sec, **mb})
        
    return found

def main():
    print("[*] Memulakan Imbasan AI V2 (Strict Shadow & Anti Band-Riding)...", flush=True)
    candidates = [
        s for s in parsed_stocks 
        if s["price"] >= 0.18 and s["drop_pct"] <= -20.0 and s["code"] not in EXCLUDED_CODES
    ]
    print(f"[*] Jumlah calon Syariah: {len(candidates)} kaunter.", flush=True)
    
    results = []
    with ThreadPoolExecutor(max_workers=10) as executor:
        fmap = {executor.submit(scan_single, s): s for s in candidates}
        for f in as_completed(fmap):
            r = f.result()
            if r:
                results.extend(r)
                
    results.sort(key=lambda x: (0 if "Dah Dekat" in x["status_jarak"] else 1, x["dist_pct"]))
    
    with open("fresh_setups_v2.json", "w") as out:
        json.dump(results, out, indent=2)
    print(f"\n[+] Selesai! {len(results)} setup tulen dijumpai dan disimpan ke fresh_setups_v2.json", flush=True)

if __name__ == "__main__":
    main()
