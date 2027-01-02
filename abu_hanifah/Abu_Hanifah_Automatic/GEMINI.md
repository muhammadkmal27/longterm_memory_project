# ⚠️ ARAHAN WAJIB — BACA SEBELUM JALANKAN APA-APA KEMPEN THREADS

> **Fail ini dibaca automatik oleh Antigravity / Gemini CLI.**
> Ia wujud khusus untuk mengelakkan **dua scheduler berjalan serentak**.

---

## 🔴 PERATURAN UTAMA: JANGAN MULAKAN SCHEDULER TANPA SEMAK DAHULU

**Sebelum** menjalankan `main.py --start`, `--loop`, `MULA_KEMPEN_AI.bat`, atau apa-apa yang menghantar post berulang:

```powershell
Get-ScheduledTask -TaskName "AbuHanifahThreadsAI" -ErrorAction SilentlyContinue
```

| Keadaan task | Tindakan Antigravity |
| :--- | :--- |
| `State = Ready` atau `Running` | ⛔ **JANGAN mulakan scheduler lain.** Kempen sudah dikendalikan oleh task Windows. |
| `State = Disabled` | ✅ Boleh mula, tetapi maklumkan kepada pengguna dahulu. |
| Task tidak wujud | ✅ Boleh mula seperti biasa. |

---

## 🔵 PEMILIKAN JADUAL (SIAPA PUNYA APA)

| Komponen | Pemilik | Jangan diubah oleh |
| :--- | :--- | :--- |
| Windows Task **`AbuHanifahThreadsAI`** | **Copilot / DeepSeek** | Antigravity |
| Windows Task **`AbuHanifahThreadsLike`** (Kempen 2.0 Auto-Like, setiap 2 jam pada :50) | **Copilot / DeepSeek** | Antigravity |
| Windows Task **`AbuHanifahThreadsComment`** (Kempen 2.0 Auto-Komen, setiap 1 jam pada :25) | **Copilot / DeepSeek** | Antigravity |
| [`ai_copywriter.py`](ai_copywriter.py) | **Copilot / DeepSeek** | Antigravity |
| [`ai_campaign.py`](ai_campaign.py) | **Copilot / DeepSeek** | Antigravity |
| [`engagement_campaign.py`](engagement_campaign.py), [`engagement_filter.py`](engagement_filter.py), [`liker.py`](liker.py) | **Copilot / DeepSeek** | Antigravity |
| [`engagement_comment.py`](engagement_comment.py), [`commenter.py`](commenter.py) | **Copilot / DeepSeek** | Antigravity |
| [`MULA_KEMPEN_AI.bat`](MULA_KEMPEN_AI.bat), [`MULA_LIKE_AI.bat`](MULA_LIKE_AI.bat), [`MULA_KOMEN_AI.bat`](MULA_KOMEN_AI.bat) | **Copilot / DeepSeek** | Antigravity |
| [`main.py`](main.py), [`scheduler.py`](scheduler.py), [`poster.py`](poster.py) | Dikongsi | Kedua-dua |
| [`variasi_iklan.md`](variasi_iklan.md) | Dikongsi (pengguna) | — |

> **Nota Kempen 2.0 (Auto-Like):** task `AbuHanifahThreadsLike` berjalan setiap 2 jam pada minit :50
> (posting 1.0 pada :20) — ia **hanya Like**, tiada post/komen, dan menunggu `threads_profile` bebas
> jika posting sedang berjalan. **Hanya post utama (root) di-like** — calon jenis balasan (reply)
> dilangkau (`REPLY_SKIP_STATUS`) dan butang Like diskop kepada kad post calon sahaja.
> Untuk semak: `Get-ScheduledTaskInfo -TaskName "AbuHanifahThreadsLike"`.

> **Nota Kempen 2.0 (Auto-Komen):** task `AbuHanifahThreadsComment` berjalan setiap 1 jam pada minit :25.
> Ia mengomen copywriting tetap pada post yang telah di-like sahaja (maks 3 komen/pusingan,
> tiada had harian / sekatan waktu, jeda rawak 4-10 minit). **Gagal sementara** (rangkaian,
> "butang Post tidak dapat ditekan", "kotak komen tidak muncul") tidak menggagalkan post — dicuba
> semula setiap pusingan; **gagal kekal hanya bila post telah dipadam** (`POST_DELETED_STATUS`).
> Jangan jalankan `engagement_comment.py --live` serentak secara manual kerana task ini sudah aktif.
> Untuk semak: `python engagement_comment.py --status`.

> **Maksudnya:** task Windows + `ai_*` ialah kempen **AI jana ayat segar setiap jam** yang dipasang oleh Copilot DeepSeek. Antigravity tidak perlu dan tidak patut memasang versi kedua.

---

## 🟢 APA YANG ANTIGRAVITY BOLEH BUAT

1. **Pos sekali sahaja** — selamat:
   ```powershell
   python main.py --preview
   python main.py --post-now --variation 2
   python ai_campaign.py --variation 2
   ```

2. **Semak status** — selamat:
   ```powershell
   Get-ScheduledTaskInfo -TaskName "AbuHanifahThreadsAI"
   Get-Content bot_activity.log -Tail 10
   ```

3. **Hentikan kempen** jika pengguna minta:
   ```powershell
   Disable-ScheduledTask -TaskName "AbuHanifahThreadsAI"
   ```

4. **Ubah ayat / variasi** — selamat, tetapi jangan sentuh `ai_copywriter.py` tanpa kebenaran.

---

## 🔴 APA YANG ANTIGRAVITY **TIDAK** BOLEH BUAT

- ❌ Jalankan `python main.py --start` semasa task `AbuHanifahThreadsAI` aktif → **2 post setiap jam** → risiko akaun Threads disekat sebagai spam.
- ❌ Jalankan `python ai_campaign.py --loop` semasa task aktif → sama, post berganda.
- ❌ Jalankan `python engagement_campaign.py --live --loop` semasa task `AbuHanifahThreadsLike` aktif → like berganda.
- ❌ Jalankan `python engagement_comment.py --live` secara manual berulang kali semasa task `AbuHanifahThreadsComment` aktif → komen berganda / risiko spam.
- ❌ Ubah suai / padam `ai_copywriter.py` atau `ai_campaign.py` tanpa kebenaran pengguna.
- ❌ Daftarkan task Windows baharu bernama serupa.
- ❌ Menukar `POST_INTERVAL_MINUTES` dalam [`config.py`](config.py) tanpa kebenaran.

---

## 📋 PROTOKOL SEBELUM MEMULAKAN KEMPEN (WAJIB)

Jika pengguna berkata *"Abu Hanifah, mulakan kempen iklan Threads hari ini"*:

1. Jalankan semakan task di atas.
2. Jika task **aktif** → balas:
   > *"Tuan, kempen AI sudah berjalan melalui jadual Windows `AbuHanifahThreadsAI` (post seterusnya: [masa]). Saya tidak akan memulakan scheduler kedua untuk elak post berganda. Mahu saya papar post terakhir, atau hentikan jadual itu dahulu?"*
3. Jika task **tidak aktif** → baru tanya pengguna sama ada mahu guna mod AI atau mod template.
4. **Jangan sekali-kali** memulakan scheduler secara senyap.

---

## 🧭 NOTA PERBEZAAN MOD

| Mod | Arahan | Sumber ayat | Pemilik |
| :--- | :--- | :--- | :--- |
| Kempen AI | Task `AbuHanifahThreadsAI` | DeepSeek jana segar setiap jam | Copilot/DeepSeek |
| Template | `main.py --start` | 8 template tetap (berulang) | Dikongsi |

---

*Fail ini diselenggara oleh Copilot DeepSeek. Kemas kini jika pemilikan berubah.*
