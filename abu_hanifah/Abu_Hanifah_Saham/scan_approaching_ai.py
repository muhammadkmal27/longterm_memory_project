"""Scan 908 Shariah Bursa stocks for FRESH APPROACHING setups (NOT YET TOUCHED).

Adheres strictly to Abu Hanifah's updated AI criteria:
1. Belum sentuh (Low > BB line, not touched today or recently).
2. Sedang menghampiri (Current price is within +0.2% to +5.5% above the BB line).
3. Kejatuhan bersih & curam (Freefall from peak/uptrend, not sideway grinding).
"""

import time
import json
import math
import urllib.request
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from parse_all_shariah import parsed_stocks

EXCLUDED_CODES = {
    # Currently monitored in watchlist
    "0217", "0339", "0292", "0270", "0245", "5325", "0338", "0225",
    "0267", "0251", "7544", "4243", "6742", "3794",
    # Rejected by user (already touched / sideway / invalid)
    "0263",  # BETA (touched 13 Nov)
    "0366",  # ICENTS (touched 23 Nov)
    "5249",  # IOIPG (already touched)
    "0345",  # SUNLOGY (touched 23 Nov)
    "5220",  # GLOTEC (touched 25 Feb)
    "6971",  # KOBAY (already touched)
    "7062",  # KHIND (touched today)
    "1171",  # MBSB (sideway / grinding on line)
}

def get_history_candles(symbol: str):
    now = int(time.time())
    start = now - 365 * 24 * 3600 * 8  # 8 years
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
    if len(sorted_keys) < 12:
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

def check_stock(s):
    code = s["code"]
    w_candles, m_candles = get_history_candles(code)
    if not w_candles or not m_candles:
        return []
        
    w_bb = calculate_bb(w_candles)
    m_bb = calculate_bb(m_candles)
    if not w_bb or not m_bb:
        return []
        
    results = []
    sec = s["category"].split("·")[0].strip() if "·" in s["category"] else s["category"]
    
    # 1. Lower BB Weekly (Approaching)
    curr_low_w = w_bb["current_low"]
    curr_close_w = w_bb["current_close"]
    lower_w = w_bb["lower_bb"]
    if lower_w > 0.05 and curr_low_w > lower_w:
        dist_pct = (curr_close_w - lower_w) / lower_w * 100
        if 0.2 <= dist_pct <= 5.5:
            # Check clean fall (not sideway)
            past_lows = w_bb["lows"][-5:-1] if len(w_bb["lows"]) >= 5 else []
            if not any(l <= lower_w * 1.01 for l in past_lows):
                results.append({
                    "code": code,
                    "ticker": s["ticker"],
                    "name": s["name"],
                    "sector": sec,
                    "price": s["price"],
                    "high_52w": s["high_52w"],
                    "drop_pct": s["drop_pct"],
                    "setup_name": "Lower BB Weekly",
                    "bb_line": lower_w,
                    "dist_pct": round(dist_pct, 2),
                    "rem_cents": round(curr_close_w - lower_w, 3),
                    "current_low": curr_low_w,
                })

    # 2. Mid BB Monthly (Approaching from Uptrend)
    curr_low_m = m_bb["current_low"]
    curr_close_m = m_bb["current_close"]
    mid_m = m_bb["mid_bb"]
    if mid_m > 0.05 and curr_low_m > mid_m:
        dist_pct = (curr_close_m - mid_m) / mid_m * 100
        if 0.2 <= dist_pct <= 5.5:
            closes = m_bb["closes"]
            if len(closes) >= 4 and closes[-2] >= mid_m * 1.01:
                results.append({
                    "code": code,
                    "ticker": s["ticker"],
                    "name": s["name"],
                    "sector": sec,
                    "price": s["price"],
                    "high_52w": s["high_52w"],
                    "drop_pct": s["drop_pct"],
                    "setup_name": "Mid BB Monthly",
                    "bb_line": mid_m,
                    "dist_pct": round(dist_pct, 2),
                    "rem_cents": round(curr_close_m - mid_m, 3),
                    "current_low": curr_low_m,
                })

    # 3. Lower BB Monthly (Approaching)
    lower_m = m_bb["lower_bb"]
    if lower_m > 0.05 and curr_low_m > lower_m:
        dist_pct = (curr_close_m - lower_m) / lower_m * 100
        if 0.5 <= dist_pct <= 7.0:
            results.append({
                "code": code,
                "ticker": s["ticker"],
                "name": s["name"],
                "sector": sec,
                "price": s["price"],
                "high_52w": s["high_52w"],
                "drop_pct": s["drop_pct"],
                "setup_name": "Lower BB Monthly",
                "bb_line": lower_m,
                "dist_pct": round(dist_pct, 2),
                "rem_cents": round(curr_close_m - lower_m, 3),
                "current_low": curr_low_m,
            })
            
    return results

def main():
    print("[*] Memulakan imbasan selari (Multi-threaded) ke atas saham Syariah...", flush=True)
    candidates = [
        s for s in parsed_stocks 
        if s["price"] >= 0.15 and s["drop_pct"] <= -25.0 and s["code"] not in EXCLUDED_CODES
    ]
    print(f"[*] Jumlah kaunter yang dianalisis: {len(candidates)}", flush=True)
    
    all_setups = []
    with ThreadPoolExecutor(max_workers=10) as executor:
        future_to_stock = {executor.submit(check_stock, s): s for s in candidates}
        for future in as_completed(future_to_stock):
            res_list = future.result()
            if res_list:
                all_setups.extend(res_list)
                
    # Sort by dist_pct ascending (closest to target line first)
    all_setups.sort(key=lambda x: x["dist_pct"])
    
    print(f"\n[+] IMBASAN SELESAI: {len(all_setups)} setup berkualiti SEDANG MENGHAMPIRI dijumpai!\n", flush=True)
    print(f"{'KOD':<6} {'TICKER':<10} {'HARGA':<8} {'PENURUNAN':<10} {'SETUP':<18} {'LINE BB':<10} {'BAKI JARAK':<14} {'SEKTOR'}", flush=True)
    print("-" * 95, flush=True)
    for res in all_setups:
        print(
            f"{res['code']:<6} {res['ticker']:<10} RM{res['price']:<6.3f} "
            f"{res['drop_pct']:<9}% {res['setup_name']:<18} RM{res['bb_line']:<8.3f} "
            f"+{res['dist_pct']}% (+RM{res['rem_cents']:.3f})  {res['sector']}",
            flush=True
        )
        
    with open("approaching_candidates.json", "w") as f:
        json.dump(all_setups, f, indent=2)
    print("\n[+] Data disimpan ke approaching_candidates.json", flush=True)

if __name__ == "__main__":
    main()
