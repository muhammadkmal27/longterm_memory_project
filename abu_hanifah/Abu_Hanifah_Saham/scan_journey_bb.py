"""Scan 908 Shariah Bursa stocks for FRESH BOLLINGER BAND JOURNEYS.

Rules learned directly from User on 25 Nov 2026:
1. Journey A: From Upper BB freshly heading towards Mid BB (Pullback).
   - Past 2-8 candles reached Upper BB.
   - Since leaving Upper BB, ALL candle lows have been STRICTLY > Mid BB.
   - Price is heading down towards Mid BB, has NOT touched Mid BB yet!
2. Journey B: From Mid BB freshly plunging towards Lower BB (Breakdown to Floor).
   - Past 2-10 candles broke down from Mid BB.
   - Since leaving Mid BB, ALL candle lows have been STRICTLY > Lower BB.
   - Price is heading down towards Lower BB, has NOT touched Lower BB yet!
3. Rejection: Any prior touch of the target line rejects the stock (like LBS & POHUAT).
4. Distance Classification:
   - "Dah Dekat": distance < 8.0%
   - "Masih Jauh": distance >= 8.0%
"""

import json
import math
import time
import urllib.request
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from parse_all_shariah import parsed_stocks

EXCLUDED_CODES = {
    # In watchlist
    "0217", "0339", "0292", "0270", "0245", "5325", "0338", "0225",
    "0267", "0251", "7544", "4243", "6742", "3794", "5147",
    # Rejected by user
    "0263", "0366", "5249", "0345", "5220", "6971", "7062", "1171",
    "5789", "7088",
}

def get_history_candles(symbol: str):
    now = int(time.time())
    start = now - int(365.25 * 24 * 3600 * 3)  # 3 years is fast & optimal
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

def check_journey_a_upper_to_mid(bb_data, timeframe: str):
    """Journey A: From Upper BB freshly heading down to Mid BB."""
    closes = bb_data["closes"]
    lows = bb_data["lows"]
    highs = bb_data["highs"]
    mid_bb = bb_data["mid_bb"]
    upper_bb = bb_data["upper_bb"]
    curr_close = bb_data["current_close"]
    curr_low = bb_data["current_low"]
    
    if curr_low <= mid_bb or curr_close <= mid_bb:
        return None  # Already touched or below Mid BB
        
    # Look back up to 8 candles for peak at Upper BB
    lookback = min(8, len(highs))
    peak_idx = None
    for i in range(2, lookback + 1):
        idx = -i
        if highs[idx] >= upper_bb * 0.95:
            peak_idx = idx
            break
            
    if peak_idx is None:
        return None  # No prior Upper BB peak
        
    # Check that EVERY candle from peak_idx to current candle has Low > mid_bb
    for idx in range(peak_idx, 0):
        if lows[idx] <= mid_bb:
            return None  # Touched Mid BB previously, not fresh!
            
    # Also verify that current candle is falling towards Mid BB
    if closes[-1] >= highs[peak_idx]:
        return None  # Still rising
        
    dist_pct = (curr_close - mid_bb) / mid_bb * 100
    rem_cents = curr_close - mid_bb
    status_jarak = "🟢 Dah Dekat" if dist_pct < 8.0 else "🟡 Masih Jauh"
    
    return {
        "setup_type": f"Mid BB {timeframe} (Upper BB -> Mid BB)",
        "target_line": mid_bb,
        "dist_pct": round(dist_pct, 2),
        "rem_cents": round(rem_cents, 3),
        "status_jarak": status_jarak,
        "kitaran": "Kitaran A (Pullback dari Upper BB)",
    }

def check_journey_b_mid_to_lower(bb_data, timeframe: str):
    """Journey B: From Mid BB freshly plunging down to Lower BB."""
    closes = bb_data["closes"]
    lows = bb_data["lows"]
    highs = bb_data["highs"]
    mid_bb = bb_data["mid_bb"]
    lower_bb = bb_data["lower_bb"]
    curr_close = bb_data["current_close"]
    curr_low = bb_data["current_low"]
    
    if lower_bb <= 0.05 or curr_low <= lower_bb or curr_close <= lower_bb:
        return None  # Already touched or below Lower BB
        
    # Look back up to 10 candles for breakdown from Mid BB
    lookback = min(10, len(highs))
    break_idx = None
    for i in range(2, lookback + 1):
        idx = -i
        if highs[idx] >= mid_bb * 0.98:
            break_idx = idx
            break
            
    if break_idx is None:
        return None  # Did not come from Mid BB
        
    # Check that EVERY candle from break_idx to current candle has Low > lower_bb
    for idx in range(break_idx, 0):
        if lows[idx] <= lower_bb:
            return None  # Touched Lower BB previously (e.g. LBS & POHUAT rejected!)
            
    dist_pct = (curr_close - lower_bb) / lower_bb * 100
    rem_cents = curr_close - lower_bb
    status_jarak = "🟢 Dah Dekat" if dist_pct < 8.0 else "🟡 Masih Jauh"
    
    return {
        "setup_type": f"Lower BB {timeframe} (Mid BB -> Lower BB)",
        "target_line": lower_bb,
        "dist_pct": round(dist_pct, 2),
        "rem_cents": round(rem_cents, 3),
        "status_jarak": status_jarak,
        "kitaran": "Kitaran B (Terjun bebas dari Mid BB)",
    }

def process_candidate(s):
    code = s["code"]
    w_candles, m_candles = get_history_candles(code)
    if not w_candles or not m_candles:
        return []
        
    w_bb = calculate_bb(w_candles)
    m_bb = calculate_bb(m_candles)
    if not w_bb or not m_bb:
        return []
        
    found = []
    sec = s["category"].split("·")[0].strip() if "·" in s["category"] else s["category"]
    
    # 1. Weekly Journey A (Upper -> Mid)
    w_a = check_journey_a_upper_to_mid(w_bb, "Weekly")
    if w_a:
        found.append({**s, "sector": sec, **w_a})
        
    # 2. Weekly Journey B (Mid -> Lower)
    w_b = check_journey_b_mid_to_lower(w_bb, "Weekly")
    if w_b:
        found.append({**s, "sector": sec, **w_b})
        
    # 3. Monthly Journey A (Upper -> Mid) - e.g. SAMCHEM style!
    m_a = check_journey_a_upper_to_mid(m_bb, "Monthly")
    if m_a:
        found.append({**s, "sector": sec, **m_a})
        
    # 4. Monthly Journey B (Mid -> Lower) - e.g. WELLCHIP style!
    m_b = check_journey_b_mid_to_lower(m_bb, "Monthly")
    if m_b:
        found.append({**s, "sector": sec, **m_b})
        
    return found

def main():
    print("[*] Memulakan imbasan AI Kitaran Perjalanan Asli BB ke atas saham Syariah...", flush=True)
    # Universe: Shariah stocks with drop <= -20% from 52w High, price >= RM0.15
    candidates = [
        s for s in parsed_stocks 
        if s["price"] >= 0.15 and s["drop_pct"] <= -20.0 and s["code"] not in EXCLUDED_CODES
    ]
    print(f"[*] Jumlah kaunter Syariah sedia dianalisis: {len(candidates)} kaunter.", flush=True)
    
    all_results = []
    with ThreadPoolExecutor(max_workers=10) as executor:
        future_map = {executor.submit(process_candidate, s): s for s in candidates}
        for f in as_completed(future_map):
            res = f.result()
            if res:
                all_results.extend(res)
                
    # Sort: "🟢 Dah Dekat" first, then by dist_pct ascending
    all_results.sort(key=lambda x: (0 if "Dah Dekat" in x["status_jarak"] else 1, x["dist_pct"]))
    
    print(f"\n[+] IMBASAN SELESAI: {len(all_results)} setup kitaran asli dijumpai!\n", flush=True)
    with open("journey_candidates.json", "w") as f:
        json.dump(all_results, f, indent=2)

if __name__ == "__main__":
    main()
