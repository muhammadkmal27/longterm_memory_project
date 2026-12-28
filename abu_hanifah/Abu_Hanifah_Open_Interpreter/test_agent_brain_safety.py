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

    def test_skill_command_wins_over_playwright_launch(self) -> None:
        """Skill phrases must save a skill file, never open the browser."""
        phrases = [
            "simpan skill buka klse screener",
            "buat skill untuk buka klse screener",
            "ajar skill cara buka KLSE screener guna playwright",
        ]
        for phrase in phrases:
            self.assertIsNone(AntigravityBridge.detect_playwright_launch(phrase), phrase)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = _make_settings(root)
            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            brain = AgentBrain(cfg, mm, bridge)

            with patch("antigravity_bridge.spawn_detached_process") as spawn_mock:
                reply = brain._handle_memory_or_shortcut(
                    "buat skill untuk buka klse screener: 1. buka chrome 2. taip url"
                )
            spawn_mock.assert_not_called()
            self.assertIn("skill baharu", reply)

            saved = list((cfg.memory_root / "skills").glob("learned-*.md"))
            self.assertEqual(len(saved), 1)
            content = saved[0].read_text(encoding="utf-8")
            self.assertIn("buka klse screener", content.lower())
            self.assertIn("1. buka chrome 2. taip url", content)

    def test_memory_commands_write_skill_files_not_facts(self) -> None:
        """'simpan memori' / 'ingat ni' must create persistent skill files."""
        cases = [
            ("simpan memori saya suka laporan ringkas", "laporan-ringkas"),
            ("ingat ni server produksi saya di port 8080", "port-8080"),
        ]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = _make_settings(root)
            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            brain = AgentBrain(cfg, mm, bridge)

            for text, expected_slug in cases:
                reply = brain._handle_memory_or_shortcut(text)
                self.assertIn("skill baharu", reply, text)
                self.assertIn(expected_slug, reply, text)

            saved = sorted(p.name for p in (cfg.memory_root / "skills").glob("learned-*.md"))
            self.assertEqual(len(saved), 2)
            self.assertTrue(all(n.startswith("learned-") for n in saved))
            self.assertEqual(len(mm.load_local_store().get("facts", [])), 0)

    def test_skill_index_always_present_in_memory_context(self) -> None:
        """Every skill must be visible in the context so the AI cannot forget them."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = _make_settings(root)
            skills = cfg.memory_root / "skills"
            skills.mkdir(parents=True, exist_ok=True)
            (skills / "learned-uji-satu.md").write_text(
                "# Skill Dipelajari: Uji Satu\n\n## Langkah\n1. langkah pertama\n", encoding="utf-8"
            )
            (skills / "learned-uji-dua.md").write_text(
                "# Skill Dipelajari: Uji Dua\n\n## Langkah\n2. langkah kedua\n", encoding="utf-8"
            )
            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            ctx = mm.load_memory_context()

            self.assertIn("[Indeks Skill Abu Hanifah", ctx)
            self.assertIn("Uji Satu", ctx)
            self.assertIn("Uji Dua", ctx)
            self.assertIn("learned-uji-satu.md", ctx)

    def test_live_tool_saves_skill_files_not_facts(self) -> None:
        """Gemini Live 'simpan_skill' / 'simpan_memori_kekal' must write skill files."""
        from live_session_core import _run_tool_sync

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = _make_settings(root)
            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            brain = AgentBrain(cfg, mm, bridge)

            r1 = _run_tool_sync("simpan_skill", {"nota": "Saya suka laporan ringkas"}, brain, mm, bridge)
            r2 = _run_tool_sync("simpan_memori_kekal", {"nota": "Server saya di port 8080"}, brain, mm, bridge)

            self.assertIn("skill baharu", r1)
            self.assertIn("skill baharu", r2)
            self.assertIn("Tiada isi skill", _run_tool_sync("simpan_skill", {"nota": ""}, brain, mm, bridge))

            saved = sorted(p.name for p in (cfg.memory_root / "skills").glob("learned-*.md"))
            self.assertEqual(len(saved), 2)
            self.assertEqual(len(mm.load_local_store().get("facts", [])), 0)

    def test_live_tools_declare_skill_save_tool(self) -> None:
        """Gemini Live must be told a skill-save tool exists."""
        from live_audio_io import build_live_tools

        tools = build_live_tools()
        names = {fc.name for tool in tools for fc in tool.function_declarations}
        self.assertIn("simpan_skill", names)
        self.assertIn("simpan_memori_kekal", names)

    def test_finalize_turn_skill_deterministic_safety_net(self) -> None:
        """If Gemini never calls the tool, the turn end must still save the skill."""
        from live_session_core import detect_skill_intent, finalize_turn_skill

        self.assertTrue(detect_skill_intent("Abu Hanifah simpan memori kekal saya suka ringkas"))
        self.assertTrue(detect_skill_intent("buat skill buka klse"))
        self.assertTrue(detect_skill_intent("ingat ni server port 8080"))
        self.assertFalse(detect_skill_intent("buka carta maybank"))

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = _make_settings(root)
            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            brain = AgentBrain(cfg, mm, bridge)

            self.assertIsNone(finalize_turn_skill(brain, "buka carta maybank", False))
            self.assertIsNone(finalize_turn_skill(brain, "simpan memori saya suka ringkas", True))

            saved = finalize_turn_skill(brain, "simpan memori saya suka ringkas", False)
            self.assertIsNotNone(saved)
            self.assertIn("skill baharu", saved)
            files = list((cfg.memory_root / "skills").glob("learned-*.md"))
            self.assertEqual(len(files), 1)

    def test_web_shortcut_opens_requested_site_not_default_klse(self) -> None:
        """'buka gemini' must open Gemini in REGULAR Chrome, never KLSE/Playwright."""
        cases = {
            "buka gemini": "https://gemini.google.com/",
            "buka Gemini ai": "https://gemini.google.com/",
            "buka claude": "https://claude.ai/",
            "buka chatgpt": "https://chatgpt.com/",
            "buka youtube": "https://www.youtube.com/",
        }
        from playwright_launcher import match_plain_chrome_site

        for text, expected_url in cases.items():
            self.assertEqual(match_plain_chrome_site(text), expected_url, text)
            self.assertIsNone(
                AntigravityBridge.detect_playwright_launch(text),
                f"{text} mesti guna Chrome biasa, bukan Playwright",
            )

        self.assertIsNone(match_plain_chrome_site("buka gmail"))
        self.assertEqual(
            AntigravityBridge.extract_playwright_url("buka klse screener"),
            "https://www.klsescreener.com/v2/screener",
        )

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = _make_settings(root)
            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            brain = AgentBrain(cfg, mm, bridge)

            with patch("agent_brain.open_in_plain_chrome") as plain_mock:
                plain_mock.return_value = (True, "Chrome biasa dibuka")
                brain._handle_memory_or_shortcut("buka gemini")
            plain_mock.assert_called_once_with("https://gemini.google.com/")

    def test_skill_url_overrides_hardcoded_shortcut(self) -> None:
        """A saved skill with a URL must beat the generic shortcut (deepseek api case)."""
        from skill_learner import find_skill_url

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = _make_settings(root)
            skills = cfg.memory_root / "skills"
            skills.mkdir(parents=True, exist_ok=True)
            (skills / "learned-buka-deepseek.md").write_text(
                "# Skill Dipelajari: Buka DeepSeek\n\n## Langkah & Rujukan\n"
                'PowerShell Start-Process "https://chat.deepseek.com/"\n',
                encoding="utf-8",
            )
            (skills / "learned-buka-deepseek-api.md").write_text(
                "# Skill Dipelajari: Buka DeepSeek API\n\n## Langkah & Rujukan\n"
                'PowerShell Start-Process "https://platform.deepseek.com/usage"\n',
                encoding="utf-8",
            )

            self.assertEqual(
                find_skill_url("buka api deepseek", skills),
                ("https://platform.deepseek.com/usage", "Skill Dipelajari: Buka DeepSeek API"),
            )
            self.assertEqual(
                find_skill_url("buka deepseek api", skills),
                ("https://platform.deepseek.com/usage", "Skill Dipelajari: Buka DeepSeek API"),
            )
            self.assertEqual(
                find_skill_url("buka deepseek", skills),
                ("https://chat.deepseek.com/", "Skill Dipelajari: Buka DeepSeek"),
            )
            self.assertIsNone(find_skill_url("buka gemini", skills))
            self.assertIsNone(find_skill_url("buka klse screener", skills))

            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            brain = AgentBrain(cfg, mm, bridge)

            with patch("agent_brain.open_in_plain_chrome") as plain_mock:
                plain_mock.return_value = (True, "Chrome biasa")
                brain._handle_memory_or_shortcut("buka api deepseek")
            plain_mock.assert_called_once_with("https://platform.deepseek.com/usage")

    def test_explicit_url_beats_shortcut_and_live_buka_laman(self) -> None:
        """Gemini sometimes rewrites 'buka api deepseek' into a raw URL — honour it."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = _make_settings(root)
            skills = cfg.memory_root / "skills"
            skills.mkdir(parents=True, exist_ok=True)
            (skills / "learned-buka-deepseek.md").write_text(
                "# Skill Dipelajari: Buka DeepSeek\n\nPowerShell Start-Process \"https://chat.deepseek.com/\"\n",
                encoding="utf-8",
            )
            (skills / "learned-buka-deepseek-api.md").write_text(
                "# Skill Dipelajari: Buka DeepSeek API\n\nPowerShell Start-Process \"https://platform.deepseek.com/usage\"\n",
                encoding="utf-8",
            )

            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            brain = AgentBrain(cfg, mm, bridge)

            with patch("agent_brain.open_in_plain_chrome") as plain_mock:
                plain_mock.return_value = (True, "ok")
                brain._handle_memory_or_shortcut(
                    "Buka https://api.deepseek.com dalam browser Chrome"
                )
            plain_mock.assert_called_once_with("https://api.deepseek.com")

            from live_session_core import _run_tool_sync

            with patch("agent_brain.open_in_plain_chrome") as plain_mock:
                plain_mock.return_value = (True, "ok")
                _run_tool_sync("buka_laman", {"permintaan": "buka api deepseek"}, brain, mm, bridge)
            plain_mock.assert_called_once_with("https://platform.deepseek.com/usage")

            self.assertIn("Tiada laman dinyatakan", _run_tool_sync("buka_laman", {}, brain, mm, bridge))

    def test_live_prompt_contains_skill_urls(self) -> None:
        """Live prompt must list skill URLs so Gemini never guesses."""
        from live_session_core import build_live_config, build_skill_url_hint

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = _make_settings(root)
            skills = cfg.memory_root / "skills"
            skills.mkdir(parents=True, exist_ok=True)
            (skills / "learned-buka-deepseek-api.md").write_text(
                "# Skill Dipelajari: Buka DeepSeek API\n\nStart-Process \"https://platform.deepseek.com/usage\"\n",
                encoding="utf-8",
            )
            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            hint = build_skill_url_hint(mm)
            self.assertIn("platform.deepseek.com/usage", hint)

            live_cfg = build_live_config(cfg, mm)
            self.assertIn("URL SKILL TUAN", live_cfg.system_instruction)
            self.assertIn("buka_laman", live_cfg.system_instruction)

    def test_shell_commands_are_not_saved_as_skills(self) -> None:
        """PowerShell commands that write files must not become skill files."""
        from skill_learner import should_auto_learn

        reply = "Baik Tuan, fail kemahiran buka-fcc.md berjaya dicipta dan disahkan."
        shell_prompts = [
            'PowerShell -Command "$c = \'# Skill: Buka FCC\'; $c | Out-File -FilePath \'buka-fcc.md\'"',
            'Write-Output "Skill Dipelajari: Membuka Chrome biasa"',
            "Set-Content -Path 'X.md' -Value 'skill'",
            "New-Item -Path 'skills' -ItemType Directory",
        ]
        for prompt in shell_prompts:
            self.assertFalse(should_auto_learn(prompt, reply, source="agy"), prompt)

        self.assertTrue(
            should_auto_learn("Tolong buat skill cara buka FCC untuk Tuan", reply, source="agy")
        )

    def test_fcc_skill_url_is_resolved(self) -> None:
        """'buka FCC' must resolve to freeCodeCamp, not the KLSE default."""
        from skill_learner import find_skill_url

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = _make_settings(root)
            skills = cfg.memory_root / "skills"
            skills.mkdir(parents=True, exist_ok=True)
            (skills / "learned-buka-fcc.md").write_text(
                "# Skill Dipelajari: Buka FCC (freeCodeCamp)\n\nURL: https://www.freecodecamp.org/\n",
                encoding="utf-8",
            )
            for phrase in ("buka FCC", "buka fcc", "buka freecodecamp"):
                self.assertEqual(
                    find_skill_url(phrase, skills)[0], "https://www.freecodecamp.org/", phrase
                )

            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            brain = AgentBrain(cfg, mm, bridge)
            with patch("agent_brain.open_in_plain_chrome") as plain_mock:
                plain_mock.return_value = (True, "ok")
                brain._handle_memory_or_shortcut("buka FCC")
            plain_mock.assert_called_once_with("https://www.freecodecamp.org/")

    def test_skill_index_includes_all_skill_folders(self) -> None:
        """Every skill file must be visible in the index (no orphan folders)."""
        from skill_learner import build_skill_index, list_skills

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = _make_settings(root)
            skills = cfg.memory_root / "skills"
            skills.mkdir(parents=True, exist_ok=True)
            (skills / "learned-buka-fcc.md").write_text(
                "# Skill Dipelajari: Buka FCC\n\nhttps://www.freecodecamp.org/\n", encoding="utf-8"
            )
            self.assertIn("learned-buka-fcc", list_skills(skills))
            self.assertIn("Buka FCC", build_skill_index(skills))

    def test_gmail_still_uses_persistent_playwright_profile(self) -> None:
        """Login-sensitive sites must keep using the Playwright profile."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = _make_settings(root)
            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            brain = AgentBrain(cfg, mm, bridge)

            with (
                patch("agent_brain.open_in_plain_chrome") as plain_mock,
                patch.object(bridge, "launch_local_system") as launch_mock,
            ):
                launch_mock.return_value = BridgeResult(True, "Gmail dibuka")
                brain._handle_memory_or_shortcut("buka gmail")
            plain_mock.assert_not_called()
            launch_mock.assert_called_once_with(
                "playwright_saham", target_url="https://mail.google.com/"
            )

    def test_system_prompt_orders_skill_priority(self) -> None:
        """Prompt must forbid opening KLSE when the user did not ask for it."""
        from config import build_system_prompt

        with tempfile.TemporaryDirectory() as td:
            cfg = _make_settings(Path(td))
            prompt = build_system_prompt(cfg, "[Indeks Skill]\n- Buka Gemini (`learned-skill-buka-gemini.md`)")
        self.assertIn("SKILL ABU HANIFAH", prompt)
        self.assertIn("IKUT SKILL ITU SEPENUHNYA", prompt)
        self.assertIn("KLSE", prompt)

    def test_t_abbreviation_means_continue(self) -> None:
        """'t' alone must continue the previous task, not be treated as noise."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = _make_settings(root)
            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            fake = MagicMock()
            fake.llm = MagicMock()
            fake.chat.return_value = [
                {"role": "assistant", "type": "message", "content": "Siap diteruskan."}
            ]
            fake.messages = []
            fake.auto_run = False
            fake.custom_instructions = ""
            brain = AgentBrain(cfg, mm, bridge, interpreter_obj=fake)

            # Tiada konteks: beritahu Tuan, jangan reka tugasan.
            no_ctx = brain.process_command("t")
            self.assertIn("teruskan", no_ctx.lower())
            fake.chat.assert_not_called()

            # Selepas arahan: ulang arahan terakhir.
            brain._execute_interpreter = MagicMock(return_value="Siap diteruskan.")
            brain.process_command("semak ruang cakera")
            brain._execute_interpreter.reset_mock()
            brain.history = [{"user": "semak ruang cakera", "assistant": "ok"}]
            brain.process_command("T.")
            brain._execute_interpreter.assert_called_once_with("semak ruang cakera")

            # Dalam mod pengesahan, 't' bermaksud ya.
            brain._pending_confirmation_cmd = "padam fail lama"
            brain._execute_interpreter = MagicMock(return_value="Dipadam.")
            self.assertEqual(brain.process_command("t"), "Dipadam.")
            self.assertIsNone(brain._pending_confirmation_cmd)

    def test_filler_words_do_not_break_skill_routing(self) -> None:
        """'boleh tak buka whatsapp?' etc. must still route to the desktop skill."""
        from skill_learner import find_skill_desktop_app, find_skill_url, load_relevant_skills

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = _make_settings(root)
            skills = cfg.memory_root / "skills"
            skills.mkdir(parents=True, exist_ok=True)
            (skills / "learned-buka-whatsapp-desktop.md").write_text(
                "# Skill Dipelajari: Buka WhatsApp Desktop\n\n"
                "Laluan: `C:\\Program Files\\WindowsApps\\Paket_1.0_x64__abc\\WhatsApp.Root.exe`\n",
                encoding="utf-8",
            )
            (skills / "learned-buka-fcc.md").write_text(
                "# Skill Dipelajari: Buka FCC (freeCodeCamp)\n\nURL: https://www.freecodecamp.org/\n",
                encoding="utf-8",
            )

            for phrase in (
                "boleh tak buka whatsapp?",
                "boleh ke buka whatsapp",
                "Sekali lagi buka WhatsApp.",
                "cuba buka whatsapp",
                "Matikan proses WhatsApp dan buka semula WhatsApp Desktop",
            ):
                self.assertIsNotNone(find_skill_desktop_app(phrase, skills), phrase)

            self.assertIsNone(find_skill_desktop_app("buka whatsapp web", skills))
            self.assertEqual(
                find_skill_url("boleh tak buka fcc?", skills)[0],
                "https://www.freecodecamp.org/",
            )

            ctx = load_relevant_skills("boleh tak buka whatsapp?", skills, max_chars=2000)
            self.assertIn("WhatsApp Desktop", ctx)
            self.assertIn("WhatsApp.Root.exe", ctx)  # kandungan penuh, bukan ringkasan

    def test_desktop_app_skill_overrides_browser_shortcut(self) -> None:
        """'buka whatsapp' must launch WhatsApp Desktop, not WhatsApp Web."""
        from desktop_launcher import launch_desktop_app
        from skill_learner import find_skill_desktop_app

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = _make_settings(root)
            skills = cfg.memory_root / "skills"
            skills.mkdir(parents=True, exist_ok=True)
            (skills / "learned-buka-whatsapp-desktop.md").write_text(
                "# Skill Dipelajari: Buka WhatsApp Desktop\n\n"
                "Laluan: `C:\\Program Files\\WindowsApps\\Paket_1.0_x64__abc\\WhatsApp.Root.exe`\n"
                "Nota: jangan guna WhatsApp Web dalam browser.\n",
                encoding="utf-8",
            )

            hit = find_skill_desktop_app("buka whatsapp", skills)
            self.assertIsNotNone(hit)
            self.assertTrue(hit[0].lower().endswith("whatsapp.root.exe"))
            # Permintaan web dikecualikan daripada laluan desktop.
            self.assertIsNone(find_skill_desktop_app("buka whatsapp web", skills))
            self.assertIsNone(find_skill_desktop_app("buka whatsapp dalam browser", skills))

            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            brain = AgentBrain(cfg, mm, bridge)

            with (
                patch("agent_brain.launch_desktop_app") as app_mock,
                patch("agent_brain.open_in_plain_chrome") as plain_mock,
                patch.object(bridge, "launch_local_system") as pw_mock,
            ):
                app_mock.return_value = (True, "dibuka desktop")
                brain._handle_memory_or_shortcut("buka whatsapp")
            app_mock.assert_called_once()
            plain_mock.assert_not_called()
            pw_mock.assert_not_called()

            # Permintaan web kekal melalui Playwright (profil log masuk).
            with (
                patch("agent_brain.launch_desktop_app") as app_mock2,
                patch.object(bridge, "launch_local_system") as pw_mock2,
            ):
                pw_mock2.return_value.message = "dibuka web"
                brain._handle_memory_or_shortcut("buka whatsapp web")
            app_mock2.assert_not_called()
            pw_mock2.assert_called_once_with("playwright_saham", target_url="https://web.whatsapp.com/")

        ok, msg = launch_desktop_app(r"C:\tidak\wujud\app.exe")
        self.assertFalse(ok)
        self.assertIn("tidak dijumpai", msg)
        ok2, msg2 = launch_desktop_app("")
        self.assertFalse(ok2)

    def test_desktop_launcher_handles_appsfolder_and_missing_path(self) -> None:
        from desktop_launcher import is_appsfolder_target, launch_desktop_app

        self.assertTrue(is_appsfolder_target("shell:AppsFolder\\Pkg_cv1!App"))
        with (
            patch("desktop_launcher.subprocess.Popen") as popen,
            patch("desktop_launcher.restart_if_hidden", return_value=False),
        ):
            ok, _msg = launch_desktop_app("shell:AppsFolder\\Pkg_cv1!App")
        self.assertTrue(ok)
        popen.assert_called_once()

        with tempfile.TemporaryDirectory() as td:
            exe = Path(td) / "dummy.exe"
            exe.write_bytes(b"MZ")
            with (
                patch("desktop_launcher.os.startfile", create=True) as startfile,
                patch("desktop_launcher.restart_if_hidden", return_value=False),
            ):
                ok, msg = launch_desktop_app(str(exe))
            self.assertTrue(ok)
            self.assertIn("dummy.exe", msg)
            startfile.assert_called_once_with(str(exe))

    def test_desktop_launcher_kills_hidden_process_then_reopens(self) -> None:
        """Stuck background app (no window) must be killed before relaunch."""
        from desktop_launcher import launch_desktop_app, restart_if_hidden, _find_hidden_processes

        exe = r"C:\Program Files\WindowsApps\Paket\WhatsApp.Root.exe"
        with (
            patch("desktop_launcher.is_appsfolder_target", return_value=False),
            patch("desktop_launcher._find_hidden_processes", return_value=[8864]) as find,
            patch("desktop_launcher._pid_alive", return_value=False),
        ):
            self.assertTrue(restart_if_hidden(exe))
            find.assert_called_once_with("WhatsApp.Root.exe")
        # Proses dengan tetingkap (handle != 0) tidak dibunuh.
        with patch("desktop_launcher._find_hidden_processes", return_value=[]):
            self.assertFalse(restart_if_hidden(exe))

        with (
            patch("desktop_launcher.os.path.isfile", return_value=True),
            patch("desktop_launcher.restart_if_hidden", return_value=True) as restart,
            patch("desktop_launcher.os.startfile", create=True) as startfile,
        ):
            ok, msg = launch_desktop_app(exe)
        self.assertTrue(ok)
        restart.assert_called_once_with(exe)
        startfile.assert_called_once_with(exe)
        self.assertIn("semula", msg)

        # AppsFolder (MSIX/Store) juga restart proses tersangkut ikut nama pakej.
        with (
            patch("desktop_launcher.is_appsfolder_target", return_value=True),
            patch("desktop_launcher._find_hidden_processes", return_value=[8864]) as find,
            patch("desktop_launcher._pid_alive", return_value=False),
        ):
            self.assertTrue(
                restart_if_hidden("shell:AppsFolder\\5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App")
            )
            find.assert_called_once_with("5319275A.WhatsAppDesktop_cv1g1gvanyjgm")

        # Nama pakej dipadankan ikut publisherHash dalam laluan WindowsApps.
        with patch("desktop_launcher.subprocess.run") as run:
            run.return_value = SimpleNamespace(stdout="", stderr="")
            self.assertEqual(
                _find_hidden_processes("5319275A.WhatsAppDesktop_cv1g1gvanyjgm"), []
            )
        ps_cmd = run.call_args[0][0][-1]
        self.assertIn("*cv1g1gvanyjgm*", ps_cmd)

    def test_heavy_task_falls_back_to_deepseek_when_agy_exhausted(self) -> None:
        """Quota/auth failures from Antigravity CLI must fall back to DeepSeek."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = _make_settings(root)
            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            bridge.send_to_antigravity = MagicMock(
                return_value=BridgeResult(False, "Baki kuota Antigravity sudah habis", "AGY_EXIT:1")
            )
            fake_interp = SimpleNamespace(
                llm=SimpleNamespace(model="", api_base="", api_key="", supports_functions=True),
                auto_run=False,
                custom_instructions="",
                messages=[],
                chat=lambda cmd, display=False, stream=False: [
                    {"role": "assistant", "type": "message", "content": "Siap dibuat oleh DeepSeek"}
                ],
            )
            brain = AgentBrain(cfg, mm, bridge, interpreter_obj=fake_interp)

            result = brain.process_command("Baiki ralat dalam skrip main.py")
            self.assertIn("DeepSeek", result)
            bridge.send_to_antigravity.assert_called_once()

            bridge.send_to_antigravity = MagicMock(
                return_value=BridgeResult(False, "Antigravity CLI melebihi had masa 180 saat", "AGY_TIMEOUT")
            )
            timeout_res = brain.process_command("Baiki ralat dalam skrip main.py")
            self.assertIn("had masa", timeout_res)
            self.assertNotIn("DeepSeek", timeout_res)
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


class TestCustomPythonToggle(unittest.TestCase):
    """`USE_CUSTOM_PYTHON` (.env) menghidup/mematikan seluruh lapisan python custom."""

    def _off(self, cfg):
        return cfg.__class__(**{**cfg.__dict__, "use_custom_python": False})

    def test_on_by_default_and_guide_lists_custom_scripts(self) -> None:
        from config import build_system_prompt
        from custom_python import build_custom_python_guide, is_custom_python_enabled

        with tempfile.TemporaryDirectory() as td:
            cfg = _make_settings(Path(td))
            self.assertTrue(is_custom_python_enabled(cfg))
            guide = build_custom_python_guide(cfg, Path(td) / "cua")
            self.assertIn("cdp_chart_tool.py", guide)
            self.assertIn("buka_browser_threads.py", guide)
            self.assertIn("Output CUA", guide)
            self.assertNotIn("MOD TANPA PYTHON CUSTOM", guide)
            self.assertIn("cdp_chart_tool.py", build_system_prompt(cfg, ""))

    def test_off_removes_custom_scripts_from_prompt_but_keeps_skills(self) -> None:
        from config import build_system_prompt
        from custom_python import build_custom_python_guide, is_custom_python_enabled

        with tempfile.TemporaryDirectory() as td:
            cfg = self._off(_make_settings(Path(td)))
            self.assertFalse(is_custom_python_enabled(cfg))
            guide = build_custom_python_guide(cfg, Path(td) / "cua")
            self.assertIn("MOD TANPA PYTHON CUSTOM", guide)
            self.assertNotIn("cdp_chart_tool.py", guide)
            self.assertNotIn("buka_browser_login.py", guide)
            prompt = build_system_prompt(cfg, "[Indeks Skill]")
            self.assertIn("MOD TANPA PYTHON CUSTOM", prompt)
            self.assertNotIn("cdp_chart_tool.py", prompt)
            self.assertNotIn("buka_browser_threads.py", prompt)
            self.assertIn("OUTPUT CUA", prompt)
            self.assertIn("SKILL ABU HANIFAH", prompt)

    def test_env_flag_parsed_from_environment(self) -> None:
        import os
        from config import load_settings

        with tempfile.TemporaryDirectory() as td:
            with patch.dict(os.environ, {"USE_CUSTOM_PYTHON": "false"}):
                self.assertFalse(load_settings(Path(td) / ".env").use_custom_python)
            with patch.dict(os.environ, {"USE_CUSTOM_PYTHON": "true"}):
                self.assertTrue(load_settings(Path(td) / ".env").use_custom_python)

    def test_off_bypasses_custom_python_shortcuts(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = self._off(_make_settings(Path(td)))
            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            brain = AgentBrain(cfg, mm, bridge)
            with (
                patch("agent_brain.open_in_plain_chrome") as plain_mock,
                patch("agent_brain.capture_active_screen") as shot_mock,
                patch("agent_brain.run_research") as research_mock,
            ):
                for phrase in ("buka gemini", "snapshot", "research cara kerja panel solar"):
                    self.assertIsNone(brain._handle_memory_or_shortcut(phrase), phrase)
            plain_mock.assert_not_called()
            shot_mock.assert_not_called()
            research_mock.assert_not_called()

    def test_off_keeps_memory_and_skill_shortcuts(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = self._off(_make_settings(Path(td)))
            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            brain = AgentBrain(cfg, mm, bridge)
            self.assertIn("Belum ada skill", brain._handle_memory_or_shortcut("senarai skill"))


if __name__ == "__main__":
    unittest.main()
