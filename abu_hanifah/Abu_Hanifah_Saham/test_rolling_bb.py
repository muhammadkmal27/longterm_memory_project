import math
from scan_journey_bb import get_history_candles

def compute_rolling_bb(candle_dict, period=20):
    sorted_keys = sorted(candle_dict.keys())
    if len(sorted_keys) < period + 5:
        return None
        
    bars = []
    closes = [candle_dict[k]["close"] for k in sorted_keys]
    lows = [candle_dict[k]["low"] for k in sorted_keys]
    highs = [candle_dict[k]["high"] for k in sorted_keys]
    
    for i in range(period, len(sorted_keys) + 1):
        window = closes[i - period:i]
        sma = sum(window) / period
        variance = sum((x - sma) ** 2 for x in window) / period
        std = math.sqrt(variance)
        
        bars.append({
            "key": sorted_keys[i - 1],
            "close": closes[i - 1],
            "low": lows[i - 1],
            "high": highs[i - 1],
            "mid_bb": round(sma, 3),
            "lower_bb": round(sma - 2 * std, 3),
            "upper_bb": round(sma + 2 * std, 3),
            # Check if this specific bar touched lower BB or mid BB at that time
            "touched_lower": lows[i - 1] <= round(sma - 2 * std, 3) * 1.005,
            "touched_mid": lows[i - 1] <= round(sma, 3),
        })
    return bars

test_stocks = ["5185", "5211", "6599", "7230", "5147", "0270"]

for code in test_stocks:
    wc, mc = get_history_candles(code)
    w_bars = compute_rolling_bb(wc) if wc else None
    m_bars = compute_rolling_bb(mc) if mc else None
    print(f"\n========================== CODE: {code} ==========================")
    if m_bars:
        print("--- MONTHLY (Past 5 Bars) ---")
        for b in m_bars[-5:]:
            print(f"Date={b['key']}, Close={b['close']}, Low={b['low']}, LowerBB={b['lower_bb']}, MidBB={b['mid_bb']} | TouchedLower={b['touched_lower']}, TouchedMid={b['touched_mid']}")
    if w_bars:
        print("--- WEEKLY (Past 5 Bars) ---")
        for b in w_bars[-5:]:
            print(f"Date={b['key']}, Close={b['close']}, Low={b['low']}, LowerBB={b['lower_bb']}, MidBB={b['mid_bb']} | TouchedLower={b['touched_lower']}, TouchedMid={b['touched_mid']}")
