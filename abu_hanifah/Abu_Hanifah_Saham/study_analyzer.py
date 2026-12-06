"""Statistical analyzer for Fresh Touch historical dataset (WIN >=10% vs <10%)."""

import json
import statistics
from collections import defaultdict


FEATURES = [
    ("drop_from_peak_pct", "Penurunan Dari Puncak (%)"),
    ("ret_5d_pre_pct", "Kejatuhan 5-Hari Terakhir (%)"),
    ("bb_slope_3bar_pct", "Cerun Garisan BB 3-Bar (%)"),
    ("bb_slope_1bar_pct", "Cerun Garisan BB 1-Bar (%)"),
    ("bb_width_pct", "Lebar Bollinger Band (%)"),
    ("room_to_next_band_pct", "Ruang Ke Band Seterusnya (%)"),
    ("rsi14_daily", "RSI(14) Daily"),
    ("rsi_tf", "RSI(14) Timeframe Setup"),
    ("mfi14_daily", "Money Flow Index MFI(14) Daily"),
    ("cmf20_daily", "Chaikin Money Flow CMF(20) Daily"),
    ("stoch_k_daily", "Stochastic %K(14) Daily"),
    ("atr14_pct", "ATR(14) Volatiliti Harian (%)"),
    ("vol_ratio_daily", "Nisbah Volume Harian vs 20d"),
    ("vol_ratio_3d_pre", "Purata Vol 3-Hari Sebelum vs 20d"),
    ("turnover_20d_rm", "Kecairan Purata Harian (RM)"),
    ("entry_price", "Paras Harga Sentuhan (RM)"),
    ("m5_rsi14", "RSI(14) Chart 5-Minit"),
    ("m5_mfi14", "MFI(14) Chart 5-Minit"),
    ("m5_vol_spike_touch", "Lonjakan Vol 5m Lilin Sentuhan"),
    ("m5_vol_spike_15m", "Lonjakan Vol 5m Max 15-Minit"),
    ("m5_touch_clv", "Penolakan Ekor 5m (CLV)"),
    ("m5_green_vol_30m", "Nisbah Vol Hijau 5m (30m) %"),
    ("m5_flush_30m_pct", "Kejatuhan Pantas 30m 5m (%)"),
]


def safe_stats(vals):
    clean = [v for v in vals if v is not None]
    if not clean:
        return None, None, 0
    return round(statistics.mean(clean), 3), round(statistics.median(clean), 3), len(clean)


def main():
    with open("fresh_touch_dataset.json", encoding="utf-8") as f:
        data = json.load(f)

    wins = [r for r in data if r["outcome_group"] == "WIN_10PLUS"]
    near = [r for r in data if r["outcome_group"] == "NEAR_4_TO_9"]
    fail = [r for r in data if r["outcome_group"] == "FAIL_UNDER_4"]
    non_win = near + fail

    print(f"=== RINGKASAN DATASET KAJIAN SEJARAH ({len(data)} PERISTIWA) ===")
    print(f"WIN (>=10% Rebound Bersih): {len(wins)} ({len(wins)/len(data)*100:.1f}%)")
    print(f"NEAR (4% - 9.9% Rebound)  : {len(near)} ({len(near)/len(data)*100:.1f}%)")
    print(f"FAIL (<4% Rebound/Tembus) : {len(fail)} ({len(fail)/len(data)*100:.1f}%)")

    print("\n--- PECAHAN MENGIKUT JENIS SETUP ---")
    by_setup = defaultdict(list)
    for r in data:
        by_setup[r["setup_type"]].append(r)
    for st, rows in sorted(by_setup.items()):
        w_cnt = sum(1 for r in rows if r["outcome_group"] == "WIN_10PLUS")
        med_reb = statistics.median([r["clean_rebound_pct"] for r in rows])
        med_dd = statistics.median([r["max_dd_5d_pct"] for r in rows])
        print(f"{st:<20} | N={len(rows):<4} | WIN>=10%: {w_cnt:<3} ({w_cnt/len(rows)*100:>5.1f}%) | Med Rebound: {med_reb:>5.2f}% | Med DD 5d: {med_dd:>6.2f}%")

    print("\n--- PERBANDINGAN METRIK: WIN >=10% vs NEAR (4-9.9%) vs FAIL (<4%) ---")
    print(f"{'METRIK':<35} | {'WIN Mean/Med':<18} | {'NEAR Mean/Med':<18} | {'FAIL Mean/Med':<18}")
    print("-" * 98)
    for key, label in FEATURES:
        wm, wmed, _ = safe_stats([r.get(key) for r in wins])
        nm, nmed, _ = safe_stats([r.get(key) for r in near])
        fm, fmed, _ = safe_stats([r.get(key) for r in fail])
        print(f"{label:<35} | {str(wm):>7} / {str(wmed):<7} | {str(nm):>7} / {str(nmed):<7} | {str(fm):>7} / {str(fmed):<7}")

    print("\n--- FAKTOR BOOLEAN (WIN RATE >= 10%) ---")
    for bkey in ["confluence_bb", "obv_bull_div", "rsi_bull_div", "macd_turning_up", "above_sma200", "near_ema50_d"]:
        t_rows = [r for r in data if r.get(bkey) is True]
        f_rows = [r for r in data if r.get(bkey) is False]
        tw = sum(1 for r in t_rows if r["outcome_group"] == "WIN_10PLUS")
        fw = sum(1 for r in f_rows if r["outcome_group"] == "WIN_10PLUS")
        tr = tw / len(t_rows) * 100 if t_rows else 0
        fr = fw / len(f_rows) * 100 if f_rows else 0
        print(f"{bkey:<20} | TRUE: N={len(t_rows):<4} Win={tr:>5.1f}% | FALSE: N={len(f_rows):<4} Win={fr:>5.1f}%")

    print("\n--- SEMAKAN CONTOH RUJUKAN: CBHB & PWRWELL ---")
    for r in data:
        if r["ticker"] in ("CBHB", "PWRWELL", "MNHLDG", "SCGBHD") and r["touch_date"] >= "2026-10-15":
            print(
                f"{r['ticker']:<8} {r['touch_time']} | {r['setup_type']:<16} | Line:{r['line_val']:.3f} | "
                f"Reb:{r['clean_rebound_pct']:>5.1f}% (DD:{r['max_dd_5d_pct']:>5.1f}%) | "
                f"RSI_D:{r['rsi14_daily']} MFI_D:{r['mfi14_daily']} VolD:{r['vol_ratio_daily']}x | "
                f"ATR:{r['atr14_pct']}% Slope3:{r['bb_slope_3bar_pct']}% Room:{r['room_to_next_band_pct']}% | "
                f"5mVol:{r['m5_vol_spike_15m']}x 5mRSI:{r['m5_rsi14']}"
            )


if __name__ == "__main__":
    main()
