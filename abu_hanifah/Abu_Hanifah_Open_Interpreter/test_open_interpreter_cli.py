"""Tests for the new Rust Open Interpreter CLI integration (interpreter exec)."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import tempfile
import unittest

import open_interpreter_cli as oic
from agent_brain import AgentBrain
from antigravity_bridge import AntigravityBridge
from persistent_memory import MemoryManager
from test_voice_assistant import _make_settings


def _fake_interp(reply: str = "Selesai legasi."):
    return SimpleNamespace(
        llm=SimpleNamespace(model="", api_base="", api_key="", supports_functions=True),
        auto_run=False,
        custom_instructions="",
        messages=[],
        chat=MagicMock(
            return_value=[{"role": "assistant", "type": "message", "content": reply}]
        ),
    )


class TestOpenInterpreterCliHelper(unittest.TestCase):
    def test_normalize_cli_model(self) -> None:
        self.assertEqual(oic.normalize_cli_model("deepseek/deepseek-flash"), "deepseek-flash")
        self.assertEqual(oic.normalize_cli_model("deepseek-flash"), "deepseek-flash")
        self.assertEqual(oic.normalize_cli_model("deepseek/deepseek-v4-pro"), "deepseek-v4-pro")
        self.assertEqual(oic.normalize_cli_model(""), "deepseek-flash")

    def test_find_interpreter_cli_skips_legacy_venv_shim(self) -> None:
        venv_shim = r"C:\proj\venv\Scripts\interpreter.exe"
        new_cli = r"C:\Users\mypc\AppData\Local\Programs\Open Interpreter\bin\interpreter.exe"
        oic._CLI_CACHE.clear()
        with (
            patch.object(oic, "_candidate_cli_paths", return_value=[venv_shim, new_cli]),
            patch.object(oic, "_is_new_cli", side_effect=lambda p: p == new_cli),
            patch("os.path.isfile", return_value=True),
        ):
            found = oic.find_interpreter_cli(use_cache=False)
        self.assertEqual(found, new_cli)

    def test_find_interpreter_cli_none_when_missing(self) -> None:
        oic._CLI_CACHE.clear()
        with (
            patch.object(oic, "_candidate_cli_paths", return_value=[]),
            patch("os.path.isfile", return_value=False),
        ):
            self.assertIsNone(oic.find_interpreter_cli(use_cache=False))

    def test_build_cli_command_has_required_flags(self) -> None:
        cmd = oic.build_cli_command("interpreter.exe", "deepseek-flash", "danger-full-access", "out.txt")
        self.assertEqual(cmd[0], "interpreter.exe")
        self.assertEqual(cmd[1], "exec")
        self.assertIn("--chat-completions", cmd)
        self.assertIn("--skip-git-repo-check", cmd)
        self.assertIn("danger-full-access", cmd)
        self.assertIn('harness="deepseek-tui"', cmd)
        self.assertIn('model_provider="deepseek"', cmd)
        self.assertIn('model="deepseek-flash"', cmd)
        self.assertIn("out.txt", cmd)
        self.assertEqual(cmd[-1], "-")

    def test_run_cli_task_reads_output_last_message(self) -> None:
        settings = SimpleNamespace(
            deepseek_api_key="sk-test",
            deepseek_model="deepseek/deepseek-flash",
            interpreter_cli_sandbox="danger-full-access",
            interpreter_cli_timeout=120,
            workspace_root=tempfile.gettempdir(),
        )

        def fake_run(cmd, **kwargs):
            out_path = cmd[cmd.index("-o") + 1]
            Path(out_path).write_text("Jawapan akhir CLI.", encoding="utf-8")
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        with (
            patch.object(oic, "find_interpreter_cli", return_value="interpreter.exe"),
            patch.object(oic.subprocess, "run", side_effect=fake_run) as run_mock,
        ):
            ok, text = oic.run_cli_task("buat sesuatu", settings)
        self.assertTrue(ok)
        self.assertEqual(text, "Jawapan akhir CLI.")
        kwargs = run_mock.call_args.kwargs
        self.assertEqual(kwargs["input"], "buat sesuatu")
        self.assertEqual(kwargs["env"]["DEEPSEEK_API_KEY"], "sk-test")
        # CLI mesti berjalan dalam folder Abu_Hanifah_Open_Interpreter (bukan workspace root)
        self.assertEqual(Path(kwargs["cwd"]).resolve(), oic.APP_DIR)
        self.assertEqual(Path(kwargs["env"]["ABU_HANIFAH_CUA_DIR"]), oic.CUA_OUTPUT_DIR)
        self.assertEqual(oic.CUA_OUTPUT_DIR.parent, oic.APP_DIR)
        self.assertEqual(oic.CUA_OUTPUT_DIR.name, "cua")

    def test_run_cli_task_reports_missing_key_and_cli(self) -> None:
        ok, msg = oic.run_cli_task("x", SimpleNamespace(deepseek_api_key=""))
        self.assertFalse(ok)
        self.assertIn("Kunci DeepSeek", msg)

        settings = SimpleNamespace(
            deepseek_api_key="sk-test",
            deepseek_model="deepseek-flash",
            interpreter_cli_sandbox="danger-full-access",
            interpreter_cli_timeout=60,
            workspace_root=tempfile.gettempdir(),
        )
        with patch.object(oic, "find_interpreter_cli", return_value=None):
            ok2, msg2 = oic.run_cli_task("x", settings)
        self.assertFalse(ok2)
        self.assertIn("tidak dijumpai", msg2)

    def test_run_cli_task_failure_returns_error(self) -> None:
        settings = SimpleNamespace(
            deepseek_api_key="sk-test",
            deepseek_model="deepseek-flash",
            interpreter_cli_sandbox="danger-full-access",
            interpreter_cli_timeout=60,
            workspace_root=tempfile.gettempdir(),
        )
        proc = SimpleNamespace(returncode=1, stdout="", stderr="ERROR: gagal")
        with (
            patch.object(oic, "find_interpreter_cli", return_value="interpreter.exe"),
            patch.object(oic.subprocess, "run", return_value=proc),
        ):
            ok, msg = oic.run_cli_task("x", settings)
        self.assertFalse(ok)
        self.assertIn("gagal", msg.lower())


class TestAgentBrainCliRouting(unittest.TestCase):
    def _brain(self, root: Path, backend: str = "", interpreter_obj=None):
        cfg = _make_settings(root)
        if backend:
            cfg = cfg.__class__(**{**cfg.__dict__, "interpreter_backend": backend})
        mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
        bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
        return cfg, mm, bridge, AgentBrain(cfg, mm, bridge, interpreter_obj=interpreter_obj)

    def test_brain_prefers_cli_when_no_legacy_interpreter(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            _cfg, _mm, _bridge, brain = self._brain(Path(td))
            with (
                patch("agent_brain.find_interpreter_cli", return_value="interpreter.exe"),
                patch("agent_brain.run_cli_task", return_value=(True, "CLI jawab: siap.")) as run,
            ):
                out = brain.process_command("Semak penggunaan CPU sekarang")
            self.assertIn("CLI jawab", out)
            run.assert_called_once()
            prompt = run.call_args[0][0]
            self.assertIn("[ARAHAN SISTEM", prompt)
            self.assertIn("Semak penggunaan CPU sekarang", prompt)

    def test_brain_cli_failure_falls_back_to_legacy_python(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            _cfg, _mm, _bridge, brain = self._brain(Path(td))
            fake = _fake_interp("Legasi berjaya.")
            with (
                patch("agent_brain.find_interpreter_cli", return_value="interpreter.exe"),
                patch("agent_brain.run_cli_task", return_value=(False, "had masa")),
                patch.object(brain, "_get_interpreter", return_value=fake),
            ):
                out = brain.process_command("Semak penggunaan CPU sekarang")
            self.assertEqual(out, "Legasi berjaya.")
            fake.chat.assert_called_once()

    def test_injected_interpreter_skips_cli_and_python_backend_skips_cli(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fake = _fake_interp("Legasi sahaja.")
            _cfg, _mm, _bridge, brain = self._brain(Path(td), interpreter_obj=fake)
            self.assertFalse(brain._should_use_cli())

            cfg_py, _m2, _b2, brain2 = self._brain(Path(td), backend="python", interpreter_obj=_fake_interp())
            self.assertFalse(brain2._should_use_cli())

            cfg_cli, _m3, _b3, brain3 = self._brain(Path(td), backend="cli")
            self.assertTrue(brain3._should_use_cli())


if __name__ == "__main__":
    unittest.main()
