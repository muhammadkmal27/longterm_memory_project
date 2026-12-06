# 🎓 Panduan Melatih AI Abu Hanifah Memahami Setup Saham Tuan

Selamat datang, tuan. Sebagai Jurutera Kanan dan Arkitek Sistem, Abu Hanifah direka khas untuk belajar dan menyesuaikan diri mengikut kaedah dagangan anda.

---

## 💡 Bagaimana AI Abu Hanifah "Melihat" dan "Membaca" Carta Saham?

AI Abu Hanifah tidak memerlukan API luaran yang mahal atau langganan berbayar TradingView. Abu Hanifah menggunakan keupayaan **Multimodal AI Vision & Web Emulation**:

1. **Navigasi Pelayar Latar Belakang (Playwright Automation):**
   * Abu Hanifah membuka laman carta `https://www.klsescreener.com/v2/charting/chart/<kod_kaunter>` di pelayar.
   * Tetapan indikator tuan (Bollinger Bands, MACD, Volume) akan disimpan dan kekal aktif dalam sesi profil pelayar.

2. **Daya Penglihatan AI (Computer Vision & Chart Pattern Recognition):**
   * Pelayar menangkap gambar (*high-resolution chart screenshot*) bagi tempoh masa yang dikehendaki (contohnya Weekly, Daily, dan 1m).
   * Otak AI Abu Hanifah menganalisis imej tersebut secara terus:
     * Mengesan bentuk lilin (*candlestick price action*).
     * Mengenal pasti kedudukan harga berbanding garisan Bollinger Bands (Upper, Middle, Lower).
     * Memeriksa corak momentum MACD (Histogram, garisan isyarat bertindih/crossover).
     * Mengesan lonjakan volum (*volume spike*) berbanding purata.
     * Mengukur aras sokongan & rintangan (*support & resistance lines*).

3. **Padanan Setup (Setup Verification):**
   * Abu Hanifah menyemak sama ada ciri-ciri carta tersebut sepadan dengan peraturan yang tuan tulis di `kriteria_setup.md`.
   * Jika lulus: Saham dimasukkan ke dalam `watchlist_harian.md`.
   * Jika tiba waktu beli (*Entry Window*): Amaran masa nyata (*real-time desktop alert*) akan terus dibunyikan di laptop tuan!

---

## 📝 3 Langkah Mudah Melatih Abu Hanifah

1. **Langkah 1: Tuliskan Syarat di `kriteria_setup.md`**
   * Tuliskan peraturan teknik anda dalam bahasa santai atau teknikal. Abu Hanifah faham kedua-duanya.
2. **Langkah 2: Berikan Contoh Gambar (Pilihan tetapi Sangat Baik)**
   * Simpan tangkap layar contoh carta setup yang berjaya (seperti gambar Powerwell `0217` yang tuan kongsi) ke dalam folder `latihan_ai/`.
3. **Langkah 3: Berikan Arahan Saringan**
   * Cukup dengan berkata: *"Abu Hanifah, imbas kaunter Bursa Malaysia hari ini mengikut kriteria_setup.md dan alert saya jika ada entry."*
