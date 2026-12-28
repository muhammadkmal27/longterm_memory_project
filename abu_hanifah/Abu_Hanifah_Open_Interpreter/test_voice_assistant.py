"""Offline unit tests for Abu Hanifah Open Interpreter Voice Assistant."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import tempfile
import unittest
import numpy as np

from agent_brain import AgentBrain, clean_text_for_tts
from antigravity_bridge import AntigravityBridge
from config import BASE_DIR, Settings, build_system_prompt, load_settings
from persistent_memory import MemoryManager, sanitize_memory_text
from audio_capture import consume_space_press
from voice_io import detect_wake_word, record_until_silence


def _make_settings(tmp_dir: Path) -> Settings:
    return Settings(
        deepseek_api_key="sk-test-placeholder-only",
        deepseek_api_base="https://api.deepseek.com",
        deepseek_model="deepseek/deepseek-chat",
        voice_mode="classic",
        gemini_api_key="",
        gemini_live_model="gemini-3.1-flash-live-preview",
        gemini_live_voice="Orus",
        tts_voice="ms-MY-OsmanNeural",
        stt_engine="auto",
        whisper_model="small",
        whisper_language="ms",
        whisper_device="cpu",
        whisper_compute_type="int8",
        wake_word="abu hanifah",
        auto_run_safe_commands=True,
        voice_barge_in=True,
        memory_root=tmp_dir,
        workspace_root=tmp_dir,
        local_memory_file=tmp_dir / "memory_store.json",
    )


class TestVoiceAssistantModules(unittest.TestCase):
    """Covers prompt rules, persistent memory, wake word, VAD, safety, and bridge."""

    def test_system_prompt_bans_indonesian_and_enforces_safety(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = _make_settings(Path(td))
            prompt = build_system_prompt(cfg, "Nota memori ujian")
            self.assertIn("BAHASA MELAYU MALAYSIA SAHAJA", prompt)
            self.assertIn("DILARANG SAMA SEKALI", prompt)
            self.assertNotIn("Anda pasti mahu saya padam", prompt)
            self.assertIn("Nota memori ujian", prompt)
            # Peraturan output cua: hanya dalam Abu_Hanifah_Open_Interpreter\cua
            self.assertIn("OUTPUT CUA", prompt)
            self.assertIn(str(BASE_DIR / "cua"), prompt)
            strict_cfg = cfg.__class__(**{**cfg.__dict__, "require_destructive_confirmation": True})
            self.assertIn("Anda pasti mahu saya padam", build_system_prompt(strict_cfg, ""))

    def test_clean_text_for_tts_strips_markdown_and_indonesian(self) -> None:
        raw = (
            "## Status\n**Baik Tuan**, sistem *dah* boleh jalan `python main.py`.\n"
            "```python\nprint('secret')\n```\n"
            "Nanti enggak bisa cek gimana kapan banget udah aja."
        )
        cleaned = clean_text_for_tts(raw)
        self.assertNotIn("```", cleaned)
        self.assertNotIn("**", cleaned)
        self.assertNotIn("##", cleaned)
        self.assertIn("Kod telah selesai diproses.", cleaned)
        for forbidden in ("bisa", "enggak", "gimana", "kapan", "banget", "udah"):
            self.assertNotRegex(cleaned.lower(), rf"\b{forbidden}\b")

    def test_detect_wake_word_variants_and_inline_command(self) -> None:
        self.assertEqual(detect_wake_word("Abu Hanifah"), (True, ""))
        self.assertEqual(
            detect_wake_word("Abu Hanifa, hidupkan monitor saham"),
            (True, "hidupkan monitor saham"),
        )
        self.assertEqual(
            detect_wake_word("Tolong abuhanifah semak watchlist"),
            (True, "semak watchlist"),
        )
        self.assertEqual(detect_wake_word("Buka fail explorer"), (False, ""))

    def test_vad_record_stops_after_speech_and_silence(self) -> None:
        noise_chunk = np.full((4000, 1), 0.0003, dtype=np.float32)
        speech_chunk = np.full((4000, 1), 0.006, dtype=np.float32)
        silence_chunk = np.full((4000, 1), 0.0002, dtype=np.float32)
        sequence = [noise_chunk, speech_chunk, speech_chunk] + [silence_chunk] * 8

        class FakeStream:
            def __init__(self, **kwargs) -> None:
                self.idx = 0

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, block_size):
                chunk = sequence[min(self.idx, len(sequence) - 1)]
                self.idx += 1
                return chunk, False

        with patch("sounddevice.InputStream", FakeStream):
            audio = record_until_silence(
                sample_rate=16000,
                silence_seconds=0.75,
                max_seconds=5.0,
                rms_threshold=0.0022,
                chunk_seconds=0.25,
            )
        self.assertGreater(audio.size, 0)
        self.assertEqual(audio.ndim, 1)

    def test_audio_normalization_boosts_quiet_mic_and_caps_gain(self) -> None:
        from audio_capture import is_whisper_hallucination, normalize_voice_audio

        quiet_voice = np.full(1000, 0.015, dtype=np.float32)
        self.assertAlmostEqual(float(np.max(np.abs(normalize_voice_audio(quiet_voice)))), 0.33, places=2)
        ultra_quiet = np.full(1000, 0.005, dtype=np.float32)
        self.assertAlmostEqual(float(np.max(np.abs(normalize_voice_audio(ultra_quiet)))), 0.11, places=2)
        room_hiss = np.full(1000, 0.0002, dtype=np.float32)
        self.assertAlmostEqual(float(np.max(np.abs(normalize_voice_audio(room_hiss)))), 0.0002, places=4)
        self.assertTrue(is_whisper_hallucination("Terima kasih kerana menonton."))
        self.assertTrue(is_whisper_hallucination("うるさい。"))
        self.assertFalse(is_whisper_hallucination("Abu Hanifah buka terminal"))

    def test_consume_space_press_drains_queued_repeats(self) -> None:
        queued = [b" ", b" ", b" ", b"x"]

        class FakeMsvcrt:
            @staticmethod
            def kbhit() -> bool:
                return bool(queued)

            @staticmethod
            def getch() -> bytes:
                return queued.pop(0)

        with patch("audio_capture.msvcrt", FakeMsvcrt):
            self.assertTrue(consume_space_press())
            self.assertEqual(queued, [])
            self.assertFalse(consume_space_press())

    def test_wait_or_interrupt_speech_detects_space_without_worker_stealing(self) -> None:
        from voice_io import VoiceEngine
        import threading

        with tempfile.TemporaryDirectory() as td:
            ve = VoiceEngine(_make_settings(Path(td)))
            alive = threading.Event()
            alive.set()

            class FakeThread:
                def is_alive(self) -> bool:
                    return alive.is_set() and not ve._speaking_stop.is_set()

            ve._playback_thread = FakeThread()
            with patch("voice_io.consume_space_press", side_effect=[False, True]):
                src = ve.wait_or_interrupt_speech(None)
            self.assertEqual(src, "space")
            self.assertTrue(ve._speaking_stop.is_set())

    def test_auto_stt_uses_google_first_and_falls_back_to_whisper(self) -> None:
        from voice_io import VoiceEngine

        with tempfile.TemporaryDirectory() as td:
            ve = VoiceEngine(_make_settings(Path(td)))
            sample = np.full(1600, 0.05, dtype=np.float32)
            with patch.object(ve, "_transcribe_google", return_value=(True, "buka watchlist")):
                self.assertEqual(ve.transcribe(sample), "buka watchlist")
            with (
                patch.object(ve, "_transcribe_google", return_value=(False, "")),
                patch.object(ve, "_transcribe_whisper", return_value="semak saham"),
            ):
                self.assertEqual(ve.transcribe(sample), "semak saham")

    def test_persistent_memory_read_write_and_redaction(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "master-memory.md").write_text("# Master\nAbu Hanifah", encoding="utf-8")
            (root / "session").mkdir()
            (root / "session" / "current-session.md").write_text(
                "# Session\n\n## Status\n- Aktif\n", encoding="utf-8"
            )
            mm = MemoryManager(root, root / "memory_store.json")
            msg = mm.save_fact("Jangan lupa kunci sk-secretkey1234567890abcd ini")
            self.assertIn("REDACTED", msg.upper())
            self.assertNotIn("sk-secretkey", msg)
            skill_files = list((root / "skills").glob("learned-*.md"))
            self.assertEqual(len(skill_files), 1)
            self.assertNotIn("sk-secretkey", skill_files[0].read_text(encoding="utf-8"))

            ctx = mm.load_memory_context()
            self.assertIn("[Master Memory]", ctx)
            self.assertIn("[Memori Suara Terkini]", ctx)
            session_txt = (root / "session" / "current-session.md").read_text(encoding="utf-8")
            self.assertIn("Memori Pembantu Suara", session_txt)
            self.assertNotIn("sk-secretkey", session_txt)

    def test_agent_brain_destructive_confirmation_and_routing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = _make_settings(Path(td))
            mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
            bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
            fake_interp = SimpleNamespace(
                llm=SimpleNamespace(model="", api_base="", api_key="", supports_functions=True),
                auto_run=False,
                custom_instructions="",
                messages=[],
                chat=MagicMock(return_value=[{"role": "assistant", "type": "message", "content": "Fail **berjaya** disemak."}]),
            )
            brain = AgentBrain(cfg, mm, bridge, interpreter_obj=fake_interp)

            direct_del = brain.process_command("Tolong padam folder temp lama")
            self.assertEqual(direct_del, "Fail berjaya disemak.")
            fake_interp.chat.assert_called_once()

            strict_cfg = cfg.__class__(**{**cfg.__dict__, "require_destructive_confirmation": True})
            strict_brain = AgentBrain(strict_cfg, mm, bridge, interpreter_obj=fake_interp)
            warn = strict_brain.process_command("Tolong padam folder temp lama")
            self.assertIn("pasti", warn.lower())
            self.assertIn("dibatalkan", strict_brain.process_command("batalkan").lower())
            self.assertIn("skill baharu", brain.process_command("ingat ni Tuan suka suara Yasmin").lower())
            self.assertEqual(brain.process_command("Semak penggunaan CPU sekarang"), "Fail berjaya disemak.")

    def test_antigravity_bridge_and_secret_sanitizer(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            saham = root / "Abu_Hanifah_Saham"
            saham.mkdir()
            (saham / "watchlist_harian.md").write_text("# Watchlist\n1. SIME RM2.01", encoding="utf-8")
            bridge = AntigravityBridge(root, root)
            wl = bridge.read_watchlist_summary()
            self.assertTrue(wl.ok)
            self.assertIn("SIME", wl.message)

            with patch.dict("os.environ", {}, clear=True), patch("antigravity_bridge.find_agy_executable", return_value=None):
                res = bridge.send_to_antigravity("Semak status")
                self.assertFalse(res.ok)
                self.assertEqual(res.detail, "AGY_NOT_FOUND")

        self.assertEqual(sanitize_memory_text("key sk-1234567890abcdefg"), "key [REDACTED_SECRET]")


if __name__ == "__main__":
    unittest.main()
