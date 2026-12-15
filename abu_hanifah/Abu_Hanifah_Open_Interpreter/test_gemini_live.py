"""Unit tests for Gemini Live streaming client, preamp, ring buffer, and tools."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock
import asyncio
import tempfile
import unittest
import numpy as np
from google.genai import types

from config import Settings
from gemini_live_client import AdaptiveMicAGC, AudioStreamPlayer, GeminiLiveAssistant, apply_mic_preamp, build_live_tools


def _live_settings(tmp_dir: Path) -> Settings:
    return Settings(
        deepseek_api_key="sk-test-only",
        deepseek_api_base="https://api.deepseek.com",
        deepseek_model="deepseek/deepseek-chat",
        voice_mode="gemini_live",
        gemini_api_key="AIza-test-only",
        gemini_live_model="gemini-3.1-flash-live-preview",
        gemini_live_voice="Orus",
        tts_voice="ms-MY-OsmanNeural",
        stt_engine="whisper",
        whisper_model="medium",
        whisper_language="ms",
        whisper_device="auto",
        whisper_compute_type="int8",
        wake_word="abu hanifah",
        auto_run_safe_commands=True,
        voice_barge_in=False,
        memory_root=tmp_dir,
        workspace_root=tmp_dir,
        local_memory_file=tmp_dir / "memory_store.json",
    )


class TestGeminiLiveClient(unittest.TestCase):
    """Covers AudioStreamPlayer, mic preamp, live config, and tool dispatching."""

    def test_audio_stream_player_append_read_and_clear(self) -> None:
        player = AudioStreamPlayer()
        pcm = np.array([1000, -1000, 500, -500], dtype=np.int16).tobytes()
        player.append(pcm)
        self.assertTrue(player.is_speaking())

        out = np.zeros((4, 1), dtype=np.int16)
        player.read_into_callback(out, 4)
        self.assertEqual(out[:, 0].tolist(), [1000, -1000, 500, -500])

        player.append(pcm)
        player.clear()
        out2 = np.zeros((2, 1), dtype=np.int16)
        player.read_into_callback(out2, 2)
        self.assertEqual(out2[:, 0].tolist(), [0, 0])

    def test_apply_mic_preamp_amplifies_without_overflow(self) -> None:
        raw = np.array([200, -200, 15000], dtype=np.int16).tobytes()
        boosted = np.frombuffer(apply_mic_preamp(raw, 4.0), dtype=np.int16)
        self.assertEqual(boosted[0], 800)
        self.assertEqual(boosted[1], -800)
        self.assertEqual(boosted[2], 32767)

        agc = AdaptiveMicAGC()
        quiet_speech = np.array([220, -220, 180], dtype=np.int16).tobytes()
        out_q, pk = agc.process(quiet_speech, speaker_active=False)
        self.assertEqual(pk, 220)
        self.assertGreater(int(np.max(np.abs(np.frombuffer(out_q, dtype=np.int16)))), 1000)
        bleed, _ = agc.process(quiet_speech, speaker_active=True)
        self.assertEqual(bleed, b"\x00" * len(quiet_speech))

    def test_live_tools_and_tool_call_dispatch(self) -> None:
        tools = build_live_tools()
        names = [fd.name for fd in tools[0].function_declarations]
        self.assertEqual(
            names,
            [
                "kawal_komputer_atau_sistem",
                "buka_laman",
                "simpan_skill",
                "simpan_memori_kekal",
                "research_web",
                "hantar_ke_antigravity",
            ],
        )
        self.assertTrue(all(fd.behavior == types.Behavior.NON_BLOCKING for fd in tools[0].function_declarations))

        with tempfile.TemporaryDirectory() as td:
            cfg = _live_settings(Path(td))
            brain = SimpleNamespace(
                process_command=MagicMock(return_value="Monitor aktif"),
                save_skill=MagicMock(return_value="Disimpan"),
            )
            memory = SimpleNamespace(
                build_startup_briefing=MagicMock(return_value="Memori OK"),
                load_memory_context=MagicMock(return_value="Konteks ringkas"),
                save_fact=MagicMock(return_value="Disimpan"),
                record_turn=MagicMock(),
            )
            bridge = SimpleNamespace(
                send_to_antigravity=MagicMock(return_value=SimpleNamespace(message="AG OK"))
            )
            assistant = GeminiLiveAssistant(cfg, brain, memory, bridge)
            live_cfg = assistant._build_config("handle-1")
            self.assertEqual(live_cfg.speech_config.voice_config.prebuilt_voice_config.voice_name, "Orus")
            self.assertIn("Memori OK", live_cfg.system_instruction)

            calls = [
                SimpleNamespace(id="1", name="kawal_komputer_atau_sistem", args={"arahan": "check cpu"}),
                SimpleNamespace(id="2", name="simpan_memori_kekal", args={"nota": "ingat ni"}),
            ]
            sent_payloads = []

            class FakeSess:
                async def send_tool_response(self, function_responses):
                    sent_payloads.extend(function_responses)

            asyncio.run(assistant._handle_tool_call(FakeSess(), SimpleNamespace(function_calls=calls)))
            self.assertEqual(len(sent_payloads), 2)
            self.assertEqual(sent_payloads[0].response, {"result": "Monitor aktif"})
            self.assertEqual(sent_payloads[0].scheduling, types.FunctionResponseScheduling.WHEN_IDLE)
            self.assertEqual(sent_payloads[1].response, {"result": "Disimpan"})

            sent_payloads.clear()
            asyncio.run(
                assistant._handle_tool_call(FakeSess(), SimpleNamespace(function_calls=calls), cancelled_ids={"2"})
            )
            self.assertEqual([p.id for p in sent_payloads], ["1"])

            from live_audio_io import is_closing_phrase
            import live_session_core as core

            self.assertTrue(is_closing_phrase("No, it's a Thank you."))
            self.assertFalse(is_closing_phrase("Buka carta AWC"))
            brain.process_command.reset_mock()
            state = {"saw_user_since_tool": False, "last_user_closed": True, "active_tools": set(), "recent_tools": {}}
            sent_payloads.clear()
            single = SimpleNamespace(function_calls=[calls[0]])
            asyncio.run(core.dispatch_live_tool_call(FakeSess(), single, brain, memory, bridge, state=state))
            self.assertEqual(sent_payloads[0].scheduling, types.FunctionResponseScheduling.SILENT)
            sent_payloads.clear()
            asyncio.run(core.dispatch_live_tool_call(FakeSess(), single, brain, memory, bridge, state=state))
            self.assertEqual(sent_payloads[0].scheduling, types.FunctionResponseScheduling.SILENT)
            brain.process_command.assert_called_once()


if __name__ == "__main__":
    unittest.main()
