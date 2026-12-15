"""Real-time PCM stream ring buffer, smart AGC preamp, and Gemini Live tools."""

import json
import re
import threading
import time
import numpy as np
from google.genai import types

_CLOSING_PHRASE_RE = re.compile(r"\b(?:thank\s+you|thanks|terima\s+kasih|tqvm)\b", re.IGNORECASE)


def is_closing_phrase(text: str) -> bool:
    """Return True if user utterance closes the topic (e.g. 'Thank you')."""
    return bool(_CLOSING_PHRASE_RE.search(text or ""))


def tool_call_key(name: str, args: dict) -> str:
    """Build deterministic key for deduplicating identical live tool calls."""
    norm = {k: " ".join(str(v).lower().split()) for k, v in sorted((args or {}).items())}
    return f"{name}:{json.dumps(norm, ensure_ascii=False)}"


def is_duplicate_tool_call(state: dict | None, key: str, now: float) -> bool:
    """Block duplicate concurrent calls or unprompted self-retries within 15s."""
    if state is None:
        return False
    if key in state.setdefault("active_tools", set()):
        return True
    recent = state.setdefault("recent_tools", {})
    return not state.get("saw_user_since_tool", True) and (now - recent.get(key, -999.0)) < 15.0


class AudioStreamPlayer:
    """Thread-safe ring buffer playing 24kHz mono int16 PCM with instant clear."""

    def __init__(self) -> None:
        self._buf = bytearray()
        self._lock = threading.Lock()
        self._last_audio_at = 0.0

    def append(self, pcm_bytes: bytes) -> None:
        if not pcm_bytes:
            return
        with self._lock:
            self._buf.extend(pcm_bytes)
            self._last_audio_at = time.monotonic()

    def clear(self) -> None:
        with self._lock:
            self._buf.clear()

    def is_speaking(self, tail_guard: float = 0.15) -> bool:
        with self._lock:
            if self._buf:
                return True
            return (time.monotonic() - self._last_audio_at) < tail_guard

    def read_into_callback(self, outdata, frames: int) -> None:
        needed = frames * 2
        with self._lock:
            if len(self._buf) >= needed:
                chunk = bytes(self._buf[:needed])
                del self._buf[:needed]
            else:
                chunk = bytes(self._buf) + b"\x00" * (needed - len(self._buf))
                self._buf.clear()
        outdata[:, 0] = np.frombuffer(chunk, dtype=np.int16)


class AdaptiveMicAGC:
    """Automatic gain control boosting quiet human speech while keeping noise low."""

    def __init__(self, target_peak: float = 9000.0, max_gain: float = 24.0) -> None:
        self.target_peak = target_peak
        self.max_gain = max_gain
        self._smooth_gain = 2.0

    def process(self, pcm_bytes: bytes, speaker_active: bool = False) -> tuple[bytes, int]:
        if not pcm_bytes:
            return pcm_bytes, 0
        samples = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32)
        raw_peak = float(np.max(np.abs(samples)))
        if speaker_active and raw_peak < 750.0:
            return b"\x00" * len(pcm_bytes), int(raw_peak)
        if raw_peak < 22.0:
            desired = 1.5
        elif raw_peak < 60.0:
            desired = 2.5
        else:
            desired = min(self.max_gain, max(2.5, self.target_peak / raw_peak))
        alpha = 0.75 if desired > self._smooth_gain else 0.25
        self._smooth_gain = ((1.0 - alpha) * self._smooth_gain) + (alpha * desired)
        boosted = np.clip(samples * self._smooth_gain, -32768.0, 32767.0).astype(np.int16)
        return boosted.tobytes(), int(raw_peak)


def apply_mic_preamp(pcm_bytes: bytes, gain: float = 4.0) -> bytes:
    """Apply fixed digital preamp to int16 PCM bytes safely without clipping."""
    if gain <= 1.0 or not pcm_bytes:
        return pcm_bytes
    samples = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) * gain
    return np.clip(samples, -32768.0, 32767.0).astype(np.int16).tobytes()


def build_live_tools() -> list[types.Tool]:
    """Declare Windows desktop, persistent memory, and Antigravity tools for Live."""
    str_s = lambda desc: types.Schema(type="STRING", description=desc)
    return [
        types.Tool(
            function_declarations=[
                types.FunctionDeclaration(
                    name="kawal_komputer_atau_sistem",
                    behavior=types.Behavior.NON_BLOCKING,
                    description=(
                        "Jalankan arahan pada Windows PC Tuan melalui Open Interpreter DeepSeek "
                        "atau sistem tempatan (buka app Windows, browser Playwright/Chrome, semak fail, saham, Threads)."
                    ),
                    parameters=types.Schema(
                        type="OBJECT",
                        properties={"arahan": str_s("Arahan tugasan komputer dalam Bahasa Melayu")},
                        required=["arahan"],
                    ),
                ),
                types.FunctionDeclaration(
                    name="buka_laman",
                    behavior=types.Behavior.NON_BLOCKING,
                    description=(
                        "Buka laman web untuk Tuan. WAJIB gunakan tool ini bila Tuan berkata 'buka ...' "
                        "(contoh: 'buka gemini', 'buka api deepseek', 'buka gmail'). "
                        "Hantar permintaan Tuan SEPENUHNYA SEPERTI DIDENGAR — JANGAN tulis semula, "
                        "JANGAN tukar kepada URL sendiri, JANGAN tambah perkataan lain."
                    ),
                    parameters=types.Schema(
                        type="OBJECT",
                        properties={
                            "permintaan": str_s("Ayat Tuan yang asal tanpa diubah, contoh: 'buka api deepseek'"),
                        },
                        required=["permintaan"],
                    ),
                ),
                types.FunctionDeclaration(
                    name="simpan_skill",
                    behavior=types.Behavior.NON_BLOCKING,
                    description=(
                        "Simpan nota, fakta, arahan kekal, atau prosedur sebagai FAIL SKILL kekal dalam folder skills. "
                        "WAJIB dipanggil bila Tuan berkata 'simpan memori', 'ingat ni', 'buat skill', 'simpan skill', "
                        "'ajar skill', 'rekod skill', atau memberi sebarang arahan yang perlu diingati selama-lamanya. "
                        "JANGAN hantar tugasan ini ke Antigravity."
                    ),
                    parameters=types.Schema(
                        type="OBJECT",
                        properties={
                            "nota": str_s("Isi skill: tajuk, atau 'tajuk: langkah 1, langkah 2'"),
                        },
                        required=["nota"],
                    ),
                ),
                types.FunctionDeclaration(
                    name="simpan_memori_kekal",
                    behavior=types.Behavior.NON_BLOCKING,
                    description=(
                        "Alias lama untuk simpan_skill. Simpan nota penting sebagai fail skill kekal. "
                        "Guna tool ini bila Tuan berkata 'simpan memori kekal'."
                    ),
                    parameters=types.Schema(
                        type="OBJECT",
                        properties={"nota": str_s("Isi fakta atau nota untuk diingati")},
                        required=["nota"],
                    ),
                ),
                types.FunctionDeclaration(
                    name="research_web",
                    behavior=types.Behavior.NON_BLOCKING,
                    description=(
                        "Cari maklumat di Google/pelbagai laman web secara SENYAP (headless, tanpa buka tetingkap "
                        "atau mengganggu skrin Tuan), baca sumber, dan pulangkan rumusan. "
                        "WAJIB panggil tool ini bila Tuan berkata 'research ...', 'kaji ...', 'cari maklumat ...', "
                        "'google ...', atau 'search ...'. Hantar topik Tuan seperti didengar."
                    ),
                    parameters=types.Schema(
                        type="OBJECT",
                        properties={
                            "topik": str_s("Topik atau soalan yang Tuan mahu di-research, contoh: 'cara kerja solar panel'"),
                        },
                        required=["topik"],
                    ),
                ),
                types.FunctionDeclaration(
                    name="hantar_ke_antigravity",
                    behavior=types.Behavior.NON_BLOCKING,
                    description=(
                        "Hantar tugasan berat atau suntingan kod kompleks dan pelayar visual ke Antigravity CLI (agy) "
                        "(bukan untuk sekadar membuka browser Chrome atau Playwright biasa)."
                    ),
                    parameters=types.Schema(
                        type="OBJECT",
                        properties={"arahan": str_s("Arahan kejuruteraan untuk Antigravity")},
                        required=["arahan"],
                    ),
                ),
            ]
        )
    ]
