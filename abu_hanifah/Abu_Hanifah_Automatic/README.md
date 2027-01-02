# 🤖 Abu_Hanifah_Automatic: Enjin Pemasaran Automatik Threads

Sistem automasi hantaran promosi ke **Threads** khas untuk mempromosikan **BijakEnglish** (`http://bijakenglish.imat.my/`) setiap 1 jam secara berterusan tanpa perlu buat manual.

---

> ## ⚠️ NOTIS PEMILIKAN JADUAL — BACA DULU
>
> Folder ini dikongsi oleh **dua ejen AI**: **Antigravity** dan **Copilot DeepSeek**.
>
> **Jadual Windows `AbuHanifahThreadsAI` + fail `ai_copywriter.py` / `ai_campaign.py` / `MULA_KEMPEN_AI.bat` adalah MILIK COPILOT DEEPSEEK.**
>
> Jika anda Antigravity yang membaca fail ini:
> - **JANGAN** jalankan `main.py --start` atau `ai_campaign.py --loop` semasa task itu aktif.
> - **SEMAK** dahulu: `Get-ScheduledTask -TaskName "AbuHanifahThreadsAI"`
> - Arahan penuh: 👉 **[`GEMINI.md`](GEMINI.md)**
>
> Kegagalan berbuat demikian akan menghasilkan **2 post setiap jam** dan boleh menyebabkan akaun Threads disekat sebagai spam.

---

## 📊 Ringkasan 3 Kempen Threads (1.0 vs 2.0 Auto-Like vs 2.0 Auto-Komen)

| Aspek | **1.0 — Auto-Post AI** | **2.0 Fasa 1 — Auto-Like (Filter AI)** | **2.0 Fasa 2 — Auto-Komen** |
| :--- | :--- | :--- | :--- |
| **Tujuan** | Hantar post iklan promosi BijakEnglish setiap jam | Cari & like post orang yang betul-betul berminat belajar English | Komen copywriting promosi pada setiap post yang telah di-like |
| **Apa yang dibuat di Threads** | Cipta post baharu (teks + imej) di akaun sendiri | Cari post melalui 12 query BM, like post yang lulus | Buka permalink post di-like, balas (Reply) dengan copywriting |
| **Sumber kandungan** | DeepSeek jana ayat baharu setiap jam (3 variasi `variasi_iklan.md` + `templates_v*.py`) | Tiada kandungan dijana — hanya **penilaian** post orang lain | **Satu copywriting tetap** dalam `config.COMMENT_TEXT` (tiada AI) |
| **Guna AI?** | ✅ Ya — DeepSeek jana ayat segar setiap pusingan | ✅ Ya — DeepSeek nilai LIKE/SKIP (batch JSON) + fallback heuristik | ❌ Tidak — teks sama untuk semua post |
| **Sasaran / penapis** | Tiada (post iklan ke akaun sendiri) | Individu **Malaysia** (`Based in: Malaysia` / teks BM Malaysia) yang bertanya tentang kelas English / cara praktis English / cara ajar anak English; **tolak** iklan guru/tuisyen, kandungan Indonesia, engagement bait | Hanya post yang **sudah lulus** Fasa 1 (di-like) — belum dikomen; gagal sementara dicuba semula, hanya post **dipadam** dilangkau kekal |
| **Mod lalai** | Automatik (tiada flag perlu) | `--dry-run` (lalai) — perlu `--live` untuk like sebenar | `--dry-run` (lalai) — perlu `--live` untuk komen sebenar |
| **Had kadar** | 1 post setiap jam (+ jitter ±5 minit) | **Tanpa had like** setiap pusingan (laluan berjadual), jeda **18–40 saat** antara like, semua 12 query dijalankan | **3 komen/pusingan** (tanpa had harian, tiada sekatan waktu), jeda rawak **4–10 minit**, gagal sementara dicuba semula tanpa henti (gagal kekal hanya jika post dipadam), elak komen berganda |
| **Saringan tarikh** | — | Carian **Recent** (hanya post **hari ini**, diutamakan) + carian **Top** | — |
| **Kekerapan / Task** | Setiap 1 jam pada **:20** — `AbuHanifahThreadsAI` | Setiap 2 jam pada **:50** — `AbuHanifahThreadsLike` | Setiap 1 jam pada **:25** — `AbuHanifahThreadsComment` |
| **Pelancar** | `MULA_KEMPEN_AI.bat` → `ai_campaign.py --variation 3` | `MULA_LIKE_AI.bat` → `engagement_campaign.py --live --max-likes 0 --queries-per-run 999` | `MULA_KOMEN_AI.bat` → `engagement_comment.py --live --max-comments 3` |
| **Modul utama** | `ai_campaign.py`, `ai_copywriter.py`, `generator.py`, `browser.py` | `engagement_campaign.py`, `engagement_filter.py`, `liker.py` | `engagement_comment.py`, `commenter.py` |
| **Data / sejarah** | `posts_history.json` | `engagement_history.json` (`seen` + `likes`) | `comment_history.json` (`comments` + `attempts`) |
| **Log** | `bot_activity.log`, `logs\campaign_run.log` | `engagement_activity.log`, `logs\engagement_run.log` | `comment_activity.log`, `logs\comment_run.log` |
| **Profil Chrome** | `threads_profile/` (headless) | `threads_profile/` (menunggu jika posting sedang jalan) | `threads_profile/` (menunggu jika posting/like sedang jalan) |
| **Semak status** | `Get-ScheduledTaskInfo -TaskName "AbuHanifahThreadsAI"` | `python engagement_campaign.py --status` / `--history` | `python engagement_comment.py --status` / `--history` |
| **Ujian unit** | `test_ai_copywriter.py`, `test_generator.py` | `test_engagement_filter.py` | `test_engagement_comment.py` |

> **Aliran penuh:** **1.0** promosi iklan sendiri setiap jam · **2.0 Fasa 1** (penapis AI) pilih & like post orang Malaysia yang berminat → **2.0 Fasa 2** (tanpa AI) komen copywriting pada post yang telah di-like.
> Ketiga-tiga task berkongsi satu profil `threads_profile/` — jadual diofsetkan (:20 post, :25 komen, :50 like) dan setiap task menunggu profil bebas jika berlaku pertindihan.

---

## ⚡ Ciri-Ciri Utama

1. **Variasi Ayat Pintar (Dynamic Copywriting)**:
   - Berasaskan formula ayat pemenang (*winning copy*) yang telah terbukti menghasilkan jualan.
   - Mengubah cangkuk (*hook*) dan susunan ayat pada setiap jam agar Meta tidak mengesan hantaran sebagai robot/spam berulang.
   - Sentiasa menyertakan poin teras: **teori hafal ayat demi ayat**, **video 2 subtitle (Melayu/English)**, **harga RM50 setahun**, dan link laman web.
2. **Sesi Log Masuk Kekal (*Persistent Context*)**:
   - Anda hanya perlu log masuk sekali sahaja. Kuki dan sesi Threads disimpan selamat di dalam folder tempatan `threads_profile/`.
3. **Penjadual 1 Jam dengan Jitter Semula Jadi**:
   - Memuat naik post secara automatik setiap 1 jam (bersama variasi rawak +/- 5 minit) agar menyerupai tingkah laku manusia sebenar.

---

## 🚀 Panduan Penggunaan (4 Langkah Mudah)

Buka terminal **PowerShell** dan masuk ke folder ini:
```powershell
cd "c:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_Automatic"
```

### Langkah 1: Log Masuk Threads (Sekali Sahaja)
Jalankan arahan ini:
```powershell
python main.py --login
```
- Tetingkap Google Chrome akan terbuka ke laman Threads.
- Sila log masuk ke akaun Threads / Instagram anda seperti biasa.
- Selepas selesai log masuk dan berada di halaman Feed Threads, kembali ke terminal dan tekan **[ENTER]**.
- Sesi anda telah disimpan selamat!

---

### Langkah 2: Uji & Lihat Contoh Ayat yang Dijana
Jika anda ingin melihat contoh variasi ayat yang akan diposkan:
```powershell
python main.py --preview
```

---

### Langkah 3: Uji Hantar 1 Post Serta-Merta (Ujian Pertama)
Untuk menguji sama ada bot berjaya membuka Threads dan menekan butang hantar:
```powershell
python main.py --post-now
```

---

### Langkah 4: Jalankan Automasi Setiap 1 Jam Berterusan
Bila anda sudah bersedia untuk membiarkan bot bekerja secara automatik setiap 1 jam:
```powershell
python main.py --start
```
- Bot akan menghantar 1 post sekarang, kemudian menunggu 1 jam sebelum menghantar variasi post baharu.
- Tekan **[Ctrl + C]** di terminal pada bila-bila masa jika ingin memberhentikan bot.

---

## ✨ Mod Baharu: Kempen AI (Ayat Baharu Setiap Jam)

Variasi 1 & 2 masing-masing ada **8 pecahan template** — selepas 8 jam ayat akan berulang. Mod AI menyelesaikan masalah ini bagi **Variasi 2**: **DeepSeek menjana bahagian core iklan segar setiap jam** dengan sudut berbeza, sambil mengekalkan hook dan penutup rasmi.

### Variasi Yang Tersedia

| Variasi | Tema | Lampiran Imej | Sumber Ayat |
| :--- | :--- | :--- | :--- |
| **1** | Formula Menang Asal (hafal ayat demi ayat) | Tiada | 8 template tetap |
| **2** | Ceramah Mufti Menk + Subtitle Interaktif | `variasi2a.png`, `variasi2b.png` | **AI jana core** (hook kekal) atau 8 template |
| **3** | Teks Asal Akhi (hafal ayat + Seksyen Mufti Menk) | Tiada | **Hanya hook dijana AI** (badan ayat asal kekal 100%) |

> **Penting:** Variasi 2 dan 3 menggunakan AI supaya Threads tidak mengesan hantaran berulang sebagai spam.
> - **Variasi 2:** hook kekal, isi/core dijana AI.
> - **Variasi 3:** **seluruh teks asal dikekalkan 100%**, hanya **hook (ayat pembuka)** dijana semula setiap jam.
> - **Variasi 1:** kekal guna 8 template tetap.

```powershell
python main.py --post-now --variation 3     # pos sekali guna Variasi 3 (hook AI)
python ai_campaign.py --variation 3         # pusingan AI Variasi 3
```

### Kenapa guna mod AI?

| | Template (`--start`) | Kempen AI |
| :--- | :--- | :--- |
| Sumber ayat | 8 template tetap | Dijana DeepSeek setiap jam |
| Selepas 8 jam | Berulang | Sentiasa baharu |
| Sudut iklan | Tetap | 8 sudut rasmi Variasi 2 |
| Perlukan AI hidup | Tidak | Tidak — proses sendiri |
| Tahan restart PC | Tidak | **Ya** (Windows Task Scheduler) |
| Fallback jika AI gagal | — | Template sedia ada |

### Cara menjalankan

**Uji tanpa pos (selamat):**
```powershell
python ai_campaign.py --dry-run --variation 2
```

**Pos satu kali:**
```powershell
python ai_campaign.py --variation 2
```

**Mod berterusan (terminal mesti terbuka):**
```powershell
python ai_campaign.py --loop --variation 2
```

**Klik dua kali:** `MULA_KEMPEN_AI.bat`

### Berjalan di belakang tabir (tidak kacau skrin)

Secara lalai Chrome berjalan **headless** — tiada tetingkap muncul langsung. Ini dikawal oleh `HEADLESS_MODE = True` dalam [`config.py`](config.py).

| Keperluan | Cara |
| :--- | :--- |
| Chrome tak muncul (lalai) | Tiada apa-apa perlu dibuat |
| Paksa papar Chrome untuk debugging | `python ai_campaign.py --show-browser` |
| Tetingkap konsol pun tak muncul | Task Scheduler guna `run_hidden.vbs` |

`run_hidden.vbs` menjalankan `MULA_KEMPEN_AI.bat` dengan tetingkap **tersembunyi sepenuhnya** (`sh.Run(..., 0, True)`), jadi tiada konsol berkelip setiap jam. Output pergi ke `logs/campaign_run.log`.

### Jadual tahan restart (Windows Task Scheduler)

Task **`AbuHanifahThreadsAI`** berjalan setiap jam, bebas daripada sebarang sesi AI:

```powershell
# Lihat status
Get-ScheduledTask -TaskName "AbuHanifahThreadsAI"
Get-ScheduledTaskInfo -TaskName "AbuHanifahThreadsAI"

# Jalankan sekali sekarang untuk ujian
Start-ScheduledTask -TaskName "AbuHanifahThreadsAI"

# Hentikan kempen sepenuhnya
Disable-ScheduledTask -TaskName "AbuHanifahThreadsAI"
# atau buang terus
Unregister-ScheduledTask -TaskName "AbuHanifahThreadsAI"
```

### Format Variasi Dikekalkan

Ayat AI **tidak** bebas sepenuhnya — ia mengikut acuan rasmi setiap variasi:

| Bahagian | Sumber | Boleh berubah? |
| :--- | :--- | :--- |
| **Hook** (ayat pertama) | AI (V3) / teks asal (V2) | ✅ V3 berubah setiap jam · ❌ V2 kekal |
| **Badan ayat** | Teks asal pengguna (V3) / AI (V2) | ❌ V3 kekal 100% · ✅ V2 berubah |
| **Penutup + pautan** | Teks asal (V3) / `CLOSING_CALLS` (V2) | ❌ V3 kekal · ✅ V2 4 variasi |
| **Gambar** | `variasi2a.png`, `variasi2b.png` (V2 sahaja) | ❌ Sentiasa 2 keping |

Hook yang dijana (V3) mesti berbeza daripada 5 hook terakhir. Contoh:

| Jam | Hook dijana AI |
| :--- | :--- |
| 1 | *"Rasa macam belajar English cara biasa tak jadi? Cuba cara lain pulak."* |
| 2 | *"Pernah tak rasa macam belajar English tapi tak tahu nak mula dari mana?"* |
| 3 | *"English korang masih lagi tersangkut ke? Cuba cerita sikit."* |

> **Hook wajib sebut "English"** (atau "Inggeris"). Tanpa perkataan itu, pembaca tidak
> faham iklan itu tentang apa. Contoh yang **ditolak**: *"Hafal perkataan banyak tapi
> masih tergagap nak cakap?"* — tiada konteks. Contoh yang **diterima**: *"Hafal banyak
> perkataan English tapi masih tak lancar?"* Jika AI gagal 3 kali, hook asal
> *"Nak Improve English skill korang??"* digunakan.

Badan ayat Variasi 3 **kekal sama sepenuhnya** — hanya hook berubah, jadi Threads melihat
hantaran sebagai kandungan baharu, bukan spam berulang.

Jika DeepSeek gagal, hook asal *"Nak Improve English skill korang??"* digunakan sebagai fallback.

### Bagaimana keselamatan dijamin

Setiap ayat AI disemak **sebelum** dipos (dalam [`ai_copywriter.py`](ai_copywriter.py)):

- **Mesti bermula** dengan hook kekal (V2) **atau** mengandungi badan ayat asal 100% (V3)
- Mesti ada pautan `bijakenglish.imat.my` (tiada pautan luar)
- Mesti sebut harga `RM50`
- Mesti ada tema variasi (contoh V3: `subtitle` / `ayat demi ayat` / `Mufti Menk` / `perbualan harian`)
- **Hook V3 mesti mengandungi "English" atau "Inggeris"** (konteks jelas untuk pembaca)
- Jumlah keseluruhan **≤ 480 aksara** (had Threads 500)
- Tiada Markdown, tiada emoji, tiada tajuk
- Tiada kosa kata Indonesia (`bisa`, `enggak`, `gimana`, dll.)
- Hook V3 **tidak boleh sama** dengan 5 hook terakhir

Jika gagal selepas 3 cubaan → **fallback automatik** ke template sedia ada supaya kempen tidak terhenti. Jika DeepSeek gagal juga → pusingan dilangkau, log direkod, dan cubaan seterusnya dibuat pada jam berikutnya.

> ⚠️ **PENTING — Satu scheduler sahaja pada satu masa.**
> Jangan jalankan `main.py --start` **dan** task `AbuHanifahThreadsAI` serentak. Itu akan menghasilkan 2 post setiap jam dan boleh dianggap spam oleh Threads.

---

## 💬 Arahan Siap Guna (Template Prompt Harian Akhi Bersama Abu Hanifah)

Akhi boleh mengawal automasi ini terus di dalam ruangan sembang Antigravity **atau** DeepSeek Copilot tanpa perlu buka terminal setiap kali:

### 1. Arahan Memulakan Kempen (Setiap Pagi)
> **"Abu Hanifah, mulakan kempen iklan Threads hari ini guna Variasi 2 (setiap 1 jam)."**

- **Dengan AI:** jalankan kempen AI yang menjana ayat baharu setiap jam melalui `ai_campaign.py` + Windows Task Scheduler.
- **Tanpa AI:** jalankan `python main.py --start` menggunakan 8 template sedia ada.
- Rujukan variasi imej diambil daripada [`variasi_iklan.md`](variasi_iklan.md).
- Teks pos dipaparkan di ruangan chat untuk semakan akhi.

### 2. Rujukan Variasi Iklan
Akhi boleh menambah atau mengemas kini variasi iklan pada bila-bila masa di:
👉 [`variasi_iklan.md`](variasi_iklan.md)

### 2. Arahan Menyesuaikan Gaya Ayat (Bila-Bila Masa)
Jika akhi mahu mengubah gaya ayat promosi pada bila-bila masa:
> **"Abu Hanifah, pos seterusnya fokus pada golongan pekerja pejabat / santai / mak ayah."**

### 3. Arahan Berhenti / Rehat (Waktu Malam)
Bila tiba waktu malam atau ingin berehat:
> **"Abu Hanifah, rehat untuk hari ini."** *(atau tutup sahaja Antigravity)*.

---

## 🛠️ Pilihan Tambahan (Flags Terminal)

| Arahan | Fungsi |
| :--- | :--- |
| `python main.py --login` | Buka pelayar untuk log masuk akaun Threads kali pertama |
| `python main.py --preview` | Papar 3 contoh variasi ayat promosi tanpa memuat naik |
| `python main.py --post-now` | Jana dan pos 1 kandungan serta-merta |
| `python main.py --start` | Mulakan jadual automatik setiap 1 jam (template) |
| `python ai_campaign.py --variation 2` | Pos 1 kali dengan ayat dijana DeepSeek |
| `python ai_campaign.py --variation 3` | Pos 1 kali guna teks tetap Variasi 3 |
| `python ai_campaign.py --dry-run` | Jana ayat AI sahaja, tanpa pos |
| `python ai_campaign.py --loop` | Kempen AI berterusan dalam terminal |
| `--show-browser` | Paksa paparkan Chrome (untuk debugging) |
| `--no-fallback` | Jangan guna template jika AI gagal |
| `--headless` | Jalankan pelayar di latar belakang (lalai) |
| `--dry-run` | Uji simulasi tanpa menekan butang hantar di Threads sebenar |

---

## 🆕 Kempen Threads 2.0 — Fasa 1: Auto-Like Berpandukan AI

Fasa 1 (dah siap): **cari post Threads, nilai dengan AI, dan like post yang betul sahaja** —
individu Malaysia yang bertanya tentang kelas English / cara praktis English.
Fasa 2 (dah siap — lihat bahagian seterusnya): **auto-komen copywriting tetap pada setiap post yang telah di-like**.

### Idea & aliran

```
Carian Threads untuk setiap query (Playwright headless, profil threads_profile yang sama)
  ├─ carian "Recent" (filter=recent) → hanya post bertarikh HARI INI (diutamakan dahulu)
  └─ carian lalai (Top) → post relevan lain (seperti sebelum ini)
  → kumpul post baharu (buang pendua & yang pernah dinilai)
  → DeepSeek nilai setiap post: LIKE atau SKIP
  → semakan "Based in: Malaysia" (menu More → About this profile)
  → LIKE hanya post lulus (tanpa had dalam laluan berjadual + jeda 18-40s)
  → semua keputusan direkod ke engagement_history.json (termasuk post_date)
```

**Kriteria LIKE (yang AI diajar melalui contoh):**
- Individu biasa yang **mencari kelas / cikgu / tempat belajar English** (termasuk kelas dewasa, online)
- **Bertanya macam mana nak praktis / improve / fasih English**
- Meminta cadangan atau pengalaman orang lain tentang belajar English
- **Ibu bapa / penjaga bertanya cara ajar, bantu, atau biasakan anak dengan English**
  (contoh: *"macam mana nak ajar anak membaca bahasa english"*, minta tips/pengalaman ibu bapa lain)

> **SYARAT WAJIB — topik mesti tentang BAHASA INGGERIS.** Post yang hanya bertanya tentang
> pembelajaran umum kanak-kanak (ABC, nombor, menulis, membaca, alphabet, *apps belajar anak*,
> tuisyen umum) tanpa kaitan dengan bahasa Inggeris → **SKIP**. Soalan pendapat/perbincangan umum
> (*"korang rasa..."*, *"curious nak tahu opinion parents lain"*) juga SKIP (engagement bait).

**Kriteria SKIP (ditolak):**
- Iklan / promosi: guru/pusat tuisyen buka slot pendaftaran, "DM/comment", "saya ajar", harga, diskaun
- **Promosi tersembunyi ("soft promo")**: menyebut produk/aplikasi/kelas/website SENDIRI walaupun
  bertanya (contoh: *"apps saya berbayar sebab sentiasa up-to-date"*, *"kelas saya"*, *"produk kami"*).
  Selain arahan dalam prompt AI, ada pagar deterministik `looks_like_soft_promo()` dalam
  `engagement_filter.py` — walaupun AI kata LIKE, post sebegini dipaksa SKIP (`soft_promotion`).
- Bukan tentang belajar English (contoh: kelas Mandarin, matematik, jualan produk, cari kerja)
- Soalan pendapat umum / engagement bait yang bukan bertanya tentang belajar English
- Berbahasa Indonesia / jelas bukan pengguna Malaysia ("les privat", "bimbel", "mau nawarin", Bandung, dll.)
- Engagement bait, giveaway, spam

**Semakan Malaysia:** setiap calon lulus AI disemak profilnya (`More → About this profile → Based in`).
Hanya `Based in: Malaysia` diluluskan. Jika profil tiada tetapan lokasi (`Not shared` / kosong),
kandungan berbahasa Melayu Malaysia digunakan sebagai ganti; jika tiada juga → SKIP.
Negara lain (cth `Based in: Georgia`, `Indonesia`) → SKIP.

**Hanya post utama (root) sahaja — balasan (reply) dilangkau:** halaman permalink sesuatu balasan
(reply) memaparkan post induk (root) di atas sekali, jadi butang Like pertama di halaman itu milik
post induk. Untuk elak tersalah like post induk thread orang lain (contoh thread tentang sekolah /
kursus yang tiada kaitan dengan English), sistem:
1. Membaca JSON thread (`resolve_root_post`) — jika post calon ialah **balasan (reply)**, ia
   **dilangkau** (`skip (post balasan/reply, bukan post utama)`); tiada like, tiada komen.
2. Mengehadkan butang Like kepada **kad post calon sahaja** (`data-abu-target-like`, ikut pautan
   `/post/<id>`), bukan butang Like pertama di halaman — jadi like sentiasa kena post yang betul.

**Scan berterusan?** Tidak — lebih selamat & menjimatkan: setiap pusingan carian menggunakan query
BM (*nak cari kelas english, kelas english dewasa, macam mana nak praktis english, nak improve
english, belajar english sendiri, nak fasih english, cari kelas english, praktis speaking english,
nak belajar english, kelas english online, cara ajar anak english, anak belajar english*), buang post
yang pernah dinilai (tiada like berulang), dan like setiap post yang lulus dengan jeda manusia sebenar
(18–40 saat). Boleh dijadualkan atau jalankan secara manual.

Laluan berjadual (`MULA_LIKE_AI.bat`) kini menggunakan `--max-likes 0 --queries-per-run 999`:
**tanpa had like** setiap pusingan dan **semua query** dijalankan, jadi ia like sebanyak mungkin
post yang lulus AI + semakan Malaysia dalam satu pusingan. Kekalkan jeda 18–40 saat supaya kelihatan
seperti manusia; `seen` dalam `engagement_history.json` menghalang like berulang pada post sama.

**Post bertarikh hari ini:** setiap query menjalankan **dua carian** — `filter=recent` (Threads "Recent")
dan carian lalai (Top). Daripada carian Recent, hanya post yang **tarikhnya hari ini** (waktu tempatan,
dibaca dari `<time datetime>` pada kad post) diambil, dan post ini diletakkan **paling awal** dalam
senarai calon supaya dilike dahulu. Post Top (contoh bertarikh Julai) tetap disertakan seperti biasa.
Dalam log, post hari ini ditanda `[HARI INI]`; bilangan setiap query dipaparkan sebagai
`N hasil (M hari ini), K baharu`. Tetapan: `LIKE_INCLUDE_RECENT = True` dan
`LIKE_RECENT_PER_QUERY = 15` dalam [`config.py`](config.py).

> ⚠️ **Mod lalai ialah DRY-RUN** — tiada Like ditekan. Mesti tambah `--live` untuk like sebenar.

### Cara guna

```powershell
cd "C:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_Automatic"

# 1) Ujian (tiada like ditekan — hanya lapor cadangan AI + semakan Malaysia)
python engagement_campaign.py --dry-run

# 2) Ujian satu query tertentu
python engagement_campaign.py --dry-run --query "nak cari kelas english"

# 3) LIKE sebenar (maks 2 setiap pusingan)
python engagement_campaign.py --live --max-likes 2

# 3b) LIKE sebanyak mungkin (tanpa had like, semua query)
python engagement_campaign.py --live --max-likes 0 --queries-per-run 999

# 4) Lihat sejarah like & keputusan
python engagement_campaign.py --history

# 4b) Status ringkas (untuk bot suara / semakan pantas)
python engagement_campaign.py --status

# 5) Berjalan berterusan setiap 90 minit (tutup terminal untuk berhenti)
python engagement_campaign.py --live --loop --interval-minutes 90

# Atau klik dua kali: MULA_LIKE_AI.bat (--live --max-likes 0 --queries-per-run 999, log ke logs\engagement_run.log)
```

| Flag | Fungsi |
| :--- | :--- |
| `--dry-run` | Nilai & lapor sahaja (lalai) — tiada like |
| `--live` | Tekan Like sebenar pada post lulus |
| `--max-likes N` | Had like setiap pusingan (lalai 3; **0 = tanpa had**) |
| `--query "..."` | Query carian khusus (boleh ulang) |
| `--queries-per-run N` | Bilangan query berputar setiap pusingan (lalai 2) |
| `--show-browser` | Papar Chrome untuk debugging |
| `--no-malaysia-check` | Matikan semakan Based in (tidak disyorkan) |
| `--loop --interval-minutes N` | Berjalan berulang setiap N minit |
| `--history` | Ringkasan sejarah like & keputusan |
| `--status` | Ringkasan pendek: jumlah like, larian terakhir, jadual seterusnya (guna ini untuk bot suara) |

### Modul

| Fail | Fungsi |
| :--- | :--- |
| [`engagement_filter.py`](engagement_filter.py) | Prompt AI + panggilan DeepSeek (batch JSON), fallback heuristik (corak iklan & carian BM) |
| [`liker.py`](liker.py) | Playwright: `collect_posts`, `check_profile_based_in`, `open_post_and_like`, tunggu profil bebas |
| [`engagement_campaign.py`](engagement_campaign.py) | Runner: query berputar, AI, semakan Malaysia, like, sejarah |
| [`test_engagement_filter.py`](test_engagement_filter.py) | Ujian unit (heuristik contoh sebenar, AI JSON, fallback, dry-run/live, skip bukan-Malaysia, mod tanpa had) |
| `MULA_LIKE_AI.bat` | Pelancar satu klik (`--live --max-likes 0 --queries-per-run 999`) |

**Nota keselamatan:** profil Chrome `threads_profile` dikongsi dengan kempen posting 1.0. Jika
`ai_campaign.py` sedang berjalan, auto-like akan **menunggu** sehingga profil bebas (elak konflik).
Data runtime (`engagement_history.json`, `engagement_activity.log`, `logs/`) di-`.gitignore`.

### ⏰ Jadual Automatik (Windows Task Scheduler)

| Task | Trigger | Komponen |
| :--- | :--- | :--- |
| `AbuHanifahThreadsAI` | Setiap 1 jam pada :20 | Posting iklan 1.0 (`MULA_KEMPEN_AI.bat`) |
| `AbuHanifahThreadsLike` | **Setiap 2 jam pada :50** + `StartWhenAvailable` | Auto-Like 2.0 (`wscript.exe run_hidden.vbs MULA_LIKE_AI.bat` → `--live --max-likes 0 --queries-per-run 999`) |
| `AbuHanifahThreadsComment` | **Setiap 1 jam pada :25** + `StartWhenAvailable` | Auto-Komen 2.0 (`wscript.exe run_hidden.vbs MULA_KOMEN_AI.bat` → `--live --max-comments 3`) |

- Didaftarkan pada 22–23 Dis 2026; `run_hidden.vbs` menerima argumen nama `.bat` (`run_hidden.vbs MULA_KOMEN_AI.bat`).
- Ofset :50 (like) dan :25 (komen) dipilih supaya tidak bertembung dengan posting 1.0 pada :20.
  Auto-komen biasanya siap dalam ~20 minit (3 komen + jeda rawak 4–10 minit), jadi selesai sebelum like pada :50.
- Semak / kawal:

```powershell
Get-ScheduledTaskInfo -TaskName "AbuHanifahThreadsLike"
Start-ScheduledTask -TaskName "AbuHanifahThreadsLike"      # jalankan sekarang
Disable-ScheduledTask -TaskName "AbuHanifahThreadsLike"    # hentikan sementara

Get-ScheduledTaskInfo -TaskName "AbuHanifahThreadsComment"
Start-ScheduledTask -TaskName "AbuHanifahThreadsComment"   # jalankan sekarang
Disable-ScheduledTask -TaskName "AbuHanifahThreadsComment" # hentikan sementara
```

Log: `logs\engagement_run.log` (like), `logs\comment_run.log` (komen); ringkasan:
`python engagement_campaign.py --history` dan `python engagement_comment.py --history`.

---

## 🆕 Kempen Threads 2.0 — Fasa 2: Auto-Komen (Copywriting Tetap)

Fasa 2: **komen copywriting promosi pada setiap post yang telah di-like oleh Fasa 1** — TIADA AI
digunakan untuk komen (teks tetap sama untuk semua post). AI hanya digunakan di Fasa 1 sebagai
penapis (memilih post yang relevan).

### Aliran & anti-spam

Setiap pusingan (`engagement_comment.py`, berjadual setiap 1 jam pada :25):

```
Baca senarai post yang telah di-LIKE (engagement_history.json)
  → tapis yang belum dikomen (comment_history.json) — gagal sementara dicuba semula;
    hanya post yang telah DIPADAM dilangkau kekal
  → had 3 komen setiap pusingan (tiada had harian, tiada sekatan waktu)
  → jeda RAWAK 4–10 minit antara komen
  → buka permalink post yang di-like → tentukan POST UTAMA (root) thread
      • jika post yang di-like itu sendiri ialah komen/reply → naik ke post teratas
      • jika ia sudah post utama → kekal
  → buka halaman post utama → cari kad post TARGET → klik Reply → taip copywriting
    (perlahan 25ms/aksara) → tekan Post
  → semak jika akaun sendiri sudah komen (elak komen berganda)
  → rekod ke comment_history.json; log ke comment_activity.log
```

**Gagal sementara vs gagal kekal (post dipadam):**
- **Gagal sementara** — ralat rangkaian (`net::ERR_CONNECTION_ABORTED`, `ERR_QUIC_PROTOCOL_ERROR`,
  `ERR_CONNECTION_TIMED_OUT`), *"butang Post tidak dapat ditekan"*, *"kotak komen tidak muncul"*,
  *"butang Reply tidak dijumpai"*, dsb. — **TIDAK** menggagalkan post. Ia kekal dalam senarai
  `Belum dikomen` dan **dicuba semula** pada pusingan seterusnya sehingga berjaya.
  `comment_history.json → attempts[url]` merekod `count` + `status` + `permanent: false`.
- **Gagal kekal (satu-satunya)** — post telah **dipadam / tidak wujud**. Bila post dipadam,
  Threads mengalih halaman ke profil atau memaparkan *"the page is gone"*; `commenter._post_page_gone()`
  mengesannya (`POST_DELETED_STATUS`) dan menanda `attempts[url].permanent = true`. Hanya post ini
  dilangkau selama-lamanya.
- Dalam senarai menunggu, post yang belum pernah dicuba didahulukan; post yang kerap gagal
  diletakkan ke belakang supaya tidak menghalang post baharu.

**Komen sentiasa pada POST UTAMA (root) thread — bukan pada komen orang lain.**
Banyak post yang di-like oleh Fasa 1 sebenarnya ialah **komen/balasan (reply)** dalam sesuatu thread
(contoh: `@hidayahahmad._` membalas komen `@puteri_ismail`, `@_nurf4` membalas post `@ainahafizahmf`).
Untuk elak komen kita tersangkut pada komen orang lain, bot membaca JSON halaman Threads
(`parse_thread_posts` / `resolve_root_post` dalam [`commenter.py`](commenter.py)) dan menaiki
rantaian `reply_to_post_id` sehingga post teratas (root) thread itu, kemudian mengomen **pada post
utama tersebut**. Jika rantaian tidak dapat ditentukan, bot kekal mengomen pada post yang di-like.

**Nota teknikal post jenis thread (Reply to @...):** pada halaman post yang membalas post lain, kad
post induk dipaparkan di atas. Butang Reply yang diklik mesti milik **kad post target** (dicari
melalui pautan `/post/<id>`), bukan butang Reply pertama di halaman — jika tidak, Threads membuka
composer inline untuk post induk dan komen gagal dihantar.

**Kenapa ia tidak dianggap spam:**
- Hanya komen pada post yang **sudah lulus penapis AI + semakan Malaysia + di-like** (sangat relevan).
- **Jeda rawak 4–10 minit** antara komen (bukan selang tetap seperti bot).
- **Had 3 komen setiap pusingan** (laluan berjadual); tiada had harian / sekatan waktu kerana
  komputer ditutup pada malam.
- Taip perlahan seperti manusia, dan komen berlaku **lewat** (pusingan berjadual berasingan),
  bukan serta-merta selepas like.
- **Elak komen berganda**: `comment_history.json` + semakan kad komen di halaman post.
- ⚠️ **Nasihat:** teks sama + pautan sama berulang kali adalah isyarat spam paling kuat di Threads.
  Jika komen mula disembunyikan/dihadkan, cadangan: tambah 2–3 variasi kecil copywriting (ayat
  pembuka berbeza) atau tetapkan `COMMENT_DAILY_MAX` kepada nilai > 0. (Buat masa ini satu copywriting seperti diminta.)

### Copywriting komen (dalam `config.COMMENT_TEXT`)

```
Try belajar pakai website saya... konsep saya buat adalah kena hafal ayat demi ayat... Mmg teori hafal ayat demi ayat ni lebih berkesan berbanding kita hafal word by word..... Ada juga seksyen video dan special 2 subtitle melayu dan english khas utk tambah vocarbulary... Harga murah2 jer RM50 setahun...

Jemput singgah website:

bijakenglish.imat.my
```

### Cara guna

```powershell
cd "C:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_Automatic"

# 1) Ujian (tiada komen dihantar — hanya semak post & butang Reply)
python engagement_comment.py --dry-run

# 2) Komen sebenar (maks 3 post setiap pusingan, jeda rawak 4-10 minit)
python engagement_comment.py --live --max-comments 3

# 3) Komen satu post sahaja (untuk ujian pantas)
python engagement_comment.py --live --max-comments 1

# 4) Komen semua post yang belum dikomen dalam satu larian (tanpa had per pusingan)
python engagement_comment.py --live --max-comments 0

# 5) Status ringkas / sejarah like → komen
python engagement_comment.py --status
python engagement_comment.py --history

# Atau klik dua kali: MULA_KOMEN_AI.bat (--live --max-comments 3, log ke logs\comment_run.log)
```

| Flag | Fungsi |
| :--- | :--- |
| `--dry-run` | Semak sahaja (lalai) — tiada komen dihantar |
| `--live` | Hantar komen sebenar |
| `--max-comments N` | Had komen setiap pusingan (lalai 3; **0 = tanpa had**) |
| `--delay-min S` / `--delay-max S` | Jeda rawak (saat) antara komen (lalai 240–600s = 4–10 minit) |
| `--no-hours-check` | Abaikan sekatan waktu aktif (lalai: tiada sekatan) |
| `--ignore-daily-cap` | Abaikan had harian (lalai: tiada had harian) |
| `--text "..."` | Ganti copywriting untuk larian ini sahaja |
| `--show-browser` | Papar Chrome untuk debugging |
| `--status` | Ringkasan pendek: post di-like, sudah/belum dikomen, komen hari ini, jadual |
| `--history` | Senarai setiap post di-like bersama status komen |

**Tetapan dalam [`config.py`](config.py):** `COMMENT_TEXT`, `COMMENT_MAX_PER_RUN = 3`,
`COMMENT_DAILY_MAX = 0` (0 = tanpa had harian), `COMMENT_DELAY_MIN_SECONDS = 240`,
`COMMENT_DELAY_MAX_SECONDS = 600`, `COMMENT_ACTIVE_HOURS = (0, 24)` (tiada sekatan waktu).
Tiada tetapan had cubaan: gagal sementara dicuba semula tanpa henti; hanya post yang telah
dipadam dilangkau kekal.

### Modul Fasa 2

| Fail | Fungsi |
| :--- | :--- |
| [`commenter.py`](commenter.py) | Playwright: semak komen sedia ada, klik Reply, taip copywriting, tekan Post |
| [`engagement_comment.py`](engagement_comment.py) | Runner: baca post di-like, had kadar, jeda rawak, rekod sejarah, `--status` |
| [`test_engagement_comment.py`](test_engagement_comment.py) | Ujian unit (pending, had harian, waktu aktif, dry-run/live, cubaan semula, logger berasingan) |
| `MULA_KOMEN_AI.bat` | Pelancar satu klik (`--live --max-comments 3`) |

Data runtime (`comment_history.json`, `comment_activity.log`, `logs\comment_run.log`) di-`.gitignore`.

