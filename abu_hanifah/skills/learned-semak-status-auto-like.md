# Skill Dipelajari: Semak Status Kempen Threads 2.0 (Auto-Like)

- **Tarikh Direkod**: `2026-12-23T12:20:00+08:00`
- **Status**: DISAHKAN AKTIF
- **Pemicu**: "status auto like", "status kempen threads 2.0", "semak auto like", "status like threads"

## Tujuan
Memberi status ringkas Kempen Threads 2.0 (auto-like) tanpa perlu membaca fail log penuh yang panjang.

## Langkah
1. Jalankan arahan ini (ringkasan pendek & mudah dibaca):
   ```powershell
   cd "C:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_Automatic"
   python engagement_campaign.py --status
   ```
2. Bacakan hasilnya kepada Tuan: bilangan pusingan, post dinilai, jumlah like, like terakhir, larian terakhir dan jadual seterusnya.
3. Jika Tuan mahu sejarah lebih penuh: `python engagement_campaign.py --history` (bukan `Get-Content logs\engagement_run.log`!).

## Nota Penting (elak salah anggap "error")
- Baris `[MY TOLAK] @nama -> Based in: Indonesia/Turkey/...` ialah **penolakan biasa** oleh semakan Malaysia — BUKAN ralat.
- Baris `[SKIP]` ialah keputusan AI (iklan/promosi/bukan English) — BUKAN ralat. Termasuk `soft_promotion` (post yang menyebut produk/aplikasi sendiri, cth "apps saya berbayar") dan `engagement_bait` (soalan pendapat umum yang bukan tentang belajar English) — kedua-duanya sengaja ditolak oleh penapis.
- Baris `[SKIP] @nama — post balasan (reply) dalam thread orang lain — dilangkau` ialah **penapis reply** — BUKAN ralat. Auto-like hanya like **post utama (root)**; balasan (reply) dilangkau supaya tidak tersalah like post induk thread yang tak berkaitan.
- `[!] Ralat rangkaian DeepSeek: ... SSLError ...` kadang-kadang berlaku (gangguan sementara); sistem cuba semula secara automatik. Semak keputusan selepas baris itu — jika masih ada `(AI)` bermakna berjaya.
- Log ringkasan larian: `logs\engagement_run.log`. Log like: `engagement_activity.log`. Sejarah penuh: `engagement_history.json`.
