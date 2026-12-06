"""Deep feature discovery within liquid active Fresh Touch setups to maximize >=10% accuracy."""

import json
import statistics
from study_collector import fetch_tv
from study_indicators import calc_rsi, calc_mfi, calc_sma


def inspect_active_universe(data):
    # Filter to liquid stocks (>= RM100k daily turnover) and decent ATR & BB room
    liquid = [r for r in data if r["turnover_20d_rm"] >= 100000 and r["entry_price"] >= 0.20]
    wins = [r for r in liquid if r["outcome_group"] == "WIN_10PLUS"]
    near = [r for r in liquid if r["outcome_group"] == "NEAR_4_TO_9"]
    fail = [r for r in liquid if r["outcome_group"] == "FAIL_UNDER_4"]

    print(f"=== SAMPEL CAIR (>=RM100k/hari & >=RM0.20): N={len(liquid)} | WIN={len(wins)} ({len(wins)/len(liquid)*100:.1f}%) | NEAR={len(near)} | FAIL={len(fail)} ===")

    # Compare Mid BB vs Lower BB inside liquid universe
    for bt in ["Lower BB", "Mid BB"]:
        sub = [r for r in liquid if r["band_target"] == bt]
        sw = [r for r in sub if r["outcome_group"] == "WIN_10PLUS"]
        sn = [r for r in sub if r["outcome_group"] == "NEAR_4_TO_9"]
        sf = [r for r in sub if r["outcome_group"] == "FAIL_UNDER_4"]
        print(f"\n--- {bt} (N={len(sub)}, WIN={len(sw)} -> {len(sw)/len(sub)*100:.1f}%) ---")
        for k, name in [
            ("drop_90d_pct", "Drop 90d (%)"),
            ("drop_from_peak_pct", "Drop Dari Puncak (%)"),
            ("ret_5d_pre_pct", "Jatuh 5-Hari (%)"),
            ("atr14_pct", "ATR(14) (%)"),
            ("bb_width_pct", "BB Width (%)"),
            ("room_to_next_band_pct", "Ruang Band Atas (%)"),
            ("bb_slope_3bar_pct", "Cerun BB 3-Bar (%)"),
            ("rsi14_daily", "RSI Daily"),
            ("mfi14_daily", "MFI Daily"),
            ("cmf20_daily", "CMF Daily"),
            ("vol_ratio_daily", "Vol Daily Ratio"),
            ("m5_flush_30m_pct", "5m Flush 30m (%)"),
            ("m5_vol_spike_15m", "5m Vol Spike 15m"),
            ("m5_green_vol_30m", "5m Vol Hijau 30m %"),
            ("m5_touch_clv", "5m Rejection CLV"),
            ("daily_clv", "Daily CLV (Ekor)"),
        ]:
            wm = statistics.median([r[k] for r in sw if r.get(k) is not None]) if sw else 0
            nm = statistics.median([r[k] for r in sn if r.get(k) is not None]) if sn else 0
            fm = statistics.median([r[k] for r in sf if r.get(k) is not None]) if sf else 0
            print(f"  {name:<24} | WIN Med:{wm:>7.2f} | NEAR Med:{nm:>7.2f} | FAIL Med:{fm:>7.2f}")


def test_refined_scoring(data):
    liquid = [r for r in data if r["turnover_20d_rm"] >= 100000 and r["entry_price"] >= 0.20]
    in_s = [r for r in liquid if r["touch_date"] < "2026-10-01"]
    out_s = [r for r in liquid if r["touch_date"] >= "2026-10-01"]

    def score_setup(r):
        pts = 0
        # 1. Liquidity & Volatility Engine (Must have movement capacity)
        if (r["atr14_pct"] or 0) >= 4.2:
            pts += 2
        elif (r["atr14_pct"] or 0) >= 3.5:
            pts += 1

        # 2. Deep Drop ("Penurunan yang banyak" - Guru Rule)
        if r.get("drop_90d_pct", 0) <= -28.0 or r["drop_from_peak_pct"] <= -18.0:
            pts += 2
        elif r.get("drop_90d_pct", 0) <= -20.0 or r["drop_from_peak_pct"] <= -13.0:
            pts += 1

        # 3. Sharp Short-Term Plunge (Rubber-band stretch)
        if r["ret_5d_pre_pct"] <= -10.0:
            pts += 2
        elif r["ret_5d_pre_pct"] <= -7.0:
            pts += 1

        # 4. Wide BB Room Above (No nearby ceiling blocking 10%)
        if r["room_to_next_band_pct"] >= 16.0:
            pts += 2
        elif r["room_to_next_band_pct"] >= 12.0:
            pts += 1

        # 5. Supporting BB Slope & Oversold/Money Flow / Climax
        if r["bb_slope_3bar_pct"] >= 0.5:
            pts += 1
        if r["band_target"] == "Lower BB":
            # Lower BB works best when deeply oversold + capitulation volume/MFI OR turning MACD
            if ((r["rsi14_daily"] or 50) <= 32.0 and (r["mfi14_daily"] or 50) <= 28.0) or r["vol_ratio_daily"] >= 2.0:
                pts += 2
        else:
            # Mid BB works best when sharp drop from upper BB + MACD/CMF healthy or high volume flush
            if (r["cmf20_daily"] or 0) >= 0.02 or r.get("macd_turning_up") or r["vol_ratio_daily"] >= 1.8:
                pts += 1
        return pts

    print("\n=== UJIAN SISTEM SKOR KAJIAN ABU HANIFAH (LIQUID >= RM100k) ===")
    for thr in [5, 6, 7, 8, 9]:
        # Require minimum hard gates + score >= thr
        def passed(r):
            hard = (
                (r["atr14_pct"] or 0) >= 3.5
                and r["room_to_next_band_pct"] >= 12.0
                and (r.get("drop_90d_pct", 0) <= -20.0 or r["drop_from_peak_pct"] <= -13.0)
            )
            return hard and score_setup(r) >= thr

        all_p = [r for r in liquid if passed(r)]
        is_p = [r for r in in_s if passed(r)]
        oos_p = [r for r in out_s if passed(r)]
        aw = sum(1 for r in all_p if r["outcome_group"] == "WIN_10PLUS")
        iw = sum(1 for r in is_p if r["outcome_group"] == "WIN_10PLUS")
        ow = sum(1 for r in oos_p if r["outcome_group"] == "WIN_10PLUS")
        med_r = statistics.median([r["clean_rebound_pct"] for r in all_p]) if all_p else 0
        med_d = statistics.median([r["max_dd_5d_pct"] for r in all_p]) if all_p else 0
        print(
            f"HardGates + Skor>={thr} | ALL: N={len(all_p):<3} WIN={aw/len(all_p)*100 if all_p else 0:>5.1f}% (Med:+{med_r:.1f}%, DD:{med_d:.1f}%) | "
            f"IS(Jun-Sep): {iw}/{len(is_p)} ({iw/len(is_p)*100 if is_p else 0:>5.1f}%) | "
            f"OOS(Okt-Nov): {ow}/{len(oos_p)} ({ow/len(oos_p)*100 if oos_p else 0:>5.1f}%)"
        )

    # Also test strict rules without score blackbox
    print("\n=== UJIAN PERATURAN TERAS TELUS (TRANSPARENT HARD RULES) ===")
    rule_sets = [
        (
            "A: ATR>=4.0% + Room>=14% + DropPuncak<=-15% + Drop90d<=-22%",
            lambda r: (r["atr14_pct"] or 0) >= 4.0 and r["room_to_next_band_pct"] >= 14.0 and r["drop_from_peak_pct"] <= -15.0 and r.get("drop_90d_pct", 0) <= -22.0,
        ),
        (
            "B: A + (VolD>=1.5x ATAU 5mFlush<=-4%)",
            lambda r: (r["atr14_pct"] or 0) >= 4.0 and r["room_to_next_band_pct"] >= 14.0 and r["drop_from_peak_pct"] <= -15.0 and r.get("drop_90d_pct", 0) <= -22.0 and (r["vol_ratio_daily"] >= 1.5 or r["m5_flush_30m_pct"] <= -4.0),
        ),
        (
            "C: A + Cerun BB >= 0% + (5dJatuh<=-8%)",
            lambda r: (r["atr14_pct"] or 0) >= 4.0 and r["room_to_next_band_pct"] >= 14.0 and r["drop_from_peak_pct"] <= -15.0 and r.get("drop_90d_pct", 0) <= -22.0 and r["bb_slope_3bar_pct"] >= 0.0 and r["ret_5d_pre_pct"] <= -8.0,
        ),
        (
            "D: Lower BB Khas (ATR>=4% + Drop90d<=-25% + Room>=15% + MFI_D<=28)",
            lambda r: r["band_target"] == "Lower BB" and (r["atr14_pct"] or 0) >= 4.0 and r.get("drop_90d_pct", 0) <= -25.0 and r["room_to_next_band_pct"] >= 15.0 and (r["mfi14_daily"] or 50) <= 28.0,
        ),
        (
            "E: Mid BB Khas (ATR>=4% + DropPuncak<=-16% + Room>=16% + BB_Slope>=1% + VolD>=1.5x)",
            lambda r: r["band_target"] == "Mid BB" and (r["atr14_pct"] or 0) >= 4.0 and r["drop_from_peak_pct"] <= -16.0 and r["room_to_next_band_pct"] >= 16.0 and r["bb_slope_3bar_pct"] >= 1.0 and r["vol_ratio_daily"] >= 1.5,
        ),
        (
            "F: Hybrid Emas (ATR>=4.0% + Room>=14% + Drop90d<=-24% + [D atau E])",
            lambda r: (r["atr14_pct"] or 0) >= 4.0 and r["room_to_next_band_pct"] >= 14.0 and r.get("drop_90d_pct", 0) <= -24.0 and (
                (r["band_target"] == "Lower BB" and ((r["mfi14_daily"] or 50) <= 30.0 or r["vol_ratio_daily"] >= 1.8 or r.get("macd_turning_up")))
                or (r["band_target"] == "Mid BB" and r["drop_from_peak_pct"] <= -15.0 and (r["vol_ratio_daily"] >= 1.5 or r["m5_flush_30m_pct"] <= -4.5) and r["bb_slope_3bar_pct"] >= 0.5)
            ),
        ),
    ]
    for label, fn in rule_sets:
        all_p = [r for r in liquid if fn(r)]
        is_p = [r for r in in_s if fn(r)]
        oos_p = [r for r in out_s if fn(r)]
        aw = sum(1 for r in all_p if r["outcome_group"] == "WIN_10PLUS")
        iw = sum(1 for r in is_p if r["outcome_group"] == "WIN_10PLUS")
        ow = sum(1 for r in oos_p if r["outcome_group"] == "WIN_10PLUS")
        med_r = statistics.median([r["clean_rebound_pct"] for r in all_p]) if all_p else 0
        med_d = statistics.median([r["max_dd_5d_pct"] for r in all_p]) if all_p else 0
        print(
            f"{label}\n  -> ALL: {aw}/{len(all_p)} ({aw/len(all_p)*100 if all_p else 0:>5.1f}%) Med:+{med_r:.1f}% DD:{med_d:.1f}% | "
            f"IS: {iw}/{len(is_p)} ({iw/len(is_p)*100 if is_p else 0:>5.1f}%) | OOS: {ow}/{len(oos_p)} ({ow/len(oos_p)*100 if oos_p else 0:>5.1f}%)"
        )

    # Check how reference examples score!
    print("\n=== UJIAN KES RUJUKAN TERHADAP SKOR ===")
    for r in data:
        if r["ticker"] in ("CBHB", "PWRWELL", "MNHLDG", "SCGBHD", "DNEX") and r["touch_date"] >= "2026-10-10":
            print(
                f"{r['ticker']:<8} {r['touch_date']} {r['setup_type']:<16} | Reb:+{r['clean_rebound_pct']:>5.1f}% | "
                f"Skor:{score_setup(r)}/11 | ATR:{r['atr14_pct']}% Drop90:{r.get('drop_90d_pct')}% Room:{r['room_to_next_band_pct']}% "
                f"MFI:{r['mfi14_daily']} VolD:{r['vol_ratio_daily']}x 5mFlush:{r['m5_flush_30m_pct']}%"
            )


def main():
    with open("fresh_touch_dataset.json", encoding="utf-8") as f:
        data = json.load(f)
    inspect_active_universe(data)
    test_refined_scoring(data)


if __name__ == "__main__":
    main()
