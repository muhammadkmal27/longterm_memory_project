"""Verify Pre-Touch vs Live-5m Criteria accuracy and inspect all 34 Watchlist targets."""

import json
import math
import statistics
from datetime import datetime

from main import DEFAULT_TARGETS
from study_collector import aggregate_tf, fetch_tv
from study_indicators import (
    calc_atr_pct,
    calc_cmf,
    calc_macd_hist_pct,
    calc_mfi,
    calc_obv_series,
    calc_rsi,
    compute_rolling_bb_bars,
)


def evaluate_history_tiers():
    with open("fresh_touch_dataset.json", encoding="utf-8") as f:
        data = json.load(f)

    liquid = [r for r in data if r["turnover_20d_rm"] >= 100000 and r["entry_price"] >= 0.20]

    # Tier A: Pre-Touch Structural Filter (knowable BEFORE touch!)
    def pre_touch_pass(r):
        base = (
            (r["atr14_pct"] or 0) >= 3.8
            and r["room_to_next_band_pct"] >= 14.0
            and (r.get("drop_90d_pct", 0) <= -24.0 or r["drop_from_peak_pct"] <= -18.0)
        )
        if not base:
            return False
        if r["band_target"] == "Mid BB":
            return r["bb_slope_3bar_pct"] >= 0.8 and r["drop_from_peak_pct"] <= -14.0
        # Lower BB
        return r["bb_slope_3bar_pct"] >= -2.5

    # Tier B: Strict Sniper Pre-Touch + MoneyFlow/Vol/5m Confirmation
    def full_sniper_pass(r):
        if not pre_touch_pass(r):
            return False
        if r["band_target"] == "Lower BB":
            return (
                (r["atr14_pct"] or 0) >= 4.2
                and (r.get("drop_90d_pct", 0) <= -25.0)
                and (
                    (r["mfi14_daily"] or 50) <= 30.0
                    or r["vol_ratio_daily"] >= 1.8
                    or r["m5_flush_30m_pct"] <= -4.0
                    or r.get("macd_turning_up")
                )
            )
        # Mid BB
        return (
            (r["atr14_pct"] or 0) >= 4.2
            and r["drop_from_peak_pct"] <= -15.0
            and r["bb_slope_3bar_pct"] >= 1.0
            and (
                r["vol_ratio_daily"] >= 1.5
                or r["m5_flush_30m_pct"] <= -4.5
                or (r["cmf20_daily"] or -1) >= 0.05
                or r.get("macd_turning_up")
            )
        )

    for label, fn in [("PRA-SENTUHAN (Structural Watchlist Filter)", pre_touch_pass), ("SNIPER PENUH (+ Live Vol/5m/MF Trigger)", full_sniper_pass)]:
        rows = [r for r in liquid if fn(r)]
        is_r = [r for r in rows if r["touch_date"] < "2026-10-01"]
        oos_r = [r for r in rows if r["touch_date"] >= "2026-10-01"]
        w = sum(1 for r in rows if r["outcome_group"] == "WIN_10PLUS")
        n4 = sum(1 for r in rows if r["outcome_group"] in ("WIN_10PLUS", "NEAR_4_TO_9"))
        iw = sum(1 for r in is_r if r["outcome_group"] == "WIN_10PLUS")
        ow = sum(1 for r in oos_r if r["outcome_group"] == "WIN_10PLUS")
        med = statistics.median([r["clean_rebound_pct"] for r in rows])
        dd = statistics.median([r["max_dd_5d_pct"] for r in rows])
        print(f"\n[{label}]")
        print(f"  N={len(rows)} | WIN >=10%: {w} ({w/len(rows)*100:.1f}%) | Rebound >=4%: {n4} ({n4/len(rows)*100:.1f}%) | MedReb: +{med:.2f}% | MedDD5d: {dd:.2f}%")
        print(f"  In-Sample (Jun-Sep): {iw}/{len(is_r)} ({iw/len(is_r)*100:.1f}%) | Out-of-Sample (Okt-Nov): {ow}/{len(oos_r)} ({ow/len(oos_r)*100:.1f}%)")


def inspect_current_watchlist():
    print("\n=== PENILAIAN TERKINI 34 SASARAN DALAM WATCHLIST HARIAN ===")
    cache = {}
    print(f"{'TICKER':<9} {'KOD':<5} {'LEVEL':<17} {'HARGA':<7} {'GARIS':<7} {'JARAK':<7} {'ATR%':<6} {'DROP90':<7} {'DROPPK':<7} {'ROOM%':<7} {'SLOPE3':<7} {'MFI':<5} {'CMF':<7} {'TURNOVER':<10} {'STATUS'}")
    print("-" * 140)
    lulus_cnt = 0
    for t in DEFAULT_TARGETS:
        code = t["code"]
        if code not in cache:
            d1 = fetch_tv(code, "D", 1700)
            w, m = aggregate_tf(d1)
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

        # Estimate peak from recent 10 bars of timeframe
        peak_tf = max(b["high"] for b in bars[-10:])
        drop_pk_at_line = (line_val - peak_tf) / peak_tf * 100.0
        curr_b = bars[-1]
        prev3_b = bars[max(0, len(bars) - 4)]
        cur_line_tf = curr_b["lower_bb"] if band == "Lower BB" else curr_b["mid_bb"]
        pre_line_tf = prev3_b["lower_bb"] if band == "Lower BB" else prev3_b["mid_bb"]
        slope3 = (cur_line_tf - pre_line_tf) / pre_line_tf * 100.0 if pre_line_tf > 0 else 0.0
        room = (curr_b["mid_bb"] - line_val) / line_val * 100.0 if band == "Lower BB" else (curr_b["upper_bb"] - line_val) / line_val * 100.0

        # Check Pre-Touch Study Criteria (Kajian Abu Hanifah)
        reasons = []
        if turnover < 100000:
            reasons.append("Kurang Cair (<RM100k)")
        if atr < 3.8:
            reasons.append(f"ATR Perlahan ({atr:.1f}% < 3.8%)")
        if room < 14.0:
            reasons.append(f"Ruang Sempit ({room:.1f}% < 14%)")
        if drop90_at_line > -24.0 and drop_pk_at_line > -18.0:
            reasons.append(f"Drop Kurang Dalam ({drop90_at_line:.1f}%)")
        if band == "Mid BB" and slope3 < 0.8:
            reasons.append(f"Cerun Mid BB Lemah ({slope3:.1f}%)")
        if band == "Lower BB" and slope3 < -2.5:
            reasons.append(f"Lower BB Menjunam Tajam ({slope3:.1f}%)")

        lulus = len(reasons) == 0
        if lulus:
            lulus_cnt += 1
        status = "LULUS" if lulus else f"TIDAK LULUS ({'; '.join(reasons)})"
        print(
            f"{t['symbol']:<9} {code:<5} {t['level']:<17} {curr_p:<7.3f} {line_val:<7.3f} +{dist_pct:<5.1f}% "
            f"{atr:<5.2f}% {drop90_at_line:<6.1f}% {drop_pk_at_line:<6.1f}% {room:<6.1f}% {slope3:<6.2f}% "
            f"{mfi:<4.1f} {cmf:<+6.3f} {turnover:>9,.0f} {status}"
        )
    print(f"\nJumlah Lulus Kriteria Kajian Abu Hanifah: {lulus_cnt} / {len(DEFAULT_TARGETS)}")


if __name__ == "__main__":
    evaluate_history_tiers()
    inspect_current_watchlist()
