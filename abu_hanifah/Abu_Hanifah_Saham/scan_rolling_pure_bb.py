"""Pure Dynamic Rolling Bar-by-Bar Bollinger Band Scanner.

Implements the exact visual logic taught by User:
At each historical candle t, calculate that specific candle's Bollinger Bands:
- Mid BB(t), Lower BB(t), Upper BB(t).
A candle is counted as 'touched' if its Low(t) <= Lower BB(t) (for Lower BB)
or Low(t) <= Mid BB(t) (for Mid BB).

Zero tolerance for past shadow or body touches during the journey!
"""

import argparse
import json
import math
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from parse_all_shariah import parsed_stocks

from main import DEFAULT_TARGETS
from morning_scan_helper import build_excluded_codes, format_morning_scan_summary
from price_adjustment import fetch_tv_history

EXCLUDED_CODES = build_excluded_codes(DEFAULT_TARGETS)


def get_history_candles(symbol: str):
    data = fetch_tv_history(symbol, "D", int(365.25 * 3.5), adjusted=True, retries=2, timeout=8)
    if not data or not data.get("c"):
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

def compute_rolling_bb(candle_dict, period=20):
    sorted_keys = sorted(candle_dict.keys())
    if len(sorted_keys) < period + 5:
        return None
        
    closes = [candle_dict[k]["close"] for k in sorted_keys]
    lows = [candle_dict[k]["low"] for k in sorted_keys]
    highs = [candle_dict[k]["high"] for k in sorted_keys]
    
    bars = []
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
        })
    return bars

def evaluate_rolling_kitaran_a(bars, timeframe: str):
    """Upper BB -> Mid BB: Zero bars touched Mid BB since Upper BB rally."""
    if not bars or len(bars) < 8:
        return None
        
    curr = bars[-1]
    if curr["low"] <= curr["mid_bb"] or curr["close"] <= curr["mid_bb"]:
        return None  # Current bar already touched Mid BB
        
    # Search for Upper BB peak in prior 2 to 8 bars
    lookback = min(8, len(bars))
    peak_idx = None
    for i in range(2, lookback + 1):
        bar = bars[-i]
        if bar["high"] >= bar["upper_bb"] * 0.95:
            peak_idx = -i
            break
            
    if peak_idx is None:
        return None
        
    # Verify that from peak_idx to current bar, ZERO bars touched Mid BB(t)
    for idx in range(peak_idx, 0):
        bar = bars[idx]
        if bar["low"] <= bar["mid_bb"]:
            return None  # Touched Mid BB at time t!
            
    dist_pct = (curr["close"] - curr["mid_bb"]) / curr["mid_bb"] * 100
    rem_cents = curr["close"] - curr["mid_bb"]
    if dist_pct > 35.0:
        return None
        
    status = "🟢 Dah Dekat" if dist_pct < 8.0 else "🟡 Masih Jauh"
    return {
        "kitaran": "Kitaran A (Upper BB -> Mid BB)",
        "setup_type": f"Mid BB {timeframe}",
        "target_line": curr["mid_bb"],
        "dist_pct": round(dist_pct, 2),
        "rem_cents": round(rem_cents, 3),
        "status_jarak": status,
    }

def evaluate_rolling_kitaran_b(bars, timeframe: str):
    """Mid BB -> Lower BB: Zero bars touched Lower BB during descent from Mid BB."""
    if not bars or len(bars) < 10:
        return None
        
    curr = bars[-1]
    if curr["lower_bb"] <= 0.05 or curr["low"] <= curr["lower_bb"] or curr["close"] <= curr["lower_bb"]:
        return None  # Current bar already touched Lower BB
        
    # Check for crossing down from Mid BB in prior 2 to 12 bars
    lookback = min(12, len(bars))
    break_idx = None
    for i in range(2, lookback + 1):
        bar = bars[-i]
        if bar["high"] >= bar["mid_bb"] * 0.98:
            break_idx = -i
            break
            
    if break_idx is None:
        return None
        
    # STRICT ROLLING CHECK:
    # From break_idx to current bar, NOT A SINGLE BAR may have Low(t) <= Lower BB(t) * 1.005!
    # Even a shadow touching that bar's Lower BB rejects the stock!
    for idx in range(break_idx, 0):
        bar = bars[idx]
        if bar["low"] <= bar["lower_bb"] * 1.005:
            return None  # Touched Lower BB at that bar in history!
            
    dist_pct = (curr["close"] - curr["lower_bb"]) / curr["lower_bb"] * 100
    rem_cents = curr["close"] - curr["lower_bb"]
    if dist_pct > 40.0:
        return None
        
    status = "🟢 Dah Dekat" if dist_pct < 8.0 else "🟡 Masih Jauh"
    return {
        "kitaran": "Kitaran B (Mid BB -> Lower BB)",
        "setup_type": f"Lower BB {timeframe}",
        "target_line": curr["lower_bb"],
        "dist_pct": round(dist_pct, 2),
        "rem_cents": round(rem_cents, 3),
        "status_jarak": status,
    }

def scan_pure(s):
    wc, mc = get_history_candles(s["code"])
    w_bars = compute_rolling_bb(wc) if wc else None
    m_bars = compute_rolling_bb(mc) if mc else None
    if not w_bars and not m_bars:
        return []
        
    found = []
    sec = s["category"].split("·")[0].strip() if "·" in s["category"] else s["category"]
    
    if m_bars:
        ma = evaluate_rolling_kitaran_a(m_bars, "Monthly")
        if ma:
            found.append({**s, "sector": sec, **ma})
        mb = evaluate_rolling_kitaran_b(m_bars, "Monthly")
        if mb:
            found.append({**s, "sector": sec, **mb})
            
    if w_bars:
        wa = evaluate_rolling_kitaran_a(w_bars, "Weekly")
        if wa:
            found.append({**s, "sector": sec, **wa})
        wb = evaluate_rolling_kitaran_b(w_bars, "Weekly")
        if wb:
            found.append({**s, "sector": sec, **wb})
            
    return found

def main():
    parser = argparse.ArgumentParser(description="Imbasan Fresh Touch BBMTF Pagi.")
    parser.add_argument("--auto-add", action="store_true", help="Masukkan automatik calon menepati kriteria ke watchlist.")
    args = parser.parse_args()

    print("[*] Memulakan Imbasan AI Rolling BB Sebenar (Bar-by-Bar Historical Verification)...", flush=True)
    candidates = [
        s for s in parsed_stocks 
        if s["price"] >= 0.20 and s["drop_pct"] <= -20.0 and s["code"] not in EXCLUDED_CODES
    ]
    print(f"[*] Jumlah calon: {len(candidates)} kaunter.", flush=True)
    
    pure_results = []
    with ThreadPoolExecutor(max_workers=10) as executor:
        fmap = {executor.submit(scan_pure, s): s for s in candidates}
        for f in as_completed(fmap):
            r = f.result()
            if r:
                pure_results.extend(r)
                
    pure_results.sort(key=lambda x: (0 if "Dah Dekat" in x["status_jarak"] else 1, x["dist_pct"]))

    if pure_results:
        from fund_manager_study import evaluate_fund_manager_batch

        print("[*] Menyemak status 'Pilihan Fund Managers' & sejarah rebound BB bagi calon baharu...", flush=True)
        verdicts = evaluate_fund_manager_batch([(r["code"], r["ticker"]) for r in pure_results])
        for r in pure_results:
            v = verdicts.get(r["code"], {})
            r["fund_choice"] = v.get("label", "Tidak")
            r["fund_badge"] = v.get("badge", "❌ **Tidak**")
            r["fund_summary"] = v.get("summary", "Tidak")

    with open("pure_rolling_setups.json", "w", encoding="utf-8") as f:
        json.dump(pure_results, f, indent=2)
    print(format_morning_scan_summary(pure_results), flush=True)

    if args.auto_add and pure_results:
        from watchlist_auto_add import auto_add_morning_candidates

        added = auto_add_morning_candidates(pure_results, existing_targets=DEFAULT_TARGETS)
        print(f"\n[+] Auto-Tambah Watchlist: {len(added)} kaunter baharu dimasukkan automatik ke watchlist.")

if __name__ == "__main__":
    main()
