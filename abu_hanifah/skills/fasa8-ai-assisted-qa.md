# 🤖 Fasa 8 — AI-Assisted QA & Visual Audit (Playwright + AI Visual Check)

Skill ini menggantikan Fasa 8 lama (Ujian Automasi E2E - Playwright). Ia mengarahkan Abu Hanifah menjalankan
audit QA **read-only** terhadap projek Tuan menggunakan **Docker (production-like) + Playwright + semakan
visual AI (DeepSeek vision)**, dan hanya menulis laporan `ai_assisted_qa.md`.

Lokasi tool (feature utama Abu Hanifah, standalone — bukan sebahagian Abu Hanifah Live):
`C:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_QA\qa_audit.py`
Dokumentasi: `abu_hanifah\Abu_Hanifah_QA\README.md`

## 🎙️ Kata Kunci Arahan (Trigger Phrases)

- *"Abu Hanifah jalankan fasa 8"*
- *"Abu Hanifah jalankan fasa 8 pada projek <nama>"*
- *"jalankan fasa 8 ai-assisted qa"* / *"fasa 8 visual audit"*
- (Frasa yang menyebut `safeguard` BUKAN trigger ini — Safeguard hanya ada 4 fasa.)

## 🔴 Peraturan Wajib

1. **READ-ONLY — JANGAN BAIKI PEPIJAT.** Jangan ubah kod projek, jangan betulkan bug yang ditemui.
   Hanya tulis `ai_assisted_qa.md` di root projek + folder bukti `.qa_audit/` (screenshots, log Docker).
   Pengguna akan double-check dahulu sebelum membaiki.
2. **Wajib Docker (production-like).** Utamakan `docker-compose.prod.yml` (atau `docker-compose.yml`).
   DILARANG sama sekali fallback ke `npm run dev`, `php artisan serve`, atau pelayan dev tempatan.
   Jika Docker gagal dibina/dihidupkan, hentikan audit dan laporkan ralat.
3. **Wajib visual audit AI.** Setiap tangkapan skrin dinilai oleh AI vision seperti pengguna manusia:
   hanya laporkan kerosakan yang benar-benar kelihatan; JANGAN anggap reka bentuk sengaja, empty state,
   atau ciri yang belum ada sebagai pepijat (kurangkan false positive).
4. **Playwright read-only.** Jangan hantar borang, jangan klik butang yang mengubah data, jangan log
   masuk dengan akaun sebenar. Hanya navigasi + tangkapan skrin + telemetri DOM.
   **Pengecualian (bila diminta `--roles`):** untuk peranan `free`/`paid`, tool mendaftar **satu akaun
   ujian baharu** melalui borang `/register` dan (untuk `paid`) menaik tarafnya melalui aliran
   **pembayaran sandbox** aplikasi (cth. ToyyibPay `dev.toyyibpay.com`). Jika pengguna minta
   "jalankan sebagai pelawat, user biasa dan user berbayar", jalankan dengan `--roles guest,free,paid`.
   Jangan guna kunci pembayaran produksi — hanya kunci sandbox.
5. **Bersihkan Docker selepas laporan berjaya.** `docker compose down -v --rmi local --remove-orphans`,
   buang imej baharu, `docker image prune -f`, `docker builder prune -f`, dan hentikan Docker Desktop
   jika tool itu sendiri yang menghidupkannya.

## 📋 Langkah Pelaksanaan

1. Tentukan folder projek sasaran (laluan/nama daripada arahan; jika tiada dan banyak projek, tanya pengguna).
2. Jalankan dari terminal (dari mana-mana folder — nyatakan `--project`, atau dari dalam folder projek tanpa `--project`):
   ```powershell
   python "C:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_QA\qa_audit.py" --project "<laluan_projek>" --max-pages 12
   ```
3. Tool akan: cari compose → hidupkan Docker → tunggu URL sedia → crawl halaman → tangkap skrin →
   AI visual check → tulis `ai_assisted_qa.md` → bersihkan Docker.
4. Baca laporan `ai_assisted_qa.md` dan sampaikan ringkasan (bilangan halaman OK / amaran / disyaki rosak,
   isu utama, lokasi laporan). **JANGAN baiki apa-apa** — tunggu pengguna semak.

## 🧾 Kandungan Laporan `ai_assisted_qa.md`

- Ringkasan eksekutif (status keseluruhan, bilangan halaman, dapatan AI, isyarat teknikal)
- Jadual halaman: URL, HTTP, verdict AI (`OK` / `AMARAN` / `DISYAKI ROSAK`), bilangan isu, bukti skrin
- Dapatan perincian setiap halaman: ringkasan AI, findings (`blocking`/`major`/`minor` + keyakinan),
  isyarat teknikal (fakta), pautan bukti skrin (`.qa_audit/screenshots/`)
- Status Docker & pembersihan (arahan dijalankan, `docker system df` sebelum/selepas)
- Metodologi & had semakan + langkah seterusnya untuk Tuan semak

## ⚙️ Flags & Tetapan

| Flag CLI | Fungsi |
| :--- | :--- |
| `--project <laluan\|nama>` | Folder/nama projek sasaran |
| `--max-pages N` | Had halaman (lalai 12; `0` = semua sehingga 60) |
| `--base-url <URL>` | URL asas khusus |
| `--compose-file <fail>` | Fail compose khusus |
| `--no-ai` | DOM/telemetri sahaja (tanpa AI visual) |
| `--keep-docker` | Jangan bersihkan Docker (debug) |
| `--wait-seconds N` | Had masa menunggu pelayan sedia |
| `--roles guest,free,paid` | Peranan untuk diaudit (lalai `guest`). `free` daftar akaun ujian baharu; `paid` naik taraf melalui pembayaran sandbox (ToyyibPay). Bukan read-only — akaun ujian sahaja diubah |

Tetapan `.env` dalam `Abu_Hanifah_QA` (lihat `.env.example`): `DEEPSEEK_API_KEY`, `DEEPSEEK_API_BASE`,
`DEEPSEEK_MODEL`, `QA_VISION_MODEL`, `QA_PROJECT`, `QA_MAX_PAGES`, `QA_BASE_URL`, `QA_COMPOSE_FILE`,
`QA_USE_AI`, `QA_KEEP_DOCKER`, `QA_WAIT_SECONDS`, `QA_EXCLUDE_SERVICES`.

## 💡 Nota

- Servis tunnel/webhook (`cloudflare-tunnel`, `ngrok`, `stripe`) dikecualikan automatik semasa QA.
- Halaman di belakang log masuk tidak diuji; skrip tidak log masuk.
- Dapatan AI ialah **disyaki**, bukan pengesahan muktamad — semak bukti skrin dahulu.
- Selepas pembaikan manual, jalankan semula Fasa 8 untuk audit baharu.
