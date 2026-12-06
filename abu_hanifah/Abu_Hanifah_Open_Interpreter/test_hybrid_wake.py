"""Unit and integration tests for Hybrid WebRTC Standby <-> Live wake/sleep mode."""

import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock
import tempfile
import unittest
import numpy as np
from aiohttp.test_utils import TestClient, TestServer

from config import BASE_DIR, Settings
from web_live_server import create_web_app
from web_wake_detector import (
    StandbyWakeDetector,
    extract_wake_and_command,
    fast_transcribe_for_wake,
    is_sleep_ack,
    is_sleep_command,
)


def _hybrid_settings(tmp_dir: Path) -> Settings:
    return Settings(
        deepseek_api_key="sk-test-only",
        deepseek_api_base="https://api.deepseek.com",
        deepseek_model="deepseek/deepseek-chat",
        voice_mode="gemini_web",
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


class _HybridFakeSess:
    """Fake Gemini Live session yielding reply first, then sleep phrase on next audio."""

    def __init__(self, sleep_in: str = "Close Abu Hanifah.", wake_out: str = "Saham dipantau.", resume_tok: str = "") -> None:
        self.sleep_in = sleep_in
        self.wake_out = wake_out
        self.resume_tok = resume_tok
        self.client_texts: list[str] = []
        self.audio_chunks: list[bytes] = []
        self._got_audio = asyncio.Event()
        self._step = 0

    async def send_client_content(self, turns, turn_complete: bool = True) -> None:
        self.client_texts.append(turns.parts[0].text)

    async def send_realtime_input(self, audio) -> None:
        self.audio_chunks.append(audio.data)
        self._got_audio.set()

    async def receive(self):
        upd = SimpleNamespace(resumable=True, new_handle=self.resume_tok) if self.resume_tok else None
        if self._step == 0:
            self._step = 1
            yield SimpleNamespace(
                go_away=None,
                session_resumption_update=upd,
                tool_call=None,
                server_content=SimpleNamespace(
                    interrupted=False,
                    input_transcription=None,
                    output_transcription=SimpleNamespace(text=self.wake_out),
                    model_turn=SimpleNamespace(parts=[SimpleNamespace(inline_data=SimpleNamespace(data=b"\x02\x01\x02\x01"))]),
                    turn_complete=True,
                ),
            )
            return
        if self._step == 1:
            await self._got_audio.wait()
            self._step = 2
            yield SimpleNamespace(
                go_away=None,
                session_resumption_update=None,
                tool_call=None,
                server_content=SimpleNamespace(
                    interrupted=False,
                    input_transcription=SimpleNamespace(text=self.sleep_in),
                    output_transcription=SimpleNamespace(text="Baik Tuan, mod tidur diaktifkan."),
                    model_turn=SimpleNamespace(
                        parts=[SimpleNamespace(inline_data=SimpleNamespace(data=b"\x03\x04"))]
                    ),
                    turn_complete=True,
                ),
            )
            return
        await asyncio.sleep(5)


class _HybridFakeClient:
    def __init__(self, sessions) -> None:
        self._sessions = list(sessions) if isinstance(sessions, (list, tuple)) else [sessions]
        self.handles: list = []
        self.aio = self
        self.live = self

    def connect(self, model: str, config):
        sr = getattr(config, "session_resumption", None)
        self.handles.append(getattr(sr, "handle", None))
        sess = self._sessions.pop(0) if len(self._sessions) > 1 else self._sessions[0]

        class _Ctx:
            async def __aenter__(self):
                return sess

            async def __aexit__(self, *args):
                return False

        return _Ctx()


class TestHybridStandbyWake(unittest.TestCase):
    """Covers wake/sleep matchers, VAD segmenting, STT fallback, and full WS lifecycle."""

    def test_wake_sleep_matchers_and_fast_stt_fallback(self) -> None:
        self.assertTrue(is_sleep_command("Close Abu Hanifah"))
        self.assertTrue(is_sleep_command("Klaus Abu Hanifah"))
        self.assertTrue(is_sleep_command("Uh stop uh stop abah ni fa."))
        self.assertTrue(is_sleep_command("tolong tutup abu hanifah sekarang"))
        self.assertTrue(is_sleep_command("mod tidur"))
        self.assertFalse(is_sleep_command("close the browser tab"))
        self.assertTrue(is_sleep_ack("Baik Tuan, mod tidur diaktifkan."))
        self.assertFalse(is_sleep_ack("Saya ada ciri mod tidur di sini."))

        self.assertEqual(extract_wake_and_command("Abu Hanifah semak saham"), (True, "semak saham"))
        self.assertEqual(extract_wake_and_command("close abu hanifah"), (False, ""))

        audio = np.full(3200, 0.05, dtype=np.float32)
        g_voice = SimpleNamespace(
            _transcribe_google=MagicMock(return_value=(True, "abu hanifah")),
            _transcribe_whisper=MagicMock(return_value="should not run"),
        )
        self.assertEqual(fast_transcribe_for_wake(g_voice, audio), "abu hanifah")
        g_voice._transcribe_whisper.assert_not_called()

        offline_voice = SimpleNamespace(
            _transcribe_google=MagicMock(return_value=(False, "")),
            _transcribe_whisper=MagicMock(return_value="abu hanifah"),
        )
        self.assertEqual(fast_transcribe_for_wake(offline_voice, audio), "abu hanifah")

    def test_standby_detector_segments_soft_speech_and_respects_cooldown(self) -> None:
        det = StandbyWakeDetector(silence_seconds=0.10, min_seconds=0.10)
        voiced_chunk = (np.full(320, 450, dtype=np.int16)).tobytes()
        silent_chunk = b"\x00" * 640

        det.reset(cooldown_seconds=5.0)
        self.assertIsNone(det.feed_pcm_bytes(voiced_chunk))

        det.reset(cooldown_seconds=0.0)
        for _ in range(8):
            self.assertIsNone(det.feed_pcm_bytes(voiced_chunk))
        out = None
        for _ in range(8):
            seg = det.feed_pcm_bytes(silent_chunk)
            if seg is not None:
                out = seg
                break
        self.assertIsNotNone(out)
        self.assertGreater(out.size, 1000)

        chimes_js = (BASE_DIR / "web_ui" / "chimes.js").read_text(encoding="utf-8")
        self.assertNotIn("innerHTML", chimes_js)

    def test_hybrid_ws_standby_to_wake_to_sleep_roundtrip(self) -> None:
        asyncio.run(self._run_roundtrip("Close Abu Hanifah.", "Baik Tuan, mod tidur diaktifkan.", second_wake=True))
        asyncio.run(self._run_roundtrip("garbled noise", "Saham dipantau.", second_wake=False))

    async def _run_roundtrip(self, sleep_in: str, wake_out: str = "Saham dipantau.", second_wake: bool = False) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = _hybrid_settings(Path(td))
            brain = SimpleNamespace(process_command=MagicMock(return_value="OK"))
            memory = SimpleNamespace(
                build_startup_briefing=MagicMock(return_value="Memori OK"),
                load_memory_context=MagicMock(return_value="Konteks"),
                record_turn=MagicMock(),
                save_fact=MagicMock(return_value="OK"),
                save_session_summary=MagicMock(return_value="Disimpan"),
            )
            bridge = SimpleNamespace(send_to_antigravity=MagicMock())
            s1 = _HybridFakeSess(sleep_in=sleep_in, wake_out=wake_out, resume_tok="h-stale-1")
            s2 = _HybridFakeSess(wake_out="Sedia semula.")
            fake_client = _HybridFakeClient([s1, s2] if second_wake else [s1])
            fake_voice = SimpleNamespace(
                _transcribe_google=MagicMock(return_value=(True, "abu hanifah semak saham")),
                _transcribe_whisper=MagicMock(return_value=""),
            )
            app, token = create_web_app(
                cfg, brain, memory, bridge, auth_token="hybrid-tok",
                client_factory=lambda: fake_client, voice=fake_voice,
            )
            async with TestClient(TestServer(app)) as client:
                await client.get(f"/?token={token}")
                ws = await client.ws_connect("/ws?mode=hybrid")
                self.assertEqual((await ws.receive_json())["state"], "standby")
                voiced = (np.full(320, 600, dtype=np.int16)).tobytes()
                for _ in range(18):
                    await ws.send_bytes(voiced)
                for _ in range(32):
                    await ws.send_bytes(b"\x00" * 640)
                events = []
                for _ in range(12):
                    msg = await asyncio.wait_for(ws.receive(), timeout=4.0)
                    if isinstance(msg.data, str):
                        events.append(msg.json())
                        if events[-1].get("type") == "turn_complete":
                            break
                self.assertTrue(any(e.get("type") == "wake_triggered" for e in events), events)
                self.assertFalse(any(e.get("type") == "sleep_mode" for e in events), events)
                self.assertEqual(s1.client_texts[0], "semak saham")
                await ws.send_bytes(voiced)
                sleep_events = []
                for _ in range(12):
                    msg = await asyncio.wait_for(ws.receive(), timeout=4.0)
                    if isinstance(msg.data, str):
                        sleep_events.append(msg.json())
                        if sleep_events[-1].get("state") == "standby":
                            break
                if second_wake:
                    await ws.send_json({"type": "wake_now"})
                    for _ in range(8):
                        m = await asyncio.wait_for(ws.receive(), timeout=4.0)
                        if isinstance(m.data, str) and m.json().get("type") == "turn_complete":
                            break
                    self.assertEqual(fake_client.handles, [None, None])
                await ws.close()
                self.assertTrue(any(e.get("type") == "sleep_mode" for e in sleep_events), sleep_events)
                memory.save_session_summary.assert_called_once()


if __name__ == "__main__":
    unittest.main()
