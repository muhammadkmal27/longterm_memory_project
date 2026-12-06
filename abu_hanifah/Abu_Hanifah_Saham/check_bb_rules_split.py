"""Verify separate winning drivers for Lower BB vs Mid BB, plus 5m/Daily/Volume effects."""

import json
import statistics

with open("fresh_touch_dataset.json", encoding="utf-8") as f:
    data = json.load(f)

liquid = [r for r in data if r["turnover_20d_rm"] >= 100000 and r["entry_price"] >= 0.20]

for bt in ["Lower BB", "Mid BB"]:
    sub = [r for r in liquid if r["band_target"] == bt]
    base = sum(1 for r in sub if r["outcome_group"] == "WIN_10PLUS") / len(sub) * 100
    print(f"\n=== {bt} (N={len(sub)}, Baseline WIN>=10%: {base:.1f}%) ===")
    if bt == "Lower BB":
        checks = [
            ("ATR >= 3.8%", lambda r: (r["atr14_pct"] or 0) >= 3.8),
            ("ATR >= 4.2%", lambda r: (r["atr14_pct"] or 0) >= 4.2),
            ("Drop 90d <= -22%", lambda r: r.get("drop_90d_pct", 0) <= -22.0),
            ("Drop Puncak <= -15%", lambda r: r["drop_from_peak_pct"] <= -15.0),
            ("Ruang ke Mid BB >= 12%", lambda r: r["room_to_next_band_pct"] >= 12.0),
            ("Ruang ke Mid BB >= 15%", lambda r: r["room_to_next_band_pct"] >= 15.0),
            ("Cerun BB >= 0%", lambda r: r["bb_slope_3bar_pct"] >= 0.0),
            ("Cerun BB < -3% (Mengembang)", lambda r: r["bb_slope_3bar_pct"] < -3.0),
            ("Vol Harian >= 1.5x", lambda r: r["vol_ratio_daily"] >= 1.5),
            ("MFI Daily <= 30", lambda r: (r["mfi14_daily"] or 50) <= 30.0),
            ("RSI Daily <= 32", lambda r: (r["rsi14_daily"] or 50) <= 32.0),
            ("5m Vol Hijau 30m >= 70%", lambda r: r["m5_green_vol_30m"] >= 70.0),
            ("5m Flush 30m <= -3.5%", lambda r: r["m5_flush_30m_pct"] <= -3.5),
            ("KOMBO L1: ATR>=3.8% + Drop90<=-22% + Room>=14%", lambda r: (r["atr14_pct"] or 0) >= 3.8 and r.get("drop_90d_pct", 0) <= -22.0 and r["room_to_next_band_pct"] >= 14.0),
            ("KOMBO L2: L1 + (Slope>=-3% ATAU VolD>=1.5x)", lambda r: (r["atr14_pct"] or 0) >= 3.8 and r.get("drop_90d_pct", 0) <= -22.0 and r["room_to_next_band_pct"] >= 14.0 and (r["bb_slope_3bar_pct"] >= -3.0 or r["vol_ratio_daily"] >= 1.5)),
            ("KOMBO L3: L1 + VolD>=1.5x + (5mHijau>=60% atau MFI<=30)", lambda r: (r["atr14_pct"] or 0) >= 3.8 and r.get("drop_90d_pct", 0) <= -22.0 and r["room_to_next_band_pct"] >= 14.0 and r["vol_ratio_daily"] >= 1.5 and (r["m5_green_vol_30m"] >= 60.0 or (r["mfi14_daily"] or 50) <= 30.0)),
        ]
    else:
        checks = [
            ("ATR >= 3.8%", lambda r: (r["atr14_pct"] or 0) >= 3.8),
            ("ATR >= 4.2%", lambda r: (r["atr14_pct"] or 0) >= 4.2),
            ("Drop Puncak <= -14%", lambda r: r["drop_from_peak_pct"] <= -14.0),
            ("Drop 90d <= -20%", lambda r: r.get("drop_90d_pct", 0) <= -20.0),
            ("Ruang ke Upper BB >= 15%", lambda r: r["room_to_next_band_pct"] >= 15.0),
            ("Cerun Mid BB >= +1.0%", lambda r: r["bb_slope_3bar_pct"] >= 1.0),
            ("Cerun Mid BB >= +2.0%", lambda r: r["bb_slope_3bar_pct"] >= 2.0),
            ("Cerun Mid BB < 0% (Bearish)", lambda r: r["bb_slope_3bar_pct"] < 0.0),
            ("Vol Harian >= 1.5x", lambda r: r["vol_ratio_daily"] >= 1.5),
            ("CMF Daily >= 0", lambda r: (r["cmf20_daily"] or -1) >= 0.0),
            ("5m Flush 30m <= -3.5%", lambda r: r["m5_flush_30m_pct"] <= -3.5),
            ("KOMBO M1: ATR>=3.8% + DropPk<=-14% + Room>=15% + Slope>=+1%", lambda r: (r["atr14_pct"] or 0) >= 3.8 and r["drop_from_peak_pct"] <= -14.0 and r["room_to_next_band_pct"] >= 15.0 and r["bb_slope_3bar_pct"] >= 1.0),
            ("KOMBO M2: M1 + Drop90<=-20%", lambda r: (r["atr14_pct"] or 0) >= 3.8 and r["drop_from_peak_pct"] <= -14.0 and r["room_to_next_band_pct"] >= 15.0 and r["bb_slope_3bar_pct"] >= 1.0 and r.get("drop_90d_pct", 0) <= -20.0),
            ("KOMBO M3: M2 + (VolD>=1.5x atau 5mFlush<=-4%)", lambda r: (r["atr14_pct"] or 0) >= 3.8 and r["drop_from_peak_pct"] <= -14.0 and r["room_to_next_band_pct"] >= 15.0 and r["bb_slope_3bar_pct"] >= 1.0 and r.get("drop_90d_pct", 0) <= -20.0 and (r["vol_ratio_daily"] >= 1.5 or r["m5_flush_30m_pct"] <= -4.0)),
        ]
    for name, fn in checks:
        rows = [r for r in sub if fn(r)]
        if not rows:
            continue
        w = sum(1 for r in rows if r["outcome_group"] == "WIN_10PLUS")
        n4 = sum(1 for r in rows if r["outcome_group"] in ("WIN_10PLUS", "NEAR_4_TO_9"))
        med = statistics.median([r["clean_rebound_pct"] for r in rows])
        dd = statistics.median([r["max_dd_5d_pct"] for r in rows])
        print(f"  {name:<55} | N={len(rows):<3} | WIN>=10%: {w/len(rows)*100:>5.1f}% | >=4%: {n4/len(rows)*100:>5.1f}% | MedReb:+{med:>5.1f}% | DD5d:{dd:>5.1f}%")
