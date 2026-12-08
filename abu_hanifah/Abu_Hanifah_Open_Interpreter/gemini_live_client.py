"""Gemini Multimodal Live API client with real-time PCM streaming and tool bridge."""

import asyncio
import sys
import time
from google import genai
from google.genai import types

from agent_brain import AgentBrain
from antigravity_bridge import AntigravityBridge
from audio_capture import consume_space_press, drain_key_buffer
from config import Settings
from live_audio_io import AdaptiveMicAGC, AudioStreamPlayer, apply_mic_preamp, build_live_tools
from live_session_core import (
    ACK_WAIT_TEXT,
    SKILL_TOOL_NAMES,
    build_live_config,
    cancel_pending_tasks,
    dispatch_live_tool_call,
    finalize_turn_skill,
    load_ack_wait_pcm,
    should_send_tool_ack,
    spawn_live_tool_task,
)
from persistent_memory import MemoryManager

__all__ = ["AdaptiveMicAGC", "AudioStreamPlayer", "GeminiLiveAssistant", "apply_mic_preamp", "build_live_tools"]


class GeminiLiveAssistant:
    """Two-way streaming voice assistant backed by Gemini Live + Open Interpreter."""

    def __init__(
        self, settings: Settings, brain: AgentBrain, memory: MemoryManager, bridge: AntigravityBridge
    ) -> None:
        self.settings = settings
        self.brain = brain
        self.memory = memory
        self.bridge = bridge
        self.player = AudioStreamPlayer()
        self.agc = AdaptiveMicAGC()
        self._stop_event = asyncio.Event()
        self._force_listen_until = 0.0
        self._active_role: str | None = None
        self._skill_tool_called = False

    def _build_config(self, resume_handle: str | None = None) -> types.LiveConnectConfig:
        return build_live_config(self.settings, self.memory, resume_handle)

    async def _handle_tool_call(self, sess, tool_call, cancelled_ids: set[str] | None = None) -> None:
        def _on_tool(name: str, status: str, args: dict) -> None:
            if name in SKILL_TOOL_NAMES and status == "running":
                self._skill_tool_called = True
            if status == "running":
                print(f"\n[Tool -> {name}]: {args}", flush=True)
                self._active_role = None

        await dispatch_live_tool_call(
            sess, tool_call, self.brain, self.memory, self.bridge,
            on_tool_event=_on_tool, cancelled_ids=cancelled_ids,
        )

    async def _sender_loop(self, sess, mic_queue: asyncio.Queue) -> None:
        sent_chunks = 0
        last_meter = 0.0
        while not self._stop_event.is_set():
            if consume_space_press():
                self.player.clear()
                self._force_listen_until = time.monotonic() + 5.0
                sys.stdout.write("\n[Space — Memotong suara, sila bercakap...]\n")
                sys.stdout.flush()
                self._active_role = None
            try:
                pcm_chunk = mic_queue.get_nowait()
            except asyncio.QueueEmpty:
                await asyncio.sleep(0.02)
                continue
            speaker_busy = self.player.is_speaking() and (time.monotonic() >= self._force_listen_until)
            suppress_echo = speaker_busy and not self.settings.voice_barge_in
            payload, raw_peak = self.agc.process(pcm_chunk, speaker_active=suppress_echo)
            sent_chunks += 1
            now = time.monotonic()
            if self._active_role is None and not self.player.is_speaking() and (now - last_meter) >= 0.4:
                bars = min(10, max(1 if raw_peak >= 22 else 0, raw_peak // 60))
                sys.stdout.write(f"\r[Mic hidup | aras:{'|'*bars}{'.'*(10-bars)} ({raw_peak:4d}) | pkt:{sent_chunks}] ")
                sys.stdout.flush()
                last_meter = now
            await sess.send_realtime_input(
                audio=types.Blob(data=payload, mime_type="audio/pcm;rate=16000")
            )

    def _stream_print(self, target_role: str, text: str) -> None:
        if self._active_role != target_role:
            prefix = "\n" if self._active_role is not None else "\r\x1b[2K"
            sys.stdout.write(f"{prefix}{target_role}: ")
            self._active_role = target_role
        sys.stdout.write(text)
        sys.stdout.flush()

    async def _receiver_loop(self, sess) -> str | None:
        in_parts, out_parts = [], []
        bg_tasks: set[asyncio.Task] = set()
        cancelled_ids: set[str] = set()
        turn_had_audio = False
        resume_handle: str | None = None

        try:
            while not self._stop_event.is_set():
                received_any = False
                async for msg in sess.receive():
                    received_any = True
                    if msg.go_away:
                        print("\n[Menyegar semula sambungan Gemini Live secara automatik...]", flush=True)
                        return resume_handle
                    if msg.session_resumption_update and msg.session_resumption_update.new_handle:
                        resume_handle = msg.session_resumption_update.new_handle
                    cancel_msg = getattr(msg, "tool_call_cancellation", None)
                    if cancel_msg and getattr(cancel_msg, "ids", None):
                        cancelled_ids.update(cancel_msg.ids)
                    if msg.tool_call:
                        if should_send_tool_ack(msg.tool_call, turn_had_audio):
                            turn_had_audio = True
                            self.player.append(load_ack_wait_pcm())
                            self._stream_print("Abu Hanifah", ACK_WAIT_TEXT)
                        spawn_live_tool_task(bg_tasks, self._handle_tool_call(sess, msg.tool_call, cancelled_ids))
                    sc = msg.server_content
                    if not sc:
                        continue
                    if sc.interrupted:
                        self.player.clear()
                        turn_had_audio = False
                        u_part, a_part = "".join(in_parts).strip(), "".join(out_parts).strip()
                        if u_part or a_part:
                            await asyncio.to_thread(self.memory.record_turn, u_part, a_part)
                        in_parts.clear()
                        out_parts.clear()
                        sys.stdout.write("\n[Dicelah — suara/noise dikesan]\n")
                        sys.stdout.flush()
                        self._active_role = None
                    if sc.input_transcription and sc.input_transcription.text:
                        chunk = sc.input_transcription.text
                        in_parts.append(chunk)
                        self._stream_print("Tuan (Live)", chunk)
                    if sc.output_transcription and sc.output_transcription.text:
                        turn_had_audio = True
                        chunk = sc.output_transcription.text
                        out_parts.append(chunk)
                        self._stream_print("Abu Hanifah", chunk)
                    if sc.model_turn:
                        for part in sc.model_turn.parts:
                            if part.inline_data and part.inline_data.data:
                                turn_had_audio = True
                                self.player.append(part.inline_data.data)
                    if sc.turn_complete:
                        turn_had_audio = False
                        if self._active_role is not None:
                            sys.stdout.write("\n")
                            sys.stdout.flush()
                            self._active_role = None
                        u_txt, a_txt = "".join(in_parts).strip(), "".join(out_parts).strip()
                        if not self._skill_tool_called:
                            saved = await asyncio.to_thread(finalize_turn_skill, self.brain, u_txt, False)
                            if saved:
                                sys.stdout.write(f"\nAbu Hanifah: {saved}\n")
                                sys.stdout.flush()
                        self._skill_tool_called = False
                        if u_txt or a_txt:
                            await asyncio.to_thread(self.memory.record_turn, u_txt, a_txt)
                        if any(w in u_txt.lower() for w in ("tutup pembantu", "tamatkan sesi")):
                            self._stop_event.set()
                            return resume_handle
                        in_parts.clear()
                        out_parts.clear()
                if not received_any:
                    break
            return resume_handle
        finally:
            await cancel_pending_tasks(bg_tasks)

    async def run_async(self) -> None:
        """Open bidirectional PCM audio streams and connect to Gemini Live."""
        import sounddevice as sd

        loop = asyncio.get_running_loop()
        mic_queue: asyncio.Queue[bytes] = asyncio.Queue(maxsize=64)

        def mic_cb(indata, frames, time_info, status) -> None:
            data = bytes(indata)
            loop.call_soon_threadsafe(lambda: mic_queue.put_nowait(data) if not mic_queue.full() else None)

        def spk_cb(outdata, frames, time_info, status) -> None:
            self.player.read_into_callback(outdata, frames)

        client = genai.Client(api_key=self.settings.gemini_api_key, http_options={"api_version": "v1beta"})
        resume_handle: str | None = None
        drain_key_buffer()

        with (
            sd.RawInputStream(samplerate=16000, blocksize=960, channels=1, dtype="int16", callback=mic_cb),
            sd.OutputStream(samplerate=24000, blocksize=1200, channels=1, dtype="int16", callback=spk_cb),
        ):
            while not self._stop_event.is_set():
                cfg = self._build_config(resume_handle)
                try:
                    async with client.aio.live.connect(model=self.settings.gemini_live_model, config=cfg) as sess:
                        print("[Gemini Live bersedia! Bercakap terus & lihat transkrip masa nyata di bawah.]", flush=True)
                        sender = asyncio.create_task(self._sender_loop(sess, mic_queue))
                        receiver = asyncio.create_task(self._receiver_loop(sess))
                        try:
                            done, pending = await asyncio.wait(
                                {sender, receiver}, return_when=asyncio.FIRST_COMPLETED
                            )
                            await cancel_pending_tasks(pending)
                            for d in done:
                                exc = d.exception()
                                if exc is not None:
                                    raise exc
                                if d is receiver and d.result():
                                    resume_handle = d.result()
                        finally:
                            await cancel_pending_tasks({sender, receiver})
                except Exception as exc:
                    if self._stop_event.is_set():
                        break
                    print(f"\n[Menyambung semula Gemini Live... ({type(exc).__name__}: {exc})]", flush=True)
                    await asyncio.sleep(1.0)

    def run(self) -> None:
        """Run Gemini Live session synchronously with clean Ctrl+C shutdown."""
        if not self.settings.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY tiada dalam .env.")
        try:
            asyncio.run(self.run_async())
        except KeyboardInterrupt:
            pass
        finally:
            self.player.clear()
            self.memory.save_session_summary("Sesi Gemini Live ditutup oleh Tuan.")
