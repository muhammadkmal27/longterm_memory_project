"""Aggregate daily candles into Weekly and Monthly, then calculate BB(20, 2)."""

import math
from datetime import datetime

from price_adjustment import fetch_tv_history


def get_aggregated_bb(symbol: str):
    data = fetch_tv_history(symbol, "D", 365 * 10, adjusted=True)
    if not data:
        return {}, {}
    
    times = data["t"]
    opens = data["o"]
    highs = data["h"]
    lows = data["l"]
    closes = data["c"]
    
    # 1. Weekly Aggregation (group by year and ISO week)
    weekly_candles = {}
    monthly_candles = {}
    
    for t, o, h, l, c in zip(times, opens, highs, lows, closes):
        dt = datetime.fromtimestamp(t)
        # Week key: (year, iso_week)
        w_key = dt.isocalendar()[:2]
        if w_key not in weekly_candles:
            weekly_candles[w_key] = {"open": o, "high": h, "low": l, "close": c, "date": dt}
        else:
            weekly_candles[w_key]["high"] = max(weekly_candles[w_key]["high"], h)
            weekly_candles[w_key]["low"] = min(weekly_candles[w_key]["low"], l)
            weekly_candles[w_key]["close"] = c
            
        # Month key: (year, month)
        m_key = (dt.year, dt.month)
        if m_key not in monthly_candles:
            monthly_candles[m_key] = {"open": o, "high": h, "low": l, "close": c, "date": dt}
        else:
            monthly_candles[m_key]["high"] = max(monthly_candles[m_key]["high"], h)
            monthly_candles[m_key]["low"] = min(monthly_candles[m_key]["low"], l)
            monthly_candles[m_key]["close"] = c
            
    def calc_bb(candle_dict, period=20):
        # Sort by date
        sorted_keys = sorted(candle_dict.keys())
        closes = [candle_dict[k]["close"] for k in sorted_keys]
        lows = [candle_dict[k]["low"] for k in sorted_keys]
        highs = [candle_dict[k]["high"] for k in sorted_keys]
        
        last_closes = closes[-period:]
        sma = sum(last_closes) / len(last_closes)
        variance = sum((x - sma) ** 2 for x in last_closes) / len(last_closes)
        std_dev = math.sqrt(variance)
        
        return {
            "num_candles": len(closes),
            "last_close": closes[-1],
            "last_low": lows[-1],
            "last_high": highs[-1],
            "mid_bb": round(sma, 3),
            "upper_bb": round(sma + 2 * std_dev, 3),
            "lower_bb": round(sma - 2 * std_dev, 3),
        }

    return {
        "weekly": calc_bb(weekly_candles),
        "monthly": calc_bb(monthly_candles),
    }

for sym, name in [("0217", "PWRWELL"), ("0339", "CBHB"), ("0245", "MNHLDG"), ("0292", "JTGROUP"), ("0270", "NATGATE")]:
    res = get_aggregated_bb(sym)
    w = res["weekly"]
    m = res["monthly"]
    print(f"=== {name} ({sym}) ===")
    print(f"  [Weekly]  Close: {w['last_close']} | Low: {w['last_low']} | Mid BB: {w['mid_bb']} | Upper BB: {w['upper_bb']} | Lower BB: {w['lower_bb']}")
    print(f"  [Monthly] Close: {m['last_close']} | Low: {m['last_low']} | Mid BB: {m['mid_bb']} | Upper BB: {m['upper_bb']} | Lower BB: {m['lower_bb']}")
