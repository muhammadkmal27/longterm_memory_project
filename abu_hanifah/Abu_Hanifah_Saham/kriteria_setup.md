# 🎯 Kriteria Setup Teknikal Saham: Teknik BBMTF (Mid & Lower BB Weekly & Monthly)

> [!IMPORTANT]
> **Teori Teras Teknik BBMTF (Diajar oleh Pengguna):**
> Aras sokongan (*support*) yang **paling kuat dan padu** dalam pasaran adalah:
> 1. **Garisan Mid Bollinger Band (Weekly & Monthly)**
> 2. **Garisan Lower Bollinger Band (Weekly & Monthly)**
>
> *Setiap semakan carta, aras garisan BB, dan lilin wajib dibuka bersama tetapan **Dividend & Corporate-Action Adjustment ON** (`ADJ`).*

---

## 📋 Ringkasan 7 Peraturan Rasmi Teknik BBMTF (`Rule 1` – `Rule 7`)

**Rule 1 - Pasaran Syariah & Penurunan Banyak (*Heavy Drop*)**  
Pilih saham Bursa Malaysia (fokus patuh Syariah) yang mengalami penurunan ketara dari paras puncak (anggaran **-30% hingga -55%+**) dan kini sedang menghampiri sokongan terkuat **Mid BB** atau **Lower BB** pada carta **Weekly** atau **Monthly**.

**Rule 2 - Penggunaan Carta dengan *Dividend & Corporate-Action Adjustment ON***  
Semua semakan garisan BB dan lilin wajib menggunakan data harga terlaras (*Dividend, Right Issue, Bonus Issue, Share Consolidation & Share Split* dengan tetapan `Dividend Adjustment ON` / `ADJ`) supaya tiada jurang harga palsu yang mengelirukan paras sokongan sebenar.

**Rule 3 - Kitaran Perjalanan *Fresh Touch* (*Fresh Journey Leg*)**  
Setup hanya sah jika ia sedang menuju sentuhan pertama kali (*Fresh*) mengikut salah satu kitaran:
* **Kitaran A (*Upper BB ➔ Mid BB*)**: Harga turun dari *Upper BB* kali pertama ke arah *Mid BB* tanpa pernah menyentuhnya sepanjang penurunan itu.
* **Kitaran B (*Mid BB ➔ Lower BB*)**: Harga menembusi *Mid BB* lalu turun kali pertama ke arah *Lower BB* tanpa pernah menyentuhnya sepanjang perjalanan tersebut.

**Rule 4 - Peraturan *Shadow* (Ekor Lilin) & Semakan 15–20 Lilin Lampau (*Anti Band-Riding*)**  
Harga terendah (*Low* / ekor bawah lilin) dikira sebagai sentuhan sah. Dalam semakan **15 hingga 20 lilin ke belakang**, jika ada sebarang lilin atau ekor yang pernah menyentuh, menembusi, atau merayap sepanjang garisan sasaran (*band-riding*), kaunter tersebut **batal / tidak fresh**.

**Rule 5 - Kelonggaran Jarak Pemantauan (`Dah Dekat < 8%` vs `Masih Jauh > 8%`)**  
Selagi kitarannya masih *Fresh*, kaunter tetap dimasukkan ke dalam *watchlist* walaupun jarak masih jauh, dan dikelaskan kepada **`🟢 Dah Dekat` (`< 8%`)** untuk keutamaan segera dan **`🟡 Masih Jauh` (`> 8%`)** untuk radar awal.

**Rule 6 - Pemilihan Kerangka Masa Alternatif (*Weekly* vs *Monthly*)**  
Sekiranya satu kerangka masa (contohnya *Mid BB Monthly*) telah disentuh, ambil aras lain pada kerangka masa berbeza (seperti *Lower BB Weekly*) yang masih *Fresh* dan sedang dihampiri.

**Rule 7 - Ketepatan Sentuhan Lilin pada Garisan BB Sebenar (*Exact Touch*)**  
Amaran atau rekod sentuhan hanya diambil kira apabila harga/lilin benar-benar menyentuh nilai garisan BB sebenar pada carta — bukan ketika harga masih terapung di atas garisan.

---

## 🛠️ Perincian Tapisan AI Teknik BBMTF (Panduan & Contoh Latihan)

> [!CAUTION]
> **Peraturan Wajib Yang Mesti Dipatuhi Semasa AI Mengimbas Saham:**

### Perincian Rule 1 & Rule 2: Syarat Pra-Saringan & Carta Terlaras (`Dividend Adjustment ON`)
* **Pasaran**: Saham Bursa Malaysia Sahaja (Fokus patuh Syariah).
* **Penurunan & Kedudukan Semasa**: Harga saham turun **-30% hingga -55%+** dari paras puncak dan sedang **hampir mendekati (*approaching*)** paras **Mid BB** atau **Lower BB** pada carta **Weekly** atau **Monthly**.
* **Data Carta Terlaras (`Div ON`)**: Pengiraan garisan BB(20, 2) dan imbasan sejarah *Fresh Touch* mesti menggunakan data `adjusted=1` & `adjusted_dividend=1` (contohnya pelarasan dividen `SIME` pada Mid BB Monthly `RM2.016 -> dibundar 2.015`, dan `SAMCHEM` pada Mid BB Monthly `RM0.377`) supaya tidak tersalah trigger pada paras belum terlaras.

### Perincian Rule 3: Konsep Kitaran Perjalanan Bollinger Band (*Fresh Journey Leg*)
Sesuatu setup dikira **FRESH BARU NAK SENTUH** HANYA jika ia mematuhi salah satu daripada dua kitaran perjalanan berikut:
1. **Kitaran A (*Rally ➔ Pullback ke Mid BB*): Dari Upper BB baru nak sentuh Mid BB**
   - Harga sebelum ini berada di Upper BB (dalam fasa *rally/uptrend*).
   - Lilin mula berundur/menjunam kali pertama ke arah **Mid BB**.
   - Sepanjang penurunan ini, lilin **BELUM PERNAH menyentuh atau menembusi Mid BB**.
   - *Contoh*: **SIME** (`1M`: turun bersih menuju Mid BB Monthly `RM2.016`) dan **SAMCHEM** (`1M`: melonjak ke Upper BB, lalu turun kali pertama menuju Mid BB `RM0.377`).
2. **Kitaran B (*Breakdown ➔ Lantai Lower BB*): Dari Mid BB baru nak sentuh Lower BB**
   - Harga sebelum ini berada di sekitar Mid BB, kemudian menembusi Mid BB ke bawah dan memulakan penurunan bebas kali pertama menuju **Lower BB**.
   - Sepanjang perjalanan ini, lilin **BELUM PERNAH menyentuh Lower BB**.
   - *Contoh*: **NATGATE** (`1W`: tembus Mid BB, lalu dalam perjalanan bersih menjunam kali pertama menuju Lower BB `RM1.068`).

### Perincian Rule 4: Peraturan *Shadow* (Ekor Lilin) & Imbasan 15–20 Lilin Lampau (*Anti Band-Riding*)
* **Shadow / Ekor Lilin Dikira Sentuhan Sah:**
  - Harga terendah (*Low*) iaitu ekor bawah lilin mencerminkan transaksi sebenar yang telah berlaku dalam pasaran.
  - Jika lilin sebelum ini (contohnya bulan lepas atau minggu lepas) mempunyai **ekor yang menyentuh garisan sokongan** (seperti kes **KPJ** atau **PIE** di mana bayang lilin lepas mencecah garisan sasaran), ia dikira **SUDAH PERNAH SENTUH** dan **BATAL / TIDAK FRESH**.
* **Tolak Saham Merayap di Garisan (*Reject Band Riding*):**
  - Kes **KENANGA, KAWAN, TEXCYCL, LFG, AXIATA**: Lilin-lilin mereka berulang kali menyentuh dan merayap di sepanjang Lower BB pada minggu/bulan lepas — ini pengukuhan trend menurun lemah, bukan *Fresh Touch*.
* **Contoh Sahih Menepati Syarat:**
  - **IBRACO (`1M`)**: Dari Mid BB Monthly turun bersih secara bertahap menuju Lower BB Monthly tanpa sebarang lilin atau ekor sebelum ini pernah mencecah garisan tersebut.
  - **NATGATE (`1W`)**: Sepanjang penurunan selepas menembusi Mid BB Weekly, tiada sebarang ekor lilin sebelum ini yang menyentuh Lower BB Weekly.

### Perincian Rule 5: Fleksibiliti Jarak & Klasifikasi Keutamaan
* Status "Sedang Menghampiri" adalah **tidak terhad kepada jarak terlalu dekat sahaja** selagi kitaran masih **FRESH**.
* Setiap kaunter diklasifikasikan kepada:
  - **`🟢 Dah Dekat`**: Jarak baki ke garisan sasaran **kurang daripada 8%** (keutamaan tinggi pemantauan segera).
  - **`🟡 Masih Jauh`**: Jarak baki ke garisan sasaran **melebihi 8%** (pemantauan radar / persediaan awal).

### Perincian Rule 6: Pilihan Kerangka Masa Alternatif (*Weekly* vs *Monthly*)
* Jika sesuatu saham telah menyentuh satu kerangka masa (contoh: Mid BB Monthly pada **YTLPOWR**), tetapi di carta Weekly masih mempunyai aras sokongan **Lower BB Weekly** yang *Fresh* dan sedang dihampiri, ambil kerangka masa alternatif yang sedang dihampiri tersebut.

### Perincian Rule 7: Ketepatan Aras Nilai Garisan Sebenar (*Exact Touch*)
* Amaran hanya dicetuskan apabila lilin harga **benar-benar menyentuh titik persilangan tepat garisan Bollinger Band** (dikira oleh `sync_bb_lines.py` dengan `Div ON`, contoh: `SIME RM2.016`, `SAMCHEM RM0.377`, `MCEMENT RM4.615`), bukan ketika harga masih terapung di atas garisan.

---

## 📊 Contoh Kaunter Rujukan (*Dividend Adjustment ON*)

| Kaunter | Kod | Sasaran | Aras Teknikal Khusus (`Teknik BBMTF`) | Paras Garisan Sebenar (`Div ON`) | Status Rujukan |
|:---|:---:|:---:|:---:|:---:|:---:|
| **SIME** | `4197` | Sasaran 1 | **Mid BB Monthly** | RM2.016 *(Chart ~2.015)* | 🟢 Dah Dekat |
| **IBRACO** | `5084` | Sasaran 1 | **Lower BB Monthly** | RM0.891 | 🟢 Dah Dekat |
| **LBICAP** | `8494` | Sasaran 1 | **Mid BB Weekly** | RM0.426 | 🟢 Dah Dekat |
| **SNS** | `0259` | Sasaran 1 | **Lower BB Monthly** | RM0.367 | 🟢 Dah Dekat |
| **TOMEI** | `7230` | Sasaran 1 | **Lower BB Monthly** | RM1.514 | 🟢 Dah Dekat |
| **SAMCHEM** | `5147` | Sasaran 1 | **Mid BB Monthly** | RM0.377 | 🟡 Masih Jauh |
| **WELLCHIP** | `5325` | Sasaran 1 | **Lower BB Monthly** | RM0.799 | 🟡 Masih Jauh |
| **PWRWELL** | `0217` | Sasaran 2 | **Mid BB Monthly** | RM0.689 | ✅ Disahkan Sentuh (Rebound +10.30%) |
| **MNHLDG** | `0245` | Sasaran 2 | **Mid BB Monthly** | RM2.148 | ✅ Disahkan Sentuh (Rebound +18.72%) |
| **SCGBHD** | `0225` | Sasaran 1 | **Mid BB Monthly** | RM2.039 | ✅ Disahkan Sentuh (Rebound +13.29%) |
