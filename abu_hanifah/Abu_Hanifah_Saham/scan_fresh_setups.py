"""Scan all 908 Shariah Bursa stocks for FRESH TOUCH setups on Mid BB Monthly and Lower BB Weekly."""

import time
import json
import math
import urllib.request
from datetime import datetime

# Import the parsed heavy drops
from parse_all_shariah import parsed_stocks

def get_history_candles(symbol: str):
    now = int(time.time())
    start = now - 365 * 24 * 3600 * 8  # 8 years
    url = f"https://www.klsescreener.com/v2/trading_view/history?symbol={symbol}&resolution=D&from={start}&to={now}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        data = json.loads(urllib.request.urlopen(req, timeout=8).read().decode("utf-8"))
        if data.get("s") != "ok" or not data.get("c"):
            return None, None
    except Exception:
        return None, None
        
    times, opens, highs, lows, closes = data["t"], data["o"], data["h"], data["l"], data["c"]
    
    weekly = {}
    monthly = {}
    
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

def calculate_bb_series(candle_dict, period=20):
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
    
    mid_bb = round(sma, 3)
    lower_bb = round(sma - 2 * std_dev, 3)
    upper_bb = round(sma + 2 * std_dev, 3)
    
    return {
        "closes": closes,
        "lows": lows,
        "highs": highs,
        "mid_bb": mid_bb,
        "lower_bb": lower_bb,
        "upper_bb": upper_bb,
        "current_close": closes[-1],
        "current_low": lows[-1],
    }

def is_fresh_touch_lower_bb(w_data):
    """Check if current weekly candle is touching Lower BB for the FIRST TIME in recent weeks."""
    lows = w_data["lows"]
    lower_bb = w_data["lower_bb"]
    curr_low = lows[-1]
    curr_close = w_data["current_close"]
    
    # 1. Condition: Current candle touches or approaches within 3% of Lower BB
    touches_now = (curr_low <= lower_bb * 1.03) and (curr_close >= lower_bb * 0.90)
    if not touches_now:
        return False
        
    # 2. Condition: In the preceding 5 weeks (candles -6 to -2), how many touched lower_bb?
    # Must be 0 (fresh arrival from above)!
    past_lows = lows[-6:-1]
    if len(past_lows) < 3:
        return False
        
    past_touches = sum(1 for l in past_lows if l <= lower_bb * 1.02)
    if past_touches > 0:
        return False  # Already touched or riding band, reject!
        
    # Preceding candle was higher
    if lows[-2] <= lower_bb * 1.05:
        return False
        
    return True

def is_fresh_touch_mid_bb_monthly(m_data):
    """Check if current monthly candle is pulling back to Mid BB for the FIRST TIME from an uptrend."""
    lows = m_data["lows"]
    mid_bb = m_data["mid_bb"]
    curr_low = lows[-1]
    curr_close = m_data["current_close"]
    
    # 1. Condition: Current monthly candle touches or approaches within 3% of Mid BB
    touches_now = (curr_low <= mid_bb * 1.03) and (curr_close >= mid_bb * 0.92)
    if not touches_now:
        return False
        
    # 2. Condition: In previous 4 months, price was comfortably ABOVE mid_bb (in uptrend)
    past_lows = lows[-5:-1]
    if len(past_lows) < 2:
        return False
        
    past_touches = sum(1 for l in past_lows if l <= mid_bb * 1.02)
    if past_touches > 0:
        return False  # Reject multi-month hugging
        
    return True

print("[*] Memulakan imbasan Fresh Touch ke atas saham patuh Syariah kejatuhan besar...")

# Filter candidates: price >= 0.20, drop between -30% and -55%
candidates = [s for s in parsed_stocks if s["price"] >= 0.20 and -55.0 <= s["drop_pct"] <= -30.0]
# Exclude ones already in our watchlist
existing_codes = {"0217", "0339", "0292", "0270", "0245", "5325", "0338", "0225"}
candidates = [s for s in candidates if s["code"] not in existing_codes]

print(f"[*] Jumlah calon yang layak disemak carta: {len(candidates)} kaunter.")

fresh_setups = []

for idx, s in enumerate(candidates):
    code = s["code"]
    ticker = s["ticker"]
    price = s["price"]
    
    w_candles, m_candles = get_history_candles(code)
    if not w_candles or not m_candles:
        continue
        
    w_bb = calculate_bb_series(w_candles)
    m_bb = calculate_bb_series(m_candles)
    if not w_bb or not m_bb:
        continue
        
    # Check Fresh Lower BB Weekly
    if is_fresh_touch_lower_bb(w_bb):
        fresh_setups.append({
            "code": code,
            "ticker": ticker,
            "name": s["name"],
            "sector": s["category"].split("·")[0].strip() if "·" in s["category"] else s["category"],
            "price": price,
            "drop_pct": s["drop_pct"],
            "setup": "Lower BB Weekly (Fresh Touch)",
            "support": f"RM{w_bb['lower_bb']:.3f}",
            "band_val": w_bb["lower_bb"],
            "type": "Weekly",
        })
        
    # Check Fresh Mid BB Monthly
    if is_fresh_touch_mid_bb_monthly(m_bb):
        fresh_setups.append({
            "code": code,
            "ticker": ticker,
            "name": s["name"],
            "sector": s["category"].split("·")[0].strip() if "·" in s["category"] else s["category"],
            "price": price,
            "drop_pct": s["drop_pct"],
            "setup": "Mid BB Monthly (Fresh Touch)",
            "support": f"RM{m_bb['mid_bb']:.3f}",
            "band_val": m_bb["mid_bb"],
            "type": "Monthly",
        })

print(f"\n" + "=" * 80)
print(f"   HASIL IMBASAN AI: {len(fresh_setups)} SETUP FRESH TOUCH TERPILIH")
print("=" * 80)
print(f"{'KOD':<6} {'TICKER':<10} {'HARGA':<8} {'PENURUNAN':<11} {'ARAS SOKONGAN FRESH':<25} {'SEKTOR'}")
print("-" * 80)
for fs in fresh_setups:
    print(f"{fs['code']:<6} {fs['ticker']:<10} RM{fs['price']:<6.3f} {fs['drop_pct']:<10}% {fs['setup']} ({fs['support']})  {fs['sector']}")
print("=" * 80)
