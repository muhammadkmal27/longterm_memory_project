"""Filter heavy drop stocks and check Weekly & Monthly Bollinger Bands to find exact setups."""

import time
import json
import math
import urllib.request
from datetime import datetime

# Load the heavy drops from the previous parse
from parse_all_shariah import heavy_drops

def get_aggregated_bb(symbol: str):
    now = int(time.time())
    start = now - 365 * 24 * 3600 * 8  # 8 years
    url = f"https://www.klsescreener.com/v2/trading_view/history?symbol={symbol}&resolution=D&from={start}&to={now}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        data = json.loads(urllib.request.urlopen(req, timeout=10).read().decode("utf-8"))
    except Exception:
        return None
    
    if data.get("s") != "ok" or not data.get("c"):
        return None
        
    times = data["t"]
    opens = data["o"]
    highs = data["h"]
    lows = data["l"]
    closes = data["c"]
    
    weekly_candles = {}
    monthly_candles = {}
    
    for t, o, h, l, c in zip(times, opens, highs, lows, closes):
        dt = datetime.fromtimestamp(t)
        w_key = dt.isocalendar()[:2]
        if w_key not in weekly_candles:
            weekly_candles[w_key] = {"open": o, "high": h, "low": l, "close": c, "date": dt}
        else:
            weekly_candles[w_key]["high"] = max(weekly_candles[w_key]["high"], h)
            weekly_candles[w_key]["low"] = min(weekly_candles[w_key]["low"], l)
            weekly_candles[w_key]["close"] = c
            
        m_key = (dt.year, dt.month)
        if m_key not in monthly_candles:
            monthly_candles[m_key] = {"open": o, "high": h, "low": l, "close": c, "date": dt}
        else:
            monthly_candles[m_key]["high"] = max(monthly_candles[m_key]["high"], h)
            monthly_candles[m_key]["low"] = min(monthly_candles[m_key]["low"], l)
            monthly_candles[m_key]["close"] = c
            
    def calc_bb(candle_dict, period=20):
        sorted_keys = sorted(candle_dict.keys())
        closes = [candle_dict[k]["close"] for k in sorted_keys]
        lows = [candle_dict[k]["low"] for k in sorted_keys]
        if len(closes) < 10:
            return None
        period = min(period, len(closes))
        last_closes = closes[-period:]
        sma = sum(last_closes) / len(last_closes)
        variance = sum((x - sma) ** 2 for x in last_closes) / len(last_closes)
        std_dev = math.sqrt(variance)
        return {
            "close": closes[-1],
            "low": lows[-1],
            "mid_bb": round(sma, 3),
            "lower_bb": round(sma - 2 * std_dev, 3),
            "upper_bb": round(sma + 2 * std_dev, 3),
        }

    return {
        "weekly": calc_bb(weekly_candles),
        "monthly": calc_bb(monthly_candles),
    }

print(f"[*] Meneliti 40 kaunter utama dengan kejatuhan -30% hingga -55%...")
matching_setups = []

# Scan top 40 heavy drops with decent volume / prices >= 0.20
filtered_candidates = [s for s in heavy_drops if s["price"] >= 0.20][:40]

for s in filtered_candidates:
    code = s["code"]
    ticker = s["ticker"]
    price = s["price"]
    bb = get_aggregated_bb(code)
    if not bb or not bb["weekly"] or not bb["monthly"]:
        continue
        
    w = bb["weekly"]
    m = bb["monthly"]
    
    # Check if price is within 4% of Lower BB Weekly
    near_w_low = abs(price - w["lower_bb"]) / price <= 0.04 or (w["lower_bb"] <= price <= w["lower_bb"] * 1.05) or (w["low"] <= w["lower_bb"])
    # Check if price is within 4% of Mid BB Monthly
    near_m_mid = abs(price - m["mid_bb"]) / price <= 0.04 or (m["mid_bb"] <= price <= m["mid_bb"] * 1.05) or (m["low"] <= m["mid_bb"])
    
    if near_w_low or near_m_mid:
        reasons = []
        if near_w_low:
            reasons.append(f"Lower BB Weekly (RM{w['lower_bb']:.3f})")
        if near_m_mid:
            reasons.append(f"Mid BB Monthly (RM{m['mid_bb']:.3f})")
            
        matching_setups.append({
            "code": code,
            "ticker": ticker,
            "name": s["name"],
            "sector": s["category"].split("·")[0].strip() if "·" in s["category"] else s["category"],
            "price": price,
            "drop_pct": s["drop_pct"],
            "reasons": " / ".join(reasons),
            "w_lower": w["lower_bb"],
            "m_mid": m["mid_bb"],
        })

print(f"\n[+] Ditemui {len(matching_setups)} kaunter baharu yang menepati ciri setup kita:")
print(f"{'KOD':<6} {'TICKER':<10} {'HARGA':<8} {'DROP %':<9} {'ARAS SOKONGAN SEPADAN'}")
print("-" * 75)
for m in matching_setups:
    print(f"{m['code']:<6} {m['ticker']:<10} RM{m['price']:<6.3f} {m['drop_pct']:<8}% {m['reasons']}")
