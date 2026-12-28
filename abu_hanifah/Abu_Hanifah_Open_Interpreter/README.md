# Abu Hanifah Open Interpreter (Pembantu Suara Desktop Windows)

Pembantu desktop suara masa nyata untuk Windows 10/11 yang menggabungkan **Open Interpreter**, **DeepSeek API**, **Gemini Live API**, **faster-whisper (STT)**, **edge-tts + pygame (TTS Bahasa Melayu Malaysia)**, **Otak Abu Hanifah (Persistent Memory)**, dan **Google Antigravity CLI (`agy`) + Playwright MCP**.

> **📖 Fasa 1 — Dokumentasi Lengkap**
> Fail ini mendokumentasikan **Fasa 1** sistem Abu Hanifah Open Interpreter: kesemua ciri yang telah siap dibina **dan** cara menggunakannya langkah demi langkah. Jika ini kali pertama anda mahu hidupkan Abu Hanifah, baca dokumen ini dari atas ke bawah.

---

## 1. Apa Itu Sistem Ini?

Sistem ini menjadikan **Abu Hanifah** — pembantu AI peribadi anda — hidup di desktop Windows dengan **suara sebenar**:

- **Dengar** arahan suara anda — panggil dengan sebut **"Abu Hanifah"** atau tekan `Space`.
- **Jawab** dalam Bahasa Melayu Malaysia dengan suara lelaki (`Osman`) atau wanita (`Yasmin`).
- **Fikir** menggunakan DeepSeek/Open Interpreter untuk tugasan ringan, dan hantar tugasan berat kepada **Antigravity CLI (`agy`)** akaun anda.
- **Ingat** segala-galanya dalam **Otak Abu Hanifah** (fail Markdown + JSON) — ingatan tidak hilang walaupun komputer ditutup.
- **Bertindak** — jalankan kod Python, buka pelayar Chrome Playwright, hidupkan sistem tempatan (monitor saham, automasi Threads), semak harga saham Bursa Malaysia, dan banyak lagi.

## 2. Fasa 1 — Senarai Ciri Lengkap

### 2.1 Suara & Audio (Mikrofon + TTS)

| Ciri | Penerangan |
| --- | --- |
| **Wake-Word `"Abu Hanifah"`** | Panggil Abu Hanifah hanya dengan menyebut namanya (ejaan variasi seperti "Abu Hanifa", "Hanifah" juga dikenali). Arahan boleh terus disebut selepas nama: *"Abu Hanifah, semak ruang cakera"*. |
| **Kekunci `Space`** | Tekan `Space` untuk terus bercakap tanpa wake-word, dan tekan `Space` sekali lagi **semasa AI bercakap** untuk mencelah (barge-in). |
| **Voice Barge-In** | Pilihan `VOICE_BARGE_IN=true` — mencelah jawapan AI dengan suara kuat (disyorkan `false` untuk speaker laptop, `true` jika guna earphone). |
| **Auto-Detect Senyap (VAD)** | Mikrofon berhenti merakam secara automatik apabila anda diam (≈1.15 saat senyap, maksimum 20 saat setiap rakaman, tamat 5 saat jika tiada suara langsung). |
| **STT Dua Enjin** | `faster-whisper` (offline, bahasa `ms`, CUDA/CPU auto) dengan sandaran **Google Speech ms-MY** untuk transkripsi pantas (`STT_ENGINE=auto`). |
| **Penapis Halusinasi Whisper** | Buang transkripsi hantu biasa ("Terima kasih kerana menonton", "Subscribe", dsb.) supaya AI tidak tersalah dengar. |
| **TTS Bahasa Melayu Malaysia** | Suara `ms-MY-OsmanNeural` (lelaki) atau `ms-MY-YasminNeural` (wanita) melalui `edge-tts`, dimainkan secara *non-blocking* dengan `pygame` supaya AI boleh terus mendengar sambil bercakap. |
| **Bunyi Bip Sedia** | Bunyi bip 75ms menandakan AI sudah sedia mendengar arahan anda. |
| **Penguat Suara Adaptif** | Suara perlahan dikuatkan tanpa menguatkan bunyi bising bilik (normalisasi audio automatik). |

### 2.2 Otak Abu Hanifah — Memori Kekal

| Ciri | Penerangan |
| --- | --- |
| **Memori Kekal Merentas Sesi** | Setiap permulaan, Abu Hanifah memuat: `master-memory.md`, `identity/identity-core.md`, `relationship/user-preferences.md`, `projects/project-list.md` dan `session/current-session.md`. |
| **Simpan Fakta = Simpan Skill** | Sebut *"Ingat ni, saya suka laporan ringkas"* atau *"Simpan memori saya suka laporan ringkas"* — Abu Hanifah menulis fail **skill kekal** di `abu_hanifah/skills/learned-*.md` (tiada had, tiada pemadaman). Ia **tidak** lagi disimpan sebagai `facts` bergolek yang terhad 50 entri. Berfungsi dalam **semua mod**: teks, klasik, terminal Live, Chrome WebRTC, dan Telegram. |
| **Jaminan Simpan Skill (WebRTC)** | Gemini Live ada tool `simpan_skill`. Jika Gemini terlupa memanggil tool itu, sistem tetap menyimpan skill secara automatik pada akhir giliran — jadi ia tidak boleh lagi mendakwa "sudah disimpan" tanpa fail sebenar. |
| **Indeks Skill Sentiasa Dirujuk** | Setiap permulaan dan setiap giliran, **senarai penuh semua skill** dimasukkan ke dalam konteks otak. Abu Hanifah tidak boleh "lupa" skill yang pernah direkod. |
| **Ringkasan Sesi Automatik** | Setiap kali keluar (Ctrl+C atau arahan "keluar"), ringkasan sesi disimpan ke memori kekal. |
| **Catatan Perbualan** | 20 pusingan perbualan terakhir direkodkan secara automatik ke `memory_store.json`. |
| **Pelindung Rahsia** | Sebarang kunci API (`sk-...`, `AIza...`) yang tersalah masuk ke memori **dibuang secara automatik** sebelum disimpan. |

### 2.3 Otak Pintar — Open Interpreter + Penghala Tugasan

| Ciri | Penerangan |
| --- | --- |
| **Open Interpreter + DeepSeek** | Jalankan kod Python sebenar pada komputer anda menerusi arahan suara/teks. |
| **Penghala Tugasan Pintar** | Tugasan ringan → DeepSeek (pantas, murah). Tugasan berat (baiki kod, debug, refactor, isi borang web, dsb.) → **Antigravity CLI (`agy`)** dengan kuota akaun anda. |
| **Pelaksana Python Selamat** | Kod Python dijalankan melalui subprocess (bukan kernel Jupyter yang mudah ranap), dengan had masa 45 saat. |
| **Semak Kuota Antigravity** | *"Baki kredit Antigravity"* — baca had kuota mingguan & 5-jam akaun `agy` anda terus. |
| **Hantar Terus ke Antigravity** | *"Hantar ke Antigravity: baiki skrip ni"* — hantar tugasan berat ke `agy` secara eksplisit. |

### 2.4 Skill Belajar Sendiri & Checkpoint

| Ciri | Penerangan |
| --- | --- |
| **Skill Auto-Belajar** | Selepas tugasan berjaya yang bukan remeh, Abu Hanifah **menyimpan sendiri** langkah penyelesaiannya ke `abu_hanifah/skills/learned-*.md`. |
| **Ajar Skill Secara Manual** | *"Simpan skill buat backup: 1. buka folder ini 2. salin ke pemacu D"* — rekod langkah untuk diguna semula. Perkataan **simpan / rekod / ajar / buat / bina / cipta / tulis / tambah** + *skill* semuanya diterima. **"Simpan memori"** dan **"ingat ni"** juga menulis fail skill kekal. Arahan skill **diutamakan** sebelum pengesan pelayar, jadi ayat seperti *"buat skill buka KLSE screener"* menyimpan fail skill — bukan membuka Chrome. |
| **Senarai Skill** | *"Senarai skill"* atau *"Apa skill yang ada"* — senaraikan semua skill yang tersimpan. |
| **Satu Folder Sahaja** | Semua skill disimpan dan dibaca dari `abu_hanifah/skills/`. Tiada folder lain dibaca, jadi jangan simpan skill di tempat lain. |
| **Auto-Belajar Berpagar** | Sistem tidak lagi menyimpan perintah PowerShell (`Out-File`, `Set-Content`, `Write-Output`, `New-Item`) sebagai skill — hanya niat/prosedur sebenar. |
| **Rujukan Skill Automatik** | Sebelum menjawab, Abu Hanifah mencari skill berkaitan dan menggunakannya sebagai rujukan. |
| **Checkpoint & Rollback** | Sebelum tugasan mengubah kod (baiki/edit/padam fail), sistem menyimpan salinan fail ke `.checkpoints`. Sebut *"Rollback perubahan"* untuk pulihkan semula. |

### 2.5 Kawalan Sistem Tempatan & Pelayar

| Ciri | Penerangan |
| --- | --- |
| **Monitor & Scan Saham** | *"Hidupkan monitor saham"* → jalankan pemantau BBMTF. *"Scan saham"* → jalankan pengimbas kaunter (`scan_rolling_pure_bb.py --auto-add`). |
| **Automasi Threads** | *"Iklan Threads variasi 2"* → siarkan iklan terus. *"Jalankan kempen Threads"* → kempen automatik setiap 1 jam. |
| **Buka Pelayar Chrome Playwright** | *"Buka Gmail"*, *"Buka TradingView"*, *"Buka KLSE Screener"* — buka/lamakan semula profil Chrome kekal dengan CDP (port `9222` saham, `9223` Threads). |
| **Laman AI/Video (Chrome Biasa)** | *"Buka Gemini"*, *"Buka Claude"*, *"Buka ChatGPT"*, *"Buka Copilot"*, *"Buka Perplexity"*, *"Buka YouTube"*, *"Buka DeepSeek"* — dibuka dalam **Google Chrome biasa** (profil peribadi anda), bukan profil Playwright. |
| **Aplikasi Desktop (Skill .exe)** | *"Buka WhatsApp"*, *"Buka Telegram"* — jika ada skill yang menyimpan laluan `.exe` atau `shell:AppsFolder\...!App`, aplikasi desktop dilancarkan. Jika proses aplikasi tersangkut di Task Manager tanpa tetingkap (cth `WhatsApp.Root.exe`), proses itu dimatikan dahulu (`taskkill`) dan aplikasi dibuka semula. *"Buka WhatsApp web"* tetap guna pelayar. |
| **Laman Perlu Log Masuk (Playwright)** | *"Buka Gmail"*, *"Buka WhatsApp Web"*, *"Buka Telegram Web"*, *"Buka Instagram"*, *"Buka TikTok"* — guna profil Chrome Playwright kekal supaya sesi log masuk dikekalkan. |
| **Skill Diutamakan** | Jika ada skill yang sepadan, Abu Hanifah **wajib** ikut skill itu — tidak reka langkah sendiri dan tidak membuka KLSE jika tidak diminta. Kata pengisi seperti *"boleh tak"*, *"cuba"*, *"sekali lagi"* tidak lagi memutuskan padanan skill. |
| **Snapshot on Demand (Vision)** | *"Tengok skrin saya"*, *"snapshot"*, *"tangkap skrin"* — tangkap monitor tempat kursor, hantar ke DeepSeek vision, dan terangkan apa yang kelihatan. Berfungsi dalam mod Klasik, Teks, dan Telegram. |
| **Research Web Senyap (Headless)** | *"Research cara kerja panel solar"*, *"Kaji ..."*, *"Cari maklumat ..."*, *"Google ..."* — Abu Hanifah cari di DuckDuckGo/Google, baca beberapa laman web, dan beri rumusan Bahasa Melayu **tanpa membuka tetingkap pelayar** (skrin anda tidak terganggu). Berfungsi dalam semua mod (Klasik, Teks, WebRTC, Telegram `/research`). |
| **URL Skill Mengatasi Shortcut** | Jika skill anda mengandungi URL, URL itu digunakan walaupun ada laman lalai yang sama nama. Contoh: skill *"Buka DeepSeek API"* (`platform.deepseek.com/usage`) berbeza daripada *"Buka DeepSeek"* (`chat.deepseek.com`) — Abu Hanifah pilih mengikut kata kunci anda. |
| **Tool `buka_laman` (WebRTC)** | Dalam mod Chrome WebRTC, Gemini menghantar **ayat asal anda** kepada tool ini tanpa menulis semula, supaya skill dan URL anda dihormati. Prompt juga menyenaraikan semua URL skill supaya Gemini tidak meneka. |
| **Carta Saham Bursa** | *"Buka carta Maybank"* atau *"Buka carta 1155"* — tukar nama/kod kaunter kepada URL carta KLSE yang betul (carik data Bursa secara langsung). |
| **Baca Watchlist** | *"Baca watchlist"* — bacakan senarai saham harian anda. |
| **Kunci Profil Dikesan** | Jika profil Chrome dikunci tetingkap lama, Abu Hanifah beritahu anda untuk tutup dulu (elak profil rosak). |

### 2.6 Antaramuka & Mod Operasi

| Mod | Cara Hidupkan | Penerangan |
| --- | --- | --- |
| **Chrome WebRTC UI** (default) | `HIDUPKAN_ABU_HANIFAH_WEB.bat` atau `main.py --web` | Buka UI suara di Google Chrome (`127.0.0.1` sahaja, token sesi). Guna enjin WebRTC Chrome (echo-cancellation + noise-suppression + auto-gain) dan Gemini Live. |
| **Terminal Gemini Live** | `main.py --terminal` | Strim audio PCM dua hala di terminal — bercakap terus tanpa wake-word, boleh mencelah dengan suara. |
| **Mod Klasik (Whisper + Edge-TTS)** | `main.py --classic` | Wake-word "Abu Hanifah" + kekunci `Space` (tanpa perlu Gemini). |
| **Mod Teks** | `ABU_HANIFAH_MOD_TEKS.bat` atau `main.py --text` | Sembang teks di terminal, tanpa mikrofon. |
| **Telegram Bot** | `HIDUPKAN_TELEGRAM_BOT.bat` | Kawal Abu Hanifah dari jauh melalui Telegram (senarai putih chat ID sahaja). |

### 2.7 Keselamatan

| Ciri | Penerangan |
| --- | --- |
| **Bahasa Melayu Malaysia Paksa** | Jawapan sentiasa dalam Bahasa Melayu Malaysia; kosa kata Indonesia ("bisa", "enggak", "gimana", dll.) diganti automatik dengan perkataan Malaysia. |
| **Jawapan Mesra TTS** | Markdown, blok kod, dan pautan dibersihkan sebelum dibacakan supaya tidak janggal didengar. |
| **Pengesahan Arahan Berbahaya** | Pilihan `REQUIRE_DESTRUCTIVE_CONFIRMATION=true` — minta pengesahan lisan sebelum padam fail / ubah registry / tutup proses penting. |
| **Perlindungan Rahsia** | Kunci API dalam `.env` tidak pernah didedahkan dalam jawapan, log, atau memori. |
| **WebRTC Server Terkunci** | Pelayan web UI hanya pada `127.0.0.1`, token sesi, HttpOnly cookie, CSP, dan semakan host/origin (anti DNS-rebinding & CSWSH). |
| **Telegram Zero-Trust** | Bot Telegram **tolak semua** kecuali chat ID yang disenarai putihkan dalam `.env`, dengan had kadar 2 saat. |
| **Buka Aplikasi Tidak-Menyekat** | Aplikasi GUI dibuka dengan proses tidak-menyekat supaya sesi suara tidak tergantung. |

## 3. Struktur Modul (`< 250` Baris Setiap Fail)

- `config.py` — Tetapan `.env`, model DeepSeek, dan System Prompt Bahasa Melayu Malaysia + keselamatan OS.
- `persistent_memory.py` — Memori kekal membaca & menulis ke Otak Abu Hanifah (`master-memory.md`, `identity/identity-core.md`, `relationship/user-preferences.md`, `projects/project-list.md`, `session/current-session.md`) serta `memory_store.json`.
- `audio_capture.py` — Tangkapan mikrofon auto-stop senyap (VAD), pengesan wake-word **"Abu Hanifah"**, dan kekunci `Space`.
- `voice_io.py` — Transkripsi `faster-whisper` (CUDA/CPU) + Google ms-MY, dan suara `edge-tts` (`ms-MY-OsmanNeural`) + `pygame` secara *non-blocking*.
- `antigravity_bridge.py` & `agy_runner.py` — Jambatan ke Antigravity CLI (`agy`) akaun anda serta pelancar selamat sistem tempatan (`Abu_Hanifah_Saham`, `Abu_Hanifah_Automatic`).
- `open_interpreter_cli.py` — Integrasi **Open Interpreter baharu (Rust/Codex CLI)** melalui `interpreter exec` (DeepSeek + harness `deepseek-tui`), dengan fallback automatik ke interpreter Python legasi.
- `agent_brain.py` — Penyelaras Open Interpreter (CLI baharu / Python legasi) + DeepSeek, pembersih Markdown untuk TTS, penapis bahasa Malaysia, dan pengesahan lisan sebelum arahan berbahaya.
- `brain_helpers.py` — Pembersih teks TTS, pengawal arahan merosakkan, dan pelaksana Python subprocess yang selamat.
- `custom_python.py` — **Satu fail untuk semua "python custom" Tuan**: senarai laluan/arahan skrip Python custom (Saham, Threads, Parameters/Safeguard) + panduan prompt + suis ON/OFF `USE_CUSTOM_PYTHON` (lihat 7.14).
- `task_router.py` — Penghala pintar: tugasan ringan ke DeepSeek, tugasan berat ke Antigravity `agy`.
- `skill_learner.py` — Perpustakaan skill belajar sendiri (`skills/learned-*.md`).
- `checkpoint_manager.py` — Checkpoint & rollback fail sebelum tugasan berat mengubah kod.
- `playwright_launcher.py` & `mcp_browser_setup.py` — Pelancar Chrome Playwright profil kekal (CDP 9222/9223) + daftar `@playwright/mcp` untuk Antigravity.
- `stock_lookup.py` — Penukar nama/kod kaunter Bursa Malaysia kepada URL carta KLSE.
- `live_session_core.py`, `gemini_live_client.py`, & `live_audio_io.py` — Mod **Gemini Live API** (`--terminal`) dengan strim audio PCM dua hala, suara lelaki `Orus`, serta jambatan *Tool Calling* ke `agent_brain.py`, `persistent_memory.py`, dan `antigravity_bridge.py`.
- `web_live_server.py`, `web_live_bridge.py`, & `web_ui/` — Mod **Chrome WebRTC UI** (`VOICE_MODE=gemini_web` / `--web`) pada `127.0.0.1` bertoken sesi yang menggunakan enjin WebRTC Google Chrome (`echoCancellation`, `noiseSuppression`, `autoGainControl`) + `AudioWorklet`.
- `telegram_bridge.py` — Jambatan Telegram Bot zero-trust (senarai putih chat ID + had kadar).
- `main.py` — Pelancar semua mod: Chrome WebRTC (`--web`), terminal Gemini Live (`--terminal`), klasik (`--classic`), mod teks (`--text`), Telegram (`--telegram` / `--with-telegram`), semakan sistem (`--check`), dan ujian suara (`--test-voice`).

## 4. Prasyarat

- **Windows 10/11** dengan mikrofon + pembesar suara/earphone.
- **Python 3.11** (disyorkan) dipasang pada komputer.
- **Kunci API DeepSeek** (wajib) — dapatkan di [platform.deepseek.com](https://platform.deepseek.com).
- **Kunci API Gemini** (pilihan) — hanya diperlukan untuk mod suara **Gemini Live** (`gemini_web` / `gemini_live`). Tanpa kunci ini, Abu Hanifah **turun automatik** ke mod **Klasik** (Whisper + Edge-TTS) dan semua ciri lain tetap berfungsi.
- **Antigravity CLI (`agy`)** (pilihan) — untuk tugasan berat; log masuk sekali dengan jalankan `agy` di terminal.
- **Google Chrome** (disyorkan untuk mod WebRTC UI).
- **Node.js + `npx`** (pilihan) — untuk Playwright MCP.

## 5. Persediaan & Pemasangan

1. **Salin templat dan masukkan kunci API** anda di dalam `.env`:
   ```powershell
   copy .env.example .env
   notepad .env
   ```
   Pastikan `DEEPSEEK_API_KEY=...` diisi. Untuk mod suara Gemini, isi `GEMINI_API_KEY=...` juga.

2. **Cipta *virtual environment* (`venv`) dan pasang kebergantungan** (disyorkan Python 3.11):
   ```powershell
   py -3.11 -m venv venv
   .\venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. **Semak kesihatan sistem** — `ffmpeg`, peranti audio, kunci API, dan Otak Abu Hanifah:
   ```powershell
   .\venv\Scripts\python.exe main.py --check
   ```

4. **Uji suara TTS Malaysia** (pilihan):
   ```powershell
   .\venv\Scripts\python.exe main.py --test-voice
   ```

## 6. Konfigurasi `.env` — Rujukan Penuh

| Kunci | Nilai Lalai | Penerangan |
| --- | --- | --- |
| `DEEPSEEK_API_KEY` | *(wajib)* | Kunci API DeepSeek anda. |
| `DEEPSEEK_API_BASE` | `https://api.deepseek.com` | URL asas API DeepSeek. |
| `DEEPSEEK_MODEL` | `deepseek/deepseek-flash` | Model otak utama (cth: `deepseek/deepseek-chat`). |
| `VOICE_MODE` | `gemini_web` | Mod suara lalai: `gemini_web` (Chrome WebRTC), `gemini_live` (terminal), atau `classic` (Whisper + Edge-TTS). Set `classic` jika mahu elak Gemini sepenuhnya. |
| `GEMINI_API_KEY` | *(kosong)* | Kunci API Gemini untuk mod Live/Web. Jika **kosong**, mod Gemini dilangkau dan sistem guna mod Klasik. Jika kunci ada tetapi **kuota habis**, sistem tetap cuba Gemini — tukar ke `VOICE_MODE=classic`. |
| `GEMINI_LIVE_MODEL` | `gemini-3.1-flash-live-preview` | Model Gemini Live. |
| `GEMINI_LIVE_VOICE` | `Orus` | Suara lelaki Gemini: `Orus`, `Charon`, `Fenrir`, `Puck`. |
| `TTS_VOICE` | `ms-MY-OsmanNeural` | Suara TTS Malaysia: `ms-MY-OsmanNeural` (lelaki) atau `ms-MY-YasminNeural` (wanita). |
| `STT_ENGINE` | `whisper` | Enjin dengar: `whisper` (offline), `auto` (Google pantas + Whisper sandaran), atau `google`. |
| `WHISPER_MODEL` | `medium` | Saiz model Whisper (`tiny` hingga `large`). |
| `WHISPER_LANGUAGE` | `ms` | Bahasa transkripsi (Bahasa Melayu). |
| `WHISPER_DEVICE` | `auto` | `auto` (CUDA jika ada, kalau tidak CPU) / `cuda` / `cpu`. |
| `WHISPER_COMPUTE_TYPE` | `int8` | Jenis pengiraan Whisper. |
| `WAKE_WORD` | `abu hanifah` | Kata kunci panggilan. |
| `VOICE_BARGE_IN` | `false` | `true` untuk mencelah jawapan AI dengan suara (sesuai earphone; `false` untuk speaker laptop — guna `Space`). |
| `VOICE_BARGE_IN_PEAK` | `0.015` | Paras kekuatan suara minimum untuk mencelah. |
| `AUTO_RUN_SAFE_COMMANDS` | `true` | Jalankan terus arahan selamat tanpa tanya. |
| `REQUIRE_DESTRUCTIVE_CONFIRMATION` | `false` | `true` untuk wajibkan pengesahan lisan sebelum arahan merosakkan (padam fail, ubah registry, dsb.). |
| `MIC_RMS_THRESHOLD` | `0.0022` | Kepekaan pengesan suara mikrofon (naikkan jika AI tak dengar anda). |
| `AGY_MODEL` | *(kosong)* | Model Antigravity (lalai sistem: `gemini-4-hydrogen-medium`). |
| `AGY_TIMEOUT_SECONDS` | `180` | Had masa tugasan `agy` (30–600 saat). |
| `TELEGRAM_BOT_TOKEN` | *(kosong)* | Token bot Telegram anda. |
| `TELEGRAM_ALLOWED_CHAT_IDS` | *(kosong)* | Senarai chat ID dibenarkan, dipisahkan koma (cth: `123456789,987654321`). |
| `USE_CUSTOM_PYTHON` | `true` | `true` = **python custom aktif** (panduan laluan skrip custom masuk prompt + shortcut Python). `false` = **python custom dimatikan**; Open Interpreter bergantung pada skill Abu Hanifah sahaja. Lihat 7.14. |

## 7. Cara Menjalankan

### 7.1 Klik Dua Kali Fail `.bat` (Paling Mudah)

| Fail `.bat` | Fungsi |
| --- | --- |
| `HIDUPKAN_ABU_HANIFAH_WEB.bat` | Buka **Chrome WebRTC UI** (`main.py --web`) — mod suara Live paling canggih (**perlu `GEMINI_API_KEY`**). |
| `HIDUPKAN_ABU_HANIFAH.bat` | Jalankan mod lalai mengikut `VOICE_MODE` dalam `.env` (juga Chrome WebRTC secara lalai). |
| `ABU_HANIFAH_MOD_TEKS.bat` | Mod sembang **teks** tanpa mikrofon. |
| `HIDUPKAN_TELEGRAM_BOT.bat` | Hidupkan **Telegram Bot** sahaja. |

> Semua fail `.bat` menyemak `venv` dahulu dan memberi mesej ralat yang jelas jika belum dipasang.

### 7.2 Mod Suara Penuh — Wake-Word `"Abu Hanifah"` & Kekunci `Space` (Mod Klasik)

```powershell
.\venv\Scripts\python.exe main.py --classic
```

- Sebut **"Abu Hanifah"** diikuti arahan anda: *"Abu Hanifah, semak ruang cakera"*.
- Atau tekan **`Space`** untuk terus bercakap.
- Tekan **`Space`** semasa AI bercakap untuk **mencelah**.
- Sebut **"mod tidur"**, **"tunggu sebentar"**, atau **"diam"** untuk jeda sementara.
- Sebut **"keluar"** / **"berhenti"** / **"tutup pembantu"** untuk tamat sambil menyimpan ringkasan sesi.
- Tekan **`Ctrl+C`** untuk keluar — ringkasan sesi disimpan ke memori kekal.

### 7.3 Mod Chrome WebRTC + Gemini Live (Lalai)

```powershell
.\venv\Scripts\python.exe main.py --web
```

Google Chrome akan terbuka secara automatik pada `127.0.0.1` dengan token sesi. Bercakap terus menerusi mikrofon — enjin WebRTC Chrome membatalkan gema, menekan bising, dan mengawal gandaan mikrofon secara automatik. Tekan `Ctrl+C` di tetingkap konsol untuk menutup pelayan dan menyimpan sesi.

> **Penting:** Mod ini **memerlukan `GEMINI_API_KEY`**. Jika kunci tiada, `main.py --web` tidak membuka UI Chrome — ia turun ke mod Klasik di terminal.

### 7.4 Mod Terminal Gemini Live

```powershell
.\venv\Scripts\python.exe main.py --terminal
```

Mod perbualan berterusan — terus bercakap tanpa wake-word, dan boleh mencelah jawapan AI dengan suara.

### 7.5 Mod Teks (Tanpa Mikrofon)

```powershell
.\venv\Scripts\python.exe main.py --text
```

Taip arahan anda, Abu Hanifah menjawab dalam teks. Taip `keluar` untuk tamat.

### 7.6 Telegram Bot (Kawalan Jauh)

1. Dapatkan token bot daripada **@BotFather** di Telegram.
2. Tambah ke `.env`:
   ```
   TELEGRAM_BOT_TOKEN=123456:ABC-DEF...
   TELEGRAM_ALLOWED_CHAT_IDS=chat_id_anda
   ```
3. Hidupkan:
   ```powershell
   .\venv\Scripts\python.exe main.py --telegram
   ```
   (atau klik dua kali `HIDUPKAN_TELEGRAM_BOT.bat`). Hantar `/start` pada bot anda. Hanya chat ID yang disenarai putih dibenarkan — selainnya ditolak.

### 7.7 Tanpa Kunci Gemini / Kuota Gemini Habis — Mod Klasik

Mod Gemini Live (`gemini_web` & `gemini_live`) hanya laluan **audio & suara masa nyata**. Semua ciri lain — memori kekal, DeepSeek, Antigravity `agy`, skill, checkpoint, saham, Threads, Playwright, Telegram — berjalan pada laluan **DeepSeek** dan tidak menggunakan kuota Gemini.

**Dua situasi berbeza:**

| Situasi | Apa yang berlaku | Apa perlu buat |
| --- | --- | --- |
| `GEMINI_API_KEY` **kosong** | `main.py` langkau terus mod Gemini dan jalankan mod Klasik secara automatik (termasuk jika anda taip `--web`). | Tiada apa-apa — terus guna seperti biasa. |
| Kunci ada tetapi **kuota habis / tamat** | Sistem **tidak** turun automatik; ia akan cuba sambung semula ke Gemini dan gagal berulang kali. | Tukar `VOICE_MODE=classic` dalam `.env`, **atau** jalankan `main.py --classic`. |

**Mod Klasik = Whisper (STT) + Edge-TTS (TTS) + DeepSeek.** Ia percuma dari segi kuota Gemini kerana `edge-tts` menggunakan perkhidmatan suara Microsoft dan `faster-whisper` berjalan setempat pada komputer anda.

```powershell
# Paksa mod klasik sekali ini sahaja
.\venv\Scripts\python.exe main.py --classic
```

Atau kekalkan dalam `.env` supaya semua `.bat` guna mod Klasik secara lalai:

```
VOICE_MODE=classic
```

> **Ringkasnya:** Gemini = pilihan untuk kualiti suara masa nyata. DeepSeek = wajib untuk otak. Jadi ya — bila kuota Gemini habis, Abu Hanifah masih boleh digunakan sepenuhnya, cuma tukar ke Mod Klasik dahulu.

### 7.8 Mod Klasik Masih Bercakap — Otaknya DeepSeek

Mod Klasik **bukan** mod teks. Ia mod suara penuh: anda bercakap, Abu Hanifah mendengar, berfikir, dan menjawab dengan suara. Cuma laluan audionya berbeza.

```
Anda sebut "Abu Hanifah, semak ruang cakera"
        ↓
   Mikrofon (sounddevice) + VAD auto-stop senyap
        ↓
   STT: faster-whisper (offline, bahasa ms)
        ↓  teks
   agent_brain.process_command()
        ↓
   DeepSeek / Open Interpreter   ← OTAK
        ↓  teks jawapan
   clean_text_for_tts()  (buang Markdown)
        ↓
   TTS: edge-tts (ms-MY-OsmanNeural) + pygame
        ↓
   Speaker — anda DENGAR jawapan
```

**Gemini tidak pernah menjadi otak sebenar** — dalam mana-mana mod. Peranannya hanya lapisan audio/perbualan masa nyata.

| Komponen | Mod Klasik | Mod Gemini (Web/Live) |
| --- | --- | --- |
| **Telinga (STT)** | faster-whisper | Gemini (audio terus) |
| **Mulut (TTS)** | edge-tts (Microsoft) | Gemini (audio terus) |
| **Otak (fikir)** | **DeepSeek** | Gemini bercakap, tetapi **tindakan** tetap ke DeepSeek |
| **Tindakan (kod/sistem)** | DeepSeek + `agy` | DeepSeek + `agy` (melalui tool call) |

Dalam mod Gemini pun, apabila anda suruh "baiki fail ni", Gemini hanya menghantar *tool call* ke `agent_brain.py` → DeepSeek/Open Interpreter yang melakukannya. Dalam mod Klasik, DeepSeek terus menjadi otak perbualan **dan** pelaksana — satu lapisan kurang, hasil kerja sama.

#### Beza yang Anda Akan Rasa

| Aspek | Mod Klasik | Mod Gemini Live |
| --- | --- | --- |
| **Kelajuan jawab** | Lebih lambat (Whisper transkripsi dulu, baru fikir) | Hampir serta-merta |
| **Mencelah (barge-in)** | Tekan `Space` sahaja (lalai) | Boleh potong dengan suara |
| **Gaya perbualan** | Satu pusingan satu masa | Berterusan, macam telefon |
| **Perlu internet** | Tidak untuk Whisper (offline); edge-tts perlu internet | Ya, wajib |
| **Kuota** | Percuma (tiada kuota Gemini) | Guna kuota Gemini |
| **Antaramuka** | Konsol terminal | Chrome WebRTC UI / terminal Live |

> **Kesimpulan:** dalam mod Klasik anda kehilangan kelajuan masa nyata dan keupayaan mencelah dengan suara — tetapi **pendengaran, suara, dan otak DeepSeek kekal sepenuhnya**.

### 7.9 Snapshot on Demand — Vision DeepSeek (Mod Klasik & Teks)

Abu Hanifah boleh **melihat skrin anda** atas permintaan, kemudian menerangkannya dengan suara/teks. Ia menggunakan vision DeepSeek (disahkan berfungsi pada `deepseek-flash` dan `deepseek-chat`).

**Cara guna** — sebut/taip salah satu frasa ini:

| Frasa | Tindakan |
| :--- | :--- |
| *"Snapshot"* / *"Tangkap skrin"* | Tangkap skrin aktif, terangkan apa yang kelihatan |
| *"Tengok skrin saya"* | Sama |
| *"Tengok skrin saya, ada error tak?"* | Tangkap + jawab soalan spesifik anda |
| *"Apa yang ada di skrin ni"* | Sama |
| Telegram: `/snapshot` | Tangkap skrin, hantar teks **dan** gambar ke Telegram |

**Monitor mana yang ditangkap?**

Ia menangkap **monitor tempat kursor tetikus berada** (`sct.monitors` versi Windows API). Jadi pada setup 2 monitor:

- Kursor di monitor kiri → tangkap monitor kiri sahaja
- Kursor di monitor kanan → tangkap monitor kanan sahaja
- Hasilnya lebih tajam dan tidak terlalu lebar berbanding gabungan dua skrin

**Aliran teknikal:**

```
Frasa dikesan  →  EnumDisplayMonitors + GetCursorPos  →  PIL.ImageGrab(bbox)
      →  resize ke SNAPSHOT_MAX_WIDTH  →  encode WEBP q80 (~70-160 KB)
      →  DeepSeek vision (thinking disabled)  →  teks Bahasa Melayu
      →  sistem simpan PNG ke abu_hanifah/snapshots/ (20 terakhir sahaja)
```

**Tetapan `.env`:**

| Kunci | Lalai | Maksud |
| :--- | :--- | :--- |
| `VISION_ENABLED` | `true` | `false` mematikan ciri ini sepenuhnya |
| `VISION_MODEL` | *(kosong)* | Kosong = guna `DEEPSEEK_MODEL`. Contoh: `deepseek-chat` |
| `SNAPSHOT_MAX_WIDTH` | `1400` | Lebar maksimum (600–2560). Kecil = lebih pantas |

**Prestasi sebenar (diuji):**

| Format | Saiz lalai | Masa jawab |
| :--- | :--- | :--- |
| PNG 1400px | 841 KB | ~33 s |
| JPEG q85 | 165 KB | ~14 s |
| **WEBP q80** | **98 KB** | **~8–10 s** |

**Penting — privasi:** tangkapan skrin mengandungi **segala-galanya** yang terpapar, termasuk fail sulit, token, atau mesej peribadi. Fail snapshot disimpan dalam `abu_hanifah/snapshots/` (dikecualikan oleh `.gitignore`, simpan 20 terakhir sahaja), tetapi ia **dihantar ke API DeepSeek**. Set `VISION_ENABLED=false` jika tidak mahu.

**Jika gagal:** jika DeepSeek menolak imej atau tiada kunci, Abu Hanifah beritahu punca sebenar (bukan diam atau mereka jawapan). Jika respons kosong kerana *reasoning* habiskan token, ia mencuba semula dengan had token lebih tinggi secara automatik.

### 7.10 Research Web Senyap — Headless (Semua Mod)

Abu Hanifah boleh **mencari maklumat di web dan merumuskannya tanpa mengganggu skrin anda**. Pelayar dijalankan secara *headless* (tiada tetingkap Chrome muncul, tiada fokus bertukar), kemudian beberapa laman web dibaca dan DeepSeek menulis rumusan Bahasa Melayu.

**Cara guna** — sebut/taip salah satu frasa ini:

| Contoh ayat | Apa yang berlaku |
| :--- | :--- |
| *"Research cara kerja panel solar"* | Cari web → baca 3 laman → rumusan BM + sebut sumber |
| *"Kaji kesan AI pada pekerjaan"* | Sama |
| *"Cari maklumat tentang quantum computing"* | Sama |
| *"Google harga emas terkini"* | Sama |
| *"Search web berita teknologi hari ini"* | Sama |
| Telegram: `/research <topik>` | Sama, hasil dihantar ke Telegram |
| Mod WebRTC: *"Research ..."* | Gemini panggil tool `research_web` → hasil dipulangkan untuk dibaca kuat |

**Yang TIDAK dicetuskan:** *"Buka Google"*, *"Buka google.com"*, *"Buka Gemini"* — ayat `buka ...` kekal membuka pelayar seperti biasa (tidak dirampas oleh research).

**Aliran teknikal:**

```
Frasa dikesan (research/kaji/cari maklumat/google/search)
      →  Playwright headless (Chrome sistem, --headless, tiada tetingkap)
      →  DuckDuckGo (utama) / Google (sandaran)  →  senarai hasil
      →  ambil 1 laman bagi setiap domain (utamakan sumber berbeza)
      →  requests + html2text  →  teks bersih setiap laman
      →  DeepSeek (thinking disabled)  →  rumusan BM ≤ 8 ayat + sebut sumber
      →  jika DeepSeek gagal → pulangkan hasil carian mentah (tidak diam)
```

**Tetapan `.env`:**

| Kunci | Lalai | Maksud |
| :--- | :--- | :--- |
| `RESEARCH_ENABLED` | `true` | `false` mematikan ciri research sepenuhnya |
| `RESEARCH_MAX_SOURCES` | `3` | Bilangan laman dibaca setiap query (1–5). Lebih banyak = lebih lengkap, lebih lambat |

**Prestasi sebenar (diuji):** ~25 saat untuk 2 laman (carian ~4–8 s, baca laman ~2–3 s setiap satu, rumusan DeepSeek ~5–10 s).

**Privasi & keselamatan:**
- Tiada tangkapan skrin — hanya topik carian yang dihantar ke DuckDuckGo/Google dan laman yang dibaca.
- Hanya URL **awam** (`http`/`https`) dibenarkan; alamat IP persendirian/loopback/metadata disekat (`is_safe_public_url`).
- Jika pelayar atau carian gagal, Abu Hanifah beritahu punca sebenar (tidak mereka jawapan).

**Nota:** Chrome sistem digunakan untuk mod headless (`find_chrome_executable`). Jika Chrome tiada, ia cuba Chromium Playwright. Jika Playwright langsung tiada, ia pulangkan mesej jujur "tak jumpa hasil carian".

### 7.11 Keupayaan Kawalan Desktop (Pakej GUI)

Abu Hanifah boleh mengawal desktop Windows melalui pakej yang disenaraikan dalam `requirements.txt`:

| Pakej | Kegunaan | Status |
| :--- | :--- | :--- |
| `pyautogui` | Gerak kursor, klik, taip, tekan kekunci, **scroll** (`pyautogui.scroll()`), tangkap skrin | Disahkan (scroll halaman Chrome, taip teks) |
| `pygetwindow` | Cari / aktifkan / fokus tetingkap mengikut tajuk | Disahkan |
| `pywinauto` | Kawalan UI tetingkap Windows (fokus, klik butang, baca kawalan) | Disahkan (fokus tetingkap) |
| `pyperclip` | Baca/tulis clipboard | Tersedia |
| `opencv-python` (`cv2`) | Perbandingan imej skrin (sahkan scroll/klik berkesan) | Tersedia |
| `pywin32` | Win32 API (tetingkap, proses) | Tersedia |
| `Pillow` | Pemprosesan imej (snapshot) | Tersedia |
| `pytesseract` | OCR teks daripada skrin — **perlu Tesseract-OCR binary** (`winget install UB-Mannheim.TesseractOCR`); tanpa binary, gunakan snapshot + DeepSeek vision sebagai ganti | Pakej ada, binary belum dipasang |
| `playwright` | Kawalan pelayar yang lebih tepat (DOM/CSS selector, headless atau headful, CDP) | Tersedia |

**Prinsip pemilihan:** untuk tugasan dalam pelayar, **Playwright** diutamakan (tepat, tidak bergantung pada koordinat); `pyautogui`/`pywinauto` digunakan untuk aplikasi desktop atau bila Playwright tidak sesuai.

> **Nota penting:** `pyautogui` belum disambungkan ke laluan arahan suara Abu Hanifah. Arahan suara untuk scroll/klik/taip pada masa ini dikendalikan oleh **Open Interpreter** (kod Python `ctypes.windll.user32`). Jadual penuh "Tugasan → Laluan → Arahan" ada di **Bahagian 7.12**.

### 7.12 Rujukan Pantas: Tugasan → Laluan → Arahan Suara

Jadual ini menyenaraikan tugasan utama, fail/fungsi yang mengendalikannya, dan contoh ayat yang boleh disebut atau ditaip.

#### A. Tugasan Desktop (scroll, klik, taip, tetingkap)

| Tugasan | Laluan sebenar | Arahan suara / teks |
| :--- | :--- | :--- |
| Scroll halaman / tetingkap | **Open Interpreter** → Python `ctypes.windll.user32.keybd_event(0x22)` (Page Down) — menghasilkan skrip seperti `%TEMP%\scroll_abu.py` | *"skrol ke bawah dalam tetingkap aktif"*, *"scroll down"*, *"skrol ke atas"* |
| Klik / taip / tekan kekunci | **Open Interpreter** → Python `ctypes.windll.user32.mouse_event` / `keybd_event` | *"klik butang itu"*, *"taip 'hai' di Notepad"*, *"tekan Ctrl+S"* |
| Fokus / cari tetingkap | `ctypes.windll.user32` (`EnumWindows`, `SetForegroundWindow`) atau `pywin32` (`win32gui`) | *"aktifkan tetingkap YouTube"*, *"fokus Chrome"* |
| Buka aplikasi desktop | `desktop_launcher.py` → `launch_desktop_app()` (skill `.exe` / `shell:AppsFolder`); jika proses tersangkut → `restart_if_hidden()` (taskkill + buka semula) | *"buka WhatsApp"*, *"buka Telegram"* |
| Buka laman dalam Chrome biasa | `playwright_launcher.py` → `open_in_plain_chrome()` via `match_plain_chrome_site()` | *"buka Gemini"*, *"buka Claude"*, *"buka YouTube"* |
| Buka laman perlu log masuk (Playwright) | `playwright_launcher.py` → `detect_playwright_launch()` / `launch_local_system()` (profil kekal + CDP) | *"buka Gmail"*, *"buka WhatsApp Web"*, *"buka carta Maybank"* |
| Tangkap skrin + baca teks | `screen_capture.py` (`capture_active_screen`, `encode_image`, `save_snapshot`) → `vision_helper.py` (`describe_screen`, DeepSeek vision) | *"snapshot"*, *"tengok skrin saya"*, *"apa yang ada di skrin"* |
| Cari maklumat web tanpa buka tetingkap | `research_helper.py` → `run_research()` (Chrome headless + DuckDuckGo/Google + DeepSeek) | *"research cara kerja panel solar"*, *"kaji …"*, *"cari maklumat …"* |
| Baca/tulis clipboard, banding imej skrin | `pyperclip`, `opencv-python` (`cv2`), `Pillow` (tersedia dalam venv, tidak dipanggil terus oleh laluan suara) | — |

**Kenapa scroll kadang "tak jalan"?** Kaedah sedia ada (`0x22` Page Down) memerlukan **fokus pada kandungan halaman** (bukan tab/address bar) dan skrip memilih tetingkap Chrome pertama (`w[0]`) yang dijumpai. Alternatif yang lebih dipercayai ialah `pyautogui.scroll(-500)` / `mouse_event(MOUSEEVENTF_WHEEL)` — belum disambungkan; lihat Bahagian 7.11.

#### B. Tugasan Memori, Skill & Sistem

| Tugasan | Laluan sebenar | Arahan suara / teks |
| :--- | :--- | :--- |
| Simpan memori / skill kekal | `agent_brain.py` → `_handle_memory_or_shortcut()` → `save_skill()` → `skill_learner.save_learned_skill()` (fail `abu_hanifah/skills/learned-*.md`) | *"ingat ni …"*, *"simpan memori …"*, *"simpan skill …"*, *"buat skill …"* |
| Rujuk skill automatik | `skill_learner.py` → `load_relevant_skills()`, `find_skill_desktop_app()`, `find_skill_url()` | *"boleh tak buka whatsapp?"* (kata pengisi diabaikan) |
| Senarai skill | `skill_learner.list_skills()` | *"senarai skill"*, *"apa skill yang ada"* |
| Research web | `research_helper.py` → `run_research()` | *"research <topik>"*, *"google <topik>"* |
| Monitor / scan saham, Threads | `antigravity_bridge.py` → `launch_local_system()` | *"hidupkan monitor saham"*, *"scan saham"*, *"iklan Threads variasi 2"* |
| Tugasan berat / baiki kod | `task_router.classify_task_complexity()` → `antigravity_bridge.send_to_antigravity()` (fallback DeepSeek jika kuota habis) | *"baiki skrip …"*, *"audit …"*, *"debug …"* |
| Tanya soalan umum / rutin ringan | `agent_brain._execute_interpreter()` → Open Interpreter + DeepSeek | ayat bebas (contoh: *"semak ruang cakera"*) |
| Singkatan `t` | `agent_brain.process_command()` → ulang arahan pengguna terakhir / sahkan | *"t"* |

#### C. Mod Operasi & Arahan Khas

| Arahan | Maksud |
| :--- | :--- |
| *"Buka …"* (app) | Laluan desktop skill → jika tiada skill, shortcut Chrome/Playwright |
| *"Buka … web"* / *"… dalam browser"* | Memaksa laluan Playwright (bukan desktop) |
| *"Research …"* / *"Kaji …"* / *"Cari maklumat …"* | Carian web headless (tiada tetingkap) |
| *"Snapshot"* / *"Tengok skrin"* / *"Tangkap skrin"* | Tangkap monitor aktif → DeepSeek vision |
| *"Simpan memori"* / *"Ingat ni"* | Tulis fail skill kekal |
| *"t"* sahaja | Teruskan tugasan terakhir / sahkan tindakan tertangguh |
| *"Rollback perubahan"* | Pulihkan checkpoint terakhir |

### 7.13 Open Interpreter Baharu (Rust CLI) + QA Skills

Pada Disember 2026, Open Interpreter telah ditulis semula dalam **Rust** (berasaskan Codex CLI) dengan **Harness Emulation** — ia tidak lagi bergantung pada loop kod Python lama yang kerap "suruh lain, buat lain". Abu Hanifah kini menggunakan CLI baharu ini sebagai otak utama untuk arahan suara, dengan interpreter Python legasi sebagai sandaran.

**Pemasangan (sekali sahaja):**

```powershell
# 1) CLI Open Interpreter baharu (Rust) — dipasang ke %LOCALAPPDATA%\Programs\Open Interpreter
irm https://www.openinterpreter.com/install.ps1 | iex
interpreter --version   # mesti cetak: interpreter 0.0.71

# 2) QA skill untuk pelayar web: agent-browser
npm install -g agent-browser
agent-browser install   # muat turun Chrome for Testing
agent-browser skills get core

# 3) QA skill untuk aplikasi desktop natif: cua-driver (trycua)
irm https://cua.ai/driver/install.ps1 | iex
cua-driver list-tools
```

**Konfigurasi CLI (`~/.openinterpreter/config.toml`):**

```toml
model_provider = "deepseek"
model = "deepseek-flash"
harness = "deepseek-tui"
model_reasoning_effort = "low"
sandbox_mode = "workspace-write"
approval_policy = "never"

[model_providers.deepseek]
name = "DeepSeek"
base_url = "https://api.deepseek.com"
env_key = "DEEPSEEK_API_KEY"
wire_api = "chat"
```

> **Nota penting:** Untuk DeepSeek (wire API `chat`), `interpreter exec` memerlukan `harness = "deepseek-tui"` dan flag `--chat-completions`. Tanpa harness itu, CLI memulangkan ralat *"non-Responses wire APIs require the compatibility transport"*.

**Cara Abu Hanifah menggunakan CLI baharu:**

- `agent_brain._execute_interpreter()` memanggil `open_interpreter_cli.run_cli_task()`:
  `interpreter exec --skip-git-repo-check --chat-completions --sandbox <mode> -c harness="deepseek-tui" -c model_provider="deepseek" -c model="deepseek-flash" -c approval_policy="never" -o <fail> -`
- Prompt (arahan sistem Abu Hanifah + rujukan skill + arahan Tuan) dihantar melalui **stdin**; jawapan akhir diambil daripada fail `-o`.
- Jika CLI tiada atau gagal → **beralih automatik** ke interpreter Python legasi (`venv`).
- Jika `interpreter_obj` disuntik (ujian/kustom) → laluan Python legasi digunakan.

**Tetapan `.env` baharu:**

| Kunci | Lalai | Maksud |
| :--- | :--- | :--- |
| `INTERPRETER_BACKEND` | `auto` | `auto` = guna CLI baharu jika dijumpai, jika tiada guna Python legasi. `cli` = paksa CLI. `python` = paksa Python legasi. |
| `INTERPRETER_CLI_SANDBOX` | `danger-full-access` | Mod sandbox CLI: `danger-full-access` (boleh kawal laptop — buka app, PowerShell, dsb.), `workspace-write` (hadkan ke folder projek) atau `read-only`. |
| `INTERPRETER_CLI_TIMEOUT_SECONDS` | `240` | Had masa satu tugasan CLI (30–900 saat). |

**QA skills (kawalan pelayar & aplikasi natif):**

| Alat | Lokasi skill | Kegunaan untuk suara |
| :--- | :--- | :--- |
| Bundled `qa-testing` | `~/.openinterpreter/skills/.system/qa-testing/SKILL.md` | Panduan QA: sahkan kerja dengan benar-benar mengendalikan aplikasi/laman |
| `agent-browser` | `~/.agents/skills/agent-browser/SKILL.md` | Pelayar web: `open`, `snapshot -i`, `click @eN`, `fill`, `scroll @eN`, `screenshot`, `read`, `close` |
| `cua-driver` (trycua) | `~/.agents/skills/cua-driver/SKILL.md` | Aplikasi desktop natif: snapshot accessibility tree, klik/taip/scroll, urus tetingkap |

Contoh arahan suara yang kini boleh dikendalikan melalui kombinasi ini:
- *"Buka laman ini dan klik butang Login"* → agent-browser (`open` → `snapshot -i` → `click`)
- *"Skrol ke bawah dalam Chrome"* → `agent-browser scroll` atau CLI (bukan sentiasa Page Down)
- *"Buka Notepad dan taip ayat ini"* → cua-driver (aplikasi natif) atau `pyautogui`/Win32 API

**Lokasi output cua (WAJIB):** semua fail yang dihasilkan cua-driver oleh Abu Hanifah Live —
screenshot, state JSON, accessibility tree, log, dan script bantuan `.cua_*.py` — disimpan dalam
`Abu_Hanifah_Open_Interpreter\cua\`, **bukan** di workspace root atau folder projek lain.
Perlaksanaan:
- `config.CUA_OUTPUT_DIR = BASE_DIR / "cua"` dan peraturan dalam `build_system_prompt()` mengarahkan
  AI menyimpan setiap output cua di folder itu (contoh `cua-driver call get_desktop_state '{"screenshot_out_file": "...\\cua\\skrin.png"}'`).
- `open_interpreter_cli.run_cli_task()` menjalankan CLI dengan `cwd = Abu_Hanifah_Open_Interpreter`
  (dan env `ABU_HANIFAH_CUA_DIR`), jadi fail relatif cua kekal di dalam folder ini.
- `main.py` memanggil `os.chdir(BASE_DIR)` semasa permulaan, jadi mod suara/WebRTC/teks juga bermula di
  folder Abu Hanifah Live.
- Folder `cua/` di-`.gitignore` (screenshot/state tidak di-commit).

**Pengesahan sebenar (20 Dis 2026):**
- `interpreter --version` → `interpreter 0.0.71`
- `agent-browser open example.com` + `snapshot -i` → `- link "Learn more" [ref=e1]` lalu `close`
- `cua-driver --version` → `0.79.3`; autostart `registered (running)`
- `AgentBrain._execute_interpreter("Jalankan arahan shell 'echo hai-dari-cli-baharu'...")` → jawapan tepat dalam **6.4 saat**

### 7.14 Mod Tanpa Python Custom — Uji Open Interpreter + Skill Sahaja (`USE_CUSTOM_PYTHON`)

Semua **python custom** Tuan (laluan skrip Saham/Threads/Parameters/Safeguard + panduan
yang disuntik ke system prompt) kini dikumpul dalam **satu fail sahaja**:
`Abu_Hanifah_Open_Interpreter\custom_python.py`. Ia dikawal oleh satu suis `.env`:

```env
# Abu_Hanifah_Open_Interpreter\.env
USE_CUSTOM_PYTHON=true    # (lalai) python custom AKTIF
USE_CUSTOM_PYTHON=false   # DIMATIKAN — Open Interpreter guna skill Abu Hanifah sahaja
```

> Tukar nilai dalam `.env` kemudian **mula semula** Abu Hanifah (tutup & jalankan semula `.bat`).
> Jika baris ini tiada dalam `.env`, nilai lalai ialah `true` (tingkah laku lama).

**Apa yang berlaku bila `USE_CUSTOM_PYTHON=false`**

| Bahagian | Bila `true` (lalai) | Bila `false` |
| --- | --- | --- |
| System prompt (`custom_python.build_custom_python_guide`) | Senarai laluan + arahan skrip custom Tuan (`main.py --monitor`, `cdp_chart_tool.py`, `buka_browser_login.py`, `buka_browser_threads.py`, `main.py --post-now`, dll.) | Ditukar kepada arahan **"MOD TANPA PYTHON CUSTOM"** — AI dilarang guna/reka skrip Python custom dan wajib ikut skill |
| Shortcut Python (`agent_brain._handle_memory_or_shortcut`) | Buka laman/aplikasi (Chrome biasa, WhatsApp Desktop, Playwright CDP), snapshot, research, monitor/scan saham, Threads, baca watchlist | **Semua dilangkau** — arahan dihantar terus ke Open Interpreter (CLI) + rujukan skill |
| Memori & skill (`simpan skill`, `senarai skill`, `ingat ni`, `apa yang awak ingat`) | Aktif | **Kekal aktif** (bukan python custom) |
| Antigravity (`agy`) untuk tugasan berat & rollback checkpoint | Aktif | **Kekal aktif** |
| Peraturan output CUA (`cua\`), Bahasa Melayu, TTS | Aktif | **Kekal aktif** |
| Agen yang menyelesaikan tugasan | Shortcut Python Abu Hanifah (pantas) | **Open Interpreter** (`interpreter exec`) yang membaca `abu_hanifah\skills\*.md` |

**Perbandingan: guna python custom vs tak guna python custom dalam Open Interpreter**

| Aspek | Guna Python Custom (`USE_CUSTOM_PYTHON=true`) | Tak Guna Python Custom (`USE_CUSTOM_PYTHON=false`) |
| --- | --- | --- |
| **Kelajuan** | Sangat pantas — terus panggil fungsi Python (≤ 1 saat), tiada panggilan model tambahan | Lebih perlahan — setiap arahan melalui Open Interpreter (panggilan DeepSeek + beberapa perintah shell; beberapa saat) |
| **Kos token DeepSeek** | Hampir sifar untuk shortcut | Lebih tinggi (system prompt + skill + langkah shell berulang) |
| **Kebolehpercayaan arahan biasa** | Tinggi & deterministik — "buka Gemini" sentiasa URL yang sama | Bergantung pada model & kualiti skill — boleh tersalah langkah/URL jika skill tidak lengkap |
| **Liputan ciri** | Semua shortcut: snapshot, research headless, Playwright CDP (9222/9223), monitor/scan saham, Threads, watchlist, aplikasi desktop | Hanya apa yang tertulis dalam skill + keupayaan asas shell/PowerShell/CLI (`agent-browser`, `cua-driver`) |
| **Fleksibiliti / belajar** | Rendah — tambah shortcut perlu ubah kod Python | Tinggi — cukup tambah/ubah fail skill `abu_hanifah\skills\*.md` |
| **Penyelenggaraan** | Banyak kod & fail untuk dijaga + ujian unit | Minimum — prompt + skill sahaja |
| **Risiko "suruh lain, buat lain"** | Rendah (kod tetap, contoh: tidak buka KLSE bila tidak diminta) | Lebih tinggi (model boleh reka langkah, ulang arahan, atau pilih laman lalai) |
| **Keselamatan** | Laluan & tindakan terkawal dalam kod; shortcut tidak bergantung pada tekaan model | Model ada kuasa penuh shell; bergantung pada prompt + skill untuk hadkan tindakan |
| **Penyahpepijatan** | Mudah — jejak fungsi Python + unittest | Perlu baca log Open Interpreter CLI; output model tidak deterministik |
| **Kesesuaian untuk menguji skill** | Skill hanya rujukan tambahan | **Ideal** — membuktikan sama ada skill Abu Hanifah benar-benar cukup untuk buat tugasan |

**Bila patut guna yang mana?**

- Guna `USE_CUSTOM_PYTHON=true` untuk penggunaan harian — laju, jimat token, tingkah laku tepat.
- Guna `USE_CUSTOM_PYTHON=false` bila Tuan mahu **menguji Open Interpreter + skill sahaja** (cth nak tahu skill mana yang masih kurang langkah), kemudian simpan skill baharu (`"simpan skill ..."`) atau kembali ke `true`.

**Pengesahan teknikal (automatik):** `test_agent_brain_safety.TestCustomPythonToggle` —
memastikan `USE_CUSTOM_PYTHON=false` membuang panduan skrip custom dari prompt, melangkau
shortcut python custom (`buka gemini`, `snapshot`, `research ...`), tetapi mengekalkan
shortcut memori/skill dan peraturan output CUA.

## 8. Contoh Arahan Sebenar

### 8.1 Memori & Sesi

| Anda sebut / taip | Apa Abu Hanifah buat |
| --- | --- |
| *"Abu Hanifah, ingat ni saya suka laporan ringkas"* | Simpan sebagai **skill kekal** (`skills/learned-saya-suka-laporan-ringkas.md`) — tiada had, kekal selama-lamanya. |
| *"Simpan memori server saya di port 8080"* | Sama — tulis fail skill kekal. |
| *"Apa yang awak ingat?"* | Bacakan ringkasan memori kekal. |
| *"Simpan sesi"* | Tutup sesi & simpan ringkasan. |
| *"Senarai skill"* | Senaraikan skill yang tersimpan. |
| *"t"* (huruf t sahaja) | Singkatan khas: **teruskan** tugasan terakhir. Jika ada pengesahan tertunggak, ia bermaksud "ya". |
| *"Simpan skill backup: buka folder X, salin ke pemacu D"* | Rekod langkah sebagai skill baharu. |
| *"Buat skill buka KLSE screener: 1. buka Chrome 2. taip url"* | Simpan skill (tidak membuka browser). |
| *"Tulis skill pasal tradingview"* | Simpan skill daripada ayat arahan. |
| *"Apa skill yang ada"* | Senaraikan semua skill yang tersimpan. |
| *"Rollback perubahan"* | Pulihkan fail daripada checkpoint terakhir. |

### 8.2 Sistem & Saham

| Anda sebut / taip | Apa Abu Hanifah buat |
| --- | --- |
| *"Hidupkan monitor saham"* | Jalankan pemantau saham BBMTF. |
| *"Scan saham"* | Jalankan pengimbas kaunter. |
| *"Baca watchlist"* | Bacakan watchlist harian anda. |
| *"Buka carta Maybank"* | Buka carta KLSE kaunter Maybank (kod 1155) di Chrome Playwright. |
| *"Buka Gmail"* | Buka Gmail dalam profil Chrome kekal. |
| *"Buka Gemini"* | Buka `gemini.google.com` dalam **Google Chrome biasa** (bukan Playwright, bukan KLSE). |
| *"Buka Claude"* / *"Buka ChatGPT"* | Buka laman AI berkenaan dalam Chrome biasa. |
| *"Buka Gmail"* / *"Buka WhatsApp Web"* | Buka dalam profil Chrome Playwright kekal (sesi log masuk dikekalkan). |
| *"Iklan Threads variasi 2"* | Siarkan iklan Threads Variasi Dua terus. |
| *"Jalankan kempen Threads"* | Hidupkan kempen iklan automatik setiap jam. |
| *"Semak ruang cakera"* | Jalankan kod Python dan bacakan hasilnya. |

### 8.3 Antigravity

| Anda sebut / taip | Apa Abu Hanifah buat |
| --- | --- |
| *"Baki kredit Antigravity"* | Bacakan kuota akaun `agy` anda. |
| *"Status Antigravity"* | Semak CLI, Playwright MCP, dan bilangan skill. |
| *"Hantar ke Antigravity: baiki skrip ni"* | Hantar tugasan berat terus ke `agy`. |
| *"Debug ralat dalam fail main.py"* | Tugasan berat → dihala automatik ke Antigravity (checkpoint disimpan dulu). Jika kuota/log masuk Antigravity bermasalah, tugas itu **beralih automatik ke DeepSeek** dan tetap disiapkan. |

### 8.4 Kawalan Desktop & Laman Web

| Anda sebut / taip | Apa Abu Hanifah buat |
| --- | --- |
| *"Skrol ke bawah dalam tetingkap aktif"* | Open Interpreter hantar Page Down (`keybd_event 0x22`) ke tetingkap aktif. Untuk hasil lebih dipercayai, sebut nama tetingkap: *"skrol ke bawah dalam YouTube"*. |
| *"Scroll down"* / *"Skrol ke atas"* | Sama — arah mengikut perkataan "bawah"/"atas". |
| *"Klik butang itu"* / *"Klik di tengah skrin"* | Open Interpreter jalankan klik tetikus melalui Win32 API. |
| *"Taip 'hai' di Notepad"* | Buka/fokus Notepad, taip teks melalui `keybd_event`. |
| *"Tekan Ctrl+S"* / *"Tekan Enter"* | Hantar kekunci pintas. |
| *"Aktifkan tetingkap Chrome"* | Cari tetingkap ikut tajuk dan bawa ke depan. |
| *"Snapshot"* / *"Tengok skrin saya, ada error tak?"* | Tangkap monitor aktif → DeepSeek vision → jawapan BM. |
| *"Research cara kerja panel solar"* | Carian web headless (tanpa tetingkap) → rumusan BM + sumber. |
| *"Buka carta Maybank"* | Buka carta KLSE kaunter di Chrome Playwright. |
| *"Buka WhatsApp"* | Buka **WhatsApp Desktop** ikut skill (bukan WhatsApp Web). |

**Nota:** untuk scroll yang gagal (contoh: halaman YouTube tidak menatal dengan Page Down), cuba fokus klik dalam kawasan video/kandungan dahulu, atau minta *"aktifkan tetingkap YouTube, kemudian skrol"*. Cadangan teknikal: sambungkan `pyautogui.scroll()` sebagai alternatif (lihat Bahagian 7.11 & 7.12A).

## 9. Penyelesaian Masalah

| Masalah | Penyelesaian |
| --- | --- |
| `[RALAT] Persekitaran maya Python (venv) tidak dijumpai` | Jalankan langkah pemasangan Bahagian 5 dahulu. |
| AI jawab *"Kunci API DeepSeek belum diisi"* | Isi `DEEPSEEK_API_KEY` dalam `.env`, kemudian hidupkan semula. |
| AI tak dengar suara / rakaman kosong | Semak mikrofon lalai Windows; naikkan `MIC_RMS_THRESHOLD`; jalankan `main.py --check`. |
| Suara TTS tiada bunyi | Semak pembesar suara; uji dengan `main.py --test-voice`; pastikan `TTS_VOICE` betul. |
| Whisper lambat kali pertama | Biasa — model dimuat sekali sahaja. Guna `WHISPER_MODEL=small` atau `STT_ENGINE=auto` untuk lebih pantas. |
| Amaran CUDA gagal | Sistem tukar automatik ke CPU — tiada tindakan perlu. |
| *"Profil Chrome masih dikunci"* | Tutup tetingkap Playwright lama dahulu, kemudian ulang arahan. |
| *"Antigravity CLI belum dijumpai"* | Pasang `agy` dan log masuk sekali dengan jalankan `agy` di terminal. |
| *"Akaun Antigravity perlu log masuk"* | Jalankan `agy` di terminal untuk login semula. |
| Arahan skill buka browser, bukan simpan skill | Dulu berlaku bila ayat mengandungi "buka" + nama laman. Kini dibetulkan — arahan skill diutamakan. Kemas kini kod & mulakan semula pembantu. |
| *"semak skrin"*? | Hantar terus ke Antigravity (jika kuota ada) atau balas ralat bila kuota habis. |
| Kata "sudah disimpan" tapi tiada fail skill | Dalam mod Chrome WebRTC, Gemini kini ada tool `simpan_skill` + jaring keselamatan automatik pada akhir giliran. Mulakan semula pembantu suara selepas kemas kini. |
| "Tengok skrin" tapi tiada respons | Semak `VISION_ENABLED=true`, `DEEPSEEK_API_KEY` sah, dan sambungan internet. Sistem akan beritahu punca sebenar jika gagal. |
| Snapshot lambat (>20s) | Turunkan `SNAPSHOT_MAX_WIDTH` (cth 1100) — payload lebih kecil, jawapan lebih pantas. |
| "Buka Gemini" tapi KLSE Screener terbuka | Dulu berlaku kerana "gemini" tidak dikenali. Kini Gemini/Claude/ChatGPT dibuka dalam **Chrome biasa**, Gmail/WhatsApp kekal Playwright. Mulakan semula pembantu suara. |
| "Buka WhatsApp" tapi WhatsApp Web terbuka | Skill perlukan laluan `.exe` yang sah. Kini skill desktop diutamakan sebelum Playwright, dan ujian mengesahkan `os.path.isfile` pada laluan tersebut. Kemas kini skill jika versi aplikasi bertukar. |
| Abu Hanifah tak ikut skill | Prompt kini mewajibkan keutamaan skill + larangan buka KLSE jika tidak diminta. Pastikan fail skill ada dalam `abu_hanifah/skills`. |
| Dua skill nama sama (cth DeepSeek vs DeepSeek API) tapi URL salah dibuka | Skill kini mengatasi shortcut lalai. Pastikan URL ditulis dalam fail skill; sebut kata kunci pembeza (cth "api"). Mulakan semula pembantu. |
| Masih buka laman salah walaupun skill betul | Gemini mungkin menulis semula arahan. Kini tool `buka_laman` menghantar ayat asal + URL eksplisit diutamakan. Mulakan semula pembantu suara (wajib). |
| Telegram bot tidak balas | Pastikan `TELEGRAM_ALLOWED_CHAT_IDS` mengandungi chat ID anda, dan hantar `/start`. |
| Pelayan WebRTC tidak terbuka | Tutup tetingkap lama dahulu; pelayan hanya berjalan pada `127.0.0.1`. Kini tetingkap Chrome dibawa ke depan secara automatik apabila UI dibuka. |
| Buka URL WebRTC manual → *"Token sesi tidak sah atau tamat"* | Normal. Token dijana rawak setiap kali pelayan hidup dan hanya ada pada URL yang Chrome buka automatik (`?token=...`). Membuka `http://127.0.0.1:8765/` tanpa token (atau URL/sesi lama) ditolak. Jika port bertukar ke `8766`, bermakna masih ada sesi lama di `8765` — tutup terminal lama dahulu. |
| Terminal kata UI bersedia tetapi Chrome tidak terbuka | Semak amaran *"integriti rendah (Low integrity)"* dalam terminal. Jika ada, folder projek membawa label sandbox yang tertinggal (sesi agen sandbox terhenti secara paksa). Jalankan sekali: `icacls "C:\Users\mypc\Desktop\Longterm Memory Project" /setintegritylevel Medium`, tutup terminal dan jalankan semula `HIDUPKAN_ABU_HANIFAH.bat`. Sistem juga cuba membaikinya secara automatik semasa startup. |
| Gemini asyik *"Menyambung semula Gemini Live..."* | Kuota/kunci Gemini bermasalah — tukar `VOICE_MODE=classic` atau jalankan `main.py --classic` (lihat Bahagian 7.7). |
| CLI Open Interpreter gagal: *"non-Responses wire APIs require the compatibility transport"* | DeepSeek guna wire API `chat`. Pastikan `harness = "deepseek-tui"` dalam `~/.openinterpreter/config.toml` (atau `-c harness="deepseek-tui"`) dan flag `--chat-completions` digunakan. Abu Hanifah sudah menetapkan ini secara automatik. |
| Terminal kata *"Open Interpreter CLI gagal ... Beralih ke interpreter Python legasi"* | CLI baharu tiada/gagal; sistem jatuh ke interpreter Python lama. Semak `interpreter --version` (mesti `interpreter 0.x`), atau paksa `INTERPRETER_BACKEND=python`/`cli` dalam `.env`. |
| `interpreter exec` berhenti dengan sandbox `workspace-write` (perintah shell ditolak) | Dasar sandbox Windows menyekat shell. Untuk kawal laptop, guna `INTERPRETER_CLI_SANDBOX=danger-full-access` (lalai Abu Hanifah). Tukar ke `workspace-write` jika mahu lebih selamat. |
| `agent-browser` kata Chrome tidak dijumpai | Jalankan `agent-browser install` sekali untuk muat turun Chrome for Testing. |
| `cua-driver` tidak berfungsi selepas log masuk | Semak `cua-driver autostart status`. Jika belum berjalan, jalankan `cua-driver autostart kick` (atau `cua-driver serve`). |

