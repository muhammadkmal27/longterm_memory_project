"""Unit tests for restricted GUI control and skill-aware task routing."""

from __future__ import annotations

from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

import gui_control
from antigravity_bridge import AntigravityBridge, BridgeResult
from agent_brain import AgentBrain
from gui_control import (
    GuiAction,
    GuiControlUnavailable,
    execute_gui_action,
    handle_gui_command,
    parse_gui_command,
)
from persistent_memory import MemoryManager
from skill_learner import build_skill_catalogue, find_confident_skill, load_confident_skills
from task_router import classify_task_route, extract_explicit_mode, is_general_web_task
from test_voice_assistant import _make_settings


class FakePin:
    """Backend palsu: merekod panggilan tanpa menyentuh desktop sebenar."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, object]] = []

    def scroll(self, clicks: int) -> None:
        self.calls.append(("scroll", clicks))

    def press(self, key: str) -> None:
        self.calls.append(("press", key))


class TestGuiControl(unittest.TestCase):
    def test_natural_and_action_name_phrases(self) -> None:
        positive = {
            "scroll bawah": GuiAction("scroll_bawah"),
            "scroll_bawah": GuiAction("scroll_bawah"),
            "tolong scroll ke atas sikit": GuiAction("scroll_atas"),
            "boleh tak skrol bawah": GuiAction("scroll_bawah"),
            "next slide": GuiAction("next_slide"),
            "sila tukar slaid seterusnya": GuiAction("next_slide"),
            "previous_slide": GuiAction("previous_slide"),
            "slaid sebelumnya": GuiAction("previous_slide"),
            "tekan kekunci kanan": GuiAction("press_key", "right"),
            "tekan butang kiri": GuiAction("press_key", "left"),
            "tekan anak panah atas": GuiAction("press_key", "up"),
            "tekan space": GuiAction("press_key", "space"),
            "press_key(pagedown)": GuiAction("press_key", "pagedown"),
            "tekan enter": GuiAction("press_key", "enter"),
        }
        for text, expected in positive.items():
            self.assertEqual(parse_gui_command(text), expected, text)

    def test_questions_negations_and_unsafe_keys_are_rejected(self) -> None:
        rejected = [
            "jangan scroll bawah",
            "macam mana nak scroll bawah",
            "apa itu next slide",
            "boleh ke tekan enter",
            "scroll kanan",
            "tekan a",
            "tekan huruf a",
            "tekan delete",
            "tekan backspace",
            "tekan ctrl c",
            "tekan alt f4",
            "tekan win r",
            "taip hello world",
            "klik butang beli",
            "",
        ]
        for text in rejected:
            self.assertIsNone(parse_gui_command(text), text)

    def test_execute_calls_only_whitelisted_navigation(self) -> None:
        driver = FakePin()
        for action in (
            GuiAction("scroll_atas"),
            GuiAction("scroll_bawah"),
            GuiAction("next_slide"),
            GuiAction("previous_slide"),
            GuiAction("press_key", "pagedown"),
        ):
            execute_gui_action(action, backend=driver)
        self.assertEqual(
            driver.calls,
            [
                ("scroll", gui_control.SCROLL_NOTCHES),
                ("scroll", -gui_control.SCROLL_NOTCHES),
                ("press", "right"),
                ("press", "left"),
                ("press", "pagedown"),
            ],
        )

    def test_invalid_action_or_key_never_reaches_driver(self) -> None:
        driver = FakePin()
        for action in (
            GuiAction("click", "left"),
            GuiAction("type", "hello"),
            GuiAction("press_key", "delete"),
            GuiAction("press_key", "ctrl c"),
            GuiAction("scroll_bawah", "right"),
        ):
            with self.assertRaises(ValueError, msg=repr(action)):
                execute_gui_action(action, backend=driver)
        self.assertEqual(driver.calls, [])

    def test_handle_and_missing_dependency_are_graceful(self) -> None:
        driver = FakePin()
        self.assertIsNone(handle_gui_command("apa khabar", backend=driver))
        self.assertEqual(handle_gui_command("next slide", backend=driver), "Baik Tuan, slaid seterusnya.")
        with patch.object(gui_control, "_load_pyautogui", side_effect=GuiControlUnavailable("tiada pyautogui")):
            reply = handle_gui_command("scroll bawah")
        self.assertIn("pyautogui", reply)
        self.assertIn("belum tersedia", reply)


class TestSkillConfidenceAndRouting(unittest.TestCase):
    def test_explicit_modes_and_web_fallback(self) -> None:
        explicit = extract_explicit_mode("Guna Playwright: buka Shopee, baca komen dan tambah ke troli")
        self.assertEqual(explicit.name, "playwright")
        self.assertIn("Shopee", explicit.payload)
        self.assertEqual(extract_explicit_mode("Abu Hanifah, guna GUI: next slide").name, "gui")
        self.assertEqual(extract_explicit_mode("Guna skill: buka Gemini").name, "skill")
        self.assertEqual(classify_task_route("Buka Shopee dan baca komen produk ini"), "playwright")
        self.assertEqual(classify_task_route("Guna GUI: next slide"), "gui")
        self.assertEqual(classify_task_route("Baiki kod berbilang fail"), "heavy")
        self.assertEqual(classify_task_route("Semak penggunaan RAM sekarang"), "light")
        self.assertFalse(is_general_web_task("Macam mana nak buka Shopee?"))
        self.assertFalse(is_general_web_task("Baca watchlist harian"))

    def test_confident_skill_only_injects_matching_title(self) -> None:
        from skill_learner import save_learned_skill

        with tempfile.TemporaryDirectory() as td:
            skills = Path(td) / "skills"
            save_learned_skill(
                skills, "Post Threads Saham",
                "1. Semak watchlist\n2. Guna skrip post_threads_saham.py untuk hantar.",
            )
            save_learned_skill(
                skills, "Matikan Windows (Shutdown)",
                "1. Jalankan shutdown /s /t 0 untuk shutdown.",
            )
            matched = find_confident_skill("tolong post threads", skills)
            self.assertIsNotNone(matched)
            self.assertEqual(matched.name, "learned-post-threads-saham.md")
            self.assertIn("post_threads_saham.py", load_confident_skills("tolong post threads", skills))
            # Dua kata generik dalam tajuk lain tidak boleh menawan tugasan Shopee.
            self.assertIsNone(find_confident_skill("baca komen Shopee", skills))
            self.assertEqual(load_confident_skills("baca komen Shopee", skills), "")
            # Kata kunci khusus dalam permintaan dua kata masih boleh dipadankan.
            self.assertIsNotNone(find_confident_skill("shutdown laptop", skills))

    def test_catalogue_is_titles_only_and_can_skip_meta(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            skills = Path(td) / "skills"
            skills.mkdir()
            (skills / "learned-buka-fcc.md").write_text(
                "# Skill Dipelajari: Buka FCC\n\nLaluan rahsia fail: C:\\contoh\\fcc.py\n",
                encoding="utf-8",
            )
            (skills / "learned-sentiasa-rujuk-skill.md").write_text(
                "# Skill Dipelajari: Sentiasa Rujuk Skill\n\nMeta.\n", encoding="utf-8"
            )
            catalogue = build_skill_catalogue(skills)
            self.assertIn("- Buka FCC", catalogue)
            self.assertNotIn("Laluan rahsia", catalogue)
            self.assertNotIn("learned-buka-fcc.md", catalogue)
            self.assertNotIn("Sentiasa Rujuk Skill", catalogue)


class TestAgentBrainNewRoutes(unittest.TestCase):
    def _brain(self, root: Path, fake_chat=None):
        cfg = _make_settings(root)
        mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
        bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
        chat = fake_chat or MagicMock(
            return_value=[{"role": "assistant", "type": "message", "content": "Siap."}]
        )
        fake_interp = SimpleNamespace(
            llm=SimpleNamespace(model="", api_base="", api_key="", supports_functions=True),
            auto_run=False,
            custom_instructions="",
            messages=[],
            chat=chat,
        )
        return cfg, AgentBrain(cfg, mm, bridge, interpreter_obj=fake_interp), bridge, fake_interp

    def test_gui_commands_bypass_model_completely(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg, brain, _bridge, fake = self._brain(Path(td))
            driver = FakePin()
            with patch.object(gui_control, "_load_pyautogui", return_value=driver):
                reply = brain.process_command("tolong scroll bawah")
                explicit = brain.process_command("Guna GUI: next slide")
                unsupported = brain.process_command("Guna GUI: klik butang beli")
            self.assertEqual(reply, "Baik Tuan, saya scroll ke bawah.")
            self.assertEqual(explicit, "Baik Tuan, slaid seterusnya.")
            self.assertIn("tidak disokong", unsupported)
            self.assertEqual(
                driver.calls,
                [("scroll", -gui_control.SCROLL_NOTCHES), ("press", "right")],
            )
            fake.chat.assert_not_called()

    def test_explicit_playwright_overrides_skills(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg, brain, bridge, fake = self._brain(Path(td))
            bridge.send_playwright_task = MagicMock(return_value=BridgeResult(True, "Siap guna Playwright."))
            reply = brain.process_command(
                "Guna Playwright: buka Shopee, baca komen dan tambah produk ke troli"
            )
            self.assertEqual(reply, "Siap guna Playwright.")
            bridge.send_playwright_task.assert_called_once_with(
                "buka Shopee, baca komen dan tambah produk ke troli"
            )
            fake.chat.assert_not_called()

    def test_general_web_task_defaults_to_playwright(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg, brain, bridge, fake = self._brain(Path(td))
            bridge.send_playwright_task = MagicMock(return_value=BridgeResult(True, "Selesai baca komen."))
            bridge.send_to_antigravity = MagicMock(return_value=BridgeResult(True, "Tidak sepatutnya."))
            reply = brain.process_command("Buka Shopee dan baca komen produk ini")
            self.assertEqual(reply, "Selesai baca komen.")
            bridge.send_playwright_task.assert_called_once()
            bridge.send_to_antigravity.assert_not_called()
            fake.chat.assert_not_called()

    def test_confident_repeated_web_skill_still_wins_over_default_playwright(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            skills = root / "skills"
            skills.mkdir()
            (skills / "learned-post-threads-saham.md").write_text(
                "# Skill Dipelajari: Post Threads Saham\n\n"
                "Guna skrip post_threads_saham.py untuk hantar jawapan berulang.\n",
                encoding="utf-8",
            )
            captured: dict[str, str] = {}

            def fake_chat(prompt, display=False, stream=False):
                captured["prompt"] = prompt
                return [{"role": "assistant", "type": "message", "content": "Siap guna skill Threads."}]

            cfg, brain, bridge, _fake = self._brain(root, fake_chat=fake_chat)
            bridge.send_playwright_task = MagicMock(return_value=BridgeResult(True, "Tidak sepatutnya."))
            reply = brain.process_command("boleh tak post threads")
            self.assertEqual(reply, "Siap guna skill Threads.")
            bridge.send_playwright_task.assert_not_called()
            self.assertIn("post_threads_saham.py", captured["prompt"])
            self.assertIn("MESTI DIIKUT SEPENUHNYA", captured["prompt"])

    def test_playwright_fallback_directs_oi_to_playwright_without_old_skills(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            skills = root / "skills"
            skills.mkdir()
            (skills / "learned-baca-komen-threads.md").write_text(
                "# Skill Dipelajari: Baca Komen Threads\n\nGuna skrip comments_lama.py sahaja.\n",
                encoding="utf-8",
            )
            captured: dict[str, str] = {}

            def fake_chat(prompt, display=False, stream=False):
                captured["prompt"] = prompt
                return [{"role": "assistant", "type": "message", "content": "Siap guna Playwright."}]

            cfg, brain, bridge, fake = self._brain(root, fake_chat=fake_chat)
            bridge.send_playwright_task = MagicMock(
                return_value=BridgeResult(False, "agy tiada", "AGY_NOT_FOUND")
            )
            reply = brain.process_command("Baca komen Shopee dan tambah produk ke troli")
            self.assertEqual(reply, "Siap guna Playwright.")
            self.assertIn("[MOD PLAYWRIGHT", captured["prompt"])
            self.assertNotIn("comments_lama.py", captured["prompt"])
            self.assertNotIn("[MOD TUGASAN UMUM]", captured["prompt"])

    def test_general_light_task_gets_no_forced_old_skill(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            skills = root / "skills"
            skills.mkdir()
            (skills / "learned-baca-komen-threads.md").write_text(
                "# Skill Dipelajari: Baca Komen Threads\n\nGuna skrip comments_lama.py sahaja.\n",
                encoding="utf-8",
            )
            captured: dict[str, str] = {}

            def fake_chat(prompt, display=False, stream=False):
                captured["prompt"] = prompt
                return [{"role": "assistant", "type": "message", "content": "Siap tugasan baharu."}]

            cfg, brain, _bridge, _fake = self._brain(root, fake_chat=fake_chat)
            # Uji suntikan konteks OI secara langsung (laluan web biasa sudah
            # dihalakan ke Playwright oleh process_command).
            reply = brain._execute_interpreter("Baca komen Shopee dan tambah produk ke troli")
            self.assertEqual(reply, "Siap tugasan baharu.")
            self.assertIn("[MOD TUGASAN UMUM]", captured["prompt"])
            self.assertIn("JANGAN paksa guna skrip", captured["prompt"])
            self.assertNotIn("comments_lama.py", captured["prompt"])

    def test_explicit_skill_mode_requires_and_injects_confident_skill(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            skills = root / "skills"
            skills.mkdir()
            (skills / "learned-matikan-windows.md").write_text(
                "# Skill Dipelajari: Matikan Windows (Shutdown)\n\n"
                "## Langkah\n1. Jalankan shutdown /s /t 0 untuk shutdown.\n",
                encoding="utf-8",
            )
            captured: dict[str, str] = {}

            def fake_chat(prompt, display=False, stream=False):
                captured["prompt"] = prompt
                return [{"role": "assistant", "type": "message", "content": "Siap guna skill."}]

            cfg, brain, _bridge, _fake = self._brain(root, fake_chat=fake_chat)
            missing = brain.process_command("Guna skill: buka Shopee dan baca komen")
            self.assertIn("tiada skill yang padan dengan yakin", missing.lower())
            self.assertNotIn("prompt", captured)
            reply = brain.process_command("Guna skill: shutdown laptop")
            self.assertEqual(reply, "Siap guna skill.")
            self.assertIn("MESTI DIIKUT SEPENUHNYA", captured["prompt"])
            self.assertIn("shutdown /s /t 0", captured["prompt"])

    def test_playwright_agy_prompt_has_mode_and_no_old_skills(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            skills = root / "skills"
            skills.mkdir()
            (skills / "learned-baca-komen-threads.md").write_text(
                "# Skill Dipelajari: Baca Komen Threads\n\nGuna skrip comments_lama.py sahaja.\n",
                encoding="utf-8",
            )
            bridge = AntigravityBridge(root, root)
            captured: dict[str, object] = {}

            def fake_run(prompt, *args, **kwargs):
                captured["prompt"] = prompt
                return True, "Selesai guna Playwright MCP.", ""

            with (
                patch("antigravity_bridge.find_agy_executable", return_value="C:\\agy\\agy.exe"),
                patch("antigravity_bridge.run_agy_cli", side_effect=fake_run) as run_mock,
            ):
                res = bridge.send_playwright_task("Baca komen Shopee dan tambah ke troli")
            self.assertTrue(res.ok)
            run_mock.assert_called_once()
            self.assertIn("[MOD PLAYWRIGHT", captured["prompt"])
            self.assertIn("baca komen shopee", captured["prompt"].lower())
            self.assertNotIn("comments_lama.py", captured["prompt"])

            with patch("antigravity_bridge.find_agy_executable", return_value=None):
                missing = bridge.send_playwright_task("Baca komen Shopee")
            self.assertFalse(missing.ok)
            self.assertEqual(missing.detail, "AGY_NOT_FOUND")


if __name__ == "__main__":
    unittest.main()
