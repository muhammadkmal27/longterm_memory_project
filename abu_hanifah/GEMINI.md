# ⚠️ PERATURAN OPERASI — JADUAL KEMPEN THREADS (DUA EJEN)

> Fail ini terpakai kepada **semua** subfolder di bawah `abu_hanifah/`.
> Ia dibaca automatik oleh Antigravity / Gemini CLI.

---

## 1. Pemilik Jadual: Copilot DeepSeek

Jadual Windows **`AbuHanifahThreadsAI`** (bersama `ai_copywriter.py`, `ai_campaign.py`, `MULA_KEMPEN_AI.bat`) dalam `abu_hanifah/Abu_Hanifah_Automatic/` ialah **MILIK COPILOT DEEPSEEK**. Ia menjana ayat iklan Threads baharu setiap jam.

## 2. Larangan Mutlak

**SEBELUM** menjalankan apa-apa yang menghantar post Threads berulang:

```powershell
Get-ScheduledTask -TaskName "AbuHanifahThreadsAI" -ErrorAction SilentlyContinue
```

- Jika `State = Ready` atau `Running` → ⛔ **DILARANG** jalankan `main.py --start` atau `ai_campaign.py --loop`.
- Sebab: dua scheduler = **2 post setiap jam** = akaun Threads berisiko disekat sebagai spam.

## 3. Jika Pengguna Minta "Mulakan Kempen Threads"

1. Semak task di atas **dahulu**.
2. Jika sudah aktif, balas bahawa kempen AI sedang berjalan dan **jangan** mulakan scheduler kedua.
3. Jika tidak aktif, tanya pengguna: mod **AI** (ayat segar) atau mod **template** (8 ayat tetap).
4. Jangan sekali-kali memulakan scheduler secara senyap.

## 4. Rujukan Penuh

Arahan terperinci, jadual pemilikan, dan protokol lengkap:
👉 `abu_hanifah/Abu_Hanifah_Automatic/GEMINI.md`

Juga direkod dalam `abu_hanifah/relationship/user-preferences.md` (Protokol Pemilikan Scheduler Threads).

---

*Dikendalikan oleh Copilot DeepSeek. Kemas kini jika pemilikan berubah.*
