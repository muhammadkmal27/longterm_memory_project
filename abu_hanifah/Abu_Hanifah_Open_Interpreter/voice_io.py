"""Voice I/O engine: faster-whisper STT (CPU/CUDA) and interruptible edge-tts."""

import asyncio
import os
import tempfile
import threading
import time
import numpy as np

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from audio_capture import (
    cleanup_temp_file,
    consume_space_press,
    detect_wake_word,
    is_whisper_hallucination,
    normalize_voice_audio,
    record_until_silence,
    register_cuda_dlls,
)
from config import Settings

GOOGLE_STT_TIMEOUT_SECONDS = 4.0

__all__ = [
    "VoiceEngine",
    "consume_space_press",
    "detect_wake_word",
    "is_whisper_hallucination",
    "record_until_silence",
]


class VoiceEngine:
    """Manages faster-whisper transcription and interruptible edge-tts speech output."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._whisper_model = None
        self._active_device = settings.whisper_device
        self._force_cpu = False
        self._mixer_ready = False
        self._speaking_stop = threading.Event()
        self._playback_thread: threading.Thread | None = None

    def _ensure_whisper(self):
        if self._whisper_model is None:
            from faster_whisper import WhisperModel

            local_dir = os.path.join(os.path.dirname(__file__), "models", f"faster-whisper-{self.settings.whisper_model}")
            model_src = local_dir if os.path.isfile(os.path.join(local_dir, "model.bin")) else self.settings.whisper_model
            device = "cpu" if self._force_cpu else self.settings.whisper_device.lower()
            compute = self.settings.whisper_compute_type
            if device in {"cuda", "auto"} and register_cuda_dlls():
                try:
                    self._whisper_model = WhisperModel(model_src, device="cuda", compute_type="int8_float16" if compute == "int8" else compute)
                    self._active_device = "cuda"
                    return self._whisper_model
                except Exception:
                    if device == "cuda":
                        print("[Amaran CUDA]: Gagal muat GPU, beralih ke CPU.")
            self._whisper_model = WhisperModel(model_src, device="cpu", compute_type="int8", cpu_threads=min(8, os.cpu_count() or 4))
            self._active_device = "cpu"
        return self._whisper_model

    def preload_whisper(self) -> None:
        """Warm up Whisper model ahead of time to avoid first-utterance delay."""
        self._ensure_whisper()

    def _ensure_mixer(self) -> None:
        if not self._mixer_ready:
            import pygame

            pygame.mixer.init()
            self._mixer_ready = True

    def _transcribe_google(self, pcm16_bytes: bytes) -> tuple[bool, str]:
        """Fast Malaysian Malay recognition via Google Web Speech; returns (ok, text)."""
        import speech_recognition as sr

        recognizer = sr.Recognizer()
        recognizer.operation_timeout = GOOGLE_STT_TIMEOUT_SECONDS
        audio_data = sr.AudioData(pcm16_bytes, self.settings.sample_rate, 2)
        try:
            text = recognizer.recognize_google(audio_data, language="ms-MY")
            return True, (text or "").strip()
        except sr.UnknownValueError:
            return True, ""
        except (sr.RequestError, OSError):
            # Socket resets (WinError 10053/10054) are raised as OSError by urlopen and
            # bypass speech_recognition's RequestError wrapper, so they must be swallowed
            # here or they tear down the whole WebSocket session.
            return False, ""

    def _transcribe_whisper(self, pcm16: np.ndarray) -> str:
        from scipy.io.wavfile import write as wav_write

        fd, tmp_wav = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            wav_write(tmp_wav, self.settings.sample_rate, pcm16)
            for _ in range(2):
                model = self._ensure_whisper()
                beam = 4 if self._active_device == "cuda" else 1
                try:
                    segments, _ = model.transcribe(
                        tmp_wav,
                        language=self.settings.whisper_language,
                        beam_size=beam,
                        vad_filter=True,
                        condition_on_previous_text=False,
                        no_speech_threshold=0.6,
                        log_prob_threshold=-1.0,
                        compression_ratio_threshold=2.4,
                        initial_prompt="Abu Hanifah, buka, semak, watchlist, saham, Threads, Antigravity.",
                    )
                    kept = [seg.text.strip() for seg in segments if getattr(seg, "no_speech_prob", 0.0) < 0.70 and seg.text.strip()]
                    return " ".join(kept).strip()
                except RuntimeError as exc:
                    if self._active_device == "cuda" and ("cublas" in str(exc).lower() or "cudnn" in str(exc).lower()):
                        self._force_cpu, self._whisper_model = True, None
                        continue
                    raise
            return ""
        finally:
            cleanup_temp_file(tmp_wav)

    def transcribe(self, audio: np.ndarray) -> str:
        """Transcribe audio using Google ms-MY (auto) with offline Whisper fallback."""
        if audio.size == 0:
            return ""
        try:
            normalized = normalize_voice_audio(audio)
            pcm16 = np.clip(normalized * 32767.0, -32768, 32767).astype(np.int16)
            if self.settings.stt_engine in {"auto", "google"}:
                ok, g_text = self._transcribe_google(pcm16.tobytes())
                if ok:
                    return "" if is_whisper_hallucination(g_text) else g_text
                if self.settings.stt_engine == "google":
                    return ""
            w_text = self._transcribe_whisper(pcm16)
            return "" if is_whisper_hallucination(w_text) else w_text
        except Exception as exc:
            raise RuntimeError(f"Ralat transkripsi STT: {exc}") from exc

    def stop_speaking(self) -> None:
        """Interrupt ongoing TTS synthesis or playback immediately."""
        self._speaking_stop.set()
        if self._mixer_ready:
            try:
                import pygame

                pygame.mixer.music.stop()
                pygame.mixer.music.unload()
            except Exception:
                pass

    def _speak_and_play_worker(self, text: str, mp3_path: str) -> None:
        import edge_tts, pygame

        try:
            asyncio.run(edge_tts.Communicate(text, self.settings.tts_voice).save(mp3_path))
            if self._speaking_stop.is_set():
                return
            self._ensure_mixer()
            pygame.mixer.music.load(mp3_path)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy() and not self._speaking_stop.is_set():
                time.sleep(0.05)
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()
        except Exception:
            pass
        finally:
            cleanup_temp_file(mp3_path)

    def is_speaking(self) -> bool:
        """Return True while TTS synthesis or playback thread is active."""
        return self._playback_thread is not None and self._playback_thread.is_alive()

    def wait_or_interrupt_speech(self, voice_barge_in_peak: float | None = None) -> str:
        """Wait while TTS plays; return 'space' or 'voice' immediately on interrupt."""
        if not self.is_speaking():
            return ""
        if voice_barge_in_peak is None:
            while self.is_speaking():
                if consume_space_press():
                    self.stop_speaking()
                    return "space"
                time.sleep(0.05)
            return ""

        import sounddevice as sd

        block_size, loud_streak = max(256, int(self.settings.sample_rate * 0.1)), 0
        try:
            with sd.InputStream(
                samplerate=self.settings.sample_rate, channels=1, dtype="float32", blocksize=block_size
            ) as stream:
                while self.is_speaking():
                    if consume_space_press():
                        self.stop_speaking()
                        return "space"
                    chunk, _ = stream.read(block_size)
                    peak = float(np.max(np.abs(chunk[:, 0])))
                    loud_streak = loud_streak + 1 if peak >= voice_barge_in_peak else 0
                    if loud_streak >= 2:
                        self.stop_speaking()
                        return "voice"
        except Exception:
            return self.wait_or_interrupt_speech(None)
        return ""

    def speak(self, text: str, wait: bool = False) -> None:
        """Synthesize and play Bahasa Melayu TTS asynchronously."""
        cleaned = (text or "").strip()
        if not cleaned:
            return
        self.stop_speaking()
        self._speaking_stop.clear()
        fd, tmp_mp3 = tempfile.mkstemp(suffix=".mp3")
        os.close(fd)
        worker = threading.Thread(
            target=self._speak_and_play_worker, args=(cleaned, tmp_mp3), daemon=True
        )
        self._playback_thread = worker
        worker.start()
        if wait:
            worker.join(timeout=60.0)

    def listen_for_wake_chunk(self, chunk_seconds: float = 2.8) -> tuple[bool, str, bool]:
        """Record a short window; return (woke, trailing_command, space_pressed)."""
        try:
            audio = record_until_silence(
                sample_rate=self.settings.sample_rate,
                silence_seconds=0.65,
                max_seconds=chunk_seconds,
                rms_threshold=self.settings.speech_rms_threshold,
                cancel_on_space=True,
                no_speech_timeout=chunk_seconds,
            )
        except InterruptedError:
            return True, "", True
        if audio.size == 0:
            return False, "", False
        text = self.transcribe(audio)
        if not text:
            return False, "", False
        woke, trailing = detect_wake_word(text, wake_word=self.settings.wake_word)
        if not woke and text:
            print(f"[Terdengar bukan kata kunci]: {text}")
        return woke, trailing, False
