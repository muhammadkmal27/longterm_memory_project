"""Refine Lower BB vs Mid BB unified study and evaluate all 34 Watchlist targets with retries."""

import json
import statistics
from datetime import datetime

from main import DEFAULT_TARGETS
from price_adjustment import fetch_tv_history
from study_indicators import (
    calc_atr_pct,
    calc_cmf,
    calc_macd_hist_pct,
    calc_mfi,
    calc_rsi,
    compute_rolling_bb_bars,
)


def fetch_tv_safe(symbol: str, resolution: str, days: int, adjusted: bool = True):
    """Fetch KLSE Screener candles with Dividend & Corporate-Action Adjustment ON."""
    return fetch_tv_history(symbol, resolution, days, adjusted=adjusted, retries=3, timeout=15)


def aggregate_tf_local(d):
    weekly, monthly = {}, {}
    for t, o, h, l, c, v in zip(d["t"], d["o"], d["h"], d["l"], d["c"], d["v"]):
        dt = datetime.fromtimestamp(t)
        wk = dt.isocalendar()[:2]
        if wk not in weekly:
            weekly[wk] = {"open": o, "high": h, "low": l, "close": c, "vol": v, "start_ts": t, "end_ts": t}
        else:
            weekly[wk]["high"] = max(weekly[wk]["high"], h)
            weekly[wk]["low"] = min(weekly[wk]["low"], l)
            weekly[wk]["close"] = c
            weekly[wk]["vol"] += v
            weekly[wk]["end_ts"] = t
        mk = (dt.year, dt.month)
        if mk not in monthly:
            monthly[mk] = {"open": o, "high": h, "low": l, "close": c, "vol": v, "start_ts": t, "end_ts": t}
        else:
            monthly[mk]["high"] = max(monthly[mk]["high"], h)
            monthly[mk]["low"] = min(monthly[mk]["low"], l)
            monthly[mk]["close"] = c
            monthly[mk]["vol"] += v
            monthly[mk]["end_ts"] = t
    return weekly, monthly


def refine_unified_criteria():
    with open("fresh_touch_dataset.json", encoding="utf-8") as f:
        data = json.load(f)
    liquid = [r for r in data if r["turnover_20d_rm"] >= 100000 and r["entry_price"] >= 0.20]

    # Exact Golden Pre-Touch Criteria (Kriteria Kajian Abu Hanifah)
    def pre_pass(r):
        if (r["atr14_pct"] or 0) < 3.8 or r["room_to_next_band_pct"] < 14.0:
            return False
        if r.get("drop_90d_pct", 0) > -22.0 and r["drop_from_peak_pct"] > -18.0:
            return False
        if r["band_target"] == "Mid BB":
            return r["bb_slope_3bar_pct"] >= 1.0 and r["drop_from_peak_pct"] <= -14.0
        # Lower BB: avoid violently downward-expanding band (<-3.0%) unless volume climax already triggered
        return r["bb_slope_3bar_pct"] >= -3.0

    # Sniper Live Trigger (when price touches BB line on 5m/Daily)
    def live_pass(r):
        if not pre_pass(r):
            return False
        if r["band_target"] == "Lower BB":
            return r["vol_ratio_daily"] >= 1.5 or (r["mfi14_daily"] or 50) <= 30.0 or r["m5_flush_30m_pct"] <= -4.0
        return r["vol_ratio_daily"] >= 1.4 or r["m5_flush_30m_pct"] <= -4.0 or (r["cmf20_daily"] or -1) >= 0.03 or r.get("macd_turning_up")

    print("=== KEPUTUSAN AKHIR KRITERIA KAJIAN ABU HANIFAH ===")
    for name, fn in [("Kriteria Pra-Sentuhan (Lulus Watchlist)", pre_pass), ("Kriteria Penuh + Trigger 5m/Vol/MF", live_pass)]:
        rows = [r for r in liquid if fn(r)]
        is_r = [r for r in rows if r["touch_date"] < "2026-10-01"]
        oos_r = [r for r in rows if r["touch_date"] >= "2026-10-01"]
        w = sum(1 for r in rows if r["outcome_group"] == "WIN_10PLUS")
        n4 = sum(1 for r in rows if r["outcome_group"] in ("WIN_10PLUS", "NEAR_4_TO_9"))
        iw = sum(1 for r in is_r if r["outcome_group"] == "WIN_10PLUS")
        ow = sum(1 for r in oos_r if r["outcome_group"] == "WIN_10PLUS")
        med = statistics.median([r["clean_rebound_pct"] for r in rows])
        dd = statistics.median([r["max_dd_5d_pct"] for r in rows])
        print(f"  {name:<42} | N={len(rows):<3} | WIN>=10%: {w/len(rows)*100:>5.1f}% | >=4%: {n4/len(rows)*100:>5.1f}% | MedReb:+{med:.1f}% | DD5d:{dd:.1f}% | IS:{iw}/{len(is_r)}({iw/len(is_r)*100:.1f}%) | OOS:{ow}/{len(oos_r)}({ow/len(oos_r)*100:.1f}%)")


def inspect_all_34():
    print("\n=== PENILAIAN PENUH 34 SASARAN WATCHLIST HARIAN ===")
    cache = {}
    out_rows = []
    for t in DEFAULT_TARGETS:
        code = t["code"]
        if code not in cache:
            d1 = fetch_tv_safe(code, "D", 1700)
            if not d1:
                print(f"[!] Gagal muat turun {t['symbol']} ({code})")
                continue
            w, m = aggregate_tf_local(d1)
            cache[code] = (d1, compute_rolling_bb_bars(w), compute_rolling_bb_bars(m))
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

        if bars:
            peak_tf = max(b["high"] for b in bars[-10:])
            drop_pk_at_line = (line_val - peak_tf) / peak_tf * 100.0
            curr_b = bars[-1]
            prev3_b = bars[max(0, len(bars) - 4)]
            cur_line_tf = curr_b["lower_bb"] if band == "Lower BB" else curr_b["mid_bb"]
            pre_line_tf = prev3_b["lower_bb"] if band == "Lower BB" else prev3_b["mid_bb"]
            slope3 = (cur_line_tf - pre_line_tf) / pre_line_tf * 100.0 if pre_line_tf > 0 else 0.0
            room = (curr_b["mid_bb"] - line_val) / line_val * 100.0 if band == "Lower BB" else (curr_b["upper_bb"] - line_val) / line_val * 100.0
        else:
            peak_tf = max(h)
            drop_pk_at_line = (line_val - peak_tf) / peak_tf * 100.0
            slope3 = 5.0
            if wb:
                slope3 = (wb[-1]["mid_bb"] - wb[max(0, len(wb) - 4)]["mid_bb"]) / wb[max(0, len(wb) - 4)]["mid_bb"] * 100.0
            room = (hi90 - line_val) / line_val * 100.0

        reasons = []
        if turnover < 100000:
            reasons.append("Kurang Cair (<RM100k)")
        if atr < 3.8:
            reasons.append(f"ATR Perlahan ({atr:.1f}%<3.8%)")
        if room < 14.0:
            reasons.append(f"Ruang Sempit ({room:.1f}%<14%)")
        if drop90_at_line > -22.0 and drop_pk_at_line > -18.0:
            reasons.append(f"Drop Cetek ({drop90_at_line:.1f}%)")
        if band == "Mid BB" and slope3 < 1.0:
            reasons.append(f"Cerun Mid Lemah ({slope3:.1f}%)")
        if band == "Lower BB" and slope3 < -3.0:
            reasons.append(f"Band Menjunam ({slope3:.1f}%)")

        lulus = len(reasons) == 0
        out_rows.append({
            "symbol": t["symbol"], "code": code, "level": t["level"], "line": line_val,
            "price": curr_p, "dist": dist_pct, "atr": atr, "drop90": drop90_at_line,
            "room": room, "slope3": slope3, "mfi": mfi, "cmf": cmf, "rsi": rsi,
            "macd_up": macd_up, "turnover": turnover, "lulus": lulus, "reasons": reasons
        })

    out_rows.sort(key=lambda x: x["dist"])
    for r in out_rows:
        st = "LULUS" if r["lulus"] else "TIDAK LULUS (" + "; ".join(r["reasons"]) + ")"
        print(
            f"{r['symbol']:<9} ({r['code']}) | {r['level']:<16} | +{r['dist']:>4.1f}% | "
            f"ATR:{r['atr']:>5.2f}% Drop90:{r['drop90']:>6.1f}% Room:{r['room']:>5.1f}% Slope3:{r['slope3']:>+6.2f}% "
            f"MFI:{r['mfi']:>4.1f} CMF:{r['cmf']:>+6.3f} Turn:RM{r['turnover']:>9,.0f} | {st}"
        )
    print(f"\nRINGKASAN: {sum(1 for r in out_rows if r['lulus'])} LULUS / {sum(1 for r in out_rows if not r['lulus'])} TIDAK LULUS (Total {len(out_rows)})")


if __name__ == "__main__":
    refine_unified_criteria()
    inspect_all_34()
