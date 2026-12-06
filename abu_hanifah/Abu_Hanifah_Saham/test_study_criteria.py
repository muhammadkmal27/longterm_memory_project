"""Unit tests for study indicators and Kajian Abu Hanifah >=10% filtering criteria."""

import unittest
from study_indicators import calc_atr_pct, calc_cmf, calc_mfi, calc_rsi, compute_rolling_bb_bars
from sync_bb_lines import bb_at_price, compute_target_zone, read_triggered_today_from_watchlist, solve_exact_touch_price
from report_data import _compute_pre_rebound_window, detect_qr_season
from generate_report import REPORT_DOCX, REPORT_MD, summarize_stats


def check_abu_hanifah_criteria(band: str, turnover_rm: float, atr_pct: float, room_pct: float, drop90_pct: float, drop_tf_pct: float, slope3_pct: float) -> bool:
    """Evaluate Pre-Touch Abu Hanifah empirical criteria for >=10% rebound potential."""
    if turnover_rm < 100000 or atr_pct < 3.8 or room_pct < 14.0:
        return False
    if drop90_pct > -22.0 and drop_tf_pct > -18.0:
        return False
    if band == "Mid BB":
        return slope3_pct >= 1.0 and drop_tf_pct <= -14.0
    return slope3_pct >= -3.0


class TestStudyCriteria(unittest.TestCase):
    def test_pwrwell_style_passes(self):
        self.assertTrue(check_abu_hanifah_criteria(
            band="Lower BB", turnover_rm=3_900_000, atr_pct=8.07,
            room_pct=36.29, drop90_pct=-40.4, drop_tf_pct=-35.0, slope3_pct=2.67
        ))

    def test_slow_or_illiquid_stock_fails(self):
        # Slow stock like PPB (ATR 1.71%)
        self.assertFalse(check_abu_hanifah_criteria(
            band="Lower BB", turnover_rm=1_500_000, atr_pct=1.71,
            room_pct=26.5, drop90_pct=-20.5, drop_tf_pct=-19.0, slope3_pct=-7.84
        ))
        # Illiquid stock like QUALITY (Turnover RM2.9k)
        self.assertFalse(check_abu_hanifah_criteria(
            band="Lower BB", turnover_rm=2_949, atr_pct=3.14,
            room_pct=32.0, drop90_pct=-42.5, drop_tf_pct=-20.9, slope3_pct=-8.38
        ))

    def test_steep_downward_band_rejected(self):
        # Mid BB falling sharply (like SFPTECH -11.93%)
        self.assertFalse(check_abu_hanifah_criteria(
            band="Mid BB", turnover_rm=810_130, atr_pct=8.19,
            room_pct=71.1, drop90_pct=-46.7, drop_tf_pct=-46.7, slope3_pct=-11.93
        ))
        # Lower BB expanding steeply down (like MCEMENT -6.94%)
        self.assertFalse(check_abu_hanifah_criteria(
            band="Lower BB", turnover_rm=5_287_351, atr_pct=3.95,
            room_pct=24.4, drop90_pct=-32.3, drop_tf_pct=-19.3, slope3_pct=-6.94
        ))

    def test_indicators_valid_bounds(self):
        closes = [1.0 + i * 0.02 for i in range(25)]
        highs = [c + 0.01 for c in closes]
        lows = [c - 0.03 for c in closes]
        vols = [100000] * 25
        rsi = calc_rsi(closes, 14)
        mfi = calc_mfi(highs, lows, closes, vols, 14)
        cmf = calc_cmf(highs, lows, closes, vols, 20)
        atr = calc_atr_pct(highs, lows, closes, 14)
        self.assertGreater(rsi, 70.0)
        self.assertGreater(mfi, 70.0)
        self.assertGreater(cmf, 0.4)
        self.assertGreater(atr, 0.0)

    def test_rolling_bb_computation(self):
        candles = {
            i: {"start_ts": i, "end_ts": i, "open": 1.0, "high": 1.05, "low": 0.95, "close": 1.0 + (i % 3) * 0.01, "vol": 1000}
            for i in range(25)
        }
        bars = compute_rolling_bb_bars(candles, period=20)
        self.assertEqual(len(bars), 6)
        self.assertLess(bars[-1]["lower_bb"], bars[-1]["mid_bb"])
        self.assertGreater(bars[-1]["upper_bb"], bars[-1]["mid_bb"])

    def test_exact_bb_touch_solver_self_consistent(self):
        prev_c = [1.0 + i * 0.05 for i in range(19)]
        exact_mid = solve_exact_touch_price(prev_c, "Mid BB")
        mid_at_p, _, _ = bb_at_price(prev_c, exact_mid)
        self.assertAlmostEqual(exact_mid, mid_at_p, places=4)

        exact_low = solve_exact_touch_price(prev_c, "Lower BB")
        _, low_at_p, _ = bb_at_price(prev_c, exact_low)
        self.assertAlmostEqual(exact_low, low_at_p, places=2)

        t_low, t_high, lval = compute_target_zone(exact_low)
        self.assertLess(t_low, lval)
        self.assertGreaterEqual(t_high, lval)

        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        import sync_bb_lines

        sample_wl = (
            "## 🔔 Rekod Isyarat Belian (Alerts Triggered Hari Ini)\n"
            "- 🚨 **[2026-11-26 14:40]** `MNHLDG` (`0245`) — **Mid BB Monthly**\n"
            "- 🚨 **[2026-11-26 14:40]** `PWRWELL` (`0217`) — **Mid BB Monthly**\n"
        )
        with tempfile.TemporaryDirectory() as td:
            fake_wl = Path(td) / "watchlist_harian.md"
            fake_wl.write_text(sample_wl, encoding="utf-8")
            with patch.object(sync_bb_lines, "WATCHLIST_FILE", fake_wl):
                trig = read_triggered_today_from_watchlist()
        self.assertIn(("0245", "Mid BB Monthly"), trig)
        self.assertIn(("0217", "Mid BB Monthly"), trig)

    def test_report_stats_and_no_internal_kajian_leak(self):
        self.assertIn("Q3", detect_qr_season("2026-11-26"))
        self.assertEqual("Luar Musim QR", detect_qr_season("2026-10-15"))
        sample = [
            {"status": "Berjaya Rebound (>=10%)", "day_bm": "Selasa", "qr_season": "Ya", "t2_t3_context": "Normal", "rebound_pct": 11.8, "drawdown_pct": -1.0},
            {"status": "Baru Sentuh (Pantau Lanjutan)", "day_bm": "Khamis", "qr_season": "Ya", "t2_t3_context": "Aktif", "rebound_pct": 5.0, "drawdown_pct": -1.0},
            {"status": "Gagal / Tembus Garisan", "day_bm": "Khamis", "qr_season": "Ya", "t2_t3_context": "Aktif", "rebound_pct": 2.0, "drawdown_pct": -10.0},
        ]
        st = summarize_stats(sample)
        self.assertEqual(st["win"] + st["partial"] + st["fail"] + st["pending"], st["total"])
        if REPORT_MD.exists():
            txt = REPORT_MD.read_text(encoding="utf-8")
            self.assertNotIn("Kajian Abu Hanifah", txt)
            self.assertTrue(REPORT_DOCX.exists())

    def test_low_before_rebound_ignores_post_peak_drop(self):
        # Simulated 1m bars: 14:37 touch falling bar (O:1.05 H:1.05 L:0.99 C:0.99),
        # 14:38 dip 0.98 (-2%), 14:40 next 5m block peaks at 1.12 (+12%), 14:45 later drops 0.80 (-20%)
        import datetime as dtmod
        b0 = int(dtmod.datetime(2026, 11, 24, 14, 37).timestamp())
        d1m = {
            "t": [b0, b0 + 60, b0 + 180, b0 + 480],
            "o": [1.05, 0.99, 0.98, 0.95],
            "h": [1.05, 1.00, 1.12, 0.95],
            "l": [0.99, 0.98, 0.99, 0.80],
            "c": [0.99, 0.98, 1.11, 0.82],
        }
        dt = dtmod.datetime(2026, 11, 24, 14, 37)
        max_h, low_pre, low_all, _, exact_hm = _compute_pre_rebound_window(d1m, dt, 1.00, is_done=False)
        self.assertEqual(exact_hm, "14:37")
        self.assertEqual(max_h, 1.12)    # Ignores falling bar's pre-touch High 1.05!
        self.assertEqual(low_pre, 0.98)   # Low BEFORE rebound, NOT 0.80 after rebound!
        self.assertEqual(low_all, 0.80)

    def test_done_watchlist_sync_includes_kajian_column_and_isolation(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        import report_data
        from done_watchlist_sync import format_done_watchlist_markdown, resolve_kajian_status

        self.assertIn("Lulus", resolve_kajian_status("0217", "Lower BB Weekly"))
        self.assertIn("Lulus", resolve_kajian_status("0225", "Mid BB Monthly"))
        self.assertIn("Lulus", resolve_kajian_status("0223", "Mid BB Weekly"))
        self.assertIn("Tak Lulus", resolve_kajian_status("0251", "Mid BB Monthly"))
        self.assertIn("Tak Lulus", resolve_kajian_status("6742", "Lower BB Weekly"))

        sample_rows = [
            {
                "date": "2026-11-23", "day_bm": "Isnin", "time": "09:00", "code": "0217",
                "ticker": "PWRWELL", "level": "Lower BB Weekly", "entry_price": 0.750,
                "max_high": 0.850, "rebound_pct": 13.33, "drawdown_pct": -0.67,
                "status": "Berjaya Rebound (>=10%)",
            },
            {
                "date": "2026-11-26", "day_bm": "Khamis", "time": "15:05", "code": "0251",
                "ticker": "SFPTECH", "level": "Mid BB Monthly", "entry_price": 0.199,
                "max_high": 0.205, "rebound_pct": 3.02, "drawdown_pct": -4.52,
                "status": "Gagal / Rebound Lemah (<4%)",
            },
        ]
        md = format_done_watchlist_markdown(sample_rows)
        self.assertIn("Kriteria Kajian Abu Hanifah", md)
        self.assertIn("Lulus Kajian Abu Hanifah", md)
        self.assertIn("Tak Lulus Kajian Abu Hanifah", md)

        with tempfile.TemporaryDirectory() as td:
            fake_done = Path(td) / "done_watchlist.md"
            fake_done.write_text(md, encoding="utf-8")
            with patch.object(report_data, "DONE_FILE", fake_done):
                parsed = report_data.parse_done_watchlist_records()
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["ticker"], "PWRWELL")

    def test_apply_updates_to_watchlist_md_updates_prices_and_sorts(self):
        import datetime as dtmod
        import tempfile
        from pathlib import Path
        from sync_bb_lines import apply_updates_to_watchlist_md

        sample_wl = (
            "* **Tarikh Pemantauan**: 2026-11-30 *(Sesi Pagi Isnin)*\n"
            "## 🟢 Kaunter Dipantau (Zon Sasaran Belian — 2 Sasaran Fresh Touch Aktif | 1 Dah Dekat)\n"
            "| Kod | Nama Kaunter | Sektor / Pasaran | Sasaran | Aras Bollinger Band Khusus | Paras Garisan Sebenar *(Exact Touch)* | Harga Semasa | Jarak Sasaran | Status Pantauan | Kriteria Kajian Abu Hanifah | Pilihan Fund Managers |\n"
            "|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---|:---|\n"
            "| `5126` | **SOP** | Plantation | Sasaran 1 | **Lower BB Weekly** | **RM4.663** *(Kini: 4.714)* | RM4.890 | 🟢 **Dah Dekat** (+4.9%) | 🟡 Menghampiri | ✅ **Lulus** | ❌ **Tidak** |\n"
            "| `3867` | **MPI** | Semis | Sasaran 1 | **Mid BB Monthly** | **RM32.733** *(Kini: 32.885)* | RM35.780 | 🟡 **Masih Jauh** (+9.3%) | Baru Ditambah (30/11) | ✅ **Lulus** | ❌ **Tidak** |\n"
            "## 🏆 Rekod Kejayaan Terkini\n"
            "| *(Belum ada sentuhan baharu hari ini 30/11)* | - |\n"
        )
        results = [
            {"code": "5126", "level": "Lower BB Weekly", "new_line": 4.663, "bb_close": 4.681, "curr_close": 4.740, "skipped": False},
            {"code": "3867", "level": "Mid BB Monthly", "new_line": 33.652, "bb_close": 33.766, "curr_close": 35.940, "skipped": False},
        ]
        with tempfile.TemporaryDirectory() as td:
            wl = Path(td) / "watchlist_harian.md"
            wl.write_text(sample_wl, encoding="utf-8")
            updated = apply_updates_to_watchlist_md(results, md_path=wl, now_dt=dtmod.datetime(2026, 12, 1, 17, 25))
            txt = wl.read_text(encoding="utf-8")
        self.assertEqual(updated, 2)
        self.assertIn("2026-12-01", txt)
        self.assertIn("2 Dah Dekat", txt)
        self.assertIn("**RM33.652** *(Kini: 33.766)* | RM35.940 | 🟢 **Dah Dekat** (+6.8%) | 🟡 Menghampiri", txt)
        self.assertIn("hari ini 01/12", txt)


if __name__ == "__main__":
    unittest.main()
