# 🔬 Kajian Empirik Abu Hanifah: Rahsia Rebound ≥ 10% vs Gagal (< 10%) Pada Setup *Fresh Touch* Bollinger Band

> [!IMPORTANT]
> **Skop & Integriti Kajian:**
> - **Saiz Sampel Sah**: **1,305 peristiwa *Fresh Touch*** tulen (sifar sentuhan ekor/lilin lampau sebelum hari kejadian) daripada imbasan merentasi **807 kaunter patuh Syariah** di Bursa Malaysia bagi tempoh **Jun 2026 – November 2026**.
> - **Pengesahan Mikrostruktur Intraday**: Setiap satu daripada 1,305 peristiwa disemak menggunakan **carta 5-minit (`resolution=5`)** bagi mengenal pasti detik minit pertama harga menyentuh garisan *Mid BB / Lower BB (Weekly & Monthly)*, diikuti pengukuran aliran volume, RSI, MFI, dan tindak balas lilin 15–30 minit selepas sentuhan.
> - **Pengukuran Rebound Jujur (Anti-Ilusi)**: Rebound dikira daripada paras sentuhan sehingga puncak tertinggi dalam tempoh 10 hari dagangan **SEBELUM** harga menembusi paras henti rugi `-8.0%` (*Clean Rebound*).
> - **Ujian Ketahanan Silang (*Out-of-Sample Validation*)**: Kriteria diuji berasingan antara fasa **In-Sample (Jun–Sep 2026)** dan **Out-of-Sample (Okt–Nov 2026)** bagi membuktikan kesahihan tanpa berat sebelah masa lampau (*no overfitting*).

---

## 📊 1. Gambaran Keseluruhan Pasaran (Baseline Data 1,305 Peristiwa)

Jika kita hanya membeli **mana-mana kaunter** yang membuat *Fresh Touch* Mid/Lower BB Weekly & Monthly secara membuta tuli tanpa tapisan tambahan:

| Kategori Prestasi Rebound (Bersih 10 Hari) | Bilangan Kes | Peratusan (%) | Implikasi Praktikal |
|:---|---:|---:|:---|
| 🚀 **BERJAYA (Rebound `≥ 10.0%`)** | **256** | **19.6%** | Hanya ~1 daripada 5 sentuhan berjaya capai sasaran ≥10%. |
| ⚖️ **HAMPIR / SEDERHANA (`4.0% – 9.9%`)** | **494** | **37.9%** | Melantun sederhana tetapi tersekat sebelum 10% (seperti kes `CBHB` 4 Nov). |
| ❌ **GAGAL / TEMBUS (`< 4.0%`)** | **555** | **42.5%** | Lantunan terlalu lemah atau terus merudum menembusi garisan. |

*Catatan Sampel Cair (`Turnover ≥ RM100,000/hari` & Harga `≥ RM0.20`, `N = 754`): Kadar kemenangan asas `≥ 10%` hanyalah **`16.3%`**.*

**Pecahan Mengikut Jenis Garisan Bollinger Band:**
- **Lower BB Monthly** (`N = 125`): Kadar Berjaya ≥10% = **22.4%** (Median Rebound `+5.13%`, Median Drawdown 5d `-0.99%`)
- **Lower BB Weekly** (`N = 552`): Kadar Berjaya ≥10% = **20.7%** (Median Rebound `+4.94%`, Median Drawdown 5d `-1.36%`)
- **Mid BB Weekly** (`N = 484`): Kadar Berjaya ≥10% = **18.8%** (Median Rebound `+4.57%`, Median Drawdown 5d `-1.90%`)
- **Mid BB Monthly** (`N = 144`): Kadar Berjaya ≥10% = **16.0%** (Median Rebound `+4.40%`, Median Drawdown 5d `-1.42%`)

**Kesimpulan Awal:** Jenis garisan BB sahaja belum cukup untuk menjamin rebound ≥10% — faktor **kualiti pergerakan harga, volatiliti, ruang band, kedalaman kejatuhan, kecerunan garisan BB, dan letupan volume/aliran wang** jauh lebih menentukan!

---

## 🔍 2. Punca Sebenar: Perbandingan Petunjuk (`WIN ≥10%` vs `NEAR 4–9.9%` vs `FAIL <4%`)

Jadual di bawah menunjukkan nilai **Purata (*Mean*) / Median** sebenar daripada 1,305 kes merentasi Daily, Weekly/Monthly, dan **Chart 5-Minit**:

| Faktor / Petunjuk Kajian | 🚀 WIN (`≥10%`) Mean / Med | ⚖️ NEAR (`4–9.9%`) Mean / Med | ❌ FAIL (`<4%`) Mean / Med | Penemuan Kunci |
|:---|:---:|:---:|:---:|:---|
| **ATR(14) Volatiliti Harian (%)** | **5.18% / 4.43%** | 3.42% / 3.07% | **2.71% / 2.21%** | **Pemisah No. 1!** Kaunter lambat (`ATR < 3%`) gagal **93.1%** daripada masa (`WIN = 6.9%`). |
| **Penurunan Dari Puncak Kitaran (%)** | **-18.06% / -16.32%** | -12.89% / -11.53% | **-10.28% / -8.13%** | Mengesahkan syarat guru Tuan: mesti ada penurunan banyak/dalam sebelum sentuh! |
| **Kejatuhan 5-Hari Terakhir (%)** | **-12.37% / -10.53%** | -7.65% / -6.85% | **-6.67% / -5.00%** | Kejatuhan laju (*snapback*) menghasilkan tenaga pantulan 2x ganda lebih kuat. |
| **Ruang Ke Band Seterusnya (%)** | **20.23% / 16.05%** | 14.60% / 11.39% | **12.05% / 8.99%** | Jika ruang ke Mid/Upper BB cuma `< 10%`, lantunan terhalang (`WIN = 9.4%`). |
| **Lebar Bollinger Band (%)** | **36.97% / 30.69%** | 27.26% / 21.05% | **22.36% / 16.17%** | Band yang luas memberi ruang udara untuk larian ≥10%. |
| **Cerun Garisan BB 3-Bar (%)** | **+1.48% / +0.93%** | +0.91% / +0.46% | **+0.49% / +0.31%** | Garisan mendongak menaik memberi sokongan lebih mantap. |
| **Chaikin Money Flow CMF(20)** | **+0.048 / +0.015** | +0.042 / +0.009 | **-0.003 / -0.045** | Kaunter gagal mengalami pengagihan wang keluar (`CMF < 0`). |
| **5-Minit Flush 30m Sebelum Sentuh** | **-7.56% / -6.11%** | -4.31% / -3.84% | **-3.11% / -2.12%** | Sentuhan melalui *flush* panik 5m (bukan meleleh perlahan) mencetuskan belian pantas. |
| **5-Minit Nisbah Vol Hijau (30m)** | **74.5% / 84.5%** | 71.7% / 80.1% | **67.9% / 72.1%** | Pembeli menguasai lilin 5-minit sebaik garisan disentuh. |
| **5-Minit Penolakan Ekor (CLV)** | **0.456 / 0.50** | 0.402 / 0.50 | **0.362 / 0.50** | Lilin 5m menutup lebih tinggi meninggalkan ekor penolakan bawah. |
| **MACD Histogram Mula Melengkung Naik** | **WIN = 33.6%** | — | *(Tidak naik: 16.8%)* | Kadar kemenangan 2x ganda dengan **Median Drawdown cuma `-0.23%`**! |

### Perbezaan Penting Antara *Lower BB* dan *Mid BB* (Sampel Cair `N = 754`):
1. **Pada `Mid BB` (Kitaran A: Upper BB → Mid BB)**:
   - Cerun **Mid BB (`SMA20`)** amat kritikal: Apabila `Cerun Mid BB 3-Bar < 0%` (menjunam seperti `SFPTECH -11.9%`), Win Rate menjunam ke **`12.8%`**. Apabila `Cerun Mid BB >= +2.0%` (*uptrend pullback* tulen), Win Rate naik ke **`30.2%`**!
   - Median Ruang ke Upper BB bagi pemenang ialah **`+22.8%`** dan ATR ialah **`5.04%`**.
2. **Pada `Lower BB` (Kitaran B: Mid BB → Lower BB)**:
   - Di Lower BB, **`Lower BB Slope3 >= -3.0%`** ialah garis pemisah keselamatan kritikal! Dalam kumpulan bertenaga (`ATR >= 3.8%`, `Drop 90d <= -22%`, `Room >= 14%`):
     - Jika **`Slope3 >= -3.0%`**: **`43.3%`** berjaya `≥ 10%`, **`83.3%`** melantun `≥ 4%`, Median Rebound **`+9.4%`**, Drawdown 5d hanya **`-2.8%`**!
     - Jika **`Slope3 < -3.0%`** (band mengembang membuka pintu terjun curam): Rebound ≥ 4% jatuh kepada **`45.0%`**, Median Rebound cuma **`+2.4%`**, dan Drawdown merosot kepada **`-7.3%`**!
   - Apabila ditambah **`Vol Harian >= 1.5x`** di Lower BB bertenaga, Win Rate melonjak ke **`50.0%` (Median Rebound `+10.0%`)**!

---

## ⚖️ 3. Kajian Kes Sebenar (Pengesahan Carta 5-Minit & Daily/Weekly/Monthly)

| Kaunter | Tarikh & Jam Sentuh (5m) | Setup BB & Garisan | Rebound Bersih (DD 5d) | Faktor Penentu (Kenapa Capai / Tak Capai 10%) |
|:---|:---|:---|---:|:---|
| **CBHB (`0339`)** | `2026-11-03 09:45` *(berlarutan 4 Nov)* | Mid BB Weekly (`0.863`) | **+9.5%** *(-3.3%)* | ❌ **Tak sampai 10%:** `Vol Daily = 1.07x` (tiada letupan volume), `5m Flush = -1.91%` (turun perlahan), `RSI Daily = 35.3`, `MFI = 40.0` (belum kapitulasi), `5m Vol = 1.38x`. |
| **PWRWELL (`0217`)** | `2026-11-06 09:00` | Mid BB Weekly (`1.005`) | **+0.0%** *(-9.0%)* | ❌ **Gagal:** Ketika itu `RSI = 38.3`, `MFI = 31.2`, kejatuhan belum cukup dalam. |
| **PWRWELL (`0217`)** | `2026-11-23 09:20` | **Lower BB Weekly** (`0.745`) | **+14.1%** *(0.0%)* | ✅ **LULUS & MELETUP!** `ATR = 8.07%`, `Drop 90d = -40.4%`, `Room = 36.3%`, `RSI = 23.0` (*extreme oversold*), `MFI = 11.1`, `Vol Daily = 2.85x`, `5m Vol Spike = 17.45x`, `5m Flush = -8.04%`. |
| **MNHLDG (`0245`)** | `2026-11-18 09:05` | **Lower BB Weekly** (`2.648`) | **+18.6%** *(-3.0%)* | ✅ **LULUS & MELETUP!** `ATR = 8.83%`, `Drop 90d = -36.2%`, `Slope3 = +6.30%`, `Room = 31.6%`, `MFI = 12.5`, `Vol Daily = 4.30x`, `5m Flush = -5.76%`. |
| **SCGBHD (`0225`)** | `2026-11-12 16:40` | Mid BB Weekly (`2.579`) | **+2.0%** *(-19.7%)* | ❌ **Gagal:** `Drop 90d = -14.0%` (cetek!), `RSI = 39.7`, `MFI = 46.3`, `5m Flush = -1.56%`. |
| **SCGBHD (`0225`)** | `2026-11-17 12:05` | **Lower BB Weekly** (`2.125`) | **+11.5%** *(-7.3%)* | ✅ **LULUS!** `ATR = 6.25%`, `Drop 90d = -29.7%`, `RSI = 26.3`, `MFI = 23.1`, `Vol Daily = 3.29x`, `5m Flush = -4.27%`. |
| **SCGBHD (`0225`)** | `2026-11-23 09:00` | **Mid BB Monthly** (`2.062`) | **+12.1%** *(-5.8%)* | ✅ **LULUS!** `ATR = 8.27%`, `Drop 90d = -34.3%`, `Slope3 = +12.19%`, `Room = 45.8%`, `Vol Daily = 3.57x`, `5m Flush = -7.97%`. |
| **DNEX (`4456`)** | `2026-10-15 09:00` | Mid BB Weekly (`0.455`) | **+0.0%** *(-8.8%)* | ❌ **Gagal:** `Drop 90d = -19.3%` (kurang dalam), `Vol Daily = 1.06x`, `MFI = 62.2` (terlampau tinggi, tiada kapitulasi). |
| **DNEX (`4456`)** | `2026-11-17 12:00` | **Mid BB Monthly** (`0.330`) | **+31.9%** *(0.0%)* | ✅ **LULUS & TERBANG!** `ATR = 6.84%`, `Drop 90d = -39.5%`, `Slope3 = +6.22%`, `Room = 45.8%`, `Vol Daily = 2.86x`, `5m Vol = 12.22x`, `5m Flush = -5.77%`. |
| **MCEMENT (`3794`)** | `2026-09-08 11:xx` | Lower BB Weekly | **+0.8%** *(-6.3%)* | ❌ **Gagal:** `Lower BB Slope3 = -3.91%` (band mengembang menjunam ke bawah!), `ATR = 3.82%`. |

---

## 🏆 4. Piawaian Rasmi: Kriteria Kajian Abu Hanifah (Penentu Potensi ≥ 10%)

Berdasarkan bukti statistik dan ujian pengesahan silang di atas, sesuatu kaunter hanya diklasifikasikan **LULUS KRITERIA KAJIAN ABU HANIFAH** apabila ia memenuhi **keempat-empat Syarat Struktur Pra-Sentuhan** ini sebelum masuk Watchlist keutamaan:

### A. Empat Syarat Struktur Pra-Sentuhan (*Watchlist Gate*)
1. **Kecairan & Tenaga Volatiliti**:
   - Purata Nilai Dagangan Harian (20-hari) **`≥ RM100,000`** *(mengelak kaunter mati tanpa pembeli seperti RM3k–RM60k/hari)*.
   - **`ATR(14) Harian ≥ 3.8%`** *(membuang kaunter perlahan `1.7%–3.1%` yang 93% gagal capai 10%)*.
2. **Penurunan Yang Cukup Dalam (*Rubber-Band Stretch*)**:
   - Penurunan dari puncak 90-hari ke garisan BB **`≤ -22.0%`** (ATAU penurunan dari puncak kitaran TF **`≤ -18.0%`**).
3. **Ruang Sasaran Atas Yang Luas (*Clear Ceiling*)**:
   - Jarak dari garisan sentuhan ke band rintangan seterusnya (Lower → Mid BB, atau Mid → Upper BB) mestilah **`≥ 14.0%`**.
4. **Kecerunan Garisan Bollinger Band Yang Sihat (*Band Slope Law*)**:
   - Bagi **Mid BB**: Cerun Mid BB 3-bar mesti menaik (**`Slope3 ≥ +1.0%`**) dan penurunan puncak TF `≤ -14.0%`.
   - Bagi **Lower BB**: Garisan Lower BB tidak boleh menjunam terlalu curam (**`Slope3 ≥ -3.0%`**) supaya lantai tidak terus runtuh.

### B. Pencetus Pengesahan Semasa Sentuhan 5-Minit (*Live Entry Trigger* — Apabila Harga Cecah Garisan)
Apabila kaunter yang **Lulus Kriteria Pra-Sentuhan** ini menyentuh garisan BB secara langsung pada carta **5-minit**, peluang rebound `≥ 10%` meningkat paling tinggi jika disertai sekurang-kurangnya **SATU** daripada pencetus berikut:
- **Volume Climax Harian / 5-Minit**: `Volume Harian ≥ 1.5x` purata 20-hari (untuk Lower BB) atau `≥ 1.4x` (untuk Mid BB), ATAU lonjakan volume 5-minit (`≥ 3.0x`) dengan **≥ 70% volume hijau** dalam 30 minit pertama.
- **Panic Flush 5-Minit**: Harga terjun pantas `≤ -4.0%` dalam 30 minit sebelum menyentuh garisan (menghasilkan *V-shape snapback*).
- **Pengesahan Aliran Wang / Momentum**: `MFI(14) ≤ 30` bagi Lower BB (kapitulasi penuh), ATAU `CMF(20) ≥ +0.03` / `MACD Histogram` melengkung naik bagi Mid BB.

### Keputusan Ujian Pengesahan Kriteria (Di Atas Sampel Cair 2026)
| Mod Penapisan | Sampel Lulus (`N`) | Peluang Rebound `≥ 10%` | Peluang Rebound `≥ 4%` | Median Rebound | Median DD (5d) | In-Sample (`Jun–Sep`) | Out-of-Sample (`Okt–Nov`) |
|:---|---:|---:|---:|---:|---:|---:|---:|
| *Tanpa Tapisan (Baseline Cair)* | 754 | 16.3% | 50.8% | +4.1% | -1.5% | — | — |
| **Kriteria Pra-Sentuhan (Watchlist)** | **121** | **43.0%** *(2.64x)* | **79.3%** | **+8.5%** | -4.1% | **51.1%** *(23/45)* | **38.2%** *(29/76)* |
| **Pra-Sentuhan + Pencetus 5m/Vol/MF** | **100** | **45.0%** *(2.76x)* | **79.0%** | **+8.7%** | -4.2% | **50.0%** *(18/36)* | **42.2%** *(27/64)* |

*(Nota Penting: Bagi kaunter yang ditanda **`❌ Tak Lulus (<10%)`**, ia masih sah secara teknikal sebagai "Fresh Touch" mengikut hukum asas Bollinger Band guru Tuan dan masih berpotensi melantun `3%–7%`, tetapi **berdasarkan data sejarah, kebarangkalian untuk terus meletup hingga `≥ 10%` dalam jangka pendek adalah rendah** disebabkan pergerakan terlalu perlahan, kurang cair, ruang sempit, atau cerun BB sedang menjunam).*
