"""Unit tests for AgentBrain ZMQ-crash prevention, locking, and honest replies."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import subprocess
import tempfile
import threading
import time
import unittest

from agent_brain import AgentBrain, SafePythonLanguage
from antigravity_bridge import AntigravityBridge, BridgeResult
from persistent_memory import MemoryManager
from test_voice_assistant import _make_settings


class TestAgentBrainSafety(unittest.TestCase):
    """Verify SafePythonLanguage, concurrency lock, and honest console extraction."""

    def test_safe_python_language_runs_and_handles_timeout(self) -> None:
        runner = SafePythonLanguage()
        chunks = list(runner.run("print('OK_PY', 3 + 4)"))
        self.assertEqual(len(chunks), 1)
        self.assertIn("OK_PY 7", chunks[0]["content"])

        with patch("subprocess.run", side_effect=subprocess.TimeoutExpired("python", 45)):
            t_chunks = list(runner.run("import time; time.sleep(60)"))
        self.assertIn("melebihi had 45 saat", t_chunks[0]["content"])

    def test_patch_python_runner_replaces_jupyter_and_clears_cache(self) -> None:
        class FakeJupyter:
            name = "Python"

        class FakePS:
            name = "PowerShell"

        with tempfile.TemporaryDirectory() as td:
            cfg = _make_settings(Path(td))
            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            fake_term = SimpleNamespace(languages=[FakeJupyter, FakePS], _active_languages={"python": object()})
            fake_interp = SimpleNamespace(
                llm=SimpleNamespace(model="", api_base="", api_key="", supports_functions=True),
                auto_run=False,
                custom_instructions="",
                messages=[],
                computer=SimpleNamespace(terminal=fake_term),
            )
            brain = AgentBrain(cfg, mm, bridge, interpreter_obj=fake_interp)
            brain._get_interpreter()
            self.assertEqual(fake_term.languages, [SafePythonLanguage, FakePS])
            self.assertNotIn("python", fake_term._active_languages)

    def test_exec_lock_serializes_concurrent_calls_and_honest_fallbacks(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = _make_settings(Path(td))
            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            active = 0
            max_active = 0
            count_lock = threading.Lock()

            def slow_chat(cmd, display=False, stream=False):
                nonlocal active, max_active
                with count_lock:
                    active += 1
                    max_active = max(max_active, active)
                time.sleep(0.08)
                with count_lock:
                    active -= 1
                if cmd == "empty":
                    return []
                if cmd == "console_only":
                    return [{"role": "computer", "type": "console", "format": "output", "content": "PID 1234 aktif"}]
                return [{"role": "assistant", "type": "message", "content": f"Selesai {cmd}"}]

            fake_interp = SimpleNamespace(
                llm=SimpleNamespace(model="", api_base="", api_key="", supports_functions=True),
                auto_run=False,
                custom_instructions="",
                messages=[],
                chat=slow_chat,
            )
            brain = AgentBrain(cfg, mm, bridge, interpreter_obj=fake_interp)

            with ThreadPoolExecutor(max_workers=3) as pool:
                results = list(pool.map(brain.process_command, ["t1", "console_only", "empty"]))

            self.assertEqual(max_active, 1)
            self.assertEqual(results[0], "Selesai t1")
            self.assertIn("Hasil sistem: PID 1234 aktif", results[1])
            self.assertIn("tidak memulangkan sebarang hasil", results[2])

    def test_playwright_browser_routing_and_sdk_quota_fallback(self) -> None:
        launch_cases = [
            ("Buka browser Playwright Antigravity", "playwright_saham"),
            ("Buka 'buka_tradingview_login.py' dengan profil Chrome kekal", "playwright_tv"),
            ("Buka browser Playwright Threads", "playwright_threads"),
            ("Buka Gmail dalam browser Playwright", "playwright_saham"),
            ("Gunakan browser Playwright utama untuk membuka tab baru ke laman carta Nestle (https://www.klsescreener.com/v2/stocks/chart/4707)", "playwright_saham"),
            ("Buka chart saham MR DIY dekat browser Chrome biasa bukan Playwright", None),
            ("Buka browser Playwright dan semak harga Powerwell", None),
            ("Tolong edit skrip playwright dalam Antigravity", None),
            ("cdp_chart_tool.py open --site klse --query EWC", None),
        ]
        for text, expected in launch_cases:
            self.assertEqual(AntigravityBridge.detect_playwright_launch(text), expected, text)

        url_cases = [
            ("Gunakan browser Playwright utama (https://www.klsescreener.com/v2/stocks/chart/4707)", "https://www.klsescreener.com/v2/charting/chart/4707"),
            ("Buka carta Nestle di KLSE Screener", "https://www.klsescreener.com/v2/charting/chart/4707"),
            ("Buka Gmail dalam browser Playwright", "https://mail.google.com/"),
            ("Buka YouTube dalam browser Playwright", "https://www.youtube.com/"),
            ("Buka carta saham 5292 di KLSE Screener", "https://www.klsescreener.com/v2/charting/chart/5292"),
            ("Buka url http://127.0.0.1:8080/admin", None),
            ("cdp_chart_tool.py open --site klse --query EWC", None),
        ]
        for text, expected in url_cases:
            self.assertEqual(AntigravityBridge.extract_playwright_url(text), expected, text)

        from stock_lookup import lookup_bursa_stock

        lookup_bursa_stock.cache_clear()
        with patch("stock_lookup._query_klse_search_api", side_effect=lambda q: ("5296", "MRDIY") if q == "MRDIY" else None):
            self.assertEqual(
                AntigravityBridge.extract_playwright_url("Buka chart saham MR DIY di KLSE Screener"),
                "https://www.klsescreener.com/v2/charting/chart/5296",
            )
            self.assertEqual(AntigravityBridge.detect_playwright_launch("Buka carta MR DIY"), "playwright_saham")
        lookup_bursa_stock.cache_clear()
        with patch("stock_lookup._query_klse_search_api", return_value=("3182", "GENTING")):
            self.assertEqual(
                AntigravityBridge.extract_playwright_url("Buka chat saham Genting di TradingView"),
                "https://www.tradingview.com/chart/?symbol=MYX%3AGENTING",
            )
        lookup_bursa_stock.cache_clear()
        with patch("stock_lookup._query_klse_search_api", side_effect=lambda q: ("4715", "GENM") if "Malaysia" in q else None):
            self.assertEqual(
                AntigravityBridge.extract_playwright_url("Buka chart saham Genting Malaysia di KLSE Screener"),
                "https://www.klsescreener.com/v2/charting/chart/4715",
            )

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            saham = root / "Abu_Hanifah_Saham"
            saham.mkdir()
            (saham / "buka_browser_login.py").write_text("print('ok')", encoding="utf-8")
            bridge = AntigravityBridge(root, root)
            self.assertIn("agy_cli", bridge.check_capabilities())
            with (
                patch("antigravity_bridge.is_cdp_open", return_value=False),
                patch("time.sleep"),
                patch("subprocess.Popen", return_value=SimpleNamespace(pid=4321, poll=lambda: None)) as popen_mock,
            ):
                res = bridge.send_to_antigravity("Buka browser Playwright dalam Antigravity")
            self.assertTrue(res.ok)
            self.assertIn("4321", res.message)
            popen_mock.assert_called_once()

            with (
                patch("antigravity_bridge.is_cdp_open", return_value=False),
                patch("time.sleep"),
                patch("subprocess.Popen", return_value=SimpleNamespace(pid=4322, returncode=1, poll=lambda: 1)),
            ):
                crashed = bridge.launch_local_system("playwright_saham")
            self.assertFalse(crashed.ok)
            self.assertEqual(crashed.detail, "EARLY_EXIT:1")

            (saham / "browser_profile").mkdir()
            (saham / "browser_profile" / "SingletonLock").write_text("lock", encoding="utf-8")
            with patch("antigravity_bridge.is_cdp_open", return_value=False):
                locked = bridge.launch_local_system("playwright_saham")
            self.assertFalse(locked.ok)
            self.assertEqual(locked.detail, "PROFILE_LOCKED")

            with (
                patch("antigravity_bridge.is_cdp_open", return_value=True),
                patch("subprocess.Popen", return_value=SimpleNamespace(pid=4323, wait=lambda timeout=12: 0)) as cdp_mock,
            ):
                reused = bridge.launch_local_system("playwright_saham", target_url="https://mail.google.com/")
            self.assertTrue(reused.ok)
            self.assertEqual(reused.detail, "cdp_reused")
            self.assertIn("--url", cdp_mock.call_args.args[0])

            with (
                patch("antigravity_bridge.find_agy_executable", return_value="C:\\agy\\agy.exe"),
                patch("antigravity_bridge.run_agy_cli", return_value=(False, "Sila login agy", "AGY_AUTH_REQUIRED")),
            ):
                auth_res = bridge.send_to_antigravity("Analisis fungsi Python ini")
            self.assertFalse(auth_res.ok)
            self.assertEqual(auth_res.detail, "AGY_AUTH_REQUIRED")

            cfg = _make_settings(root)
            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            mm.save_session_summary("Masuk Mod Standby melalui arahan suara/UI.")
            mm.save_session_summary("Semak carta NESTLE.")
            mem_ctx = mm.load_memory_context()
            self.assertNotIn("Masuk Mod Standby", mem_ctx)
            self.assertIn("Semak carta NESTLE.", mem_ctx)
            fake_interp = SimpleNamespace(
                llm=SimpleNamespace(model="", api_base="", api_key="", supports_functions=True),
                auto_run=False, custom_instructions="", messages=[], chat=MagicMock(),
            )
            brain = AgentBrain(cfg, mm, bridge, interpreter_obj=fake_interp)
            with patch.object(bridge, "launch_local_system", return_value=BridgeResult(True, "Dilancarkan PID 99")) as lm:
                out = brain.process_command("Buka browser Playwright Antigravity")
            self.assertEqual(out, "Dilancarkan PID 99")
            lm.assert_called_once_with("playwright_saham")
            fake_interp.chat.assert_not_called()


if __name__ == "__main__":
    unittest.main()
