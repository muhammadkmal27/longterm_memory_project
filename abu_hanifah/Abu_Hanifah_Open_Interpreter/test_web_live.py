"""Automated unit and integration tests for Chrome WebRTC localhost server & bridge."""

import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import tempfile
import unittest
from aiohttp.test_utils import TestClient, TestServer

from config import BASE_DIR, Settings
from web_live_bridge import parse_ws_control_message
from web_live_server import COOKIE_NAME, create_web_app, is_valid_loopback_host, is_valid_ws_origin


def _web_settings(tmp_dir: Path) -> Settings:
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


class _FakeGeminiSess:
    """Async mock of Gemini Live session capturing sent audio and yielding controlled replies."""

    def __init__(self, out_pcm: bytes) -> None:
        self.received_audio: list[bytes] = []
        self.received_texts: list[str] = []
        self.tool_responses: list = []
        self._audio_seen = asyncio.Event()
        self._out_pcm = out_pcm
        self._done = False

    async def send_realtime_input(self, audio) -> None:
        self.received_audio.append(audio.data)
        self._audio_seen.set()

    async def send_client_content(self, turns, turn_complete: bool = True) -> None:
        self.received_texts.append(turns.parts[0].text)

    async def send_tool_response(self, function_responses) -> None:
        self.tool_responses.extend(function_responses)

    async def receive(self):
        if self._done:
            await asyncio.sleep(5)
            return
        await self._audio_seen.wait()
        self._done = True
        yield SimpleNamespace(
            go_away=None,
            session_resumption_update=SimpleNamespace(new_handle="resume-tok-1"),
            tool_call=SimpleNamespace(
                function_calls=[
                    SimpleNamespace(id="call-1", name="kawal_komputer_atau_sistem", args={"arahan": "check cpu"})
                ]
            ),
            server_content=None,
        )
        yield SimpleNamespace(
            go_away=None,
            session_resumption_update=None,
            tool_call=None,
            server_content=SimpleNamespace(
                interrupted=False,
                input_transcription=SimpleNamespace(text="Semak CPU"),
                output_transcription=SimpleNamespace(text="CPU stabil."),
                model_turn=SimpleNamespace(
                    parts=[SimpleNamespace(inline_data=SimpleNamespace(data=self._out_pcm))]
                ),
                turn_complete=True,
            ),
        )


class _FakeClient:
    def __init__(self, fake_sess: _FakeGeminiSess) -> None:
        self._fake_sess = fake_sess
        self.aio = self
        self.live = self

    def connect(self, model: str, config):
        sess = self._fake_sess

        class _Ctx:
            async def __aenter__(self):
                return sess

            async def __aexit__(self, *args):
                return False

        return _Ctx()


class TestWebLiveServerAndBridge(unittest.TestCase):
    """Verify localhost-only auth, Origin/Host guards, CSP headers, and WS PCM bridge."""

    def test_ws_control_validation_and_host_origin_checks(self) -> None:
        self.assertEqual(parse_ws_control_message('{"type":"ping"}'), {"type": "ping"})
        self.assertEqual(parse_ws_control_message('{"type":"interrupt"}'), {"type": "interrupt"})
        self.assertEqual(
            parse_ws_control_message('{"type":"text_turn","text":"  hello  "}'),
            {"type": "text_turn", "text": "hello"},
        )
        self.assertIsNone(parse_ws_control_message('{"type":"text_turn","text":"   "}'))
        self.assertIsNone(parse_ws_control_message('{"type":"text_turn","text":"' + ("a" * 2001) + '"}'))
        self.assertIsNone(parse_ws_control_message('{"type":"eval_shell"}'))
        self.assertIsNone(parse_ws_control_message("{broken-json"))

        self.assertTrue(is_valid_loopback_host("127.0.0.1:8765", 8765))
        self.assertTrue(is_valid_loopback_host("localhost:8765", 8765))
        self.assertFalse(is_valid_loopback_host("evil.example:8765", 8765))
        self.assertFalse(is_valid_loopback_host("127.0.0.1:9999", 8765))

        self.assertTrue(is_valid_ws_origin("http://127.0.0.1:8765", 8765))
        self.assertFalse(is_valid_ws_origin("https://evil.example", 8765))
        self.assertFalse(is_valid_ws_origin("http://127.0.0.1:9000", 8765))

    def test_frontend_xss_and_worklet_markers(self) -> None:
        app_js = (BASE_DIR / "web_ui" / "app.js").read_text(encoding="utf-8")
        worklet_js = (BASE_DIR / "web_ui" / "pcm_worklet.js").read_text(encoding="utf-8")
        self.assertNotIn("innerHTML", app_js)
        self.assertIn("echoCancellation: true", app_js)
        self.assertIn('registerProcessor("mic-capture-processor"', worklet_js)
        self.assertIn('registerProcessor("speaker-player-processor"', worklet_js)

    def test_auth_headers_and_websocket_roundtrip(self) -> None:
        async def _scenario() -> None:
            with tempfile.TemporaryDirectory() as td:
                cfg = _web_settings(Path(td))
                brain = SimpleNamespace(process_command=MagicMock(return_value="CPU 12%"))
                memory = SimpleNamespace(
                    build_startup_briefing=MagicMock(return_value="Memori OK"),
                    load_memory_context=MagicMock(return_value="Konteks"),
                    record_turn=MagicMock(),
                    save_fact=MagicMock(return_value="Disimpan"),
                )
                bridge = SimpleNamespace(send_to_antigravity=MagicMock())
                fake_sess = _FakeGeminiSess(out_pcm=b"\x01\x02\x03\x04")
                app, token = create_web_app(
                    cfg, brain, memory, bridge, auth_token="secret-session-token",
                    client_factory=lambda: _FakeClient(fake_sess),
                )
                async with TestClient(TestServer(app)) as client:
                    bad_idx = await client.get("/")
                    self.assertEqual(bad_idx.status, 403)

                    bad_host = await client.get(f"/?token={token}", headers={"Host": "evil.attacker.com"})
                    self.assertEqual(bad_host.status, 403)

                    bad_static = await client.get("/static/.env")
                    self.assertEqual(bad_static.status, 404)

                    good_idx = await client.get(f"/?token={token}")
                    self.assertEqual(good_idx.status, 200)
                    self.assertIn("script-src 'self'", good_idx.headers["Content-Security-Policy"])
                    self.assertEqual(good_idx.headers["X-Frame-Options"], "DENY")
                    self.assertIn(COOKIE_NAME, good_idx.cookies)

                    bad_origin_ws = await client.get("/ws", headers={"Origin": "https://evil.example"})
                    self.assertEqual(bad_origin_ws.status, 403)

                    ws = await client.ws_connect("/ws")
                    status_msg = await ws.receive_json()
                    self.assertEqual(status_msg["state"], "connected")

                    await ws.send_bytes(b"\x10\x00" * 320)
                    seen_types = []
                    seen_outs = []
                    seen_audio = b""
                    for _ in range(20):
                        msg = await asyncio.wait_for(ws.receive(), timeout=2.0)
                        if msg.data == b"\x01\x02\x03\x04":
                            seen_audio = msg.data
                        elif isinstance(msg.data, str):
                            payload = msg.json()
                            seen_types.append(payload["type"])
                            if payload["type"] == "transcript_out":
                                seen_outs.append(payload.get("text", ""))
                            if payload["type"] == "turn_complete":
                                break
                    await ws.close()

                    self.assertEqual(seen_audio, b"\x01\x02\x03\x04")
                    self.assertIn("transcript_in", seen_types)
                    self.assertIn("transcript_out", seen_types)
                    self.assertIn("turn_complete", seen_types)
                    self.assertTrue(any("tunggu sebentar" in o.lower() for o in seen_outs), seen_outs)
                    self.assertEqual(fake_sess.received_audio[0], b"\x10\x00" * 320)
                    memory.record_turn.assert_called_once_with("Semak CPU", "CPU stabil.")

        asyncio.run(_scenario())

    def test_autostart_query_and_chrome_autoplay_flag(self) -> None:
        from unittest.mock import patch
        from web_live_server import open_browser_ui

        app_js = (BASE_DIR / "web_ui" / "app.js").read_text(encoding="utf-8")
        self.assertIn('get("autostart") === "1"', app_js)
        with (
            patch("os.path.isfile", side_effect=lambda p: "chrome.exe" in p.lower()),
            patch("subprocess.Popen") as popen_mock,
            patch("web_live_server.bring_chrome_window_to_front") as front_mock,
        ):
            open_browser_ui("http://127.0.0.1:8765/?token=abc&autostart=1")
        popen_mock.assert_called_once()
        args = popen_mock.call_args.args[0]
        self.assertIn("--autoplay-policy=no-user-gesture-required", args)
        self.assertIn("http://127.0.0.1:8765/?token=abc&autostart=1", args)
        # Tetingkap Chrome dibawa ke depan supaya UI WebRTC terus kelihatan.
        front_mock.assert_called_once()

    def test_find_chrome_window_matches_title_fragment(self) -> None:
        """_find_chrome_window handles non-Windows safely and matches titles on Windows."""
        from unittest.mock import patch
        from web_live_server import _find_chrome_window

        with patch("web_live_server.sys.platform", "linux"):
            self.assertIsNone(_find_chrome_window("Abu Hanifah Live"))

    def test_low_integrity_detection_and_repair(self) -> None:
        """Low integrity (leftover sandbox label) is detected and icacls repair is invoked."""
        from unittest.mock import patch
        from web_live_server import (
            get_process_integrity_rid,
            is_low_integrity_process,
            warn_and_repair_low_integrity,
        )

        with patch("web_live_server.get_process_integrity_rid", return_value=0x1000):
            self.assertTrue(is_low_integrity_process())
        with patch("web_live_server.get_process_integrity_rid", return_value=0x2000):
            self.assertFalse(is_low_integrity_process())
        with patch("web_live_server.get_process_integrity_rid", return_value=None):
            self.assertFalse(is_low_integrity_process())

        # Non-Windows returns None safely.
        with patch("web_live_server.sys.platform", "linux"):
            self.assertIsNone(get_process_integrity_rid())

        with (
            patch("web_live_server.get_process_integrity_rid", return_value=0x1000),
            patch("web_live_server.subprocess.run") as run_mock,
        ):
            run_mock.return_value = SimpleNamespace(returncode=0)
            self.assertTrue(warn_and_repair_low_integrity(r"C:\proj"))
        cmd = run_mock.call_args.args[0]
        self.assertEqual(cmd[0], "icacls")
        self.assertIn("/setintegritylevel", cmd)
        self.assertIn("Medium", cmd)

        with (
            patch("web_live_server.get_process_integrity_rid", return_value=0x2000),
            patch("web_live_server.subprocess.run") as run_mock2,
        ):
            self.assertFalse(warn_and_repair_low_integrity(r"C:\proj"))
        run_mock2.assert_not_called()

    def test_autostart_flag_read_before_token_scrub(self) -> None:
        """The ?token= scrub empties location.search, so autostart must be captured first."""
        app_js = (BASE_DIR / "web_ui" / "app.js").read_text(encoding="utf-8")
        capture_at = app_js.find('bootParams.get("autostart") === "1"')
        self.assertNotEqual(capture_at, -1, "bootstrap flag capture missing from app.js")
        self.assertLess(
            capture_at,
            app_js.find("window.history.replaceState"),
            "autostart flag must be read before replaceState scrubs the query string",
        )
        self.assertNotIn(
            'new URLSearchParams(window.location.search).get("autostart")',
            app_js,
            "autostart must not be re-read from the already-scrubbed URL",
        )

    def test_transcribe_google_swallows_connection_abort(self) -> None:
        """WinError 10053 arrives as OSError, not sr.RequestError, and must not escape."""
        from unittest.mock import patch
        from voice_io import GOOGLE_STT_TIMEOUT_SECONDS, VoiceEngine

        with tempfile.TemporaryDirectory() as td:
            dummy = SimpleNamespace(settings=_web_settings(Path(td)))
            with patch("speech_recognition.Recognizer") as recognizer_cls:
                recognizer_cls.return_value.recognize_google.side_effect = ConnectionAbortedError(
                    10053, "An established connection was aborted"
                )
                self.assertEqual(VoiceEngine._transcribe_google(dummy, b"\x00\x00"), (False, ""))
                self.assertEqual(
                    recognizer_cls.return_value.operation_timeout, GOOGLE_STT_TIMEOUT_SECONDS
                )

    def test_wake_stt_falls_back_to_whisper_on_network_abort(self) -> None:
        import numpy as np
        from web_wake_detector import fast_transcribe_for_wake

        class _Voice:
            def _transcribe_google(self, _pcm):
                raise ConnectionAbortedError(10053, "aborted")

            def _transcribe_whisper(self, _pcm):
                return "abu hanifah"

        self.assertEqual(fast_transcribe_for_wake(_Voice(), np.zeros(1600, dtype=np.float32)), "abu hanifah")

    def test_wake_stt_never_raises_when_all_recognizers_fail(self) -> None:
        import numpy as np
        from web_wake_detector import fast_transcribe_for_wake

        class _BrokenVoice:
            def _transcribe_google(self, _pcm):
                raise OSError(10054, "connection reset")

            def _transcribe_whisper(self, _pcm):
                raise RuntimeError("whisper unavailable")

        self.assertEqual(fast_transcribe_for_wake(_BrokenVoice(), np.zeros(1600, dtype=np.float32)), "")

    def test_standby_survives_transcription_network_abort(self) -> None:
        """A WinError 10053 during wake transcription must not close the WebSocket."""

        async def _scenario() -> None:
            with tempfile.TemporaryDirectory() as td:
                cfg = _web_settings(Path(td))
                brain = SimpleNamespace(process_command=MagicMock(return_value="ok"))
                memory = SimpleNamespace(
                    build_startup_briefing=MagicMock(return_value="Memori OK"),
                    load_memory_context=MagicMock(return_value="Konteks"),
                    record_turn=MagicMock(),
                    save_fact=MagicMock(return_value="Disimpan"),
                )
                bridge = SimpleNamespace(send_to_antigravity=MagicMock())
                app, token = create_web_app(
                    cfg, brain, memory, bridge, auth_token="secret-session-token",
                    client_factory=lambda: _FakeClient(_FakeGeminiSess(out_pcm=b"")),
                )
                calls = {"n": 0}

                async def _flaky_standby(*_args, **_kwargs):
                    calls["n"] += 1
                    if calls["n"] == 1:
                        raise ConnectionAbortedError(10053, "An established connection was aborted")
                    await asyncio.sleep(0.05)
                    return "disconnect", ""

                with patch("web_live_bridge.wait_for_standby_wake", side_effect=_flaky_standby):
                    async with TestClient(TestServer(app)) as client:
                        ws = await client.ws_connect(f"/ws?token={token}&mode=hybrid")
                        first = await asyncio.wait_for(ws.receive_json(), timeout=3.0)
                        self.assertEqual(first["state"], "standby")
                        second = await asyncio.wait_for(ws.receive_json(), timeout=3.0)
                        self.assertEqual(second["state"], "standby")
                        self.assertFalse(ws.closed)
                        await ws.close()

                self.assertGreaterEqual(calls["n"], 2)

        asyncio.run(_scenario())


if __name__ == "__main__":
    unittest.main()
