"""Main entrypoint for Abu Hanifah Open Interpreter Voice Assistant (Windows)."""

import argparse
import os
import shutil
import sys

from agent_brain import AgentBrain
from antigravity_bridge import AntigravityBridge
from config import BASE_DIR, Settings, load_settings
from persistent_memory import MemoryManager
from voice_io import VoiceEngine, consume_space_press, record_until_silence
from audio_capture import drain_key_buffer, play_ready_beep


def run_startup_check(settings: Settings, memory: MemoryManager, bridge: AntigravityBridge) -> int:
    """Verify dependencies, audio hardware, memory files, and SDK status."""
    print("=== Semakan Sistem Abu Hanifah Open Interpreter ===")
    print(f"Mod Suara      : {settings.voice_mode}")
    print(f"Gemini Live    : {settings.gemini_live_model} ({'KUNCI SAH' if settings.gemini_api_key else 'TIADA KUNCI'}, suara={settings.gemini_live_voice})")
    print(f"Model DeepSeek : {settings.deepseek_model} ({settings.deepseek_api_base})")
    from open_interpreter_cli import find_interpreter_cli

    cli_path = find_interpreter_cli()
    backend = (settings.interpreter_backend or "auto").lower()
    if backend == "python":
        print("Otak Interpreter: Python legasi (INTERPRETER_BACKEND=python)")
    elif cli_path:
        print(f"Otak Interpreter: CLI baharu (Rust) -> {cli_path}")
    else:
        print("Otak Interpreter: Python legasi (CLI baharu tidak dijumpai)")
    print(f"API Key        : {'TELAH DIISI' if settings.deepseek_api_key else 'KOSONG!'}")
    print(f"Suara Classic  : {settings.tts_voice}")
    print(f"Enjin STT      : {settings.stt_engine} (Whisper fallback: {settings.whisper_model}/{settings.whisper_device})")
    print(f"Voice Barge-In : {'AKTIF' if settings.voice_barge_in else 'SPACE SAHAJA'} (peak >= {settings.voice_barge_in_peak})")
    print(f"FFmpeg         : {shutil.which('ffmpeg') or 'TIADA DI PATH'}")
    print(f"Memori Kekal   : {memory.build_startup_briefing()}")
    print(f"Jambatan       : {bridge.check_capabilities()}")
    tg_ok = "AKTIF" if (settings.telegram_bot_token and settings.telegram_allowed_chat_ids) else "BELUM DIKONFIGURASI"
    print(f"Telegram Bot   : {tg_ok} (allowlist={len(settings.telegram_allowed_chat_ids)})")
    try:
        import sounddevice as sd

        print(f"Peranti Audio  : {sd.default.device}")
    except Exception as exc:
        print(f"Peranti Audio  : RALAT ({exc})")
    return 0


def run_text_mode(brain: AgentBrain, memory: MemoryManager) -> None:
    """Run interactive terminal chat mode without microphone."""
    print("\nMod teks aktif. Taip 'keluar' atau tekan Ctrl+C untuk berhenti.\n")
    print(f"Abu Hanifah: {memory.build_startup_briefing()}")
    while True:
        try:
            user_input = input("\nTuan > ").strip()
            if not user_input:
                continue
            if user_input.lower() in {"keluar", "exit", "quit"}:
                print(brain.process_command("simpan sesi"))
                break
            reply = brain.process_command(user_input)
            print(f"Abu Hanifah > {reply}")
        except KeyboardInterrupt:
            print("\nMenyimpan memori sesi sebelum keluar...")
            memory.save_session_summary("Sesi teks ditutup dengan Ctrl+C.")
            break


def run_voice_mode(
    settings: Settings, voice: VoiceEngine, brain: AgentBrain, memory: MemoryManager
) -> None:
    """Continuous wake-word ('Abu Hanifah') + Spacebar hotkey voice loop."""
    briefing = memory.build_startup_briefing()
    print("\n============================================================")
    print("  ABU HANIFAH OPEN INTERPRETER — MOD LIVE MASA NYATA")
    print("  Sebut 'Abu Hanifah' atau tekan [SPACE] sekali untuk Mod Live")
    print("  Tekan [SPACE] bila-bila masa semasa AI bercakap untuk mencelah")
    print("  Sebut 'mod tidur' untuk jeda, atau [Ctrl+C] untuk keluar")
    print("============================================================\n")
    print(f"Abu Hanifah: {briefing}")
    if settings.stt_engine == "whisper":
        print("[Menyediakan telinga Whisper... sila tunggu sekejap]")
        voice.preload_whisper()
    else:
        print(f"[Enjin suara pantas ({settings.stt_engine}) berserta sandaran Whisper sedia]")
    try:
        voice.speak(f"Assalamualaikum Tuan. {briefing}", wait=True)
    except Exception as exc:
        print(f"[Amaran Audio/TTS]: {exc}")

    live_active = False
    silent_live_turns = 0
    barge_threshold = settings.voice_barge_in_peak if settings.voice_barge_in else None

    while True:
        try:
            interrupt_src = voice.wait_or_interrupt_speech(barge_threshold)
            space_pressed = (interrupt_src == "space") or consume_space_press()
            inline_cmd = ""

            if interrupt_src:
                live_active = True
                silent_live_turns = 0

            if not space_pressed and not live_active:
                woke, trailing, space_pressed = voice.listen_for_wake_chunk(chunk_seconds=2.8)
                if not woke:
                    continue
                voice.stop_speaking()
                live_active = True
                silent_live_turns = 0
                inline_cmd = trailing

            if space_pressed:
                live_active = True
                silent_live_turns = 0

            if not inline_cmd:
                if space_pressed or interrupt_src:
                    print("\n[MOD LIVE — MENCELAH / MENDENGAR] Sila bercakap sekarang...")
                    play_ready_beep()
                else:
                    print("\n[MOD LIVE AKTIF] Mendengar sambungan Tuan...")
                    play_ready_beep()
                drain_key_buffer()
                audio = record_until_silence(
                    sample_rate=settings.sample_rate,
                    silence_seconds=settings.silence_seconds,
                    max_seconds=settings.max_record_seconds,
                    rms_threshold=settings.speech_rms_threshold,
                    cancel_on_space=False,
                    manual_trigger=space_pressed or live_active,
                    no_speech_timeout=settings.no_speech_timeout,
                )
                if audio.size:
                    import numpy as np

                    rms_val = float(np.sqrt(np.mean(np.square(audio))))
                    peak_val = float(np.max(np.abs(audio)))
                    print(f"[Paras audio dirakam: rms={rms_val:.4f}, peak={peak_val:.4f}]")
                inline_cmd = voice.transcribe(audio) if audio.size else ""
                if not inline_cmd:
                    silent_live_turns += 1
                    if live_active and silent_live_turns >= 2:
                        live_active = False
                        silent_live_turns = 0
                        print("[Tiada suara 2 pusingan. Mod Live dijeda — sebut 'Abu Hanifah' atau tekan Space untuk sambung.]")
                    else:
                        print("[Tiada suara arahan dikesan. Mod Live masih mendengar...]")
                    continue

            silent_live_turns = 0
            print(f"Tuan (Suara): {inline_cmd}")
            normalized_cmd = inline_cmd.lower().strip(" .,!?")
            if normalized_cmd in {"mod tidur", "tunggu sebentar", "cukup dulu", "diam"}:
                live_active = False
                pause_msg = "Baik Tuan, saya tunggu panggilan Tuan."
                print(f"Abu Hanifah: {pause_msg}")
                voice.speak(pause_msg, wait=True)
                continue
            if normalized_cmd in {"keluar", "berhenti", "tutup pembantu"}:
                farewell = memory.save_session_summary("Sesi suara ditamatkan oleh Tuan.")
                print(f"Abu Hanifah: {farewell}")
                voice.speak(f"{farewell} Jumpa lagi, Tuan.", wait=True)
                break

            reply = brain.process_command(inline_cmd)
            print(f"Abu Hanifah: {reply}")
            voice.speak(reply, wait=False)

        except KeyboardInterrupt:
            print("\n[Ctrl+C] Menutup pembantu suara dan menyimpan memori kekal...")
            voice.stop_speaking()
            memory.save_session_summary("Sesi suara ditutup dengan Ctrl+C.")
            break
        except Exception as exc:
            print(f"[Ralat Sesi]: {exc}")


def main() -> int:
    # Pastikan process sentiasa bermula di folder Abu_Hanifah_Open_Interpreter supaya
    # sebarang fail relatif (termasuk output cua) tidak tertulis di folder lain.
    try:
        os.chdir(BASE_DIR)
    except OSError:
        pass
    parser = argparse.ArgumentParser(description="Abu Hanifah Voice Desktop Assistant")
    parser.add_argument("--check", action="store_true", help="Semak persekitaran & audio")
    parser.add_argument("--text", action="store_true", help="Jalankan dalam mod teks")
    parser.add_argument("--test-voice", action="store_true", help="Uji suara edge-tts")
    parser.add_argument("--classic", action="store_true", help="Paksa mod Whisper + Edge-TTS")
    parser.add_argument("--web", action="store_true", help="Jalankan UI Chrome WebRTC (localhost)")
    parser.add_argument("--terminal", action="store_true", help="Paksa mod terminal Gemini Live")
    parser.add_argument("--telegram", action="store_true", help="Jalankan jambatan Telegram Bot")
    parser.add_argument("--with-telegram", action="store_true", help="Hidupkan Telegram Bot di latar bersama suara")
    args = parser.parse_args()

    settings = load_settings()
    memory = MemoryManager(settings.memory_root, settings.local_memory_file)
    bridge = AntigravityBridge(settings.memory_root, settings.workspace_root, agy_model=settings.agy_model, agy_timeout=settings.agy_timeout_seconds)
    voice = VoiceEngine(settings)
    brain = AgentBrain(settings, memory, bridge)

    if args.check:
        return run_startup_check(settings, memory, bridge)
    if args.telegram:
        import asyncio
        from telegram_bridge import TelegramRemoteBridge

        asyncio.run(TelegramRemoteBridge(settings, brain, bridge).poll_forever())
        return 0
    if args.with_telegram:
        from telegram_bridge import start_telegram_daemon

        start_telegram_daemon(settings, brain, bridge)
    if args.test_voice:
        msg = f"Assalamualaikum Tuan. {memory.build_startup_briefing()}"
        print(f"Menguji suara ({settings.tts_voice}): {msg}")
        voice.speak(msg, wait=True)
        return 0
    if args.text:
        run_text_mode(brain, memory)
        return 0
    if not args.classic and settings.gemini_api_key:
        if args.web or (not args.terminal and settings.voice_mode == "gemini_web"):
            from web_live_server import run_web_mode

            print("\n============================================================")
            print("  ABU HANIFAH — CHROME WebRTC + GEMINI LIVE + DEEPSEEK")
            print(f"  Model: {settings.gemini_live_model} | Suara: {settings.gemini_live_voice}")
            print(f"  {memory.build_startup_briefing()}")
            print("  Membuka Google Chrome untuk tangkapan suara WebRTC (AEC+NS+AGC)")
            print("  Tekan [Ctrl+C] di tetingkap ini untuk menutup pelayan & simpan sesi")
            print("============================================================\n")
            run_web_mode(settings, brain, memory, bridge)
            return 0
        if args.terminal or settings.voice_mode == "gemini_live":
            from gemini_live_client import GeminiLiveAssistant

            print("\n============================================================")
            print("  ABU HANIFAH — GEMINI LIVE API + OPEN INTERPRETER DEEPSEEK")
            print(f"  Model: {settings.gemini_live_model} | Suara: {settings.gemini_live_voice}")
            print(f"  {memory.build_startup_briefing()}")
            print("  Mod Penuh Gemini Live — terus bercakap & boleh mencelah dengan suara!")
            print("  Tekan [Ctrl+C] untuk keluar & simpan memori sesi")
            print("============================================================\n")
            GeminiLiveAssistant(settings, brain, memory, bridge).run()
            return 0

    run_voice_mode(settings, voice, brain, memory)
    return 0


if __name__ == "__main__":
    sys.exit(main())
