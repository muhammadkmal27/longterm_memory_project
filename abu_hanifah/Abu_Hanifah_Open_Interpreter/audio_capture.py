"""Microphone VAD capture, Windows Spacebar hotkey check, and wake-word parsing."""

import os
import re
import shutil
import sys
import threading
import time
import numpy as np

try:
    import msvcrt
except ImportError:  # pragma: no cover - non-Windows fallback
    msvcrt = None

try:
    import winsound
except ImportError:  # pragma: no cover - non-Windows fallback
    winsound = None

WAKE_WORD_PATTERN = re.compile(
    r"\b(?:abu\s*h?anif(?:ah|a|oh)?|abuhanif(?:ah|a)|abu\s*nifah|hanif(?:ah|a))\b",
    re.IGNORECASE,
)

HALLUCINATION_PHRASES = {
    "terima kasih kerana menonton",
    "terima kasih telah menonton",
    "terima kasih sudah menonton",
    "bahasa melayu malaysia",
    "terima kasih",
    "selamat tinggal",
    "maaf",
    "subscribe",
}


def is_whisper_hallucination(text: str) -> bool:
    """Reject known Whisper silence hallucinations or non-Malay phantom outputs."""
    normalized = " ".join(text.lower().strip(" .!?,:;\"'").split())
    if not normalized or normalized in HALLUCINATION_PHRASES:
        return True
    return not any("a" <= ch <= "z" for ch in normalized)


def cleanup_temp_file(path: str) -> None:
    """Safely remove a temporary audio file."""
    if path and os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            pass


def normalize_voice_audio(audio: np.ndarray) -> np.ndarray:
    """Boost genuinely voiced quiet audio without amplifying room hiss."""
    if audio.size == 0:
        return audio
    peak = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(np.square(audio))))
    if peak >= 0.004 and rms >= 0.0003 and peak < 0.55:
        gain = min(22.0, 0.55 / peak)
        return np.clip(audio * gain, -1.0, 1.0)
    return audio


def register_cuda_dlls() -> bool:
    """Expose NVIDIA CUDA DLLs on Windows and return True if cublas64_12 is ready."""
    if sys.platform != "win32":
        return True
    found_cublas = any(
        os.path.isfile(os.path.join(d, "cublas64_12.dll"))
        for d in os.environ.get("PATH", "").split(";")
        if d
    )
    nvidia_root = os.path.join(sys.prefix, "Lib", "site-packages", "nvidia")
    if os.path.isdir(nvidia_root):
        for pkg in ("cublas", "cudnn", "cuda_runtime"):
            bin_dir = os.path.join(nvidia_root, pkg, "bin")
            if os.path.isdir(bin_dir):
                try:
                    os.add_dll_directory(bin_dir)
                except OSError:
                    pass
                os.environ["PATH"] = f"{bin_dir};{os.environ.get('PATH', '')}"
                if os.path.isfile(os.path.join(bin_dir, "cublas64_12.dll")):
                    found_cublas = True
    return found_cublas


def play_ready_beep() -> None:
    """Emit a crisp non-blocking 75ms ready beep on Windows."""
    if winsound is not None:
        threading.Thread(
            target=lambda: winsound.Beep(880, 75), daemon=True
        ).start()


def detect_wake_word(transcript: str, wake_word: str = "abu hanifah") -> tuple[bool, str]:
    """Check if transcript contains the wake word and extract any trailing command."""
    text = (transcript or "").strip()
    if not text:
        return False, ""

    normalized_wake = re.escape(" ".join(wake_word.lower().split()))
    exact_pattern = re.compile(rf"\b{normalized_wake}\b", re.IGNORECASE)
    match = exact_pattern.search(text) or WAKE_WORD_PATTERN.search(text)
    if not match:
        return False, ""

    after = text[match.end() :].lstrip(" ,.:;!?-")
    return True, after.strip()


def drain_key_buffer() -> None:
    """Clear any queued key auto-repeats from the Windows console input buffer."""
    if msvcrt is None:
        return
    try:
        while msvcrt.kbhit():
            msvcrt.getch()
    except Exception:
        pass


def consume_space_press() -> bool:
    """Return True once when Space/Enter is pressed, draining key-repeat queue."""
    if msvcrt is None:
        return False
    detected = False
    try:
        while msvcrt.kbhit():
            ch = msvcrt.getch()
            if ch in {b" ", b"\r"}:
                detected = True
    except Exception:
        return False
    return detected


def record_until_silence(
    sample_rate: int = 16000,
    silence_seconds: float = 0.75,
    max_seconds: float = 20.0,
    rms_threshold: float = 0.0022,
    chunk_seconds: float = 0.2,
    cancel_on_space: bool = False,
    manual_trigger: bool = False,
    no_speech_timeout: float | None = None,
) -> np.ndarray:
    """Record mono audio with adaptive VAD, silence trimming, and fast timeout."""
    import sounddevice as sd

    block_size = max(256, int(sample_rate * chunk_seconds))
    frames: list[np.ndarray] = []
    rms_history: list[float] = []
    speech_started = False
    first_speech_idx = 0
    silence_elapsed = 0.0
    start_time = time.monotonic()

    try:
        with sd.InputStream(
            samplerate=sample_rate, channels=1, dtype="float32", blocksize=block_size
        ) as stream:
            while True:
                elapsed = time.monotonic() - start_time
                if elapsed >= max_seconds:
                    break
                if (
                    not speech_started
                    and no_speech_timeout is not None
                    and elapsed >= no_speech_timeout
                ):
                    break
                if cancel_on_space and consume_space_press():
                    raise InterruptedError("SPACE_PRESSED")

                chunk, _ = stream.read(block_size)
                mono = chunk[:, 0].copy()
                rms = float(np.sqrt(np.mean(np.square(mono))))
                frames.append(mono)
                rms_history.append(rms)

                noise_floor = min(rms_history[:3]) if len(rms_history) >= 2 else rms * 0.5
                gate = max(rms_threshold, min(noise_floor * 2.8, 0.009))

                if rms >= gate:
                    if not speech_started:
                        first_speech_idx = max(0, len(frames) - 2)
                    speech_started = True
                    silence_elapsed = 0.0
                elif speech_started:
                    silence_elapsed += chunk_seconds
                    if silence_elapsed >= silence_seconds:
                        break
    except InterruptedError:
        raise
    except Exception as exc:
        raise RuntimeError(f"Ralat mikrofon semasa merakam: {exc}") from exc

    if not frames:
        return np.array([], dtype=np.float32)

    if not speech_started:
        combined = np.concatenate(frames)
        if manual_trigger and float(np.max(np.abs(combined))) >= 0.005:
            return combined
        return np.array([], dtype=np.float32)

    return np.concatenate(frames[first_speech_idx:])
