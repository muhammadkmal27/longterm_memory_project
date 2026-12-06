"""Unit tests for Phase 3: checkpoint rollback, skill learner, and zero-trust Telegram bot."""

import asyncio
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import MagicMock

from agent_brain import AgentBrain
from antigravity_bridge import AntigravityBridge, BridgeResult
from checkpoint_manager import create_checkpoint, list_checkpoints, rollback_last_checkpoint
from config import BASE_DIR
from persistent_memory import MemoryManager
from skill_learner import list_skills, load_learned_skill_summary, load_relevant_skills, maybe_auto_save_skill, save_learned_skill
from telegram_bridge import TelegramRemoteBridge, is_authorized_chat
from test_voice_assistant import _make_settings


class TestHermesAndOpenClawFeatures(unittest.TestCase):
    """Covers checkpoint rollback, self-learning skills, and Zero-Trust Telegram access."""

    def test_checkpoint_and_rollback_skips_secrets_and_restores_code(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".env").write_text("DEEPSEEK_API_KEY=secret", encoding="utf-8")
            app_py = root / "demo.py"
            app_py.write_text("print('v1')", encoding="utf-8")
            snap = create_checkpoint(root, root, label="test edit")
            self.assertIsNotNone(snap)
            self.assertFalse((snap / "files" / ".env").exists())
            self.assertEqual(len(list_checkpoints(root)), 1)

            app_py.write_text("print('broken v2')", encoding="utf-8")
            ok, msg = rollback_last_checkpoint(root, root)
            self.assertTrue(ok)
            self.assertIn("Berjaya pulihkan", msg)
            self.assertEqual(app_py.read_text(encoding="utf-8"), "print('v1')")

    def test_skill_learner_saves_redacts_blocks_traversal_and_matches(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            skills_dir = Path(td) / "skills"
            ok, msg = save_learned_skill(
                skills_dir,
                "Post Threads Saham",
                "1. Semak watchlist\n2. Jangan simpan sk-secretkey1234567890abcd",
            )
            self.assertTrue(ok)
            self.assertIn("learned-post-threads-saham.md", msg)
            self.assertIn("learned-post-threads-saham", list_skills(skills_dir))
            matched = load_relevant_skills("tolong post threads", skills_dir)
            self.assertIn("Semak watchlist", matched)
            self.assertIn("[REDACTED_SECRET]", matched)

            bad_ok, _ = save_learned_skill(skills_dir, "", "")
            self.assertFalse(bad_ok)

    def test_auto_learn_records_agy_and_brain_and_injects_into_memory(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            skills_dir = root / "skills"
            skills_dir.mkdir()
            (skills_dir / "antigravity-location.md").write_text(
                "Identiti Aplikasi: AntiGravity IDE di AppData Local Programs Antigravity IDE.", encoding="utf-8"
            )
            self.assertFalse(maybe_auto_save_skill(skills_dir, "semak status", "Semuanya beroperasi dengan baik sekarang.")[0])
            self.assertFalse(maybe_auto_save_skill(skills_dir, "Baiki kod ini", "Maaf Tuan, berlaku ralat teknikal yang tidak dijangka.")[0])

            ok_agy, _ = maybe_auto_save_skill(
                skills_dir,
                "Betulkan fungsi baca harga NESTLE di KLSE",
                "Berjaya mengemaskini fungsi cdp_chart_tool.py supaya baca quote 1m dan harian.",
                source="agy",
            )
            self.assertTrue(ok_agy)
            ok_brain, _ = maybe_auto_save_skill(
                skills_dir,
                "Lain kali bila buka AntiGravity IDE guna lokasi AppData bukan NetLimiter",
                "Baik Tuan, aplikasi AntiGravity IDE berjaya dibuka dari lokasi AppData Local Programs.",
                source="brain",
            )
            self.assertTrue(ok_brain)
            learned = [p for p in skills_dir.glob("learned-*.md")]
            self.assertEqual(len(learned), 2)

            mm = MemoryManager(root, root / "memory_store.json")
            ctx = mm.load_memory_context()
            self.assertIn("[Ilmu & Skill Dipelajari]", ctx)
            self.assertIn("antigravity-location.md", ctx)
            self.assertIn("Betulkan fungsi baca harga NESTLE", ctx)
            self.assertIn("AntiGravity IDE", load_learned_skill_summary(skills_dir))

    def test_telegram_zero_trust_deny_by_default_and_commands(self) -> None:
        self.assertFalse(is_authorized_chat(12345, ()))
        self.assertFalse(is_authorized_chat(99999, (12345,)))
        self.assertTrue(is_authorized_chat(12345, (12345,)))

        async def _scenario() -> None:
            with tempfile.TemporaryDirectory() as td:
                root = Path(td)
                (root / "skills").mkdir()
                (root / "skills" / "demo-skill.md").write_text("# Demo", encoding="utf-8")
                cfg = _make_settings(root)
                mm = MemoryManager(root, cfg.local_memory_file)
                bridge = SimpleNamespace(
                    check_capabilities=MagicMock(return_value={"agy_cli": "ok"}),
                    send_to_antigravity=MagicMock(return_value=BridgeResult(True, "Antigravity Telegram OK")),
                )
                brain = SimpleNamespace(process_command=MagicMock(return_value="Harga RM96.50"))

                unconfigured_cfg = cfg.__class__(**{**cfg.__dict__, "telegram_bot_token": "tok", "telegram_allowed_chat_ids": ()})
                locked_bot = TelegramRemoteBridge(unconfigured_cfg, brain, bridge)
                with self.assertRaises(RuntimeError):
                    await locked_bot.poll_forever()

                auth_cfg = cfg.__class__(**{**cfg.__dict__, "telegram_bot_token": "tok", "telegram_allowed_chat_ids": (777001,)})
                bot = TelegramRemoteBridge(auth_cfg, brain, bridge)
                self.assertEqual(await bot.handle_message(888999, "/status", now_ts=10.0), "")
                brain.process_command.assert_not_called()

                self.assertIn("Abu Hanifah Telegram aktif", await bot.handle_message(777001, "/start", now_ts=10.0))
                self.assertIn("Tunggu 2 saat", await bot.handle_message(777001, "/skills", now_ts=10.5))
                self.assertIn("demo-skill", await bot.handle_message(777001, "/skills", now_ts=15.0))
                self.assertIn("/confirm_rollback", await bot.handle_message(777001, "/rollback", now_ts=20.0))
                self.assertEqual(await bot.handle_message(777001, "/heavy Baiki sistem", now_ts=25.0), "Antigravity Telegram OK")
                self.assertEqual(await bot.handle_message(777001, "/price NESTLE", now_ts=30.0), "Harga RM96.50")

        asyncio.run(_scenario())


if __name__ == "__main__":
    unittest.main()
