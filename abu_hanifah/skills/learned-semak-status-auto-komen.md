# Skill Dipelajari: Semak Status Kempen Threads 2.0 (Auto-Komen)

- **Tarikh Direkod**: `2026-12-23T13:15:00+08:00`
- **Status**: DISAHKAN AKTIF
- **Pemicu**: "status auto komen", "status komen threads", "semak auto komen", "status kempen threads 2.0 komen"

## Tujuan
Memberi status ringkas Kempen Threads 2.0 Fasa 2 (auto-komen) — berapa post di-like yang sudah/belum dikomen.

## Langkah
1. Jalankan arahan ini:
   ```powershell
   cd "C:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_Automatic"
   python engagement_comment.py --status
   ```
2. Bacakan hasilnya kepada Tuan: post di-like, sudah dikomen, belum dikomen, komen hari ini, komen terakhir, larian terakhir dan jadual seterusnya.
3. Untuk senarai penuh setiap post (status KOMEN/BELUM): `python engagement_comment.py --history` (bukan baca fail log panjang).

## Nota Penting
- Auto-komen hanya berjalan pada post yang **telah di-like** oleh Fasa 1 (AI filter + Malaysia).
- Jika post yang di-like itu ialah komen/balasan dalam thread, bot mengomen pada **POST UTAMA (root)** thread itu (bukan pada komen tersebut).
- Kadar: maks 3 komen/pusingan, tiada had harian / sekatan waktu, jeda rawak 4–10 minit.
- **Gagal sementara TIDAK menggagalkan post** — ralat rangkaian (`ERR_CONNECTION_*`, `ERR_QUIC_PROTOCOL_ERROR`, `ERR_CONNECTION_TIMED_OUT`), "butang Post tidak dapat ditekan", "kotak komen tidak muncul", dll. akan dicuba semula pada pusingan seterusnya. Status `--status` akan tunjuk `Belum dikomen` + `(cuba semula): N post gagal sementara — akan dicuba lagi`.
- **Gagal kekal HANYA bila post telah dipadam** (`Gagal kekal (dipadam): N`) — bila post dipadam, Threads alih ke profil / "the page is gone"; post itu dilangkau selama-lamanya.
- Jika status kata "Belum dikomen" tinggi, ia akan diproses pada pusingan seterusnya (setiap 1 jam pada :25).
- Log ringkasan larian: `logs\comment_run.log`. Log komen: `comment_activity.log`. Sejarah: `comment_history.json`.
- Untuk status auto-like (Fasa 1): `python engagement_campaign.py --status`.
