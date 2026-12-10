# ⏳ Current Session RAM: Abu Hanifah (2 Disember 2026)


## 🎙️ Memori Pembantu Suara (Open Interpreter)
- [2026-12-10T08:25] [Ringkasan Suara] Sesi suara ditutup oleh Tuan dengan arahan tutup Abu Hanifah. (WhatsApp & Telegram dibuka sebelum ini.)
- [2026-12-08T14:19] (voice_note) Apabila Tuan berkata "buka Gemini", Abu Hanifah akan membuka laman web Gemini dalam browser Chrome biasa.
- [2026-12-08T13:23] (voice_note) Apabila Tuan berkata "buka Gemini", Abu Hanifah akan membuka website gemini.google.com menggunakan browser Chrome.
- [2026-12-07T17:57] (voice_note) Nama Tuan sekarang ialah "Ah, jangan. Jangan.". Nama saya kekal Abu Hanifah.
- [2026-12-06T13:36] [Ringkasan Suara] Sesi suara ditutup oleh Tuan dengan arahan tutup Abu Hanifah.
- [2026-12-06T09:52] (voice_note) KEMAS KINI Skill "Buka Browser Biasa": Untuk memastikan Chrome biasa dibuka (bukan Playwright/Antigravity), gunakan arahan penuh laluan sistem seperti '& "C:\Program Files\Google\Chrome\Application\chrome.exe" <URL>' dalam PowerShell. Jangan guna 'Start-Process chrome.exe' sahaja kerana ia mungkin membuka profil Playwright yang sedang aktif. Tarikh Dikemaskini: 2026-12-06T09:52:00+08:00
- [2026-12-06T09:51] (voice_note) KEMAS KINI Skill "Buka Browser Biasa": Untuk memastikan Chrome biasa dibuka (bukan Playwright/Antigravity), gunakan arahan penuh laluan sistem seperti '& "C:\Program Files\Google\Chrome\Application\chrome.exe" <URL>' dalam PowerShell. Jangan guna 'Start-Process chrome.exe' sahaja kerana ia mungkin membuka profil Playwright yang sedang aktif.
- [2026-12-06T09:47] (voice_note) Skill Baru: Apabila Tuan menyebut "browser biasa", Abu Hanifah akan membuka aplikasi Google Chrome biasa, bukannya pelayar Playwright.
- [2026-12-06T08:45] (voice_note) Sentiasa simpan skill baru yang diajar oleh Tuan ke dalam folder C:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\skills\ dengan prefix nama fail 'learned-'.
- [2026-12-06T08:39] (voice_note) Skill Baru: Apabila Tuan berkata "buka FCC", Abu Hanifah akan membuka website freeCodeCamp.org.
- [2026-12-04T20:42] (voice_note) Skill Dipelajari: Mengenal pasti dan membuka tetingkap WhatsApp sedia ada (bukan membuka aplikasi baru) dan membawanya ke hadapan skrin sebagai keutamaan apabila Tuan memberi arahan berkaitan WhatsApp.
- [2026-12-04T20:41] (voice_note) Apabila Tuan minta buka WhatsApp, pastikan buka tetingkap WhatsApp yang sedia ada/sedang berjalan (bukan buka baru) dan bawa ke hadapan. Jangan keliru dengan 'Abu_Hanifah_Automatic' melainkan disebut secara spesifik untuk Threads.
- [2026-12-04T16:48] (voice_note) AntiGravity IDE pada Desktop Tuan adalah aplikasi yang betul untuk dibuka bila diminta, menggantikan rujukan NetLimiter Antigravity sebelum ini. Pintasan desktopnya berada di AppData.
- [2026-12-02T18:14] [Ringkasan Suara] Sesi suara ditutup dengan Ctrl+C.
- [2026-12-02T16:11] (preference) Tuan memilih suara lelaki Bahasa Melayu Malaysia (ms-MY-OsmanNeural).

## 🎙️ Pembantu Desktop Suara — `Abu_Hanifah_Open_Interpreter` (2 Disember 2026)
- **Lokasi & Persekitaran**: `Abu_Hanifah_Open_Interpreter/` menggunakan `venv` Python `3.11.9`, berintegrasi dengan **Mod Gemini Live API (`gemini-2.5-flash-native-audio-preview-12-2025`, suara lelaki `Orus`)** sebagai mod utama (*streaming* 2-hala + *Tool Calling* terus ke `open-interpreter 0.4.3` DeepSeek & `google-antigravity 0.1.24`), berserta mod sandaran tempatan (`--classic`: `faster-whisper medium` pada `GTX 1650 CUDA` + `edge-tts` `ms-MY-OsmanNeural`).
- **Ciri Persistent Memory Abu Hanifah (`persistent_memory.py`)**: Membaca konteks Otak Abu Hanifah semasa permulaan serta menyokong arahan lisan/teks (`"ingat ni..."`, `"simpan memori..."`, penutupan sesi) untuk menyimpan fakta ke `memory_store.json` dan `session/current-session.md` secara automatik tanpa mendedahkan kunci rahsia.
- **Keselamatan & Bahasa**: Memaksa Bahasa Melayu Malaysia tulen, jawapan ringkas bebas Markdown untuk TTS, dan pengesahan lisan sebelum perintah OS berbahaya.

## 📅 Naik Taraf Selasa `1 Disember 2026` — `history.md` & Rutin Wajib Tutup Sesi (`close_session_eod.py`)
- **Rutin Wajib Tutup Sesi (*"Abu Hanifah, rehat untuk hari ini."*)**: Dipasang dalam `close_session_eod.py` (`201` baris) serta didaftarkan kekal dalam `relationship/user-preferences.md` & `README.md`. Setiap penutupan sesi selepas 5:00 PM akan menjalankan kalibrasi BB (`sync_bb_lines`), `generate_report.py`, selaras `Stock Paper Trade BBMTF` (`report_papertrade.md`/`.docx`), penilaian semula `Pilihan Fund Managers` (`watchlist_harian.md`, `watchlist.docx`, `history.md`), serta pengesan perubahan `Ya ⇄ Tidak` & `[QR Baru]` berasaskan `fund_status_snapshot.json` (`engine/klse_fundamentals.py` kini mengekstrak `latest_qr_date`).
- **Pembuktian Penuh Sejarah BBMTF (`history.md` — `1,631` baris)**: Dibina melalui `generate_history_report.py` (`152` baris) & `engine/bb_backtest.py` (`107` baris) termasuk penanda aras `SCGBHD` (`70.0% 1Y | 78.9% All`) dan `MNHLDG` (`71.4% 1Y | 70.6% All`). Pengetatan syarat `1Y >= 50%` menapis watchlist kepada **`8` kaunter terkuat (`8 Ya / 43 Tidak`)**: `UWC`, `MI`, `KJTS`, `PEKAT`, `KOPI`, `KERJAYA`, `HARTA`, `THMY`.
- **Snapshot Asas Disemai (`13:47:38`)**: `fund_status_snapshot.json` menyimpan rekod `8 Ya / 43 Tidak` serta terus mengesan `[QR Baru] THETA (9075) QR 2026-11-30`. Ujian unit keseluruhan: **`49/49` OK**.

## 📈 Status Sesi Pagi Isnin `W49` — Pemantauan Real-Time Aktif (30 Nov 2026, 10:15 AM)
- **Status Enjin Pemantauan & Auto-Buy**: Dihidupkan aktif (`python -u main.py --monitor`) dengan **`52` sasaran *Fresh Touch* aktif** serta sambungan **`Stock Paper Trade BBMTF`** (`Equity RM99,777.00 MYR`, `Available funds RM89,889.00 MYR`, `setup_beli.md` aktif `5m C1 Lower Shadow -> C2 Auto-Buy >= RM10k, SL -5%, TP +10%`).
- **Kolum Baharu `Pilihan Fund Managers` (`Ya` / `Tidak`) Dalam Watchlist & Scan Pagi (`21:30 PM`)**: Membina **`engine/klse_fundamentals.py`** & **`fund_manager_study.py`**, menilai kesemua **`52` baris watchlist** (**`14 Ya / 38 Tidak`**: *Dah Dekat:* `SOP`, `SNS`; *Masih Jauh:* `ELRIDGE`, `MI`, `KJTS`, `HARTA`, `KERJAYA`, `KGB`, `RANHILL`, `SLVEST`, `THMY`, `UWC`, `PEKAT`, `KOPI`), dikemas kini ke `watchlist_harian.md` + `watchlist.docx` dan disambung terus ke `scan_rolling_pure_bb.py` (`morning_scan_helper.py`). Ujian unit: **`44/44` OK**.
- **Pembetulan Bug Kritikal *First Trigger Only* & *C1 Sentuhan Pertama* (`SUPERMX 7106` — `11:34:35 AM`)**:
  - **Punca Ditemui**: (1) `ALERT_CACHE` dalam `main.py` hanya disimpan di RAM (`cooldown 3600s`), menyebabkan restart `main.py --monitor` pada `11:09` mencetuskan **trigger kedua (`RM0.370`)** bagi `SUPERMX Mid BB Weekly` walaupun sentuhan pertama `10:16:24` (`RM0.380`) **sudah pun DITOLAK** oleh `C1 5m` (`C=0.380 == L=0.380`, tiada *lower shadow*). (2) `paper_trade_runner.py` tidak menyimpan kunci `evaluated_triggers` atau menyemak lilin `5m` lebih awal pada hari yang sama.
  - **Tindakan Segera (Cut Loss Live & Baiki Kod)**:
    - Menutup posisi `MYX:SUPERMX` (`27,100` unit) di TradingView via tombol *Close* -> *Confirm* (`Sell Market Filled @ RM0.365`, SL/TP automatik *Cancelled*, *Realized PnL* `RM-271.00 / -2.67%`). Diselaraskan ke `paper_trades.json`, `report_papertrade.md`, & `report_papertrade.docx`.
    - Membina **`engine/trigger_lock.py`** (`triggered_targets.json` kekal merentasi *restart*), membuang *cooldown* berulang di `main.py` (*First Triggered Sahaja* + nyahganda `record_alert`), menambah **`has_earlier_touch_5m`** dalam `paper_trade_rules.py` & `evaluated_triggers` dalam `paper_trade_runner.py`, serta menandakan `SUPERMX Mid BB Weekly` sebagai `touched_date: "2026-11-30"` (`52` sasaran aktif di `watchlist_harian.md` & `watchlist.docx`). Ujian unit: **`37/37` OK**.
- **Naik Taraf Kritikal KLSE Real-Time (`0-saat delay`)**: Mengesan `/v2/trading_view/search` dan `/history` tanpa kuki sesi mengembalikan harga lewat 15 minit (`BAR_MISSING` pada sentuhan awal `SIME 09:00`). Memasang `engine/klse_session.py` (`load_klse_session_cookie` sekali pada permulaan tanpa mengunci `browser_profile/`) + `fetch_realtime_quote_1m` dalam `price_adjustment.py` & `main.py` -> disahkan mengembalikan bar 1m/5m masa nyata (`0` saat kelewatan) selaras dengan langganan KLSE Screener Tuan!
- **Dagangan Paper Trade Kedua (`SUPERMX 7106` — `11:11:01 AM`, Dibatalkan / Cut Loss `11:34:35 AM`)**:
  - Membuktikan peraturan `+1 lot` (`27,100` unit = `RM10,027.00`), namun ditutup terus secara *Manual Cut Loss* (`RM0.375 -> RM0.365`, `RM-271.00`) kerana ia berpunca daripada trigger kedua selepas `C1` sentuhan pertama (`10:15`) sudah tiada *lower shadow*.
- **Dagangan Paper Trade Pertama Dilaksanakan Live (`SIME 4197` — `10:38:40 AM`)**:
  - Membaiki pemilih tab `Order`/`Market` dalam `engine/tv_order_dom.py` (`230` baris) menggunakan `[data-name="order-panel"]` (bebas daripada isu susun atur bar sisi kanan).
  - Membeli **`4,800` unit `MYX:SIME`** @ **`RM2.05`** (`Nilai RM9,840.00`, `Mid BB Monthly`, sah `C1 5m Lower Shadow`) berserta **`TP RM2.26 (+10% / +RM1,008.00)`** & **`SL RM1.95 (-5% / -RM480.00)`** serentak pada **`Stock Paper Trade BBMTF`** (`Positions 1`, `Orders 2`, `Equity RM99,952.00`, `Available funds RM90,160.00`). Diselaraskan ke `report_papertrade.md` & `report_papertrade.docx`.
- **Sentuhan Pagi 30/11 (`1m/5m`)**: `SIME` (`4197` Mid BB Monthly `Exact RM2.014`) menyentuh `RM1.980` pada bar `09:00 5m` dan menutup `C1` dengan *lower shadow* di `RM2.020` *(ditandakan `touched_date: 2026-11-30`; `SIME Sasaran 2 Lower BB Weekly RM1.934` kekal aktif)*.
- **Imbasan Pagi (`scan_rolling_pure_bb.py`) & Kemaskini Watchlist**: Mengimbas `350` calon Syariah (`181` setup rolling) -> menapis `20` calon lulus penuh Kajian + Exact BB + Rule 4 -> memasukkan **`14` calon matang terbaik (`Exact >= RM0.20`)** ke `watchlist_targets.py`, `watchlist_harian.md`, & `watchlist.docx` (`OCK`, `EDELTEQ`, `CEB`, `KJTS`, `KGB`, `THETA`, `SKPRES`, `WESTRVR`, `NOTION`, `SCGM`, `IJM`, `JHM`, `OXB`, `D&O`).
- **Kemaskini `kriteria_setup.md` (`Rule 1`–`Rule 7` Teknik BBMTF)**: Memasukkan **Rule 2 (*Dividend Adjustment ON*)** dan membuang catatan sekunder `EMA50 Monthly`. Ujian unit: **`35/35` OK**.

---

## 🌐 Projek NetLimiter Antigravity — Selesai & Berjaya Dijalankan Live (29 Nov 2026, 21:56 PM)
- **Lokasi Kod & App**: `c:\Users\mypc\Desktop\net_limiter_antigravity_version` -> dipasang ke `C:\Users\mypc\Desktop\NetLimiter-Antigravity-App\net-limiter-antigravity.exe` dengan pintasan Desktop `NetLimiter Antigravity.lnk` (ikon **AG** biru-sian).
- **Seni Bina Terbukti Live**: Menjejak berbilang proses (`Antigravity IDE.exe`, `agy.exe`, `language_server*`, `inno_updater.exe`, `webm_encoder.exe`) merentasi **IPv4 & IPv6, TCP & UDP** menggunakan gabungan Windows IP Helper (`GetExtendedTcpTable` / `GetExtendedUdpTable`) + `WinDivert::socket` (*sniff mode*) + enjin 3-benang (`reader` priority `20`, `inbound_pacer` `19`, `outbound_pacer` `18`), sambil mengecualikan trafik LAN/RFC 1918 dan alat terminal pembangunan (`powershell`, `git`, `cargo`, `node`, dsb.).
- **Pengesahan Pengguna**: Disahkan berfungsi lancar serentak bersama *NetLimiter WARP* (`priority 0`); pada ujian had Upload **`50 KB/s`**, telemetri mencatatkan **`53.8 KB/s`** (`0.43 Mbps`), `469 pkts` dengan sifar *hang* pada rangkaian berkongsi 6 peranti. Ujian unit Rust: `13/13` lulus.

---

_Nota: Memori jangka pendek Abu Hanifah bagi operasi harian pemantauan saham Bursa Malaysia._

## 🛒 Fitur TradingView Paper Trading Auto-Buy (`Stock Paper Trade BBMTF` — 29 Nov 2026, 16:20 PM)
- **Pintasan Login TradingView**: `BUKA_TRADINGVIEW_LOGIN.bat` -> `buka_tradingview_login.py` berkongsi profil Chrome yang sama dengan `BUKA_BROWSER_LOGIN.bat` (`browser_profile/`) dan berjaya disahkan log masuk (`Stock Paper Trade BBMTF`, baki awal `100,000.00 MYR`).
- **Buku Peraturan Rasmi (`setup_beli.md`) — AKTIF**:
  - **Syarat Masuk 5-Minit (`Candle #1 Rejection -> Candle #2`)**: Apabila kaunter *watchlist* menyentuh garisan BB tepat (*Exact Touch*), enjin (`paper_trade_runner.py` & `paper_trade_rules.py`) menunggu `Candle #1` (`5m`) menutup dan mengesahkan kewujudan *lower shadow* penolakan ke atas (`min(open, close) > low`), barulah menghantar **Auto-Buy pada `Candle #2`**. Jika `Close == Low`, isyarat ditolak.
  - **Money Management & Auto-Jual Serentak**: **`R:R = 1 : 2`**, **`Modal Minimum >= RM10,000`** per posisi menggunakan mod **`ceil_to_min_capital`** (tambah `+1 lot` / bundar ke atas gandaan `100` unit Bursa supaya nilai posisi sekurang-kurangnya `RM10,000`), **`SL -5.0%`**, **`TP +10.0%`**, kedua-duanya dihidupkan serentak dalam tiket pesanan TradingView (`Market` + `Shares` + `Take profit price` + `Stop loss price`), dengan had maksimum `5` posisi serentak bagi mengekalkan **`RM45k–RM50k` Duit Buffer**.
- **Pengawal DOM Disahkan Live (`engine/tv_order_dom.py` & `tv_paper_trader.py`)**:
  - Disahkan secara baca-sahaja (*DRY verified* pada `MYX:SIME` tanpa pesanan dihantar): penukar akaun `[data-qa-id="account-selector"]`, tab `Order`, `Buy`, `Market`, `units-quantity-field-input` (`Shares`), toggle & input `Take profit price` / `Stop loss price`, dan semakan akhir sebelum `[data-name="place-and-modify-button"]`.
- **Enjin & Laporan Paper Trade**:
  - `paper_trade_store.py` (konfigurasi, saiz lot 100 unit Bursa, pengiraan SL/TP bracket & lejar `paper_trades.json` termasuk `pending_signals`).
  - `paper_trade_rules.py` & `paper_trade_runner.py` (penilaian `setup_beli.md`, pengesahan `5m` *lower shadow*, serta baris gilir `C1 -> C2` bersambung ke `main.py`).
  - `generate_papertrade_report.py` -> menjana `report_papertrade.md` dan `report_papertrade.docx` setiap tutup sesi. (`34/34` ujian unit lulus).
- **Kemaskini `watchlist.docx` Khas Cikgu**: Tajuk ditukar ke `Teknik BBMTF`, memaparkan 1 harga visual dibundarkan tik `0.005` (`SIME RM2.015`, dll.), dan Jadual 3 *Kaunter Baru Sentuh* dibuang (`2` jadual, `40` sasaran aktif sahaja).

## 🎯 Audit Penuh & Penyelarasan Dividend Adjustment ON (29 Nov 2026, 11:00 AM)
- **Penemuan Teknikal KLSE Screener (`Div ON`)**: Mengesahkan endpoint `/v2/trading_view/history` menggunakan kuki `klse.tradingview.adjusted=1`, `klse.tradingview.adjusted_dividend=1`, dan `klse.tradingview.rounded_price=1` untuk melaras jurang Dividen, Right Issue, Bonus Issue, Share Consolidation & Share Split.
- **Modul Terpusat (`price_adjustment.py`)**: Dibina & diintegrasikan ke dalam `sync_bb_lines.py`, `scan_rolling_pure_bb.py`, `verify_watchlist_and_triggers.py`, `report_data.py`, `study_collector.py`, `verify_bb.py`, dan `calc_bb_exact.py`.
- **Pembetulan Rekod Sentuhan & Prestasi (`16 Rekod Disahkan`, `5 Berjaya >=10% = 31.2%`)**:
  - **PWRWELL (`0217` Lower BB Weekly)**: Dengan `Div ON`, `Exact Touch` 23 Nov ialah `RM0.732` (low 23 Nov hanya `RM0.745`, tidak sentuh). Sentuhan sebenar berlaku pada **26 Nov `14:39` (`RM0.732`)**, low `RM0.660` (`-9.84%`), rebound `RM0.760` (`+3.83%`). `Mid BB Monthly` pula dianjak `RM0.696 -> RM0.689` (`14:45`), puncak `RM0.760` (**`+10.30%` — Capai TP ≥10%**).
  - **SAMCHEM (`5147` Mid BB Monthly)**: Dengan `Div ON`, `Exact Touch` anjak `RM0.401 -> RM0.377`. Low 26 Nov (`RM0.400`) belum sentuh! Digugurkan dari rekod sentuh (`report.md`, `done_watchlist.md`) dan dikembalikan ke watchlist aktif (`+10.1%`).
  - **SCGBHD (`0225` Mid BB Monthly 23/11)**: `Exact Touch` anjak `RM2.070 -> RM2.039` (`10:26`), puncak `RM2.310` (**`+13.29%`**), low sebelum TP `RM1.970` (`-3.38%`).
  - **Pelarasan Ketepatan Lain**: `GREATEC` (`RM2.087 -> RM2.082`, `+4.23%`), `MNHLDG` (`RM2.143 -> RM2.148`, `+18.72%`), `YTLPOWR` (`RM3.612 -> RM3.617`, `+8.65%`), `CBHB Lower` (`RM0.496 -> RM0.499`, `+1.20%`), `MCLEAN` (`RM0.531 -> RM0.529`, `+5.86%`), `SAMAIDEN` (`RM2.256 -> RM2.252`, `+5.68%`), `KESM` (`RM3.659 -> RM3.597`, `+7.87%`), `UMSINT` (`RM5.813 @ 09:06 -> RM5.791 @ 14:31`, `-0.19%`, low `-1.57%`).
- **Pembersihan Watchlist & Calon Baharu `Div ON` (`45 Sasaran`: 5 Sentuh 27/11 + 40 Aktif)**:
  - Digugurkan kerana gagal *Fresh Touch* visual / sejarah di bawah `Div ON`: `QUALITY` (`7544`, telah tembus Sep 2026 & tidak cair RM3k), `PPB` (`4065`, shadow Nov `RM8.23 <= BB@Close RM8.301`), `PIE` (`7095`, shadow M48 `RM1.37 <= BB@Close RM1.377`).
  - `SCOMNET` (`0001`) naik taraf menjadi **Lulus Kajian Abu Hanifah** (`Slope3 +2.0%`).
  - Ditambah **8 calon *Fresh Touch* tulen `Lulus Kajian` baharu** hasil imbasan `Div ON`: `SIME` (`4197` Mid Monthly & Lower Weekly), `MPI` (`3867`), `SUPERMX` (`7106`), `CAB` (`7174`), `CYPARK` (`5184`), `HARTA` (`5168`), `L&PBHD` (`0268`).
- **Kesemua Dokumen Dijana Semula**: `main.py`, `watchlist_harian.md`, `watchlist.docx`, `report_trades.json`, `report.md`, `report.docx`, dan `done_watchlist.md`. Ujian unit: `26/26 OK`.

## 🎯 Status Rehat Akhir Minggu — Pasaran Ditutup (27 Nov 2026, 17:30 PM)
- **Status Enjin Pemantauan**: Dimatikan dengan selamat (`task-3732` dihentikan; `0` proses latar belakang aktif) selepas penutupan pasaran Bursa Malaysia pada hari Jumaat `5:00 PM`.
- **Audit Akhir Sesi 2 (`14:30–17:00 PM`)**: Sifar sentuhan baharu dalam Sesi 2 ke atas `34` sasaran aktif (kekal 5 sentuhan hari ini iaitu `KEEMING`, `SAMAIDEN`, `KESM Lower Weekly`, `UMSINT`, dan `ECA`).
- **Kalibrasi BB & Kemaskini Ketiga-Tiga Laporan**:
  - `python sync_bb_lines.py --apply`: Mengkalibrasi kesemua `34` sasaran yang belum trigger mengikut penutupan `27 Nov 2026` sambil mengecualikan kaunter yang telah trigger.
  - `python generate_report.py`: Menjana **`report.md`**, **`report.docx`** (untuk cikgu tanpa Status Kajian), dan **`done_watchlist.md`** (lengkap dengan kolum `Kriteria Kajian Abu Hanifah`).

## 🎯 Status Sesi 2 Petang — Pemantauan Aktif (27 Nov 2026, 14:35 PM)
- **Status Enjin Pemantauan**: Aktif di latar belakang (`python -u main.py --monitor`), memantau **34 sasaran *Fresh Touch* aktif** (kecuali 5 sentuhan pagi tadi yang disenyapkan amaran berulang).
- **Imbasan Calon Baharu Sesi 2 (`scan_rolling_pure_bb.py`)**: Mengimbas `352` calon Syariah (`167` setup rolling, `29` dalam jarak `< +8%`) -> **`0/29` melepasi Kriteria Kajian Abu Hanifah** (semuanya gagal sebab kecairan rendah `< RM100k`, ATR perlahan `< 3.8%`, ruang `< 14%`, atau cerun menjunam). Tiada calon baharu berkualiti perlu ditambah buat masa ini kerana kesemua 16 calon terbaik pagi tadi sudah pun berada dalam pantauan aktif.

## 🎯 Status Rehat Tengah Hari — Menunggu Sesi 2 (27 Nov 2026, 13:00 PM)
- **Status Enjin Pemantauan**: Dimatikan dengan selamat (`task-3610` dihentikan; `0` proses aktif) atas arahan *"Abu Hanifah, rehat untuk hari ini. sesi 2 nanti saya buka lagi"*.
- **Audit Penutupan Sesi Pagi (09:00–12:30 PM)**:
  - Dikesan **`ECA` (`0267` Lower BB Weekly)** telah menyentuh garisan tepat **`RM0.261`** (Low `RM0.260` @ `09:46` 1m) dan melantun menutup sesi pagi di `RM0.275` (`+5.36%`).
  - Menjadikan jumlah sentuhan hari ini **5 kes** (`KEEMING`, `SAMAIDEN`, `KESM`, `UMSINT`, `ECA`) dan baki **34 sasaran *Fresh Touch* aktif** untuk Sesi 2 nanti.
- **Kalibrasi & Kemaskini Laporan (`sync_bb_lines.py --apply` & `generate_report.py`)**:
  - Kesemua `report.md`, `report.docx` (untuk cikgu tanpa Status Kajian) dan `done_watchlist.md` (lengkap kolum `Kriteria Kajian Abu Hanifah`) dikemas kini serentak sebelum rehat.

## 🎯 Status Sesi Pagi — Imbasan Baharu & Pemantauan Aktif (27 Nov 2026, 09:05 AM)
- **Protokol Rollover 27/11/2026 Selesai**:
  - `MNHLDG` (`0245` Mid BB Monthly, sentuh `26/11 14:42 @ RM2.143`, puncak `RM2.380` = `+11.06%`) diarkibkan ke jadual Capai TP Penuh `done_watchlist.md` dan dikeluarkan dari sasaran pantauan aktif.
  - 9 sasaran lain yang sudah sentuh `25–26/11` (`PWRWELL Mid M`, `CBHB` x2, `JTGROUP Mid M`, `SFPTECH`, `YTLPOWR`, `SAMCHEM`, `GREATEC`, `MCLEAN`) direkodkan ke log arkib `26 November 2026` dan disenyapkan amaran berulang (`touched_date`), meninggalkan **23 sasaran *Fresh Touch* aktif** (**14 Lulus / 9 Tak Lulus Kajian**) di `watchlist_harian.md` & `main.py`.
- **Imbasan Kaunter Berpotensi Pagi (`scan_rolling_pure_bb.py`)**:
  - Mengimbas 377 calon Syariah (`drop_pct <= -20%`, tidak termasuk `DEFAULT_TARGETS` & sejarah/ditolak).
  - Menemui **16 calon *Fresh Touch* tulen Lulus Kriteria Kajian Abu Hanifah** (terdekat: `PIE 7095` `+0.96%`, `KESM 9334` `+1.12%`, `SAMAIDEN 0223` `+1.51%`, `KEEMING 0392` `+3.03%`, `CPETECH 5317` `+3.98%`) untuk kelulusan Tuan.
- **Penambahan 16 Calon Baharu & Audit Sentuhan Pagi 27/11/2026 (09:50 AM)**:
  - Kesemua **16 calon baharu** dimasukkan ke dalam `main.py` (`DEFAULT_TARGETS` = 48 sasaran keseluruhan, **35 *Fresh Touch* aktif** dipantau) & `watchlist_harian.md`.
  - **4 Sentuhan Tepat Pagi `27/11/2026`** dikesan pada carta 1m/5m dan direkodkan terus ke `report.md` & `report.docx`: `SAMAIDEN` (`0223` Mid BB Weekly @ `RM2.256`, `09:01`), `KEEMING` (`0392` Lower BB Weekly @ `RM1.747`, `09:01`), `UMSINT` (`5340` Mid BB Monthly @ `RM5.813`, `09:06`), dan `KESM` (`9334` Lower BB Weekly @ `RM3.659`, `09:06`).
  - Fail `.docx` lama (`report_20261126_204700.docx`, `report_terkini.docx`) dibuang; hanya `report.docx` terkini dikekalkan.
- **Status Enjin Pemantauan**: Aktif di latar belakang (`python main.py --monitor`).

## 🎯 Status Sesi Malam — Rehat & Kalibrasi BB Exact Touch (26 Nov 2026, 18:20)
- **Status Enjin Pemantauan**: Dimatikan dengan selamat (`task-3229` dihentikan) atas arahan *"Abu Hanifah, rehat untuk hari ini."* selepas pasaran ditutup.
- **Kalibrasi Dinamik Garisan BB (`sync_bb_lines.py`)**:
  - Membina `Abu_Hanifah_Saham/sync_bb_lines.py` yang mengira titik persilangan tepat $P = \text{BB}(P)$ (*Exact Touch Price*) supaya amaran hanya berbunyi apabila lilin 5-minit benar-benar menyentuh garisan pada carta.
  - Kesemua 34 sasaran dalam `main.py` & `watchlist_harian.md` telah dikalibrasi semula (termasuk 11 sasaran yang sentuh pada 5m petang 26/11/2026 serta membetulkan salah trigger awal pada `ECA`).
  - **Protokol Rehat Malam Baharu**: Setiap kali menerima arahan *"Abu Hanifah, rehat untuk hari ini."*, Abu Hanifah wajib mematikan monitor, menjalankan `python sync_bb_lines.py --apply` (kaunter belum trigger), DAN menjana `python generate_report.py` (`report.md` & `report.docx` tanpa status kajian dalaman).
  - Fail laporan **`report.md`** & Microsoft Word **`report.docx`** telah dijana (16 rekod kes `24–26 Nov 2026` berserta analisis Hari, Musim QR, & `T+2 / T+3`).
  - Template arahan manual ditambah dalam `Abu_Hanifah_Saham/README.md`.

## 🎯 Status Sesi Pagi — Pemantauan Aktif (26 Nov 2026, 08:50 AM)
- **Status Enjin Pemantauan**: Dihidupkan secara aktif (`python main.py --monitor`) untuk memantau **34 sasaran** (**20 Lulus Kajian ≥10%**, **14 Tak Lulus Kajian <10%**) dengan tag status kajian terus dalam notifikasi Windows & log watchlist.
- **Protokol Rollover 26/11/2026 Selesai**: Rekod sentuhan semalam (`GREATEC` & `MCEMENT`) diarkibkan ke `done_watchlist.md`, dan `watchlist_harian.md` dibersihkan untuk sesi dagangan hari ini.
- **Isyarat Belian Tercetus Hari Ini (25 Nov 2026)**:
  1. `MCEMENT` (`3794`): Cecah **Lower BB Weekly** pada **RM4.610** (`11:39:02` & `15:47:41`), tutup di RM4.650 *(Nota: Tidak Lulus Kajian 10%+ kerana cerun Lower BB menjunam -6.9%)*.
  2. `GREATEC` (`0208`): Cecah **Mid BB Monthly** pada **RM2.090** (`14:46:27`), tutup di RM2.070 *(**✅ Lulus Kajian Abu Hanifah** — pantau reaksi pembukaan & 5m volume esok pagi!)*.
- **Kajian Empirik Rebound ≥10% (25 Nov 2026 Petang)**:
  - Mengumpulkan **1,305 peristiwa *Fresh Touch* tulen** merentasi 807 kaunter Syariah (Jun–Nov 2026) lengkap dengan pengesahan carta 5-minit: **256 WIN (≥10%)**, **494 NEAR (4–9.9%)**, **555 FAIL (<4%)**.
  - Laporan lengkap penyelidikan ditulis di `Abu_Hanifah_Saham/kajian.md`.
  - **4 Syarat Struktur Kriteria Kajian Abu Hanifah (Pre-Touch)**: (1) Kecairan ≥ RM100k/hari & ATR(14) ≥ 3.8%, (2) Drop 90d ≤ -22% (atau Drop Puncak TF ≤ -18%), (3) Ruang ke Band Seterusnya ≥ 14%, (4) Cerun Mid BB ≥ +1.0% (Kitaran A) atau Lower BB ≥ -3.0% (Kitaran B). Meningkatkan kadar kemenangan ≥10% daripada 16.3% ke **43.0%–45.0%** (dan ~79% rebound ≥4%).
  - Kolum **`Kriteria Kajian Abu Hanifah`** ditambah pada `watchlist_harian.md` (**20 Lulus / 14 Tak Lulus**).
- **Latihan AI Baharu (Kunci Penapisan Tajam 25 Nov 2026)**:
  1. **Dynamic Rolling Historical Bollinger Bands (Bar-by-Bar Verification)**: Setiap bar lampau disemak terhadap Lower BB(t) dan Mid BB(t) ketika bar itu terbentuk di masa lalu.
  2. **Peraturan Shadow & Anti-Band-Riding**: Menolak sebarang lilin atau shadow lepas yang pernah mencecah garisan sasaran (menyingkirkan kes AFFIN, SUNWAY, AEON).
  3. **Kelulusan Penuh Tuan**:
     - Kitaran A: SAMCHEM, GREATEC, ELRIDGE, UMSINT, GOHUB, DUFU, SLVEST, PEKAT, THMY, MCLEAN, JCY, RANHILL, UWC.
     - Kitaran B: IBRACO, TOMEI, PPB, SCOMNET, TASCO, WTK, QUALITY, MCEMENT, WELLCHIP, ECA, YTLPOWR.
- **34 Sasaran Aktif Dipantau**: Disusun rapi mengikut keutamaan `🟢 Dah Dekat` dan `🟡 Masih Jauh` di dalam watchlist_harian.md.
- **6 Kaunter Baharu Diluluskan & Dimasukkan**: ECA, SFPTECH, QUALITY, WTK, YTLPOWR (Lower BB Weekly), MCEMENT.
- **Lokasi Projek**: `c:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_Saham`
- **Protokol Rollover Selesai**: 
  - Fail `watchlist_harian.md` telah dibersihkan untuk sesi hari ini (25/11/2026).
  - Tiga perdagangan berjaya semalam (24/11/2026) iaitu **PWRWELL**, **MNHLDG**, dan **SCGBHD** telah selamat diarkibkan ke dalam `done_watchlist.md` di bawah seksyen `📅 November 2026`.

---

## 🟢 Senarai Kaunter Aktif Dipantau Hari Ini (25/11/2026)
1. **PWRWELL (`0217`)**: Sasaran 2 -> **Mid BB Monthly** (`RM0.703 – RM0.705`)
2. **CBHB (`0339`)**:
   - Sasaran 1 -> **Mid BB Monthly** (`RM0.544 – RM0.545`)
   - Sasaran 2 -> **Lower BB Weekly** (`RM0.524 – RM0.530`)
3. **JTGROUP (`0292`)**:
   - Sasaran 1 -> **Mid BB Monthly** (`RM0.665 – RM0.720`)
   - Sasaran 2 -> **Lower BB Weekly** (`RM0.550 – RM0.570`)
4. **NATGATE (`0270`)**:
   - Sasaran 1 -> **Mid BB Monthly** (`RM1.260 – RM1.290`)
   - Sasaran 2 -> **Lower BB Weekly** (`RM1.070 – RM1.100`)
5. **MNHLDG (`0245`)**: Sasaran 2 -> **Mid BB Monthly** (`RM2.188 – RM2.190`)
6. **WELLCHIP (`5325`)**: Sasaran 1 -> **Lower BB Monthly** (`RM0.830 – RM0.895`)
7. **KOPI (`0338`)**: Sasaran 1 -> **Lower BB Monthly** (`RM0.620 – RM0.780`)

---

## ⚙️ Mod Operasi
- **Status Semasa**: **Rehat Malam / Hujung Minggu (27 Nov 2026, 17:30 PM)** — `0` proses pemantauan aktif; kalibrasi BB, `report.md`, `report.docx`, dan `done_watchlist.md` dikemas kini sepenuhnya selepas penutupan Jumaat.
- **Pembukaan Sesi Seterusnya (Isnin, 30 Nov 2026, 09:00 AM)**: Apabila Tuan mengarahkan *"Abu Hanifah, mulakan pemantauan saham hari ini."*, Abu Hanifah akan menjalankan rollover `27/11`, mengimbas calon baharu (`scan_rolling_pure_bb.py`), dan memulakan pemantauan aktif.
- **Fokus Terdekat Isnin Nanti**: Zon hampir belum sentuh termasuk `IBRACO (+0.2%)`, `QUALITY (+2.6%)`, `LBICAP (+4.5%)`, `SNS (+5.1%)`, `TOMEI (+5.2%)`, `TASCO (+6.7%)`, `PIE (+6.9%)`, `KESM Mid Monthly (+8.1%)`, dan `SOP (+8.2%)`.
