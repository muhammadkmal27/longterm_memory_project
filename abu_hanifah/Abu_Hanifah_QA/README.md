# 🤖 Abu Hanifah Fasa 8 — AI-Assisted QA & Visual Audit

Tool QA **read-only** untuk feature **Fasa 8** dalam 8 fasa utama Abu Hanifah (`identity/identity-core.md`).
Ia menggantikan Fasa 8 lama (Playwright E2E sahaja) dengan **Playwright + AI visual check** dalam
**Docker (production-like)**.

> **Feature utama Abu Hanifah** — folder ini standalone. Ia **bukan** sebahagian Abu Hanifah Live
> (`Abu_Hanifah_Open_Interpreter`). Boleh dijalankan pada mana-mana projek (semasa membina website,
> website dalam development, atau yang sudah siap).

---

## 🌟 Kenapa Visual Audit?

- **Menghampiri pengguna manusia** — AI melihat tangkapan skrin penuh seperti pengguna sebenar.
- **Mengurangkan false positive** — prompt AI menetapkan supaya reka bentuk sengaja, empty state,
  atau ciri yang belum ada **tidak** dianggap pepijat. Hanya kerosakan yang benar-benar kelihatan
  dilaporkan (halaman ralat/500, halaman kosong, teks bertindih/terpotong, imej rosak, kontras
  tidak boleh dibaca, susun atur pecah).
- **READ-ONLY / lapor sahaja** — tool **tidak membaiki pepijat** dan **tidak mengubah kod projek**.
  Ia hanya menulis laporan **`ai_assisted_qa.md`** di root projek supaya anda dapat double-check
  dahulu. Tujuannya: anda jumpa isu sebelum pengguna website jumpa.
- **Docker (production-like)** — projek dijalankan melalui `docker compose up -d --build` seperti
  production. **Tiada fallback ke `npm run dev` / `php artisan serve`**; jika Docker gagal, audit berhenti.
- **Bersih selepas siap** — selepas laporan ditulis, semua kesan Docker (container, volume, imej
  baharu, build cache) dipadam supaya tidak makan ruang cakera ber-GB.

---

## 📋 Aliran Kerja

```
1. Cari projek & fail compose (utamakan docker-compose.prod.yml → docker-compose.yml)
2. Pastikan Docker Desktop hidup; `docker compose -p abuqa_<nama> up -d --build`
   (servis tunnel/webhook seperti cloudflare-tunnel/ngrok/stripe dikecualikan automatik)
3. Tunggu URL asas sedia (teka dari port compose atau QA_BASE_URL)
4. Playwright (Chrome headless, viewport 1440x900):
   crawl pautan same-origin + sitemap.xml (maks --max-pages)
   → tangkapan skrin penuh ke .qa_audit/screenshots/
   → telemetri DOM: status HTTP, ralat konsol/JS, permintaan gagal, HTTP >= 400,
     imej rosak, overflow mendatar, penanda teks ralat
5. AI visual check (DeepSeek vision) menilai setiap tangkapan skrin → JSON verdict:
   ok / warning / broken + findings severity blocking/major/minor + keyakinan
6. Tulis `ai_assisted_qa.md` di root projek
7. Bersihkan Docker: compose down -v --rmi local --remove-orphans, buang imej baharu,
   image prune -f, builder prune -f, dan hentikan Docker Desktop jika tool yang menghidupkannya
```

**Prinsip READ-ONLY Playwright:** hanya navigasi + tangkapan skrin + telemetri. Tidak mengisi atau
menghantar borang, tidak menekan butang yang mengubah data, tidak log masuk dengan akaun sebenar.
Halaman di belakang log masuk tidak diuji.

---

## 🎙️ Arahan Prompting

Dalam sesi membina projek (Abu Hanifah membaca `identity/identity-core.md`):

> *"Abu Hanifah jalankan fasa 8"* — jika dijalankan dari dalam folder projek sasaran, atau hanya satu
> projek ada `docker-compose`.
> *"Abu Hanifah jalankan fasa 8 pada projek Vocabulary"* — jika banyak projek.

AI akan menjalankan:

```powershell
python "C:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_QA\qa_audit.py" --project "<folder_projek>"
```

---

## 🚀 Cara Guna (Terminal)

```powershell
# (A) Dari dalam folder projek sasaran (paling mudah)
cd "C:\Users\mypc\Desktop\Vocabulary"
python "C:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_QA\qa_audit.py"

# (B) Dari mana-mana folder — nyatakan folder/nama projek
python "C:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_QA\qa_audit.py" --project "C:\Users\mypc\Desktop\Vocabulary"

# (C) Klik dua kali MULA_FASA8.bat (akan tanya / guna --project jika dihantar: MULA_FASA8.bat --project "C:\path")
```

**Contoh lain:**

```powershell
# Ujian tanpa AI visual (DOM/telemetri sahaja, tiada kunci DeepSeek diperlukan)
python qa_audit.py --project "C:\path\projek" --no-ai

# Had 25 halaman
python qa_audit.py --project "C:\path\projek" --max-pages 25

# Semua halaman sehingga had keras 60
python qa_audit.py --project "C:\path\projek" --max-pages 0

# URL / fail compose khusus
python qa_audit.py --project "C:\path\projek" --base-url http://localhost:8080 --compose-file docker-compose.yml

# Jangan bersihkan Docker (untuk debug)
python qa_audit.py --project "C:\path\projek" --keep-docker
```

### Flags CLI

| Flag | Fungsi |
| :--- | :--- |
| `--project <laluan\|nama>` | Folder atau nama projek sasaran. Lalai: `QA_PROJECT`, kemudian folder semasa (`cwd`) |
| `--max-pages N` | Had halaman diuji (lalai 12; `0` = semua sehingga 60) |
| `--base-url <URL>` | URL asas khusus (lalai: teka dari port compose) |
| `--compose-file <fail>` | Fail compose khusus (lalai: `*.prod.yml` → `*.yml`) |
| `--no-ai` | Matikan semakan visual AI (laporan DOM/telemetri sahaja) |
| `--keep-docker` | Jangan bersihkan Docker selepas audit (untuk debug) |
| `--wait-seconds N` | Had masa menunggu pelayan sedia (lalai 180s) |
| `--quiet` | Kurangkan cetakan kemajuan |
| `--roles guest,free,paid` | Peranan untuk diaudit (lalai `guest` sahaja). Lihat bahagian **Peranan (Roles)** di bawah |
| `--prod-url <URL>` | URL production untuk **dipautkan sahaja** dalam laporan (semakan manual Tuan). Tool **tidak** melawat production — tiada crawl, tiada tangkapan skrin, tiada trafik |

> **Iframe video:** sebelum tangkapan skrin, tool menunggu iframe YouTube (`iframe[src*="youtube.com/embed"]`)
> siap dimuatkan + 4 saat tambahan (`EMBED_SETTLE_MS`) supaya pemutar video tidak tersalah lapor sebagai
> "Memuatkan video..." dalam pelayar headless.

---

## 👥 Peranan (Roles) — Guest / User Biasa / User Berbayar

Dengan `--roles`, Fasa 8 mengaudit aplikasi sebagai **beberapa peranan** dalam konteks pelayar
berasingan (Playwright `storage_state` disimpan dalam `.qa_audit/roles/`):

| Kunci | Maksud | Apa yang berlaku |
| :--- | :--- | :--- |
| `guest` | Pelawat tanpa log masuk | Crawl biasa (read-only), sama seperti mod lalai |
| `free` | User biasa (akaun percuma) | Tool **mendaftar satu akaun ujian baharu** melalui borang `/register` (Turnstile diuji guna site key ujian Cloudflare), kemudian crawl sebagai akaun itu |
| `paid` | User berbayar | Akaun ujian yang sama dinaik taraf melalui aliran **pembayaran sandbox** aplikasi (cth. `/promo` → ToyyibPay `dev.toyyibpay.com`), kemudian crawl sebagai akaun berbayar |
| `admin` | Admin | Log masuk melalui `POST /api/login` menggunakan env `QA_ADMIN_EMAIL` / `QA_ADMIN_PASSWORD` (jangan simpan kredensial dalam repo; guna akaun DB QA sahaja) |

```powershell
# Audit 3 peranan (pelawat, user biasa, user berbayar)
python qa_audit.py --project "C:\path\ke\projek" --roles guest,free,paid --max-pages 12
```

> ⚠️ **Bukan read-only bila `--roles` mengandungi `free`/`paid`/`admin`:** tool mencipta akaun ujian,
> (untuk `paid`) menyelesaikan pembayaran sandbox, dan (untuk `admin`) log masuk ke panel admin.
> **Hanya guna pada Docker/DB QA** — jangan sekali-kali pada production. Kod/DB projek **tidak** diubah
> secara langsung dan tiada pepijat dibaiki. Jika pendaftaran/pembayaran/log masuk gagal, peranan itu
> dilangkau dan sebabnya dicatat dalam laporan (`Catatan peranan ujian`). Untuk `paid`, sediakan kunci
> **sandbox** (jangan guna kunci produksi) dalam env aplikasi yang dijalankan Docker itu. Untuk `admin`,
> tetapkan `QA_ADMIN_EMAIL` dan `QA_ADMIN_PASSWORD` (akaun admin DB QA) dalam persekitaran shell.

---

## ⚙️ Konfigurasi `.env`

Salin [`.env.example`](.env.example) → `.env` dalam folder ini (fail `.env` di-`gitignore`).

| Kunci | Lalai | Maksud |
| :--- | :--- | :--- |
| `DEEPSEEK_API_KEY` | (kosong) | Kunci API DeepSeek untuk AI visual check (`--no-ai` tidak perlukan) |
| `DEEPSEEK_API_BASE` | `https://api.deepseek.com` | Base URL API DeepSeek |
| `DEEPSEEK_MODEL` | `deepseek-flash` | Model lalai (juga digunakan untuk vision jika `QA_VISION_MODEL` kosong) |
| `QA_VISION_MODEL` | (kosong) | Override model vision sahaja |
| `QA_PROJECT` | (kosong) | Folder/nama projek lalai jika `--project` tidak diberi |
| `QA_MAX_PAGES` | `12` | Had halaman (0 = semua sehingga 60) |
| `QA_BASE_URL` | (kosong) | URL asas khusus (boleh senarai dipisah koma) |
| `QA_COMPOSE_FILE` | (kosong) | Fail compose khusus |
| `QA_USE_AI` | `true` | `false` = DOM/telemetri sahaja (tiada AI visual) |
| `QA_WAIT_SECONDS` | `180` | Had masa menunggu pelayan sedia (saat) |
| `QA_KEEP_DOCKER` | `false` | `true` = jangan bersihkan Docker selepas audit |
| `QA_EXCLUDE_SERVICES` | (kosong) | Nama servis compose dipisah koma untuk dikecualikan |

---

## 📄 Laporan `ai_assisted_qa.md`

Dijana di **root projek sasaran**, bersama bukti skrin dalam `.qa_audit/screenshots/` dan log
`.qa_audit/docker_up.log`. Tangkapan skrin **tidak** dipadam di awal audit (disimpan 14 hari) supaya
pautan dalam laporan lama / preview Markdown yang belum di-refresh tidak menjadi *file not found* —
fail bernama sama ditimpa oleh audit baharu:

> Jika preview Markdown masih menunjukkan laporan lama (klik gambar → "file not found"), tutup & buka
> semula preview atau jalankan `Developer: Reload Window`.

1. **Ringkasan Eksekutif** — status keseluruhan (`OK` / `PERLU SEMAKAN` / `DISYAKI ROSAK`),
   bilangan halaman (OK / amaran / disyaki rosak / tidak dinilai), dapatan AI ikut severity.
2. **Metadata** — tarikh, projek, URL asas, fail compose, model AI, tempoh audit, status pembersihan Docker.
3. **Senarai Halaman** — jadual: `#`, halaman, URL, HTTP, verdict AI, bilangan isu, isyarat teknikal, bukti skrin.
4. **Dapatan Perincian** (setiap halaman) — ringkasan AI, findings (`blocking`/`major`/`minor` + keyakinan
   + bukti), isyarat teknikal (fakta), pautan bukti skrin, petikan teks halaman.
5. **Status Docker & Pembersihan** — arahan pembersihan dijalankan, `docker system df` sebelum/selepas.
6. **Metodologi & Had Semakan** — apa yang diuji dan apa yang tidak (aliran log masuk, borang, pembayaran).
7. **Langkah Seterusnya** — semak bukti skrin dahulu, tandakan pepijat sebenar, baiki manual, jalankan semula.

> Dapatan AI adalah **disyaki** — bukan pengesahan muktamad. Semak bukti skrin dahulu.

---

## 🧹 Pembersihan Docker

Selepas laporan berjaya (atau jika audit gagal di tengah jalan), tool menjalankan:

```powershell
docker compose -f <compose> -p abuqa_<nama> down -v --rmi local --remove-orphans
docker image rm -f <imej baharu yang muncul semasa audit>
docker image prune -f
docker builder prune -f
docker desktop stop      # hanya jika tool ini yang menghidupkan Docker Desktop
```

- **Tidak** menggunakan `docker system prune -a` / `docker volume prune` global supaya projek lain tidak terjejas.
- Nama projek unik `abuqa_<nama>` mengasingkan container/volume/rangkaian daripada projek lain.
- Jika Docker Desktop memang sudah hidup sebelum audit, ia dibiarkan hidup.

---

## 📁 Modul

| Fail | Fungsi |
| :--- | :--- |
| [`qa_audit.py`](qa_audit.py) | Pencetus arahan, orkestrasi, penjana laporan `ai_assisted_qa.md`, ringkasan, CLI |
| [`qa_docker.py`](qa_docker.py) | Cari projek/compose, teka URL, Docker Desktop, `compose_up`, `cleanup_docker` |
| [`qa_visual.py`](qa_visual.py) | Playwright capture (read-only), crawl halaman (per peranan), prompt visual AI, `parse_ai_verdict` |
| [`qa_roles.py`](qa_roles.py) | Sesi peranan ujian: pendaftaran akaun percuma + naik taraf pembayaran sandbox (ToyyibPay), simpan `storage_state` |
| [`qa_config.py`](qa_config.py) | Muat tetapan standalone daripada OS env + `Abu_Hanifah_QA/.env` |
| [`test_qa_audit.py`](test_qa_audit.py) | Ujian unit (pencetus, projek, compose, verdict AI, laporan, pembersihan Docker) |
| `MULA_FASA8.bat` | Pelancar satu klik |

**Keperluan:** Python 3 dengan pakej `playwright`, `requests`, `PyYAML`, `pillow` (PIL pilihan untuk
kecilkan tangkapan skrin), Google Chrome, Docker Desktop.

**Rujukan:** Skill prompting [`abu_hanifah\skills\fasa8-ai-assisted-qa.md`](../skills/fasa8-ai-assisted-qa.md) ·
Piawaian Fasa 8 dalam [`identity\identity-core.md`](../identity/identity-core.md) ·
Panduan utama [`panduan_abu_hanifah.md`](../../panduan_abu_hanifah.md).

---

## 🧪 Ujian Unit

```powershell
cd "C:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_QA"
python -m unittest test_qa_audit
```

---

## ⚠️ Had Semakan

- Halaman di belakang log masuk tidak diuji (tool tidak log masuk / tidak isi borang).
- Bilangan halaman terhad kepada pautan yang ditemui (`--max-pages`).
- AI visual boleh tersilap anggap; sentiasa semak bukti skrin dalam `.qa_audit/screenshots/`.
- Tool tidak membaiki pepijat — itu tugas manusia selepas menyemak laporan.
