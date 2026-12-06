"""Unit tests for Phase 1 & Phase 2: agy CLI runner, Smart Router, and Playwright MCP setup."""

import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import subprocess

from agent_brain import AgentBrain
from agy_runner import DEFAULT_AGY_MODEL, find_agy_executable, get_agy_usage_summary, parse_agy_json_output, run_agy_cli
from antigravity_bridge import AntigravityBridge, BridgeResult
from brain_helpers import configure_deepseek_llm
from mcp_browser_setup import build_playwright_mcp_servers, sync_mcp_config_file, validate_cdp_port
from persistent_memory import MemoryManager
from task_router import classify_task_complexity
from test_voice_assistant import _make_settings


class TestAgyRouterAndMcp(unittest.TestCase):
    """Covers agy_runner JSON parsing/execution, Smart Router, and Playwright MCP config sync."""

    def test_find_agy_and_parse_json_redacts_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            local_app = Path(td)
            exe = local_app / "agy" / "bin" / "agy.exe"
            exe.parent.mkdir(parents=True)
            exe.write_text("bin", encoding="utf-8")
            with (
                patch("shutil.which", return_value=None),
                patch.dict("os.environ", {"LOCALAPPDATA": str(local_app), "USERPROFILE": td}, clear=True),
            ):
                self.assertEqual(find_agy_executable(), str(exe))

        ok, msg, detail = parse_agy_json_output(json.dumps({
            "status": "SUCCESS",
            "conversation_id": "conv-123",
            "response": "Kod siap dengan sk-secretkey1234567890abcd",
        }))
        self.assertTrue(ok)
        self.assertEqual(detail, "conv-123")
        self.assertIn("[REDACTED_SECRET]", msg)

        denied_ok, denied_msg, denied_det = parse_agy_json_output(json.dumps({
            "status": "SUCCESS",
            "response": "",
            "denied_actions": [{"action": "command", "display_name": "Bash"}],
        }))
        self.assertFalse(denied_ok)
        self.assertEqual(denied_det, "AGY_PERMISSION_DENIED")
        self.assertIn("Bash", denied_msg)

        auth_ok, _auth_msg, auth_det = parse_agy_json_output(json.dumps({
            "status": "ERROR",
            "error": "Authentication required: sign in first",
        }))
        self.assertFalse(auth_ok)
        self.assertEqual(auth_det, "AGY_AUTH_REQUIRED")

    def test_run_agy_cli_executes_print_json_and_handles_timeout(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            with patch("agy_runner.find_agy_executable", return_value="C:\\agy\\agy.exe"):
                fake_usage = SimpleNamespace(returncode=0, stdout="Gemini Models\tWeekly Limit Remaining\t18%", stderr="")
                with patch("subprocess.run", return_value=fake_usage):
                    u_ok, u_msg = get_agy_usage_summary()
                self.assertTrue(u_ok)
                self.assertIn("18%", u_msg)

                fake_proc = SimpleNamespace(
                    returncode=0,
                    stdout=json.dumps({"status": "SUCCESS", "conversation_id": "abc-1", "response": "Selesai Tuan."}),
                    stderr="",
                )
                with patch("subprocess.run", return_value=fake_proc) as run_mock:
                    ok, msg, detail = run_agy_cli("Baiki skrip", ws, timeout_seconds=90)
                self.assertTrue(ok)
                self.assertEqual(msg, "Selesai Tuan.")
                self.assertEqual(detail, "abc-1")
                cmd = run_mock.call_args.args[0]
                self.assertIn("--output-format", cmd)
                self.assertIn("--dangerously-skip-permissions", cmd)
                self.assertIn(DEFAULT_AGY_MODEL, cmd)

                with patch("subprocess.run", side_effect=subprocess.TimeoutExpired("agy", 90)):
                    t_ok, _t_msg, t_det = run_agy_cli("Tugas lama", ws, timeout_seconds=90)
                self.assertFalse(t_ok)
                self.assertEqual(t_det, "AGY_TIMEOUT")

                bridge = AntigravityBridge(ws, ws)
                with (
                    patch("antigravity_bridge.run_agy_cli") as agy_mock,
                    patch("antigravity_bridge.get_agy_usage_summary", return_value=(True, "Baki 18%")),
                    patch.object(bridge, "launch_local_system", return_value=BridgeResult(True, "Kempen aktif")) as l_mock,
                ):
                    q_res = bridge.send_to_antigravity("Tengok kredit token Antigravity tinggal berapa?")
                    t_res = bridge.send_to_antigravity("Mulakan kempen iklan Threads hari ini")
                self.assertEqual(q_res.message, "Baki 18%")
                self.assertEqual(t_res.message, "Kempen aktif")
                l_mock.assert_called_once_with("threads_campaign")
                agy_mock.assert_not_called()

    def test_smart_router_separates_light_and_heavy_and_routes_brain(self) -> None:
        self.assertEqual(classify_task_complexity("Semak harga saham NESTLE"), "light")
        self.assertEqual(classify_task_complexity("Baca watchlist harian"), "light")
        self.assertEqual(classify_task_complexity("Buka browser Playwright dan TradingView"), "light")
        self.assertEqual(classify_task_complexity("Baiki kod berbilang fail dalam Abu Hanifah Saham"), "heavy")
        self.assertEqual(classify_task_complexity("Baca komen terbaru di Threads dan balas"), "heavy")
        self.assertEqual(classify_task_complexity("Screenshot kanvas TradingView dan analisa carta visual"), "heavy")

        with tempfile.TemporaryDirectory() as td:
            cfg = _make_settings(Path(td))
            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            fake_interp = SimpleNamespace(
                llm=SimpleNamespace(model="", api_base="", api_key="", supports_functions=True),
                auto_run=False, custom_instructions="", messages=[],
                chat=MagicMock(return_value=[{"role": "assistant", "type": "message", "content": "Ringan siap."}]),
            )
            brain = AgentBrain(cfg, mm, bridge, interpreter_obj=fake_interp)
            with patch.object(bridge, "send_to_antigravity", return_value=BridgeResult(True, "Antigravity siap.")) as agy_m:
                out_heavy = brain.process_command("Tolong baiki kod bug dalam beberapa fail saham")
                out_light = brain.process_command("Semak penggunaan RAM sekarang")
            self.assertEqual(out_heavy, "Antigravity siap.")
            agy_m.assert_called_once()
            self.assertEqual(out_light, "Ringan siap.")
            fake_interp.chat.assert_called_once()
            self.assertIn("Antigravity CLI", brain.process_command("Semak antigravity cli"))

            captured_params = {}
            fake_llm = SimpleNamespace(
                model="", api_base="", api_key="", supports_functions=None, context_window=None, max_tokens=None,
                completions=lambda **kw: captured_params.update(kw) or [],
            )
            flash_cfg = cfg.__class__(**{**cfg.__dict__, "deepseek_model": "deepseek/deepseek-flash"})
            configure_deepseek_llm(fake_llm, flash_cfg)
            self.assertEqual(fake_llm.model, "openai/deepseek-flash")
            fake_llm.completions(model=fake_llm.model, messages=[])
            self.assertEqual(captured_params["extra_body"], {"thinking": {"type": "disabled"}})

    def test_mcp_browser_setup_validates_ports_and_merges_config(self) -> None:
        with self.assertRaises(ValueError):
            validate_cdp_port(80)
        servers = build_playwright_mcp_servers(9222, 9223)
        self.assertIn("--cdp-endpoint=http://127.0.0.1:9222", servers["playwright-saham"]["args"])
        self.assertIn("--cdp-endpoint=http://127.0.0.1:9223", servers["playwright-threads"]["args"])
        with tempfile.TemporaryDirectory() as td:
            cfg_path = Path(td) / "mcp_config.json"
            cfg_path.write_text(json.dumps({"mcpServers": {"custom": {"command": "echo"}}}), encoding="utf-8")
            sync_mcp_config_file(cfg_path, servers)
            merged = json.loads(cfg_path.read_text(encoding="utf-8"))
            self.assertIn("custom", merged["mcpServers"])
            self.assertIn("playwright-saham", merged["mcpServers"])
            self.assertIn("playwright-threads", merged["mcpServers"])


if __name__ == "__main__":
    unittest.main()
