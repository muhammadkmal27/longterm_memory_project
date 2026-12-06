"""Unit tests for Abu Hanifah Saham Screener & Alert logic."""

from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ENGINE_DIR = Path(__file__).resolve().parent / "engine"
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from main import ALERT_CACHE, DEFAULT_TARGETS, check_price_touch, evaluate_counter
from trigger_lock import is_target_locked, load_triggered_locks, seed_triggered_locks

class TestSahamLogic(unittest.TestCase):
    def test_check_price_touch_within_range(self):
        """Test that price inside the target zone triggers True."""
        # WELLCHIP target: 0.825 - 0.837
        self.assertTrue(check_price_touch(0.830, 0.825, 0.837))
        self.assertTrue(check_price_touch(0.837, 0.825, 0.837))
        self.assertTrue(check_price_touch(0.825, 0.825, 0.837))

    def test_check_price_touch_outside_range(self):
        """Test that price outside the target line (like 0.895) returns False."""
        self.assertFalse(check_price_touch(0.895, 0.825, 0.837))
        self.assertFalse(check_price_touch(0.820, 0.825, 0.837))

    def test_default_targets_structure_and_separated_rows(self):
        """Ensure all default targets have separate rows and precise line values."""
        self.assertGreaterEqual(len(DEFAULT_TARGETS), 16)
        
        # Verify approved counters are present (Dividend Adjustment ON watchlist)
        symbols = [t["symbol"] for t in DEFAULT_TARGETS]
        for expected in ["ECA", "SFPTECH", "SIME", "WTK", "YTLPOWR"]:
            self.assertIn(expected, symbols)

        # Check YTLPOWR is strictly Lower BB Weekly (Div-ON calibrated Exact Touch line)
        ytl = [t for t in DEFAULT_TARGETS if t["symbol"] == "YTLPOWR"][0]
        self.assertEqual(ytl["level"], "Lower BB Weekly")
        self.assertEqual(ytl["line_val"], 3.617)

        for t in DEFAULT_TARGETS:
            self.assertIn("symbol", t)
            self.assertIn("code", t)
            self.assertIn("target_low", t)
            self.assertIn("target_high", t)
            self.assertIn("level", t)
            self.assertIn("line_val", t)
            self.assertTrue("Weekly" in t["level"] or "Monthly" in t["level"])
            self.assertGreater(t["target_high"], t["target_low"])

    @patch("main.send_desktop_notification")
    @patch("main.record_alert")
    def test_evaluate_counter_triggers_alert(self, mock_record, mock_notify):
        """Ensure evaluate_counter notifies when price touches the actual line."""
        counter = {
            "symbol": "MCEMENT",
            "code": "3794",
            "target_low": 4.600,
            "target_high": 4.615,
            "level": "Lower BB Weekly",
            "line_val": 4.615,
        }
        res = evaluate_counter(counter, 4.615)
        self.assertTrue(res)
        mock_notify.assert_called_once()
        mock_record.assert_called_once()
        self.assertIn("Tak Lulus Kajian", mock_notify.call_args[0][1])

    @patch("main.send_desktop_notification")
    @patch("main.record_alert")
    def test_evaluate_counter_lulus_kajian_tag(self, mock_record, mock_notify):
        """Ensure LULUS KAJIAN (>=10%) counters display the passed study tag."""
        from main import ALERT_CACHE
        ALERT_CACHE.clear()
        counter = {
            "symbol": "GREATEC",
            "code": "0208",
            "target_low": 2.080,
            "target_high": 2.090,
            "level": "Mid BB Monthly",
            "line_val": 2.087,
        }
        res = evaluate_counter(counter, 2.087)
        self.assertTrue(res)
        self.assertIn("LULUS KAJIAN", mock_notify.call_args[0][1])

    @patch("main.send_desktop_notification")
    def test_evaluate_counter_no_alert_when_far(self, mock_notify):
        """Ensure evaluate_counter stays silent when price is far (e.g. 4.660 vs 4.615)."""
        counter = {
            "symbol": "MCEMENT",
            "code": "3794",
            "target_low": 4.600,
            "target_high": 4.615,
            "level": "Lower BB Weekly",
            "line_val": 4.615,
        }
        res = evaluate_counter(counter, 4.660)
        self.assertFalse(res)
        mock_notify.assert_not_called()

    @patch("main.send_desktop_notification")
    @patch("main.record_alert")
    def test_first_trigger_lock_blocks_repeat_even_after_restart(self, mock_record, mock_notify):
        """Ensure a counter fires only ONCE ever (First Triggered Je), even across restart."""
        ALERT_CACHE.clear()
        counter = {
            "symbol": "TESTLOCK",
            "code": "9998",
            "target_low": 0.368,
            "target_high": 0.380,
            "level": "Mid BB Weekly",
            "line_val": 0.378,
        }
        with tempfile.TemporaryDirectory() as td:
            lock_file = Path(td) / "locks.json"
            locks = load_triggered_locks(lock_file)
            self.assertTrue(evaluate_counter(counter, 0.380, locks=locks, lock_path=lock_file))
            self.assertFalse(evaluate_counter(counter, 0.370, locks=locks, lock_path=lock_file))

            # Simulate monitor process restart: empty ALERT_CACHE, reload persisted lock file
            ALERT_CACHE.clear()
            reloaded = load_triggered_locks(lock_file)
            self.assertTrue(is_target_locked(reloaded, "9998", "Mid BB Weekly"))
            self.assertFalse(evaluate_counter(counter, 0.370, locks=reloaded, lock_path=lock_file))
            mock_notify.assert_called_once()
            mock_record.assert_called_once()

    def test_seed_triggered_locks_imports_watchlist_and_touched_targets(self):
        with tempfile.TemporaryDirectory() as td:
            wl = Path(td) / "watchlist.md"
            lock_file = Path(td) / "locks.json"
            wl.write_text(
                "## 🔔 Rekod Isyarat Belian (Alerts Triggered Hari Ini)\n\n"
                "- 🚨 **[2026-11-30 10:16:24]** `SUPERMX` (`7106`) cecah **Mid BB Weekly [✅ LULUS KAJIAN (>=10%)]** pada **RM0.380**\n",
                encoding="utf-8",
            )
            locks = {}
            added = seed_triggered_locks(
                locks,
                [{"code": "4197", "symbol": "SIME", "level": "Mid BB Monthly", "touched_date": "2026-11-30", "line_val": 2.014}],
                wl,
                path=lock_file,
            )
            self.assertEqual(added, 2)
            self.assertTrue(is_target_locked(locks, "7106", "Mid BB Weekly"))
            self.assertTrue(is_target_locked(locks, "4197", "Mid BB Monthly"))


if __name__ == "__main__":
    unittest.main()
