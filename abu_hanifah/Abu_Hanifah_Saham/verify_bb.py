"""Calculate Bollinger Bands (20, 2) from KLSE Screener UDF history."""

import math

from price_adjustment import fetch_tv_history


def fetch_udf_bb(symbol: str, resolution: str):
    data = fetch_tv_history(symbol, resolution, 365 * 10, adjusted=True)
    if not data or not data.get("c"):
        return None
    
    closes = data["c"]
    lows = data.get("l", [])
    highs = data.get("h", [])
    current_close = closes[-1]
    current_low = lows[-1] if lows else current_close
    current_high = highs[-1] if highs else current_close
    
    # Calculate BB 20, 2
    period = 20
    if len(closes) < period:
        period = len(closes)
    
    recent_closes = closes[-period:]
    sma = sum(recent_closes) / period
    variance = sum((x - sma) ** 2 for x in recent_closes) / period
    std_dev = math.sqrt(variance)
    
    upper_bb = sma + 2 * std_dev
    lower_bb = sma - 2 * std_dev
    
    return {
        "symbol": symbol,
        "res": resolution,
        "candles": len(closes),
        "close": current_close,
        "low": current_low,
        "high": current_high,
        "mid_bb": round(sma, 3),
        "upper_bb": round(upper_bb, 3),
        "lower_bb": round(lower_bb, 3),
    }

for sym in ["0217", "0290", "0245", "0292", "0270"]:
    for r in ["W", "M"]:
        res = fetch_udf_bb(sym, r)
        if res:
            print(f"{sym} {r:>2}: Close={res['close']:.3f}, Low={res['low']:.3f} | Mid={res['mid_bb']:.3f}, Upper={res['upper_bb']:.3f}, Lower={res['lower_bb']:.3f}")
