"""Unit tests for TradingView Paper Trading sizing, 5m C1->C2 rejection, DOM helpers, and reports."""

from datetime import datetime
import sys
import tempfile
import unittest
from pathlib import Path
from docx import Document

ENGINE_DIR = Path(__file__).resolve().parent / "engine"
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from paper_trade_rules import check_5m_candle_rejection, evaluate_setup_beli
from paper_trade_runner import dispatch_paper_trade_trigger, process_pending_c2_signals
from paper_trade_store import (
    calculate_position_plan,
    close_paper_trade,
    load_paper_trades,
    load_setup_beli_config,
    round_bursa_price,
    upsert_paper_trade,
)
from tv_order_dom import format_bursa_order_price
from tv_paper_trader import build_tv_chart_url, parse_paper_account_metrics
from generate_papertrade_report import (
    summarize_paper_store,
    write_papertrade_docx,
    write_papertrade_markdown,
)


class TestPaperTrading(unittest.TestCase):
    """Validate Paper Trade sizing, setup_beli.md rules, 5m C1->C2 rejection, DOM formatting, and reports."""

    def test_load_real_setup_beli_md_matches_official_rr_rules(self):
        cfg = load_setup_beli_config()
        self.assertEqual(cfg["paper_account"], "Stock Paper Trade BBMTF")
        self.assertEqual(cfg["currency"], "MYR")
        self.assertTrue(cfg["auto_trade_enabled"])
        self.assertFalse(cfg["dry_run_only"])
        self.assertEqual(cfg["capital_per_trade_rm"], 10000.0)
        self.assertEqual(cfg["stop_loss_pct"], 5.0)
        self.assertEqual(cfg["take_profit_pct"], 10.0)
        self.assertEqual(cfg["risk_reward_ratio"], 2.0)
        self.assertEqual(cfg["max_open_positions"], 5)
        self.assertTrue(cfg["min_capital_per_trade"])
        self.assertEqual(cfg["round_lot_mode"], "ceil_to_min_capital")
        self.assertTrue(cfg["require_5m_confirmation"])
        self.assertTrue(cfg["require_close_above_line"])

    def test_round_bursa_price_and_order_format(self):
        self.assertEqual(round_bursa_price(0.373), 0.375)
        self.assertEqual(round_bursa_price(2.016), 2.02)
        self.assertEqual(round_bursa_price(32.879), 32.88)
        self.assertEqual(format_bursa_order_price(0.265), "0.265")
        self.assertEqual(format_bursa_order_price(2.28), "2.28")
        with self.assertRaises(ValueError):
            round_bursa_price(0.0)
        with self.assertRaises(ValueError):
            format_bursa_order_price(-1.0)

    def test_calculate_position_plan_rm10k_lots_and_1to2_rr_bracket(self):
        cfg = {
            "capital_per_trade_rm": 10000.0,
            "bursa_lot_size": 100,
            "stop_loss_pct": 5.0,
            "take_profit_pct": 10.0,
            "risk_reward_ratio": 2.0,
        }
        plan = calculate_position_plan(2.05, cfg)
        self.assertTrue(plan["valid"])
        self.assertEqual(plan["units"] % 100, 0)
        self.assertEqual(plan["units"], 4900)
        self.assertGreaterEqual(plan["est_value_rm"], 10000.0)
        self.assertEqual(plan["est_value_rm"], 10045.0)
        self.assertEqual(plan["sl_price"], 1.95)
        self.assertEqual(plan["tp_price"], 2.26)
        self.assertGreater(plan["reward_rm"], plan["risk_rm"])

        exact_plan = calculate_position_plan(2.00, cfg)
        self.assertEqual(exact_plan["units"], 5000)
        self.assertEqual(exact_plan["est_value_rm"], 10000.0)

        floor_plan = calculate_position_plan(2.05, {**cfg, "round_lot_mode": "floor"})
        self.assertEqual(floor_plan["units"], 4800)

        blocked = calculate_position_plan(2.015, {"capital_per_trade_rm": 10000.0, "bursa_lot_size": 100})
        self.assertFalse(blocked["valid"])

    def test_check_5m_candle_rejection_lower_shadow_cases(self):
        green_rej = check_5m_candle_rejection({"t": 1795831200, "o": 2.03, "h": 2.09, "l": 2.01, "c": 2.07})
        self.assertTrue(green_rej["rejected"])
        self.assertGreater(green_rej["lower_wick"], 0.0)

        red_with_tail = check_5m_candle_rejection({"t": 1795831200, "o": 2.16, "h": 2.18, "l": 2.14, "c": 2.15})
        self.assertTrue(red_with_tail["rejected"])
        self.assertAlmostEqual(red_with_tail["lower_wick"], 0.01)

        flat_bottom_red = check_5m_candle_rejection({"t": 1795831200, "o": 0.75, "h": 0.755, "l": 0.73, "c": 0.73})
        self.assertFalse(flat_bottom_red["rejected"])
        self.assertEqual(flat_bottom_red["lower_wick"], 0.0)

        no_lower_green = check_5m_candle_rejection({"t": 1795831200, "o": 1.50, "h": 1.54, "l": 1.50, "c": 1.52})
        self.assertFalse(no_lower_green["rejected"])

        broke_below = check_5m_candle_rejection(
            {"t": 1795831200, "o": 1.00, "h": 1.00, "l": 0.94, "c": 0.95},
            support_line=1.00,
        )
        self.assertFalse(broke_below["rejected"])
        self.assertTrue(broke_below["has_lower_shadow"])
        self.assertFalse(broke_below["closed_above_line"])

        closed_on_line = check_5m_candle_rejection(
            {"t": 1795831200, "o": 1.00, "h": 1.01, "l": 0.98, "c": 1.00},
            support_line=1.00,
        )
        self.assertTrue(closed_on_line["rejected"])
        self.assertTrue(closed_on_line["closed_above_line"])

    def test_evaluate_setup_beli_limits_and_session(self):
        cfg = {
            "paper_account": "Stock Paper Trade BBMTF",
            "auto_trade_enabled": True,
            "dry_run_only": False,
            "require_kajian_lulus": False,
            "allow_levels": ["Mid BB Monthly"],
            "capital_per_trade_rm": 10000.0,
            "max_open_positions": 5,
            "max_trades_per_day": 5,
            "bursa_lot_size": 100,
            "stop_loss_pct": 5.0,
            "take_profit_pct": 10.0,
            "trading_windows": [["09:00", "12:30"], ["14:30", "16:50"]],
            "min_entry_price_rm": 0.20,
        }
        store = {"trades": [], "available_funds": 100000.0}
        counter = {"code": "4197", "symbol": "SIME", "level": "Mid BB Monthly"}
        in_session = datetime(2026, 11, 30, 10, 15)
        out_session = datetime(2026, 11, 30, 13, 15)

        self.assertTrue(evaluate_setup_beli(counter, 2.05, set(), cfg, store, in_session)["should_execute"])
        self.assertFalse(evaluate_setup_beli(counter, 2.05, set(), cfg, store, out_session)["should_execute"])

        full_store = {"trades": [{"code": f"100{i}", "ticker": f"T{i}", "status": "OPEN", "entry_time": "2026-11-30 09:10:00"} for i in range(5)]}
        self.assertFalse(evaluate_setup_beli(counter, 2.05, set(), cfg, full_store, in_session)["eligible"])

    def test_c1_queue_waits_for_c1_close_then_executes_c2_or_rejects_flat_close(self):
        cfg = {
            "paper_account": "Stock Paper Trade BBMTF",
            "auto_trade_enabled": True,
            "dry_run_only": False,
            "require_kajian_lulus": False,
            "require_5m_confirmation": True,
            "allow_levels": ["Mid BB Monthly"],
            "capital_per_trade_rm": 10000.0,
            "max_open_positions": 5,
            "max_trades_per_day": 5,
            "bursa_lot_size": 100,
            "stop_loss_pct": 5.0,
            "take_profit_pct": 10.0,
            "trading_windows": [["09:00", "12:30"]],
            "min_entry_price_rm": 0.20,
        }
        touch_dt = datetime(2026, 11, 30, 10, 2, 15)
        c1_ts = (int(touch_dt.timestamp()) // 300) * 300
        still_c1 = datetime.fromtimestamp(c1_ts + 240)
        c2_open = datetime.fromtimestamp(c1_ts + 310)
        target = {"code": "4197", "symbol": "SIME", "level": "Mid BB Monthly"}

        with tempfile.TemporaryDirectory() as td:
            st_path = Path(td) / "pt.json"
            res_q = dispatch_paper_trade_trigger(target, 2.015, set(), cfg=cfg, store_path=st_path, now_dt=touch_dt)
            self.assertEqual(res_q["status"], "QUEUED_C1")
            self.assertEqual(dispatch_paper_trade_trigger(target, 2.015, set(), cfg=cfg, store_path=st_path, now_dt=touch_dt)["status"], "ALREADY_QUEUED")

            bought = []
            mock_buy = lambda sym, code, lvl, dec, c1_info=None: (bought.append((sym, dec["plan"]["units"], c1_info["rejected"])) or {"ok": True, "message": "BOUGHT"})
            # While C1 forming -> do nothing yet
            self.assertEqual(process_pending_c2_signals(set(), cfg=cfg, store_path=st_path, now_dt=still_c1, buyer=mock_buy), [])
            self.assertEqual(len(bought), 0)

            # Once C1 closes WITH lower shadow -> C2 Auto-Buy fires once and clears queue
            hist_ok = lambda *a, **kw: {"t": [c1_ts], "o": [2.02], "h": [2.05], "l": [2.00], "c": [2.04]}
            outs = process_pending_c2_signals(set(), cfg=cfg, store_path=st_path, now_dt=c2_open, history_fetcher=hist_ok, price_fetcher=lambda c: 2.045, buyer=mock_buy)
            self.assertEqual(outs[0]["status"], "EXECUTED")
            self.assertEqual(bought, [("SIME", 4900, True)])
            self.assertEqual(load_paper_trades(st_path)["pending_signals"], [])

            # Flat C1 (close == low) -> rejected without buying AND locked permanently
            dispatch_paper_trade_trigger({"code": "0217", "symbol": "PWRWELL", "level": "Mid BB Monthly"}, 0.73, set(), cfg=cfg, store_path=st_path, now_dt=touch_dt)
            hist_flat = lambda *a, **kw: {"t": [c1_ts], "o": [0.75], "h": [0.755], "l": [0.73], "c": [0.73]}
            outs_flat = process_pending_c2_signals(set(), cfg=cfg, store_path=st_path, now_dt=c2_open, history_fetcher=hist_flat, price_fetcher=lambda c: 0.73, buyer=mock_buy)
            self.assertEqual(outs_flat[0]["status"], "NO_REJECTION")
            self.assertEqual(len(bought), 1)

            # Second trigger attempt after NO_REJECTION must be ignored immediately
            re_trig = dispatch_paper_trade_trigger({"code": "0217", "symbol": "PWRWELL", "level": "Mid BB Monthly"}, 0.72, set(), cfg=cfg, store_path=st_path, now_dt=c2_open)
            self.assertEqual(re_trig["status"], "ALREADY_TRIGGERED")

            # Late stale touch after an earlier same-day bar already hit target_high must be rejected (NOT_FIRST_TOUCH)
            cfg_weekly = {**cfg, "allow_levels": ["Mid BB Monthly", "Mid BB Weekly"]}
            late_dt = datetime(2026, 11, 30, 11, 6, 10)
            late_c1_ts = (int(late_dt.timestamp()) // 300) * 300
            late_c2_open = datetime.fromtimestamp(late_c1_ts + 310)
            early_bar_ts = c1_ts  # 10:00 earlier same morning already touched <= 0.380
            late_target = {"code": "7106", "symbol": "SUPERMX", "level": "Mid BB Weekly", "target_high": 0.380, "line_val": 0.378}
            res_late = dispatch_paper_trade_trigger(late_target, 0.370, set(), cfg=cfg_weekly, store_path=st_path, now_dt=late_dt)
            self.assertEqual(res_late["status"], "QUEUED_C1")
            hist_late = lambda *a, **kw: {
                "t": [early_bar_ts, late_c1_ts],
                "o": [0.385, 0.370],
                "h": [0.385, 0.370],
                "l": [0.380, 0.365],
                "c": [0.380, 0.370],
            }
            outs_late = process_pending_c2_signals(set(), cfg=cfg_weekly, store_path=st_path, now_dt=late_c2_open, history_fetcher=hist_late, price_fetcher=lambda c: 0.370, buyer=mock_buy)
            self.assertEqual(outs_late[0]["status"], "NOT_FIRST_TOUCH")
            self.assertEqual(len(bought), 1)

    def test_c1_piercing_and_closing_below_bb_line_with_wick_is_cancelled(self):
        cfg = {
            "paper_account": "Stock Paper Trade BBMTF",
            "auto_trade_enabled": True,
            "dry_run_only": False,
            "require_kajian_lulus": False,
            "require_5m_confirmation": True,
            "require_close_above_line": True,
            "allow_levels": ["Mid BB Monthly"],
            "capital_per_trade_rm": 10000.0,
            "max_open_positions": 5,
            "max_trades_per_day": 5,
            "bursa_lot_size": 100,
            "stop_loss_pct": 5.0,
            "take_profit_pct": 10.0,
            "trading_windows": [["09:00", "12:30"]],
            "min_entry_price_rm": 0.20,
        }
        touch_dt = datetime(2026, 12, 1, 10, 2, 0)
        c1_ts = (int(touch_dt.timestamp()) // 300) * 300
        c2_open = datetime.fromtimestamp(c1_ts + 310)
        bought = []
        mock_buy = lambda sym, code, lvl, dec, c1_info=None: (bought.append(sym) or {"ok": True, "message": "BOUGHT"})

        with tempfile.TemporaryDirectory() as td:
            st_path = Path(td) / "pt.json"
            target_break = {"code": "1001", "symbol": "TESTA", "level": "Mid BB Monthly", "line_val": 1.00}
            self.assertEqual(dispatch_paper_trade_trigger(target_break, 1.00, set(), cfg=cfg, store_path=st_path, now_dt=touch_dt)["status"], "QUEUED_C1")
            hist_break = lambda *a, **kw: {"t": [c1_ts], "o": [1.00], "h": [1.00], "l": [0.94], "c": [0.95]}
            outs_break = process_pending_c2_signals(set(), cfg=cfg, store_path=st_path, now_dt=c2_open, history_fetcher=hist_break, price_fetcher=lambda c: 0.95, buyer=mock_buy)
            self.assertEqual(outs_break[0]["status"], "NO_REJECTION")
            self.assertFalse(outs_break[0]["c1"]["closed_above_line"])
            self.assertEqual(bought, [])
            self.assertEqual(dispatch_paper_trade_trigger(target_break, 0.96, set(), cfg=cfg, store_path=st_path, now_dt=c2_open)["status"], "ALREADY_TRIGGERED")

            target_hold = {"code": "1002", "symbol": "TESTB", "level": "Mid BB Monthly", "line_val": 1.00}
            self.assertEqual(dispatch_paper_trade_trigger(target_hold, 1.00, set(), cfg=cfg, store_path=st_path, now_dt=touch_dt)["status"], "QUEUED_C1")
            hist_hold = lambda *a, **kw: {"t": [c1_ts], "o": [1.00], "h": [1.01], "l": [0.94], "c": [1.00]}
            outs_hold = process_pending_c2_signals(set(), cfg=cfg, store_path=st_path, now_dt=c2_open, history_fetcher=hist_hold, price_fetcher=lambda c: 1.005, buyer=mock_buy)
            self.assertEqual(outs_hold[0]["status"], "EXECUTED")
            self.assertEqual(bought, ["TESTB"])

    def test_tv_url_encoding_and_metrics_parser(self):
        url = build_tv_chart_url("L&PBHD")
        self.assertIn("symbol=MYX%3AL%26PBHD", url)
        with self.assertRaises(ValueError):
            build_tv_chart_url("SIME;DROP TABLE")

        sample_panel = "Stock Paper Trade BBMTF 100,000.00 MYR Unrealized PnL +250.50 Realized PnL 1,200.00 Equity 101,450.50 Available funds 95,000.00"
        metrics = parse_paper_account_metrics(sample_panel)
        self.assertEqual(metrics["equity"], 101450.50)
        self.assertEqual(metrics["realized_pnl"], 1200.00)
        self.assertEqual(metrics["unrealized_pnl"], 250.50)
        self.assertEqual(metrics["available_funds"], 95000.00)

    def test_close_trade_and_generate_papertrade_md_and_docx(self):
        store = {
            "account_name": "Stock Paper Trade BBMTF",
            "currency": "MYR",
            "initial_capital": 100000.0,
            "equity": 101000.0,
            "available_funds": 101000.0,
            "unrealized_pnl": 0.0,
            "realized_pnl": 1000.0,
            "trades": [],
        }
        upsert_paper_trade(store, {
            "id": "T1", "code": "4197", "ticker": "SIME", "level": "Mid BB Monthly",
            "entry_time": "2026-11-30 10:00:00", "entry_price": 2.00, "units": 5000,
            "sl_price": 1.90, "tp_price": 2.20, "rr_ratio": 2.0, "status": "OPEN",
        })
        closed = close_paper_trade(store, "T1", 2.20, "Take Profit (TP)")
        self.assertEqual(closed["pnl_rm"], 1000.0)
        stats = summarize_paper_store(store)
        self.assertEqual(stats["win_rate"], 100.0)

        cfg = {"auto_trade_enabled": True, "capital_per_trade_rm": 10000.0, "stop_loss_pct": 5.0, "take_profit_pct": 10.0, "risk_reward_ratio": 2.0, "require_5m_confirmation": True}
        with tempfile.TemporaryDirectory() as td:
            md_p = write_papertrade_markdown(store, stats, cfg, Path(td) / "report_papertrade.md")
            docx_p = write_papertrade_docx(store, stats, cfg, Path(td) / "report_papertrade.docx")
            self.assertIn("SIME", md_p.read_text(encoding="utf-8"))
            doc = Document(str(docx_p))
            full_txt = "\n".join(c.text for tbl in doc.tables for r in tbl.rows for c in r.cells)
            self.assertIn("1,000.00", full_txt)


if __name__ == "__main__":
    unittest.main()
