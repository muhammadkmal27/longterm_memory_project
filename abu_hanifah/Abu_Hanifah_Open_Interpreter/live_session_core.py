"""Shared Gemini Live session config builder and tool call dispatcher."""

import asyncio
from collections.abc import Callable
import functools
import json
from pathlib import Path
import re
import time
from typing import Any
from aiohttp import WSMsgType, web
from google.genai import types

from agent_brain import AgentBrain, build_system_prompt
from antigravity_bridge import AntigravityBridge
from config import BASE_DIR, Settings
from live_audio_io import build_live_tools, is_duplicate_tool_call, tool_call_key
from persistent_memory import MemoryManager
from task_router import classify_task_route

ACK_WAIT_TEXT = "Baik Tuan, tunggu sebentar ya, saya sedang jalankan. "
ACK_TOOLS = frozenset({"kawal_komputer_atau_sistem", "hantar_ke_antigravity", "buka_laman", "research_web"})
SKILL_TOOL_NAMES = frozenset({"simpan_skill", "simpan_memori_kekal"})

_SKILL_INTENT_RE = re.compile(
    r"\b(?:simpan|rekod|ajar|buat|bina|cipta|tulis|tambah|save|add|create)\s+(?:skill|kemahiran|memori)\b"
    r"|\b(?:ingat\s+ni|simpan\s+memori|rekod\s+memori|simpan\s+dalam\s+memori)\b",
    re.IGNORECASE,
)


def detect_skill_intent(text: str) -> bool:
    """True when the user asked to save a skill / memory."""
    return bool(_SKILL_INTENT_RE.search(text or ""))


def finalize_turn_skill(brain, user_text: str, tool_called: bool = False) -> str | None:
    """Deterministic safety net: save a skill if the model never called the tool."""
    if tool_called or not detect_skill_intent(user_text):
        return None
    try:
        return brain.save_skill(user_text)
    except Exception as exc:  # noqa: BLE001 - never break the audio loop
        print(f"[Skill auto-save gagal]: {exc}", flush=True)
        return None


@functools.lru_cache(maxsize=1)
def load_ack_wait_pcm() -> bytes:
    """Load cached 24kHz Orus PCM waiting acknowledgement clip safely."""
    path = BASE_DIR / "assets" / "ack_wait_orus.pcm"
    try:
        return path.read_bytes() if path.is_file() else b""
    except OSError:
        return b""


def should_send_tool_ack(tool_call, turn_had_audio: bool) -> bool:
    """Return True if a slow tool started before the model spoke any audio this turn."""
    if turn_had_audio or not getattr(tool_call, "function_calls", None):
        return False
    return any(fc.name in ACK_TOOLS for fc in tool_call.function_calls)


async def emit_ws_tool_ack(ws: web.WebSocketResponse, lock: asyncio.Lock) -> None:
    """Send immediate Orus waiting text + 24kHz PCM chunks before running background tool."""
    await ws_send_json(ws, lock, {"type": "transcript_out", "text": ACK_WAIT_TEXT})
    ack_pcm = load_ack_wait_pcm()
    for off in range(0, len(ack_pcm), 65536):
        await ws_send_bytes(ws, lock, ack_pcm[off:off + 65536])


def build_skill_url_hint(memory: MemoryManager, limit: int = 900) -> str:
    """Compact 'skill -> URL' list for the Live prompt so Gemini never guesses."""
    from skill_learner import _SKILL_URL_RE

    root = getattr(memory, "memory_root", None)
    if root is None:
        return ""
    root = Path(root) / "skills"
    if not root.is_dir():
        return ""
    rows: list[str] = []
    total = 0
    for path in sorted(root.glob("*.md")):
        try:
            body = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        urls = _SKILL_URL_RE.findall(body)
        if not urls:
            continue
        title = next((ln[2:].strip() for ln in body.splitlines() if ln.startswith("# ")), path.stem)
        entry = f"- {title} -> {urls[0].rstrip('.,;)')}"
        if total + len(entry) > limit:
            break
        rows.append(entry)
        total += len(entry)
    return "\n".join(rows)


def build_live_config(
    settings: Settings, memory: MemoryManager, resume_handle: str | None = None
) -> types.LiveConnectConfig:
    """Build compact Gemini Live config enforcing Bahasa Melayu Malaysia & tools."""
    mem_brief = memory.build_startup_briefing()
    recent_ctx = memory.load_memory_context()[:2800]
    skill_urls = build_skill_url_hint(memory)
    sys_prompt = (
        build_system_prompt(settings, f"{mem_brief}\n{recent_ctx}")[:5600]
        + (
            "\n\nURL SKILL TUAN (guna TEPAT seperti ini, jangan teka sendiri):\n" + skill_urls
            if skill_urls else ""
        )
        + "\n\nPERATURAN GEMINI LIVE: Tuan sedang bercakap secara langsung melalui suara. "
        "Jawab ringkas dalam Bahasa Melayu Malaysia yang natural. PERATURAN KRITIKAL TOOL: "
        "Anda TIDAK BOLEH membuka aplikasi (Brave, Chrome, Playwright, Notepad), menjalankan skrip, "
        "atau menyemak sistem hanya dengan bercakap. "
        "JIKA Tuan berkata 'buka ...' (buka gemini, buka api deepseek, buka gmail, buka carta, buka klse), "
        "WAJIB panggil `buka_laman` SEKALI dengan medan permintaan berisi AYAT TUAN YANG ASAL, "
        "tanpa menulis semula, tanpa menukar kepada URL sendiri, tanpa menambah perkataan. "
        "Contoh betul: Tuan kata 'buka api deepseek' -> panggil buka_laman({\"permintaan\": \"buka api deepseek\"}). "
        "Contoh SALAH: menukar kepada 'buka https://api.deepseek.com' atau 'buka deepseek chat'. "
        "JIKA Tuan meminta tugas ringan lain (status/watchlist/harga/nota), "
        "panggil `kawal_komputer_atau_sistem` SEKALI sahaja. "
        "JIKA Tuan meminta kawalan GUI asas (scroll atas/bawah, slaid seterusnya/sebelumnya, tekan kekunci navigasi) "
        "atau tugasan web baharu seperti buka Shopee, baca komen, atau tambah produk ke troli, "
        "panggil `kawal_komputer_atau_sistem` dengan ayat Tuan. Untuk tugasan web, awalkan dengan 'Guna Playwright: '. "
        "JANGAN panggil hantar_ke_antigravity untuk tugasan web tersebut; biar laluan Playwright mengendalikannya. "
        "JIKA Tuan berkata 'research ...', 'kaji ...', 'cari maklumat ...', 'google ...', atau 'search ...', "
        "WAJIB panggil `research_web` SEKALI dengan medan topik berisi topik Tuan — "
        "tool ini mencari secara SENYAP (headless) tanpa membuka tetingkap pelayar. "
        "Selepas hasil diterima, sampaikan rumusan dalam Bahasa Melayu Malaysia yang ringkas. "
        "JIKA Tuan berkata 'simpan memori', 'ingat ni', 'buat skill', 'simpan skill', 'ajar skill', 'rekod skill', "
        "atau memberi apa-apa arahan yang perlu diingati selama-lamanya, WAJIB panggil `simpan_skill` SEKALI sahaja. "
        "JIKA Tuan meminta tugas berat seperti baiki kod banyak fail, bina fitur, audit atau analisa screenshot carta TradingView, panggil `hantar_ke_antigravity` SEKALI sahaja — "
        "JANGAN ulang panggil berturut-turut bila tool sedang/baru dijalankan, jangan ulangi ucapan 'Sama-sama', dan JANGAN mengaku 'sedang dibuka' atau mendakwa DeepSeek sedang 'membaiki kod di belakang tabir' (DeepSeek hanya berjalan bila dipanggil secara rasmi — jangan taip teks 'call:...' sebagai jawapan)! "
        "PENTING: JANGAN SEKALI-KALI berkata 'sudah disimpan', 'dah simpan', atau 'selesai disimpan' "
        "melainkan anda benar-benar telah memanggil `simpan_skill` dalam giliran itu. Jika belum, panggil tool dahulu, "
        "kemudian baru beritahu hasil sebenar yang dipulangkan oleh tool. "
        "Semua tool ialah NON_BLOCKING; selepas hasil tool diterima, terus sampaikan jawapan sebenar sahaja "
        "tanpa mengulangi ayat 'tunggu sebentar'. "
        "Jika Tuan menyebut 'close abu hanifah', 'tutup abu hanifah', atau 'mod tidur', balas ringkas "
        "'Baik Tuan, mod tidur diaktifkan.' sahaja."
    )
    return types.LiveConnectConfig(
        response_modalities=["AUDIO"],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=settings.gemini_live_voice)
            )
        ),
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        realtime_input_config=types.RealtimeInputConfig(
            activity_handling=types.ActivityHandling.START_OF_ACTIVITY_INTERRUPTS,
            automatic_activity_detection=types.AutomaticActivityDetection(
                disabled=False, start_of_speech_sensitivity=types.StartSensitivity.START_SENSITIVITY_HIGH,
                end_of_speech_sensitivity=types.EndSensitivity.END_SENSITIVITY_HIGH,
                prefix_padding_ms=100, silence_duration_ms=550,
            ),
        ),
        context_window_compression=types.ContextWindowCompressionConfig(sliding_window=types.SlidingWindow()),
        session_resumption=types.SessionResumptionConfig(handle=resume_handle),
        tools=build_live_tools(),
        system_instruction=sys_prompt,
    )


def _run_tool_sync(name: str, args: dict, brain: AgentBrain, memory: MemoryManager, bridge: AntigravityBridge) -> str:
    if name == "kawal_komputer_atau_sistem":
        return brain.process_command(str(args.get("arahan", "")))
    if name == "buka_laman":
        # Ayat asal Tuan — supaya skill & shortcut dalam agent_brain yang tentukan URL.
        permintaan = str(args.get("permintaan") or args.get("arahan") or "").strip()
        if not permintaan:
            return "Tiada laman dinyatakan, Tuan."
        return brain.process_command(permintaan)
    if name in {"simpan_skill", "simpan_memori_kekal"}:
        # Nota disimpan sebagai FAIL SKILL kekal (folder skills/learned-*.md).
        note = str(args.get("nota") or args.get("arahan") or "").strip()
        if not note:
            return "Tiada isi skill untuk disimpan, Tuan."
        saved = brain.save_skill(note)
        memory.record_turn(f"simpan skill: {note}", saved)
        return saved
    if name == "research_web":
        topik = str(args.get("topik") or args.get("soalan") or args.get("arahan") or "").strip()
        if not topik:
            return "Tiada topik research dinyatakan, Tuan."
        return brain.process_command(f"research {topik}")
    if name == "hantar_ke_antigravity":
        arahan = str(args.get("arahan", "")).strip()
        # Tugasan web baharu mesti melalui laluan Playwright, bukan agy bebas
        # atau skrip custom lama.
        if classify_task_route(arahan) == "playwright":
            return brain.process_command(arahan)
        return bridge.send_to_antigravity(arahan).message
    return f"Fungsi '{name}' tidak dikenali."


async def dispatch_live_tool_call(
    sess, tool_call, brain: AgentBrain, memory: MemoryManager, bridge: AntigravityBridge,
    on_tool_event: Callable[[str, str, dict], None] | None = None,
    cancelled_ids: set[str] | None = None, state: dict[str, Any] | None = None,
) -> None:
    """Execute NON_BLOCKING Live tools off-loop and send WHEN_IDLE or SILENT responses."""
    responses: list[types.FunctionResponse] = []
    silent_mode = types.FunctionResponseScheduling.SILENT
    for fc in tool_call.function_calls:
        if cancelled_ids and fc.id in cancelled_ids:
            continue
        args = fc.args or {}
        t_key = tool_call_key(fc.name, dict(args))
        if is_duplicate_tool_call(state, t_key, time.monotonic()):
            responses.append(types.FunctionResponse(id=fc.id, name=fc.name, response={"result": "Tugasan serupa sedang atau baru dijalankan."}, scheduling=silent_mode))
            continue
        if state is not None:
            state.setdefault("active_tools", set()).add(t_key)
        if on_tool_event:
            on_tool_event(fc.name, "running", dict(args))
        try:
            result = await asyncio.to_thread(_run_tool_sync, fc.name, args, brain, memory, bridge)
        except Exception as exc:
            result = f"Ralat melaksanakan tool: {exc}"
        finally:
            if state is not None:
                state.get("active_tools", set()).discard(t_key)
                state.setdefault("recent_tools", {})[t_key] = time.monotonic()
        if on_tool_event:
            on_tool_event(fc.name, "done", dict(args))
        if cancelled_ids and fc.id in cancelled_ids:
            continue
        sched = silent_mode if (state is not None and state.get("last_user_closed")) else types.FunctionResponseScheduling.WHEN_IDLE
        responses.append(types.FunctionResponse(id=fc.id, name=fc.name, response={"result": result}, scheduling=sched))
    if responses:
        try:
            await sess.send_tool_response(function_responses=responses)
        except asyncio.CancelledError:
            raise
        except Exception:
            pass


def spawn_live_tool_task(bg_tasks: set[asyncio.Task], coro) -> None:
    """Track non-blocking Live tool task so receiver loop stays unblocked."""
    task = asyncio.create_task(coro)
    bg_tasks.add(task)
    task.add_done_callback(bg_tasks.discard)


MAX_BINARY_CHUNK_BYTES = 65536
MAX_TEXT_FRAME_CHARS = 8192
MAX_USER_TEXT_CHARS = 2000


async def ws_send_json(ws: web.WebSocketResponse, lock: asyncio.Lock, data: dict[str, Any]) -> None:
    """Thread/task-safe JSON frame sender over aiohttp WebSocket."""
    if ws.closed:
        return
    async with lock:
        if not ws.closed:
            await ws.send_json(data)


async def ws_send_bytes(ws: web.WebSocketResponse, lock: asyncio.Lock, pcm_bytes: bytes) -> None:
    """Thread/task-safe binary PCM frame sender over aiohttp WebSocket."""
    if ws.closed or not pcm_bytes:
        return
    async with lock:
        if not ws.closed:
            await ws.send_bytes(pcm_bytes)


async def read_webrtc_ws(
    ws: web.WebSocketResponse,
    lock: asyncio.Lock,
    audio_queue: asyncio.Queue[bytes],
    ctrl_queue: asyncio.Queue[dict[str, Any]],
    stop_event: asyncio.Event,
) -> None:
    """Read validated binary PCM frames and JSON control commands from browser WebSocket."""
    try:
        async for msg in ws:
            if msg.type == WSMsgType.BINARY:
                data = msg.data
                if 0 < len(data) <= MAX_BINARY_CHUNK_BYTES and (len(data) % 2 == 0):
                    if audio_queue.full():
                        try:
                            audio_queue.get_nowait()
                        except asyncio.QueueEmpty:
                            pass
                    audio_queue.put_nowait(data)
            elif msg.type == WSMsgType.TEXT:
                ctrl = parse_ws_control_message(msg.data)
                if ctrl is None:
                    continue
                if ctrl["type"] == "ping":
                    await ws_send_json(ws, lock, {"type": "pong"})
                elif not ctrl_queue.full():
                    ctrl_queue.put_nowait(ctrl)
            elif msg.type in {WSMsgType.CLOSE, WSMsgType.ERROR}:
                break
    finally:
        stop_event.set()


def parse_ws_control_message(raw_text: str) -> dict[str, Any] | None:
    """Validate and sanitize incoming browser JSON control payloads."""
    if not raw_text or len(raw_text) > MAX_TEXT_FRAME_CHARS:
        return None
    try:
        payload = json.loads(raw_text)
    except (ValueError, TypeError):
        return None
    if not isinstance(payload, dict):
        return None
    msg_type = payload.get("type")
    if msg_type in {"interrupt", "ping", "wake_now", "sleep_now"}:
        return {"type": msg_type}
    if msg_type == "text_turn":
        text = str(payload.get("text", "")).strip()
        if not text or len(text) > MAX_USER_TEXT_CHARS:
            return None
        return {"type": "text_turn", "text": text}
    return None


async def flush_live_turn(memory: MemoryManager, in_parts: list[str], out_parts: list[str]) -> None:
    """Persist buffered user/assistant turn fragments off the loop and reset buffers."""
    u_txt, a_txt = "".join(in_parts).strip(), "".join(out_parts).strip()
    if u_txt or a_txt:
        await asyncio.to_thread(memory.record_turn, u_txt, a_txt)
    in_parts.clear()
    out_parts.clear()


async def cancel_pending_tasks(pending: set[asyncio.Task]) -> None:
    """Cancel remaining tasks and gather exceptions cleanly to prevent unretrieved warnings."""
    for task in pending:
        task.cancel()
    if pending:
        await asyncio.gather(*pending, return_exceptions=True)
