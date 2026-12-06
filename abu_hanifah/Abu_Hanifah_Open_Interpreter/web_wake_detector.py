"""WebRTC Standby wake-word detector ('Abu Hanifah') and sleep phrase matcher."""

import asyncio
from collections import deque
import re
import time
from typing import Any
import numpy as np

from audio_capture import detect_wake_word, is_whisper_hallucination, normalize_voice_audio

SLEEP_COMMAND_PATTERN = re.compile(
    r"\b(?:close|clos|klos|klaus|klose|kloz|klows|tutup|henti|hentikan|stop|sleep|rehat)\s+"
    r"(?:abu\s*h?anif(?:ah|a|oh)?|abuhanif(?:ah|a)|abah\s*n?i\s*fa[h]?|abu\s*n?i\s*fa[h]?|pembantu|sesi)"
    r"|\b(?:mod\s+tidur|tamatkan\s+sesi|tutup\s+pembantu)\b",
    re.IGNORECASE,
)
SLEEP_ACK_PATTERN = re.compile(
    r"\b(?:mod\s+tidur\s+(?:sudah\s+|telah\s+)?diaktifkan|mengaktifkan\s+mod\s+tidur)\b",
    re.IGNORECASE,
)


def is_sleep_command(text: str) -> bool:
    """Return True if transcript requests putting Abu Hanifah into Standby/sleep mode."""
    normalized = " ".join((text or "").strip().split())
    if not normalized:
        return False
    return bool(SLEEP_COMMAND_PATTERN.search(normalized))


def is_sleep_ack(text: str) -> bool:
    """Return True if assistant output confirms sleep/standby mode activation."""
    normalized = " ".join((text or "").strip().split())
    if not normalized:
        return False
    return bool(SLEEP_ACK_PATTERN.search(normalized))


def extract_wake_and_command(text: str, wake_word: str = "abu hanifah") -> tuple[bool, str]:
    """Detect wake phrase while ensuring sleep commands never re-trigger wake."""
    if not text or is_sleep_command(text) or is_whisper_hallucination(text):
        return False, ""
    return detect_wake_word(text, wake_word=wake_word)


def fast_transcribe_for_wake(voice, audio: np.ndarray) -> str:
    """Transcribe normalized WebRTC PCM via fast Google ms-MY first, Whisper fallback.

    Any recognizer/network failure degrades to an empty transcript so the Standby
    loop keeps listening instead of tearing down the WebSocket.
    """
    if audio.size == 0:
        return ""
    try:
        normalized = normalize_voice_audio(audio)
        pcm16 = np.clip(normalized * 32767.0, -32768, 32767).astype(np.int16)
    except Exception as exc:
        print(f"[Wake STT audio gagal]: {type(exc).__name__}: {exc}", flush=True)
        return ""

    if hasattr(voice, "_transcribe_google"):
        try:
            ok, g_text = voice._transcribe_google(pcm16.tobytes())
        except Exception as exc:
            print(f"[Wake STT Google gagal, guna Whisper]: {type(exc).__name__}: {exc}", flush=True)
            ok, g_text = False, ""
        if ok:
            return "" if is_whisper_hallucination(g_text) else g_text

    if hasattr(voice, "_transcribe_whisper"):
        try:
            w_text = voice._transcribe_whisper(pcm16)
        except Exception as exc:
            print(f"[Wake STT Whisper gagal]: {type(exc).__name__}: {exc}", flush=True)
            return ""
        return "" if is_whisper_hallucination(w_text) else w_text

    try:
        return voice.transcribe(audio)
    except Exception as exc:
        print(f"[Wake STT gagal]: {type(exc).__name__}: {exc}", flush=True)
        return ""


class StandbyWakeDetector:
    """Segments soft human utterances from 20ms WebRTC PCM chunks for wake matching."""

    def __init__(
        self,
        sample_rate: int = 16000,
        chunk_ms: int = 20,
        rms_threshold: float = 0.0025,
        silence_seconds: float = 0.55,
        max_seconds: float = 3.6,
        min_seconds: float = 0.28,
    ) -> None:
        self.sample_rate = sample_rate
        self.chunk_seconds = chunk_ms / 1000.0
        self.rms_threshold = rms_threshold
        self.silence_seconds = silence_seconds
        self.max_seconds = max_seconds
        self.min_seconds = min_seconds
        self._preroll: deque[np.ndarray] = deque(maxlen=15)
        self._frames: list[np.ndarray] = []
        self._speech_active = False
        self._onset_hits = 0
        self._silence_elapsed = 0.0
        self._speech_elapsed = 0.0
        self._noise_floor = rms_threshold * 0.5
        self._cooldown_until = 0.0

    def reset(self, cooldown_seconds: float = 0.0) -> None:
        """Clear segment state and optionally pause capture after mode transitions."""
        self._preroll.clear()
        self._frames.clear()
        self._speech_active = False
        self._onset_hits = 0
        self._silence_elapsed = 0.0
        self._speech_elapsed = 0.0
        if cooldown_seconds > 0:
            self._cooldown_until = time.monotonic() + cooldown_seconds
        else:
            self._cooldown_until = 0.0

    def feed_pcm_bytes(self, pcm_bytes: bytes) -> np.ndarray | None:
        """Consume a 16kHz int16 PCM chunk; return float32 utterance when complete."""
        if not pcm_bytes or (len(pcm_bytes) % 2 != 0):
            return None
        if time.monotonic() < self._cooldown_until:
            return None

        samples = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        rms = float(np.sqrt(np.mean(np.square(samples))))
        peak = float(np.max(np.abs(samples)))
        gate = max(self.rms_threshold, min(self._noise_floor * 2.6, 0.012))
        voiced = rms >= gate or peak >= max(0.008, gate * 2.5)

        if not self._speech_active:
            self._preroll.append(samples)
            if voiced:
                self._onset_hits += 1
                if self._onset_hits >= 2:
                    self._speech_active = True
                    self._frames = list(self._preroll)
                    self._speech_elapsed = len(self._frames) * self.chunk_seconds
                    self._silence_elapsed = 0.0
            else:
                self._onset_hits = 0
                self._noise_floor = (0.9 * self._noise_floor) + (0.1 * rms)
            return None

        self._frames.append(samples)
        self._speech_elapsed += self.chunk_seconds
        if voiced:
            self._silence_elapsed = 0.0
        else:
            self._silence_elapsed += self.chunk_seconds

        if self._silence_elapsed >= self.silence_seconds or self._speech_elapsed >= self.max_seconds:
            segment = np.concatenate(self._frames)
            elapsed = self._speech_elapsed
            self.reset()
            if elapsed >= self.min_seconds:
                return segment
        return None


async def wait_for_standby_wake(
    audio_queue: asyncio.Queue[bytes],
    ctrl_queue: asyncio.Queue[dict[str, Any]],
    stop_event: asyncio.Event,
    detector: StandbyWakeDetector,
    voice,
    wake_word: str = "abu hanifah",
    on_heard=None,
) -> tuple[str, str]:
    """Listen locally in Standby mode until wake phrase, manual wake, or disconnect."""
    while not stop_event.is_set():
        while not ctrl_queue.empty():
            ctrl = ctrl_queue.get_nowait()
            ctype = ctrl.get("type")
            if ctype == "wake_now":
                return "manual_wake", ""
            if ctype == "text_turn":
                return "manual_wake", str(ctrl.get("text", ""))

        try:
            pcm_chunk = audio_queue.get_nowait()
        except asyncio.QueueEmpty:
            await asyncio.sleep(0.02)
            continue

        utterance = detector.feed_pcm_bytes(pcm_chunk)
        if utterance is None:
            continue

        transcript = await asyncio.to_thread(fast_transcribe_for_wake, voice, utterance)
        if not transcript:
            continue
        woke, trailing = extract_wake_and_command(transcript, wake_word=wake_word)
        if on_heard:
            await on_heard(transcript, woke)
        if woke:
            return "wake", trailing
    return "disconnect", ""
