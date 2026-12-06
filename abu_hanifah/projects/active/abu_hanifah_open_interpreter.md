# 🎙️ Abu Hanifah Open Interpreter (Voice Desktop AI Agent)

- **Lokasi Kod:** `c:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_Open_Interpreter`
- **Status:** Aktif & Sedia Digunakan (`Python 3.11.9 venv`)
- **Tarikh Dibina:** 2026-12-02

## Ciri-Ciri Teras
- **Otak & Kawalan Windows:** `open-interpreter 0.4.3` + DeepSeek API (`deepseek/deepseek-chat` via `https://api.deepseek.com`).
- **Telinga & Mulut Dua Hala (`Mod Gemini Live` + `Mod Classic`):**
  - **Mod Utama (`VOICE_MODE=gemini_live`):** `gemini_live_client.py` + `live_audio_io.py` menggunakan Gemini Multimodal Live API (`gemini-2.5-flash-native-audio-preview-12-2025`, suara lelaki `Orus`, *AutomaticActivityDetection*, dan *Tool Calling* bersambung terus ke Open Interpreter DeepSeek + Persistent Memory + Antigravity Bridge).
  - **Mod Sandaran Lokal (`--classic`):** `faster-whisper medium` (`NVIDIA GeForce GTX 1650 CUDA` / CPU fallback) + `sounddevice` + `edge-tts` (`ms-MY-OsmanNeural`).
- **Abu Hanifah Persistent Memory (`persistent_memory.py`):** Menyuntik konteks teras (`master-memory.md`, `identity-core.md`, `user-preferences.md`, `project-list.md`, `session/current-session.md`) serta `memory_store.json` setiap sesi bermula, dan menyokong simpanan memori kekal melalui suara (`"ingat ni..."`, `"simpan memori..."`, penutupan sesi) dengan penapisan automatik terhadap rahsia/API key.
- **Jambatan Antigravity SDK ("Cara B") & Pelancar Sistem:** `antigravity_bridge.py` (`google-antigravity 0.1.24`) serta pelancar terus `Abu_Hanifah_Saham` dan `Abu_Hanifah_Automatic`.
