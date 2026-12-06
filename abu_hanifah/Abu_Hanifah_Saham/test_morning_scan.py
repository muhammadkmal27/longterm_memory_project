"""Unit tests for morning scan exclusion rules and summary formatting."""

import importlib
import sys
import types
import unittest
from unittest.mock import patch

from main import DEFAULT_TARGETS
from morning_scan_helper import (
    REJECTED_AND_LEGACY_EXCLUDED,
    build_excluded_codes,
    format_morning_scan_summary,
)


class TestMorningScan(unittest.TestCase):
    """Verify dynamic exclusion list and morning briefing formatting."""

    def test_build_excluded_codes_includes_targets_and_dropped_mcement(self):
        excluded = build_excluded_codes(DEFAULT_TARGETS)
        for target in DEFAULT_TARGETS:
            self.assertIn(target["code"], excluded)
        self.assertIn("3794", excluded)  # Dropped non-fresh MCEMENT
        self.assertTrue(REJECTED_AND_LEGACY_EXCLUDED.issubset(excluded))

    def test_build_excluded_codes_handles_empty_and_extra_inputs(self):
        excluded = build_excluded_codes(None, extra=["9999", ""])
        self.assertIn("9999", excluded)
        self.assertNotIn("", excluded)

    def test_scan_rolling_pure_bb_excluded_codes_syncs_with_default_targets(self):
        stub_shariah = types.ModuleType("parse_all_shariah")
        stub_shariah.parsed_stocks = []
        with patch.dict(sys.modules, {"parse_all_shariah": stub_shariah}):
            sys.modules.pop("scan_rolling_pure_bb", None)
            mod = importlib.import_module("scan_rolling_pure_bb")
            for target in DEFAULT_TARGETS:
                self.assertIn(target["code"], mod.EXCLUDED_CODES)
            self.assertIn("3794", mod.EXCLUDED_CODES)
            sys.modules.pop("scan_rolling_pure_bb", None)

    def test_format_morning_scan_summary_empty_message(self):
        msg = format_morning_scan_summary([])
        self.assertIn("Tiada kaunter berpotensi baharu", msg)

    def test_format_morning_scan_summary_with_results(self):
        sample = [{
            "code": "9369",
            "ticker": "TGL",
            "setup_type": "Lower BB Weekly",
            "price": 0.800,
            "target_line": 0.783,
            "dist_pct": 0.89,
            "status_jarak": "🟢 Dah Dekat",
            "fund_summary": "Ya (BB 65%)",
        }]
        msg = format_morning_scan_summary(sample)
        self.assertIn("9369", msg)
        self.assertIn("TGL", msg)
        self.assertIn("RM0.800", msg)
        self.assertIn("RM0.783", msg)
        self.assertIn("+0.89%", msg)
        self.assertIn("Dah Dekat", msg)
        self.assertIn("PILIHAN FUND MGR", msg)
        self.assertIn("Ya (BB 65%)", msg)

    def test_auto_add_selects_and_upserts_new_candidates_idempotently(self):
        import datetime as dtmod
        import tempfile
        from pathlib import Path
        from watchlist_auto_add import append_targets_to_py, select_new_watchlist_candidates, upsert_candidates_into_watchlist_md

        closes = [2.40 + (0.40 if (i % 6) < 3 else 0.0) for i in range(260)]
        fake_d1 = {
            "t": [1750000000 + i * 86400 for i in range(len(closes))],
            "o": closes,
            "h": [x + 0.05 for x in closes],
            "l": [x - 0.02 for x in closes],
            "c": closes,
            "v": [500000] * len(closes),
        }
        # Set current week strictly above Lower BB (~2.18) while remaining untouched over last 15 weeks
        for idx in range(len(closes) - 5, len(closes)):
            fake_d1["l"][idx] = 2.30
            fake_d1["c"][idx] = 2.32
            fake_d1["o"][idx] = 2.31

        scan_rows = [
            {
                "code": "9991", "ticker": "NEWCO", "sector": "Software &amp; Services\n Technology",
                "setup_type": "Lower BB Weekly", "drop_pct": -35.0, "dist_pct": 5.0,
                "fund_choice": "Tidak", "fund_badge": "❌ **Tidak** *(Kecil RM80M)*",
            },
            {
                "code": "4197", "ticker": "SIME", "sector": "Consumer",
                "setup_type": "Lower BB Weekly", "drop_pct": -35.0, "dist_pct": 5.0,
                "fund_choice": "Tidak", "fund_badge": "❌ **Tidak**",
            },
        ]
        selected = select_new_watchlist_candidates(scan_rows, existing_keys={("4197", "Lower BB Weekly")}, d1_fetcher=lambda c: fake_d1)
        self.assertEqual([s["code"] for s in selected], ["9991"])
        self.assertEqual(selected[0]["sector"], "Software & Services")

        with tempfile.TemporaryDirectory() as td:
            py_f = Path(td) / "targets.py"
            py_f.write_text('LULUS_KAJIAN_KEYS = {\n    ("4197", "Mid BB Monthly"),\n}\n\nDEFAULT_TARGETS = [\n    {"symbol": "SIME", "code": "4197", "target_low": 1.9, "target_high": 2.0, "level": "Mid BB Monthly", "line_val": 2.0, "drop_pct": "-24%", "sasaran": "Sasaran 1"},\n]\n', encoding="utf-8")
            self.assertEqual(append_targets_to_py(selected, targets_path=py_f, tag_label="02/12/2026"), 1)
            self.assertEqual(append_targets_to_py(selected, targets_path=py_f, tag_label="02/12/2026"), 0)

            wl_f = Path(td) / "wl.md"
            wl_f.write_text(
                "* **Tarikh Pemantauan**: 2026-12-01 *(Pasca)*\n"
                "## 🟢 Kaunter Dipantau (Zon Sasaran Belian — 1 Sasaran Fresh Touch Aktif | 1 Dah Dekat)\n"
                "> - Kolum **Kriteria Kajian Abu Hanifah** menilai potensi keupayaan kaunter untuk membuat **rebound `≥ 10%`** (**1 Lulus / 0 Tak Lulus**).\n"
                "> - Kolum **Pilihan Fund Managers** menilai (**0 Ya / 1 Tidak**).\n"
                "| Kod | Nama Kaunter | Sektor / Pasaran | Sasaran | Aras Bollinger Band Khusus | Paras Garisan Sebenar *(Exact Touch)* | Harga Semasa | Jarak Sasaran | Status Pantauan | Kriteria Kajian Abu Hanifah | Pilihan Fund Managers |\n"
                "|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---|:---|\n"
                "| `4197` | **SIME** | Consumer | Sasaran 1 | **Mid BB Monthly** | **RM2.014** | RM2.040 | 🟢 **Dah Dekat** (+1.3%) | 🟡 Menghampiri | ✅ **Lulus** | ❌ **Tidak** |\n",
                encoding="utf-8",
            )
            added = upsert_candidates_into_watchlist_md(selected, md_path=wl_f, now_dt=dtmod.datetime(2026, 12, 2, 8, 42))
            self.assertEqual(added, 1)
            self.assertEqual(upsert_candidates_into_watchlist_md(selected, md_path=wl_f, now_dt=dtmod.datetime(2026, 12, 2, 8, 42)), 0)
            txt = wl_f.read_text(encoding="utf-8")
            self.assertIn("2 Sasaran Fresh Touch Aktif", txt)
            self.assertIn("NEWCO", txt)
            self.assertIn("Baru Ditambah (02/12)", txt)


if __name__ == "__main__":
    unittest.main()
