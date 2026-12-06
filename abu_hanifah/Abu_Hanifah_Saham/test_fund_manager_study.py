"""Unit tests for Fund Manager ('Pilihan Fund Managers') study & watchlist updater."""

from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from generate_history_report import build_history_markdown
from fund_manager_study import (
    backtest_bb_rebounds,
    evaluate_fund_manager_choice,
    fetch_klse_fundamentals,
    parse_num_unit,
    update_watchlist_fund_column,
)


SAMPLE_KLSE_HTML = """
<html><body>
<table>
  <tr><td>Market Cap</td><td>2,632.5M</td></tr>
  <tr><td>Average Volume (3M)</td><td>8,207,900</td></tr>
  <tr><td>ROE</td><td>17.65</td></tr>
</table>
<table>
  <tr><th>Announced</th><th>Date Change</th><th>Type</th><th>Shares</th><th>Name</th></tr>
  <tr><td>30 Nov 2026</td><td>25 Nov 2026</td><td>Acquired</td><td>120,000</td><td>EMPLOYEES PROVIDENT FUND BOARD</td></tr>
  <tr><td>25 Nov 2026</td><td>20 Nov 2026</td><td>Disposed</td><td>500,000</td><td>PRIVATE DIRECTOR SDN BHD</td></tr>
</table>
<table>
  <tr><th>EPS</th><th>DPS</th><th>NTA</th><th>Revenue</th><th>P/L</th><th>Quarter</th><th>Q Date</th><th>FY</th><th>Announced</th><th>ROE</th><th>QoQ%</th><th>YoY%</th><th>R</th></tr>
  <tr><td>4.5</td><td>0</td><td>0.69</td><td>706.4m</td><td>45.2m</td><td>3</td><td>2026-09-30</td><td>2026</td><td>2026-11-26</td><td>6.5%</td><td>11%</td><td>26%</td><td></td></tr>
  <tr><td>3.9</td><td>1.2</td><td>0.66</td><td>527.6m</td><td>40.6m</td><td>2</td><td>2026-06-30</td><td>2026</td><td>2026-08-26</td><td>6.0%</td><td>22%</td><td>28%</td><td></td></tr>
  <tr><td>3.3</td><td>0</td><td>0.69</td><td>432.7m</td><td>33.2m</td><td>1</td><td>2026-03-31</td><td>2026</td><td>2026-05-26</td><td>4.8%</td><td>9%</td><td>21%</td><td></td></tr>
</table>
</body></html>
"""


class TestFundManagerStudy(unittest.TestCase):
    """Verify institutional HTML parser, BB rebound backtest, classification rules, and watchlist column update."""

    def test_parse_num_unit_handles_suffixes_and_invalid(self):
        self.assertEqual(parse_num_unit("2,632.5M"), 2_632_500_000.0)
        self.assertEqual(parse_num_unit("13.7B"), 13_700_000_000.0)
        self.assertEqual(parse_num_unit("450k"), 450_000.0)
        self.assertEqual(parse_num_unit("-"), 0.0)

    @patch("klse_fundamentals.requests.get")
    def test_fetch_klse_fundamentals_extracts_funds_and_qr(self, mock_get):
        resp = MagicMock()
        resp.text = SAMPLE_KLSE_HTML
        mock_get.return_value = resp
        res = fetch_klse_fundamentals("0225")
        self.assertEqual(res["mcap_m"], 2632.5)
        self.assertEqual(res["avg_vol"], 8207900)
        self.assertEqual(res["roe_val"], 17.65)
        self.assertEqual(res["funds"], ["EMPLOYEES PROVIDENT FUND BOARD"])
        self.assertEqual(res["q_pl_m"], [45.2, 40.6, 33.2])

    def test_evaluate_fund_manager_choice_criteria_boundaries(self):
        # 1) Institutional + healthy QR + >=50% BB rebound (2024 & 1Y) -> Ya
        ya_fund = evaluate_fund_manager_choice(
            {"mcap_m": 2632.5, "avg_vol": 8_000_000, "roe_val": 17.6, "funds": ["EPF"], "q_pl_m": [45.2, 40.6, 33.2, 30.0]},
            {"waves": 10, "reb10": 7, "rate10": 70.0, "waves_1y": 5, "reb10_1y": 4, "rate10_1y": 80.0, "last_px": 2.05},
        )
        self.assertTrue(ya_fund["is_fund_choice"])
        self.assertEqual(ya_fund["label"], "Ya")

        # 2) Mid/Large-cap liquid growth without Sec138 >=5% filing -> Ya
        ya_midcap = evaluate_fund_manager_choice(
            {"mcap_m": 1875.0, "avg_vol": 4_000_000, "roe_val": 25.0, "funds": [], "q_pl_m": [38.7, 24.0, 21.0, 19.0]},
            {"waves": 10, "reb10": 7, "rate10": 70.0, "waves_1y": 6, "reb10_1y": 4, "rate10_1y": 66.7, "last_px": 2.70},
        )
        self.assertTrue(ya_midcap["is_fund_choice"])

        # 2b) Passes 2024-26 overall BUT weak in last 1Y (like ELRIDGE 0/1 or RANHILL 1/3) -> Tidak
        no_1y = evaluate_fund_manager_choice(
            {"mcap_m": 3099.0, "avg_vol": 500_000, "roe_val": 18.3, "funds": ["PRUDENTIAL"], "q_pl_m": [30.1, 70.1, 20.0, 15.0]},
            {"waves": 15, "reb10": 9, "rate10": 60.0, "waves_1y": 3, "reb10_1y": 1, "rate10_1y": 33.3, "last_px": 2.39},
        )
        self.assertFalse(no_1y["is_fund_choice"])

        # 3) Fund holder present BUT negative ROE / losses -> Tidak
        no_loss = evaluate_fund_manager_choice(
            {"mcap_m": 477.2, "avg_vol": 2_900_000, "roe_val": -26.8, "funds": ["KWAP"], "q_pl_m": [-11.8, -25.6, -5.0, 1.0]},
            {"waves": 10, "reb10": 6, "rate10": 60.0, "waves_1y": 4, "reb10_1y": 3, "rate10_1y": 75.0, "last_px": 0.38},
        )
        self.assertFalse(no_loss["is_fund_choice"])
        self.assertEqual(no_loss["label"], "Tidak")

        # 4) Blue chip with EPF BUT BB rebound < 50% -> Tidak
        no_bb = evaluate_fund_manager_choice(
            {"mcap_m": 13700.0, "avg_vol": 16_000_000, "roe_val": 9.26, "funds": ["EPF"], "q_pl_m": [416.0, 322.0, 250.0, 200.0]},
            {"waves": 23, "reb10": 9, "rate10": 39.1, "waves_1y": 5, "reb10_1y": 2, "rate10_1y": 40.0, "last_px": 2.05},
        )
        self.assertFalse(no_bb["is_fund_choice"])

        # 5) Tiny illiquid stock despite high BB rebound -> Tidak
        no_cap = evaluate_fund_manager_choice(
            {"mcap_m": 51.1, "avg_vol": 100_000, "roe_val": 5.0, "funds": [], "q_pl_m": [1.0, 1.0, 1.0, 1.0]},
            {"waves": 20, "reb10": 13, "rate10": 65.0, "waves_1y": 8, "reb10_1y": 6, "rate10_1y": 75.0, "last_px": 0.44},
        )
        self.assertFalse(no_cap["is_fund_choice"])

    def test_backtest_bb_rebounds_empty_and_synthetic_series(self):
        empty_res = backtest_bb_rebounds("9999", d1_data={})
        self.assertEqual(empty_res["waves"], 0)

        # Build ~220 trading days (~44 weeks -> >36 weeks needed for BB index >= 16)
        start = datetime(2025, 1, 6, 16, 0)
        t_arr, o_arr, h_arr, l_arr, c_arr, v_arr = [], [], [], [], [], []
        d = start
        idx = 0
        while len(t_arr) < 225:
            if d.weekday() < 5:
                px = 2.00
                lo, hi = 2.00, 2.04
                if 195 <= idx <= 202:
                    px = 1.94
                    lo, hi = 1.90, 1.96
                elif 203 <= idx <= 218:
                    px = 2.24
                    lo, hi = 2.10, 2.28
                t_arr.append(int(d.timestamp()))
                o_arr.append(px)
                h_arr.append(hi)
                l_arr.append(lo)
                c_arr.append(px)
                v_arr.append(1_000_000)
                idx += 1
            d += timedelta(days=1)

        synth = {"t": t_arr, "o": o_arr, "h": h_arr, "l": l_arr, "c": c_arr, "v": v_arr}
        res = backtest_bb_rebounds("0225", since_date="2024-01-01", d1_data=synth)
        self.assertGreaterEqual(res["waves"], 1)
        self.assertGreater(res["rate10"], 0.0)

    def test_update_watchlist_fund_column_idempotent(self):
        md_content = (
            "| Kod | Nama Kaunter | Sektor / Pasaran | Sasaran | Aras Bollinger Band Khusus | Paras Garisan Sebenar *(Exact Touch)* | Harga Semasa | Jarak Sasaran | Status Pantauan | Kriteria Kajian Abu Hanifah |\n"
            "|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---|\n"
            "| `0215` | **SLVEST** | Solar | Sasaran 1 | **Mid BB Monthly** | **RM2.769** | RM3.450 | 🟡 **Masih Jauh** (+24.6%) | 🟡 Menghampiri | ✅ **Lulus Kajian Abu Hanifah** |\n"
        )
        fake_verdict = {
            "0215": {"is_fund_choice": True, "label": "Ya", "badge": "✅ **Ya** *(BB 61.1% [11/18], Dana: 2 Institusi)*"},
        }
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "wl.md"
            p.write_text(md_content, encoding="utf-8")
            with patch("fund_manager_study.evaluate_fund_manager_batch", return_value=fake_verdict):
                rows1, yes1 = update_watchlist_fund_column(p)
                rows2, yes2 = update_watchlist_fund_column(p)
            self.assertEqual((rows1, yes1), (1, 1))
            self.assertEqual((rows2, yes2), (1, 1))
            lines = p.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len([c for c in lines[0].split("|")[1:-1]]), 11)
            self.assertIn("Pilihan Fund Managers", lines[0])
            self.assertEqual(len([c for c in lines[2].split("|")[1:-1]]), 11)
            self.assertIn("Ya", lines[2])

    def test_build_history_markdown_outputs_benchmarks_and_events(self):
        items = [
            {
                "code": "0225", "symbol": "SCGBHD", "is_benchmark": True, "is_fund_choice": True,
                "mcap_m": 2632.5, "roe_val": 17.65, "funds": ["EMPLOYEES PROVIDENT FUND BOARD"],
                "waves": 2, "reb10": 2, "clean_tp": 1, "rate10": 100.0,
                "waves_1y": 2, "reb10_1y": 2, "clean_1y": 1, "rate10_1y": 100.0,
                "events": [
                    {"date": "2026-11-18", "level": "Lower BB Weekly", "entry": 2.096, "fresh": True, "reb_pct": 13.07, "dd_pct": -1.24, "hit_tp_day": 0, "hit_sl_day": None, "clean_tp": True, "is_1y": True},
                    {"date": "2025-11-10", "level": "Mid BB Weekly", "entry": 1.950, "fresh": False, "reb_pct": 11.50, "dd_pct": -6.10, "hit_tp_day": 5, "hit_sl_day": 1, "clean_tp": False, "is_1y": False},
                ],
            },
            {
                "code": "4197", "symbol": "SIME", "is_benchmark": False, "is_fund_choice": False,
                "mcap_m": 13700.0, "roe_val": 9.26, "funds": ["EMPLOYEES PROVIDENT FUND BOARD"],
                "waves": 1, "reb10": 0, "clean_tp": 0, "rate10": 0.0,
                "waves_1y": 1, "reb10_1y": 0, "clean_1y": 0, "rate10_1y": 0.0,
                "events": [
                    {"date": "2026-03-01", "level": "Mid BB Weekly", "entry": 2.100, "fresh": True, "reb_pct": 4.20, "dd_pct": -5.50, "hit_tp_day": None, "hit_sl_day": 2, "clean_tp": False, "is_1y": True},
                ],
            },
        ]
        with tempfile.TemporaryDirectory() as td:
            out = build_history_markdown(items, Path(td) / "history.md")
            txt = out.read_text(encoding="utf-8")
            self.assertIn("Penanda Aras Kajian", txt)
            self.assertIn("SCGBHD", txt)
            self.assertIn("2026-11-18", txt)
            self.assertIn("Lower BB Weekly RM2.096 Fresh", txt)
            self.assertIn("SIME", txt)
            self.assertIn("TIDAK", txt)


if __name__ == "__main__":
    unittest.main()
