# 📈 Abu_Hanifah_Saham: Enjin Analisis Saham & Screener Pintar AI

Sistem saringan (*screener*) dan amaran masa nyata (*real-time audio & desktop alert*) saham Bursa Malaysia berkuasa AI Antigravity berpandukan teknik **Rebound Mid & Lower Bollinger Band (Weekly & Monthly)**.

---

## 🎯 Teori Teknik (Diajar Oleh Pengguna)
* **Sokongan Terkuat:** Garisan **Mid Bollinger Band** dan **Lower Bollinger Band** pada carta **Weekly (Mingguan)** atau **Monthly (Bulanan)**.
* **Ciri Kaunter:** Saham yang telah mengalami penurunan yang banyak (*heavy drop*, cth: -30% hingga -50%+) dan kini menghampiri garisan Mid BB atau Lower BB.
* **Masa Amaran:** Diberikan serta-merta apabila lilin harga (*candle*) **menyentuh paras Mid BB atau Lower BB** tersebut.

---

## 🚀 Panduan Operasi Harian (Cara Buka Pagi & Tutup Malam)

Tuan mempunyai 2 cara yang sangat mudah untuk mengendalikan sistem ini setiap hari:

### Cara 1: Bercakap Terus Dengan Abu Hanifah (Paling Mudah)
* **Waktu Pagi (Buka):**
  > *"Abu Hanifah, mulakan pemantauan saham hari ini."*
  * Abu Hanifah akan menjalankan protokol hari baharu, **mengimbas pasaran Syariah untuk mencari kaunter berpotensi baharu mengikut setup Fresh Touch (`python scan_rolling_pure_bb.py --auto-add`) dan memasukkan terus kesemua calon baharu yang menepati `kriteria_setup.md` secara automatik ke dalam `watchlist_targets.py`, `watchlist_harian.md`, `watchlist.docx` & `history.md` tanpa menunggu pengesahan** *(tetap memaklumkan senarai yang dimasukkan walaupun tidak melepasi Kajian Abu Hanifah / Pilihan Fund Managers untuk tujuan kajian)*, mengaktifkan pemantauan berjadual (`main.py --monitor`), **serta membuka ciri Auto-Beli & Auto-Jual Paper Trading TradingView (`Stock Paper Trade BBMTF`) berpandukan `setup_beli.md`**.
* **Waktu Malam (Tutup / Rehat + Kalibrasi BB + Kemaskini Semua Report & Pilihan Fund Managers):**
  > *"Abu Hanifah, rehat untuk hari ini."*
  * Abu Hanifah akan mematikan semua pemantau latar belakang, menjalankan **`python close_session_eod.py`** *(kalibrasi semula garisan BB `sync_bb_lines.py --apply`, mengemaskini `report.md`, `report.docx` & `done_watchlist.md`, menyelaraskan akaun `Stock Paper Trade BBMTF` + `report_papertrade.md`/`.docx`, **serta menilai semula kolum `Pilihan Fund Managers` dalam `watchlist_harian.md`, `watchlist.docx` dan `history.md` supaya sentiasa mengesan perubahan QR atau jual/beli dana institusi selepas pasaran tutup 5:00 PM**, sambil memaparkan laporan perubahan status `Ya ⇄ Tidak` & `[QR Baru]`)*, dan merekodkan ringkasan ke dalam Diari Harian serta memori sesi.

### 🔧 Template Arahan Kalibrasi BB & Kemaskini Report (Sandaran Manual)
Sekiranya Abu Hanifah terlupa mengemaskini garisan BB atau fail report, salin dan tampal (*copy-paste*) template arahan di bawah:

1. **Template Harian Biasa (Kemaskini kaunter belum trigger sahaja):**
   > *"Abu Hanifah, tolong kalibrasi dan betulkan semula semua harga garisan Bollinger Band di dalam `watchlist_harian.md` dan `main.py` bagi semua kaunter yang belum trigger mengikut harga penutup terkini serta titik persilangan tepat lilin (`python sync_bb_lines.py --apply`)."*

2. **Template Audit Penuh (Termasuk kaunter yang sudah trigger berserta semakan carta 5-minit):**
   > *"Abu Hanifah, tolong kalibrasi dan betulkan semua harga garisan Bollinger Band termasuk kaunter yang sudah trigger hari ini (`python sync_bb_lines.py --include-triggered --apply`), dan tunjukkan pada harga serta waktu 5-minit berapakah lilin benar-benar menyentuh garisan BB sasaran."*

3. **Template Kemaskini Report Cikgu & Done Watchlist (`report.md`, `report.docx` & `done_watchlist.md`):**
   > *"Abu Hanifah, tolong kemas kini `report.md` dan fail Word `report.docx` (tanpa menulis Status Kajian Abu Hanifah) serta `done_watchlist.md` lengkap dengan kolum `Kriteria Kajian Abu Hanifah` (`python generate_report.py`) berdasarkan rekod sentuhan terkini."*

4. **Template Imbasan Kaunter Berpotensi Pagi:**
   > *"Abu Hanifah, tolong jalankan imbasan mencari kaunter berpotensi baharu mengikut setup Fresh Touch (`python scan_rolling_pure_bb.py`), semak jika ada calon lulus Kriteria Kajian Abu Hanifah, dan beritahu saya senarai kaunter baharu tersebut (atau sahkan jika tiada yang dijumpai)."*

---

### Cara 2: Dwi-Klik Pintasan (*Batch Shortcut*) di Laptop Tuan
Di dalam folder ini disediakan fail pintasan sedia ada:
1. **`MULA_PANTAU_PAGI.bat`**: Klik 2 kali pada waktu pagi. Tetingkap hitam akan dibuka dan memantau kaunter secara berterusan.
2. **`UJI_AMARAN_BUNYI.bat`**: Klik 2 kali bila-bila masa untuk menguji pembesar suara dan notifikasi pop-up Windows anda.
3. **`BUKA_BROWSER_LOGIN.bat`**: Klik 2 kali untuk membuka Google Chrome profil bot bagi log masuk akaun KLSE Screener tuan (supaya langganan pakej *Real-Time* aktif untuk AI).
4. **Untuk Tutup pada Waktu Malam**: Cukup dengan menutup (*Close / X*) tetingkap hitam tersebut atau tekan `Ctrl + C`.

---

## 🔐 Cara Buka Pelayar & Log Masuk Akaun (Pakej Real-Time)

Sekiranya tuan melanggan pakej *Real-Time* di [KLSE Screener](https://www.klsescreener.com), tuan boleh memindahkan kelebihan *real-time* tersebut terus kepada AI Abu Hanifah melalui langkah mudah berikut:

1. **Dwi-klik pintasan:**  
   Buka fail **`BUKA_BROWSER_LOGIN.bat`** di dalam folder ini.
2. **Pelayar Chrome Khas Akan Terbuka:**  
   Satu tetingkap pelayar Google Chrome visual akan muncul di skrin tuan dan membawa tuan terus ke halaman log masuk [KLSE Screener Login](https://www.klsescreener.com/v2/members/login).
3. **Log Masuk Akaun Tuan:**  
   Masukkan e-mel dan kata laluan akaun KLSE Screener tuan seperti biasa (pastikan tandakan kotak *"Remember Me"*).
4. **Sesi Disimpan Secara Kekal:**  
   Profil pelayar bot menggunakan folder setempat `browser_profile/`. Sebaik sahaja tuan berjaya log masuk, semua kuki (*cookies*), sesi aktif, dan hak langganan (*Real-Time Entitlement*) disimpan secara kekal di dalam folder ini.
5. **Selesai & Tutup Pelayar:**  
   Selepas berjaya log masuk, tekan `[ENTER]` di tetingkap hitam atau tutup pelayar Chrome tersebut.
6. **Kelebihan untuk AI Antigravity:**  
   Mulai saat itu, setiap kali Abu Hanifah mengimbas carta atau menyemak harga saham, sistem akan memuatkan sesi akaun tuan secara automatik. Jika akaun tuan mempunyai pakej *Real-Time*, data lilin dan pergerakan harga yang dipantau oleh Abu Hanifah adalah **100% langsung (Real-Time)** tanpa sebarang kelewatan 15 minit!

---

## 📂 Struktur Fail & Folder

| Fail / Folder | Peranan |
|:---|:---|
| **`BUKA_BROWSER_LOGIN.bat`** | **Pintasan Log Masuk KLSE.** Buka Chrome untuk log masuk akaun KLSE Screener tuan. |
| **`BUKA_TRADINGVIEW_LOGIN.bat`** | **Pintasan Log Masuk TradingView.** Buka Chrome profil kekal sama (`browser_profile/`) terus ke halaman log masuk TradingView (`Stock Paper Trade BBMTF`). |
| **`setup_beli.md`** | **Buku Peraturan Auto-Beli Paper Trade.** Mengawal syarat kemasukan, saiz modal, SL/TP & nisbah Risk:Reward. |
| **`tv_paper_trader.py` / `paper_trade_rules.py` / `paper_trade_runner.py`** | Enjin Auto-Buy/Auto-Sell TradingView (`Stock Paper Trade BBMTF`), penyaring 5m Candle Rejection & `setup_beli.md` (`engine/tv_order_dom.py`). |
| **`report_papertrade.md` / `report_papertrade.docx`** | Laporan prestasi harian Paper Trading & fail Word untuk semakan. |
| **`MULA_PANTAU_PAGI.bat`** | **Pintasan Pemantauan Pagi.** Memulakan enjin pemantau amaran berterusan. |
| **`UJI_AMARAN_BUNYI.bat`** | **Pintasan Ujian Amaran.** Uji pembesar suara dan notifikasi pop-up Windows. |
| **`kriteria_setup.md`** | **Buku Latihan Utama AI.** Tempat tuan membaca dan mengubah suai syarat setup teknikal bila-bila masa. |
| **`latihan_ai/`** | Menyimpan tangkap layar carta contoh setup sebenar (PWRWELL, NVDA, SCGBHD, senarai Daddy Mys). |
| **`watchlist_harian.md` / `watchlist.docx`** | Senarai kaunter sasaran harian dengan aras BB tepat, status Kajian Abu Hanifah & kolum **`Pilihan Fund Managers`** (`Ya`/`Tidak`). |
| **`fund_manager_study.py` / `history.md`** | Enjin penilaian **`Pilihan Fund Managers`** (dana institusi, QR sihat & rebound BB `1Y` + `2024-26`) serta arkib bukti penuh `history.md`. |
| **`close_session_eod.py` / `fund_status_snapshot.json`** | Skrip tutup sesi rasmi (*"Abu Hanifah, rehat untuk hari ini."*) berserta penjejak perubahan status harian `Ya ⇄ Tidak` & `[QR Baru]`. |
| **`kajian.md`** | Laporan kajian empirik 1,305 peristiwa *Fresh Touch* & carta 5-minit (kriteria rebound `≥ 10%`). |
| **`report.md` / `report.docx`** | Laporan prestasi harian & Word untuk semakan guru (Hari, % Rebound, QR Season, `T+2 / T+3`). |
| **`sync_bb_lines.py`** | Enjin kalibrasi dinamik nilai tepat garisan Bollinger Band & semakan sentuhan 5-minit. |
| **`generate_report.py`** | Penjana automatik laporan Markdown dan fail Microsoft Word (`report.docx`) cikgu. |
| **`done_watchlist.md`** | **Arkib Saham Berjaya.** Sejarah kaunter yang telah mencecah aras dan capai TP mengikut arkib bulanan. |
| **`browser_profile/`** | Menyimpan sesi log masuk, kuki dan langganan akaun KLSE Screener tuan secara kekal. |
| **`main.py`** | Enjin utama saringan dan pemantau berterusan. |
| **`buka_browser_login.py`** | Skrip pelancar pelayar Playwright berprofil kekal (headless=False). |
| **`engine/notifier.py`** | Modul amaran audio (*sound beep*) dan notifikasi tetingkap Windows. |
| **`engine/chart_grabber.py`** | Modul pelayar Playwright untuk membuka carta di KLSE Screener. |
