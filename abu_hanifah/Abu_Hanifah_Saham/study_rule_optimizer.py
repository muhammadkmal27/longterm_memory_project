"""Discover & validate high-accuracy rules separating >=10% rebounds from <10% cases."""

import json
import statistics
from datetime import datetime


def eval_mask(rows, name):
    if not rows:
        return None
    n = len(rows)
    w = sum(1 for r in rows if r["outcome_group"] == "WIN_10PLUS")
    med = statistics.median([r["clean_rebound_pct"] for r in rows])
    dd = statistics.median([r["max_dd_5d_pct"] for r in rows])
    return (name, n, w, round(w / n * 100, 1), round(med, 2), round(dd, 2))


def run_single_factor_sweeps(data):
    base_win = sum(1 for r in data if r["outcome_group"] == "WIN_10PLUS") / len(data) * 100
    print(f"\n=== BASELINE WIN RATE (>=10%): {base_win:.1f}% (N={len(data)}) ===")
    print(f"{'SYARAT TUNGGAL':<42} | {'N':>4} | {'WIN':>4} | {'WIN%':>6} | {'LIFT':>5} | {'MedReb':>7} | {'MedDD5d'}")
    print("-" * 92)

    tests = [
        ("Drop dari puncak <= -15%", lambda r: r["drop_from_peak_pct"] <= -15.0),
        ("Drop dari puncak <= -20%", lambda r: r["drop_from_peak_pct"] <= -20.0),
        ("Drop 90 hari <= -25%", lambda r: r.get("drop_90d_pct", 0) <= -25.0),
        ("Drop 90 hari <= -30%", lambda r: r.get("drop_90d_pct", 0) <= -30.0),
        ("Kejatuhan 5 hari <= -8%", lambda r: r["ret_5d_pre_pct"] <= -8.0),
        ("Kejatuhan 5 hari <= -12%", lambda r: r["ret_5d_pre_pct"] <= -12.0),
        ("ATR(14) >= 3.5%", lambda r: (r["atr14_pct"] or 0) >= 3.5),
        ("ATR(14) >= 4.0%", lambda r: (r["atr14_pct"] or 0) >= 4.0),
        ("ATR(14) >= 5.0%", lambda r: (r["atr14_pct"] or 0) >= 5.0),
        ("ATR(14) < 3.0% (Slow stock)", lambda r: (r["atr14_pct"] or 0) < 3.0),
        ("BB Width >= 22%", lambda r: r["bb_width_pct"] >= 22.0),
        ("BB Width >= 28%", lambda r: r["bb_width_pct"] >= 28.0),
        ("BB Width < 18% (Sempit)", lambda r: r["bb_width_pct"] < 18.0),
        ("Ruang ke band atas >= 12%", lambda r: r["room_to_next_band_pct"] >= 12.0),
        ("Ruang ke band atas >= 15%", lambda r: r["room_to_next_band_pct"] >= 15.0),
        ("Ruang ke band atas < 10%", lambda r: r["room_to_next_band_pct"] < 10.0),
        ("Cerun BB 3-Bar > 0% (Mendongak)", lambda r: r["bb_slope_3bar_pct"] > 0.0),
        ("Cerun BB 3-Bar >= +1.5%", lambda r: r["bb_slope_3bar_pct"] >= 1.5),
        ("Cerun BB 3-Bar < 0% (Menjunam)", lambda r: r["bb_slope_3bar_pct"] < 0.0),
        ("Vol Harian >= 1.5x 20d avg", lambda r: r["vol_ratio_daily"] >= 1.5),
        ("Vol Harian >= 2.0x 20d avg", lambda r: r["vol_ratio_daily"] >= 2.0),
        ("Vol Harian >= 2.5x 20d avg", lambda r: r["vol_ratio_daily"] >= 2.5),
        ("RSI Daily <= 32 (Oversold)", lambda r: (r["rsi14_daily"] or 50) <= 32.0),
        ("RSI Daily <= 28 (Extreme Oversold)", lambda r: (r["rsi14_daily"] or 50) <= 28.0),
        ("MFI(14) Daily <= 25 (Capitulation)", lambda r: (r["mfi14_daily"] or 50) <= 25.0),
        ("MFI(14) Daily >= 35 & CMF > 0", lambda r: (r["mfi14_daily"] or 0) >= 35.0 and (r["cmf20_daily"] or 0) > 0),
        ("CMF(20) Daily >= 0.05 (Accumulation)", lambda r: (r["cmf20_daily"] or -1) >= 0.05),
        ("CMF(20) Daily < -0.05 (Distribution)", lambda r: (r["cmf20_daily"] or 0) < -0.05),
        ("MACD Hist turning up", lambda r: r.get("macd_turning_up") is True),
        ("5m Vol Spike 15m >= 3.0x", lambda r: r["m5_vol_spike_15m"] >= 3.0),
        ("5m Vol Hijau 30m >= 80%", lambda r: r["m5_green_vol_30m"] >= 80.0),
        ("5m Flush 30m <= -4.0%", lambda r: r["m5_flush_30m_pct"] <= -4.0),
        ("5m Touch Hour Pagi (09-10)", lambda r: r["touch_hour"] in (9, 10)),
        ("Harga RM0.20 - RM1.50", lambda r: 0.20 <= r["entry_price"] <= 1.50),
        ("Harga > RM2.00 (Berat)", lambda r: r["entry_price"] > 2.00),
    ]

    for label, fn in tests:
        res = eval_mask([r for r in data if fn(r)], label)
        if res:
            name, n, w, wp, med, dd = res
            lift = wp / base_win if base_win > 0 else 1.0
            print(f"{name:<42} | {n:>4} | {w:>4} | {wp:>5.1f}% | {lift:>4.2f}x | {med:>6.2f}% | {dd:>6.2f}%")


def evaluate_combo_rules(data):
    print("\n=== UJIAN KOMBINASI KRITERIA BERLAPIS (IN-SAMPLE vs OUT-OF-SAMPLE) ===")
    in_sample = [r for r in data if r["touch_date"] < "2026-10-01"]
    out_sample = [r for r in data if r["touch_date"] >= "2026-10-01"]

    combos = [
        (
            "1. Teras Volatiliti + Ruang (ATR>=3.8% + Room>=12% + Drop<=-12%)",
            lambda r: (r["atr14_pct"] or 0) >= 3.8 and r["room_to_next_band_pct"] >= 12.0 and r["drop_from_peak_pct"] <= -12.0,
        ),
        (
            "2. + Cerun BB Mendongak (Slope3 >= 0%)",
            lambda r: (r["atr14_pct"] or 0) >= 3.8 and r["room_to_next_band_pct"] >= 12.0 and r["drop_from_peak_pct"] <= -12.0 and r["bb_slope_3bar_pct"] >= 0.0,
        ),
        (
            "3. + Kualiti Money Flow (CMF>=-0.02 atau VolD>=1.5x)",
            lambda r: (r["atr14_pct"] or 0) >= 3.8 and r["room_to_next_band_pct"] >= 12.0 and r["drop_from_peak_pct"] <= -12.0 and r["bb_slope_3bar_pct"] >= 0.0 and ((r["cmf20_daily"] or -1) >= -0.02 or r["vol_ratio_daily"] >= 1.5),
        ),
        (
            "4. Sniper PWRWELL/MNHLDG Style (ATR>=4.5% + Drop<=-15% + Room>=15% + BB_Slope>=0% + 5d<=-8%)",
            lambda r: (r["atr14_pct"] or 0) >= 4.5 and r["drop_from_peak_pct"] <= -15.0 and r["room_to_next_band_pct"] >= 15.0 and r["bb_slope_3bar_pct"] >= 0.0 and r["ret_5d_pre_pct"] <= -8.0,
        ),
        (
            "5. Sniper + Pengesahan 5m (VolSpike15m>=2x atau GreenVol30m>=70%)",
            lambda r: (r["atr14_pct"] or 0) >= 4.0 and r["drop_from_peak_pct"] <= -12.0 and r["room_to_next_band_pct"] >= 14.0 and r["bb_slope_3bar_pct"] >= 0.0 and (r["m5_vol_spike_15m"] >= 2.0 or r["m5_green_vol_30m"] >= 70.0),
        ),
        (
            "6. Capitulation Extreme (RSI_D<=33 + VolD>=1.8x + ATR>=4.0% + Room>=14%)",
            lambda r: (r["rsi14_daily"] or 50) <= 33.0 and r["vol_ratio_daily"] >= 1.8 and (r["atr14_pct"] or 0) >= 4.0 and r["room_to_next_band_pct"] >= 14.0,
        ),
    ]

    for cname, fn in combos:
        all_res = eval_mask([r for r in data if fn(r)], cname)
        is_res = eval_mask([r for r in in_sample if fn(r)], "IS")
        oos_res = eval_mask([r for r in out_sample if fn(r)], "OOS")
        print(f"\n[{cname}]")
        if all_res:
            print(f"   KESELURUHAN : N={all_res[1]:<4} | WIN>=10%: {all_res[2]:<3} ({all_res[3]:>5.1f}%) | MedReb:{all_res[4]:>5.2f}% | MedDD5d:{all_res[5]:>5.2f}%")
        if is_res:
            print(f"   Jun-Sep 2026: N={is_res[1]:<4} | WIN>=10%: {is_res[2]:<3} ({is_res[3]:>5.1f}%) | MedReb:{is_res[4]:>5.2f}%")
        if oos_res:
            print(f"   Okt-Nov 2026: N={oos_res[1]:<4} | WIN>=10%: {oos_res[2]:<3} ({oos_res[3]:>5.1f}%) | MedReb:{oos_res[4]:>5.2f}%")


def print_top_examples(data):
    print("\n=== TOP 10 CONTOH REBOUND >=10% TERBAIK (FRESH TOUCH) ===")
    wins = sorted([r for r in data if r["outcome_group"] == "WIN_10PLUS" and r["touch_date"] >= "2026-09-01"], key=lambda x: -x["clean_rebound_pct"])
    for r in wins[:15]:
        print(
            f"{r['ticker']:<9} ({r['code']}) | {r['touch_time']} | {r['setup_type']:<16} | Line:{r['line_val']:.3f} | "
            f"Reb:+{r['clean_rebound_pct']:>5.1f}% (DD:{r['max_dd_5d_pct']:>5.1f}%) | ATR:{r['atr14_pct']}% Drop:{r['drop_from_peak_pct']}% "
            f"Room:{r['room_to_next_band_pct']}% Slope3:{r['bb_slope_3bar_pct']}% VolD:{r['vol_ratio_daily']}x RSI:{r['rsi14_daily']} MFI:{r['mfi14_daily']} 5mVol:{r['m5_vol_spike_15m']}x"
        )

    print("\n=== 10 CONTOH REBOUND NYARIS (4% - 9.9%) & GAGAL (<4%) TERKINI ===")
    fails = sorted([r for r in data if r["outcome_group"] != "WIN_10PLUS" and r["touch_date"] >= "2026-10-01" and r["turnover_20d_rm"] >= 100000], key=lambda x: x["clean_rebound_pct"])
    for r in fails[:10]:
        print(
            f"{r['ticker']:<9} ({r['code']}) | {r['touch_time']} | {r['setup_type']:<16} | Line:{r['line_val']:.3f} | "
            f"Reb:+{r['clean_rebound_pct']:>5.1f}% (DD:{r['max_dd_5d_pct']:>5.1f}%) | ATR:{r['atr14_pct']}% Drop:{r['drop_from_peak_pct']}% "
            f"Room:{r['room_to_next_band_pct']}% Slope3:{r['bb_slope_3bar_pct']}% VolD:{r['vol_ratio_daily']}x RSI:{r['rsi14_daily']} MFI:{r['mfi14_daily']} 5mVol:{r['m5_vol_spike_15m']}x"
        )


def main():
    with open("fresh_touch_dataset.json", encoding="utf-8") as f:
        data = json.load(f)
    run_single_factor_sweeps(data)
    evaluate_combo_rules(data)
    print_top_examples(data)


if __name__ == "__main__":
    main()
