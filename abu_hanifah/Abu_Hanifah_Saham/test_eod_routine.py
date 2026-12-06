"""Unit tests for EOD closure routine, recent QR detection, and Fund status diff tracker."""

from datetime import date
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from close_session_eod import (
    compute_fund_status_diff,
    format_eod_diff_summary,
    is_recent_qr_date,
    load_fund_snapshot,
    run_eod_closure,
    save_fund_snapshot,
)
from klse_fundamentals import fetch_klse_fundamentals


SAMPLE_HTML_QR = """
<html><body>
<table>
  <tr><td>Market Cap</td><td>1,916.5M</td></tr>
  <tr><td>Average Volume (3M)</td><td>4,500,000</td></tr>
  <tr><td>ROE</td><td>25.47</td></tr>
</table>
<table>
  <tr><th>EPS</th><th>DPS</th><th>NTA</th><th>Revenue</th><th>P/L</th><th>Quarter</th><th>Q Date</th><th>FY</th><th>Announced</th><th>ROE</th><th>QoQ%</th><th>YoY%</th><th>R</th></tr>
  <tr><td>5.78</td><td>0</td><td>0.62</td><td>514.6m</td><td>38.7m</td><td>1</td><td>2026-09-30</td><td>30 Jun, 2027</td><td>2026-11-30</td><td>9.3%</td><td>61.2%</td><td>79.2%</td><td></td></tr>
</table>
</body></html>
"""


class TestEodRoutine(unittest.TestCase):
    """Verify QR announcement parsing, EOD status diff detection, snapshot persistence, and EOD runner."""

    @patch("klse_fundamentals.requests.get")
    def test_fetch_klse_fundamentals_parses_latest_qr_date(self, mock_get):
        resp = MagicMock()
        resp.text = SAMPLE_HTML_QR
        mock_get.return_value = resp
        res = fetch_klse_fundamentals("0245")
        self.assertEqual(res["latest_qr_date"], "2026-11-30")

    def test_is_recent_qr_date_boundaries(self):
        ref = date(2026, 12, 1)
        self.assertTrue(is_recent_qr_date("2026-12-01", ref))
        self.assertTrue(is_recent_qr_date("2026-11-28", ref))
        self.assertFalse(is_recent_qr_date("2026-11-27", ref))
        self.assertFalse(is_recent_qr_date("", ref))
        self.assertFalse(is_recent_qr_date("invalid", ref))

    def test_compute_diff_detects_upgrades_downgrades_and_recent_qr(self):
        prev_snap = {
            "5292": {"symbol": "UWC", "label": "Tidak", "latest_qr_date": "2026-09-30"},
            "0215": {"symbol": "SLVEST", "label": "Ya", "latest_qr_date": "2026-11-17"},
            "0151": {"symbol": "KGB", "label": "Ya", "latest_qr_date": "2026-11-24"},
        }
        verdicts = {
            "0225": {"symbol": "SCGBHD", "label": "Ya", "is_benchmark": True, "latest_qr_date": "2026-11-26"},
            "5292": {"symbol": "UWC", "label": "Ya", "rate10_1y": 85.7, "rate10": 52.2, "latest_qr_date": "2026-11-30", "summary": "Ya"},
            "0215": {"symbol": "SLVEST", "label": "Tidak", "rate10_1y": 42.9, "rate10": 61.1, "latest_qr_date": "2026-11-17", "summary": "Tidak (1Y BB 42.9%)"},
            "0151": {"symbol": "KGB", "label": "Ya", "rate10_1y": 55.0, "rate10": 50.0, "latest_qr_date": "2026-11-24", "summary": "Ya"},
            "0375": {"symbol": "THMY", "label": "Ya", "rate10_1y": 50.0, "rate10": 50.0, "latest_qr_date": "2026-11-19", "summary": "Ya"},
        }
        diff = compute_fund_status_diff(prev_snap, verdicts, ref_date=date(2026, 12, 1))
        self.assertEqual((diff["total_yes"], diff["total_no"]), (3, 1))
        self.assertEqual([u["code"] for u in diff["upgrades"]], ["5292"])
        self.assertEqual([d["code"] for d in diff["downgrades"]], ["0215"])
        self.assertEqual([n["code"] for n in diff["new_counters"]], ["0375"])
        self.assertEqual([q["code"] for q in diff["recent_qrs"]], ["5292"])

        txt = format_eod_diff_summary(diff)
        self.assertIn("NAIK TARAF", txt)
        self.assertIn("UWC", txt)
        self.assertIn("TURUN TARAF", txt)
        self.assertIn("SLVEST", txt)
        self.assertIn("QR BARU", txt)

    def test_snapshot_roundtrip_and_fund_only_runner(self):
        verdicts = {
            "0225": {"symbol": "SCGBHD", "label": "Ya", "is_benchmark": True, "latest_qr_date": "2026-11-26"},
            "5286": {"symbol": "MI", "label": "Ya", "rate10_1y": 60.0, "rate10": 60.0, "latest_qr_date": "2026-10-29", "roe_val": 15.4, "summary": "Ya"},
        }
        with tempfile.TemporaryDirectory() as td:
            sp = Path(td) / "snap.json"
            save_fund_snapshot(verdicts, sp, now_str="2026-12-01 17:05:00")
            loaded = load_fund_snapshot(sp)
            self.assertNotIn("0225", loaded)
            self.assertEqual(loaded["5286"]["label"], "Ya")

            with patch("fund_manager_study.generate_all_fund_reports", return_value={"verdicts": verdicts, "rows": 1, "yes_rows": 1}):
                res = run_eod_closure(fund_only=True, snapshot_path=sp)
            self.assertIn("semakan harian pilihan fund managers", res["summary"].lower())
            saved_raw = json.loads(sp.read_text(encoding="utf-8"))
            self.assertIn("5286", saved_raw["items"])


if __name__ == "__main__":
    unittest.main()
