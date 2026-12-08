"""Bidirectional Chrome WebRTC <-> Standby Wake <-> Gemini Live WebSocket bridge."""

import asyncio
from typing import Any
from aiohttp import web
from google import genai
from google.genai import types

from agent_brain import AgentBrain
from antigravity_bridge import AntigravityBridge
from config import Settings
import live_session_core as core
from live_audio_io import build_live_tools, is_closing_phrase  # noqa: F401
from persistent_memory import MemoryManager
from voice_io import VoiceEngine
from web_wake_detector import StandbyWakeDetector, is_sleep_ack, is_sleep_command, wait_for_standby_wake

MAX_BINARY_CHUNK_BYTES = core.MAX_BINARY_CHUNK_BYTES
parse_ws_control_message = core.parse_ws_control_message
__all__ = ["MAX_BINARY_CHUNK_BYTES", "WebLiveSessionBridge", "parse_ws_control_message"]


class WebLiveSessionBridge:
    """Orchestrates Chrome WebRTC Standby wake-word listening and Gemini Live dialog."""

    def __init__(
        self,
        settings: Settings,
        brain: AgentBrain,
        memory: MemoryManager,
        bridge: AntigravityBridge,
        voice: VoiceEngine | None = None,
        client_factory=None,
    ) -> None:
        self.settings = settings
        self.brain = brain
        self.memory = memory
        self.bridge = bridge
        self.voice = voice or VoiceEngine(settings)
        self._client_factory = client_factory
        self._ws_lock = asyncio.Lock()

    def _create_client(self):
        if self._client_factory is not None:
            return self._client_factory()
        return genai.Client(api_key=self.settings.gemini_api_key, http_options={"api_version": "v1beta"})

    async def _gemini_sender(
        self,
        sess,
        audio_queue: asyncio.Queue[bytes],
        ctrl_queue: asyncio.Queue[dict[str, Any]],
        stop_event: asyncio.Event,
        state: dict[str, Any],
    ) -> str:
        loop = asyncio.get_running_loop()
        while not stop_event.is_set():
            deadline = state.get("sleep_deadline")
            if deadline is not None and loop.time() >= deadline:
                return "sleep"
            while not ctrl_queue.empty():
                ctrl = ctrl_queue.get_nowait()
                ctype = ctrl["type"]
                if ctype == "sleep_now":
                    return "sleep"
                if ctype == "interrupt":
                    state["drop_audio"] = True
                elif ctype == "text_turn":
                    state["drop_audio"], state["saw_user_since_tool"] = False, True
                    state["last_user_closed"] = is_closing_phrase(ctrl["text"])
                    await sess.send_client_content(
                        turns=types.Content(role="user", parts=[types.Part(text=ctrl["text"])]),
                        turn_complete=True,
                    )
            try:
                pcm_chunk = audio_queue.get_nowait()
            except asyncio.QueueEmpty:
                await asyncio.sleep(0.02)
                continue
            await sess.send_realtime_input(
                audio=types.Blob(data=pcm_chunk, mime_type="audio/pcm;rate=16000")
            )
        return "stop"

    async def _gemini_receiver(
        self, ws: web.WebSocketResponse, sess, stop_event: asyncio.Event, state: dict[str, Any]
    ) -> str:
        in_parts, out_parts = [], []
        bg_tasks: set[asyncio.Task] = set()
        cancelled_ids: set[str] = set()
        state["turn_had_audio"] = False
        loop = asyncio.get_running_loop()

        def _on_tool(name: str, status: str, _args: dict) -> None:
            if name in core.SKILL_TOOL_NAMES and status == "running":
                state["skill_tool_called"] = True
            loop.create_task(core.ws_send_json(ws, self._ws_lock, {"type": "tool", "name": name, "status": status}))

        try:
            while not stop_event.is_set() and not ws.closed:
                received_any = False
                async for msg in sess.receive():
                    received_any = True
                    if msg.go_away:
                        await core.ws_send_json(ws, self._ws_lock, {"type": "status", "state": "reconnecting", "text": "Menyegar semula sesi..."})
                        return "reconnect"
                    if msg.session_resumption_update and msg.session_resumption_update.new_handle:
                        state["resume_handle"] = msg.session_resumption_update.new_handle
                    cancel_msg = getattr(msg, "tool_call_cancellation", None)
                    if cancel_msg and getattr(cancel_msg, "ids", None):
                        cancelled_ids.update(cancel_msg.ids)
                    if msg.tool_call:
                        if state.get("saw_user_since_tool") and core.should_send_tool_ack(msg.tool_call, state["turn_had_audio"]) and (loop.time() - state.get("last_ack_time", -999.0)) > 3.0:
                            state["turn_had_audio"] = True
                            state["saw_user_since_tool"] = False
                            state["last_ack_time"] = loop.time()
                            await core.emit_ws_tool_ack(ws, self._ws_lock)
                        core.spawn_live_tool_task(
                            bg_tasks,
                            core.dispatch_live_tool_call(
                                sess, msg.tool_call, self.brain, self.memory, self.bridge,
                                on_tool_event=_on_tool, cancelled_ids=cancelled_ids, state=state,
                            ),
                        )
                    sc = msg.server_content
                    if not sc:
                        continue
                    if sc.interrupted:
                        state["drop_audio"] = False
                        state["turn_had_audio"] = False
                        await core.flush_live_turn(self.memory, in_parts, out_parts)
                        await core.ws_send_json(ws, self._ws_lock, {"type": "interrupted"})
                    if sc.input_transcription and sc.input_transcription.text:
                        state["drop_audio"] = False
                        if (loop.time() - state.get("last_ack_time", -999.0)) > 2.5:
                            state["saw_user_since_tool"] = True
                        chunk = sc.input_transcription.text
                        in_parts.append(chunk)
                        state["last_user_closed"] = is_closing_phrase("".join(in_parts))
                        await core.ws_send_json(ws, self._ws_lock, {"type": "transcript_in", "text": chunk})
                    if sc.output_transcription and sc.output_transcription.text:
                        state["turn_had_audio"] = True
                        chunk = sc.output_transcription.text
                        out_parts.append(chunk)
                        await core.ws_send_json(ws, self._ws_lock, {"type": "transcript_out", "text": chunk})
                    can_sleep = is_sleep_command("".join(in_parts)) or (state.get("wake_turn_done", True) and is_sleep_ack("".join(out_parts)))
                    if not state["sleep_pending"] and can_sleep:
                        state["sleep_pending"], state["sleep_deadline"] = True, loop.time() + 4.5
                    if sc.model_turn and not state["drop_audio"]:
                        for part in sc.model_turn.parts:
                            if part.inline_data and part.inline_data.data:
                                state["turn_had_audio"] = True
                                await core.ws_send_bytes(ws, self._ws_lock, part.inline_data.data)
                    if sc.turn_complete:
                        state["drop_audio"], state["turn_had_audio"], state["wake_turn_done"] = False, False, True
                        spoken_user = " ".join("".join(in_parts).split())
                        if not state.get("skill_tool_called"):
                            saved = await asyncio.to_thread(
                                core.finalize_turn_skill, self.brain, spoken_user, False
                            )
                            if saved:
                                await core.ws_send_json(ws, self._ws_lock, {"type": "transcript_out", "text": saved})
                        state["skill_tool_called"] = False
                        await core.flush_live_turn(self.memory, in_parts, out_parts)
                        await core.ws_send_json(ws, self._ws_lock, {"type": "turn_complete"})
                        if state["sleep_pending"]:
                            return "sleep"
                if not received_any:
                    break
            return "reconnect"
        finally:
            await core.cancel_pending_tasks(bg_tasks)

    async def _run_live_phase(
        self, ws, client, audio_queue, ctrl_queue, stop_event, state: dict[str, Any], wake_prompt: str
    ) -> str:
        cfg = core.build_live_config(self.settings, self.memory, state.get("resume_handle"))
        async with client.aio.live.connect(model=self.settings.gemini_live_model, config=cfg) as sess:
            await core.ws_send_json(ws, self._ws_lock, {"type": "status", "state": "connected", "mode": "live", "model": self.settings.gemini_live_model, "voice": self.settings.gemini_live_voice, "text": "Mod Live Aktif — terus bercakap!"})
            if wake_prompt:
                await sess.send_client_content(
                    turns=types.Content(role="user", parts=[types.Part(text=wake_prompt)]), turn_complete=True
                )
            sender = asyncio.create_task(self._gemini_sender(sess, audio_queue, ctrl_queue, stop_event, state))
            receiver = asyncio.create_task(self._gemini_receiver(ws, sess, stop_event, state))
            try:
                done, pending = await asyncio.wait({sender, receiver}, return_when=asyncio.FIRST_COMPLETED)
                await core.cancel_pending_tasks(pending)
                for d in done:
                    if d.exception() is not None:
                        raise d.exception()
                    if d.result() == "sleep":
                        return "sleep"
                return "reconnect"
            finally:
                await core.cancel_pending_tasks({sender, receiver})

    async def handle_websocket(self, ws: web.WebSocketResponse, start_in_standby: bool = False) -> None:
        """Run Standby <-> Gemini Live loop over an authenticated WebSocket."""
        if not self.settings.gemini_api_key:
            await core.ws_send_json(ws, self._ws_lock, {"type": "error", "text": "GEMINI_API_KEY tiada dalam konfigurasi."})
            return

        stop_event = asyncio.Event()
        audio_queue: asyncio.Queue[bytes] = asyncio.Queue(maxsize=128)
        ctrl_queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=32)
        reader_task = asyncio.create_task(core.read_webrtc_ws(ws, self._ws_lock, audio_queue, ctrl_queue, stop_event))
        detector = StandbyWakeDetector(rms_threshold=self.settings.speech_rms_threshold)
        client = self._create_client()
        mode, wake_prompt, resume_handle, woke_from_standby = ("standby" if start_in_standby else "live"), "", None, False
        try:
            while not stop_event.is_set() and not ws.closed:
                if mode == "standby":
                    await core.ws_send_json(ws, self._ws_lock, {"type": "status", "state": "standby", "mode": "standby"})
                    async def _on_heard(txt: str, woke: bool) -> None:
                        await core.ws_send_json(ws, self._ws_lock, {"type": "standby_heard", "text": txt, "woke": woke})

                    try:
                        reason, trailing = await wait_for_standby_wake(
                            audio_queue, ctrl_queue, stop_event, detector, self.voice,
                            wake_word=self.settings.wake_word, on_heard=_on_heard,
                        )
                    except asyncio.CancelledError:
                        raise
                    except Exception as exc:
                        if stop_event.is_set() or ws.closed:
                            break
                        print(f"[WebRTC Standby Pulih]: {type(exc).__name__}: {exc}", flush=True)
                        detector.reset()
                        await asyncio.sleep(0.5)
                        continue
                    if reason == "disconnect":
                        break
                    if reason == "wake":
                        await core.ws_send_json(ws, self._ws_lock, {"type": "wake_triggered", "trailing": trailing})
                        wake_prompt = trailing or "Tuan baru MEMANGGIL 'Abu Hanifah' untuk AKTIF SEMULA. Mod tidur tamat; balas 'Ya Tuan, saya dengar.' dan JANGAN aktifkan mod tidur."
                        woke_from_standby = True
                    else:
                        wake_prompt, woke_from_standby = trailing, False
                    while not audio_queue.empty():
                        audio_queue.get_nowait()
                    mode = "live"
                    continue
                state: dict[str, Any] = {"drop_audio": False, "sleep_pending": False, "sleep_deadline": None, "resume_handle": resume_handle, "saw_user_since_tool": True, "last_ack_time": -999.0, "last_user_closed": False, "active_tools": set(), "recent_tools": {}, "wake_turn_done": not woke_from_standby, "skill_tool_called": False}
                woke_from_standby = False
                try:
                    outcome = await self._run_live_phase(ws, client, audio_queue, ctrl_queue, stop_event, state, wake_prompt)
                    wake_prompt = ""
                    resume_handle = None if outcome == "sleep" else state.get("resume_handle")
                    if outcome == "sleep":
                        await asyncio.to_thread(self.memory.save_session_summary, "Masuk Mod Standby melalui arahan suara/UI.")
                        while not audio_queue.empty():
                            audio_queue.get_nowait()
                        detector.reset(cooldown_seconds=2.2)
                        await core.ws_send_json(ws, self._ws_lock, {"type": "sleep_mode", "text": "Mod tidur aktif — sebut 'Abu Hanifah' untuk memanggil semula."})
                        mode = "standby"
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    if stop_event.is_set() or ws.closed:
                        break
                    print(f"[WebRTC Bridge Reconnect]: {type(exc).__name__}: {exc}", flush=True)
                    await core.ws_send_json(ws, self._ws_lock, {"type": "status", "state": "reconnecting"})
                    await asyncio.sleep(1.0)
        finally:
            stop_event.set()
            await core.cancel_pending_tasks({reader_task})
