"""Exact scoring of all 34 Watchlist targets using verified Kajian Abu Hanifah rules."""

import math
from datetime import datetime
from main import DEFAULT_TARGETS
from verify_watchlist_and_triggers import fetch_tv_safe, aggregate_tf_local
from study_indicators import (
    calc_atr_pct,
    calc_cmf,
    calc_macd_hist_pct,
    calc_mfi,
    calc_rsi,
    compute_rolling_bb_bars,
)


def compute_bb_bars_adaptive(candle_dict, period=20):
    """Use standard 20-bar BB, or adaptive cumulative BB for newer IPOs (<22 bars) like UMSINT/THMY."""
    bars = compute_rolling_bb_bars(candle_dict, period)
    if bars:
        return bars
    keys = sorted(candle_dict.keys())
    closes = [candle_dict[k]["close"] for k in keys]
    out = []
    for i in range(max(2, len(keys) - 4), len(keys) + 1):
        win = closes[:i]
        sma = sum(win) / len(win)
        std = math.sqrt(sum((x - sma) ** 2 for x in win) / len(win))
        k = keys[i - 1]
        cb = candle_dict[k]
        out.append({
            "key": k, "start_ts": cb["start_ts"], "end_ts": cb["end_ts"],
            "open": cb["open"], "high": cb["high"], "low": cb["low"], "close": cb["close"],
            "mid_bb": sma, "lower_bb": sma - 2.0 * std, "upper_bb": sma + 2.0 * std,
        })
    return out


def main():
    cache = {}
    results = []
    for t in DEFAULT_TARGETS:
        code = t["code"]
        if code not in cache:
            d1 = fetch_tv_safe(code, "D", 1700)
            w, m = aggregate_tf_local(d1)
            cache[code] = (d1, compute_bb_bars_adaptive(w), compute_bb_bars_adaptive(m))
        d1, wb, mb = cache[code]
        bars = mb if "Monthly" in t["level"] else wb
        band = "Lower BB" if "Lower" in t["level"] else "Mid BB"
        c, h, l, v = d1["c"], d1["h"], d1["l"], d1["v"]

        curr_p = c[-1]
        line_val = t["line_val"]
        dist_pct = (curr_p - line_val) / line_val * 100.0
        atr = calc_atr_pct(h, l, c, 14) or 0.0
        mfi = calc_mfi(h, l, c, v, 14) or 50.0
        cmf = calc_cmf(h, l, c, v, 20) or 0.0
        rsi = calc_rsi(c, 14) or 50.0
        _, macd_up = calc_macd_hist_pct(c)
        turnover = sum(c[i] * v[i] for i in range(-20, 0)) / 20.0
        hi90 = max(h[-90:])
        drop90_at_line = (line_val - hi90) / hi90 * 100.0
        vol_ratio_today = v[-1] / (sum(v[-21:-1]) / 20.0) if len(v) >= 21 else 1.0

        peak_tf = max(b["high"] for b in bars[-10:])
        drop_pk_at_line = (line_val - peak_tf) / peak_tf * 100.0
        curr_b = bars[-1]
        prev3_b = bars[max(0, len(bars) - 4)]
        cur_line_tf = curr_b["lower_bb"] if band == "Lower BB" else curr_b["mid_bb"]
        pre_line_tf = prev3_b["lower_bb"] if band == "Lower BB" else prev3_b["mid_bb"]
        slope3 = (cur_line_tf - pre_line_tf) / pre_line_tf * 100.0 if pre_line_tf > 0 else 0.0
        room = (curr_b["mid_bb"] - line_val) / line_val * 100.0 if band == "Lower BB" else (curr_b["upper_bb"] - line_val) / line_val * 100.0

        reasons = []
        if turnover < 100000:
            reasons.append("Kurang Cair")
        if atr < 3.8:
            reasons.append(f"ATR {atr:.1f}%<3.8%")
        if room < 14.0:
            reasons.append(f"Ruang {room:.1f}%<14%")
        if drop90_at_line > -22.0 and drop_pk_at_line > -18.0:
            reasons.append(f"Drop {drop90_at_line:.1f}% Cetek")
        if band == "Mid BB" and slope3 < 1.0:
            reasons.append(f"Cerun Mid {slope3:+.1f}%<1%")
        if band == "Lower BB" and slope3 < -3.0:
            reasons.append(f"Lower BB Menjunam {slope3:+.1f}%")

        lulus = len(reasons) == 0
        results.append({
            "symbol": t["symbol"], "code": code, "level": t["level"], "sasaran": t["sasaran"],
            "line": line_val, "price": curr_p, "dist": dist_pct, "atr": atr,
            "drop90": drop90_at_line, "room": room, "slope3": slope3, "mfi": mfi,
            "cmf": cmf, "rsi": rsi, "macd_up": macd_up, "vol_today": vol_ratio_today,
            "turnover": turnover, "lulus": lulus, "reasons": reasons,
        })

    results.sort(key=lambda x: x["dist"])
    print(f"{'TICKER':<9} {'KOD':<5} {'LEVEL':<17} {'HARGA':<6} {'GARIS':<6} {'JARAK':<7} {'ATR%':<6} {'DROP90':<7} {'ROOM%':<6} {'SLOPE3':<7} {'MFI':<5} {'TURN(RM)':<11} {'KEPUTUSAN'}")
    print("-" * 135)
    for r in results:
        st = "LULUS" if r["lulus"] else "TAK LULUS (" + ", ".join(r["reasons"]) + ")"
        print(
            f"{r['symbol']:<9} {r['code']:<5} {r['level']:<17} {r['price']:<6.3f} {r['line']:<6.3f} {r['dist']:>+5.1f}% "
            f"{r['atr']:>5.2f}% {r['drop90']:>6.1f}% {r['room']:>5.1f}% {r['slope3']:>+6.2f}% {r['mfi']:>4.1f} {r['turnover']:>10,.0f}  {st}"
        )
    print(f"\nTOTAL LULUS: {sum(1 for r in results if r['lulus'])} / {len(results)}")


if __name__ == "__main__":
    main()
