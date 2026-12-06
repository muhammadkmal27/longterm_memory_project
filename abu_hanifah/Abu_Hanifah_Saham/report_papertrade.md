# 📊 Laporan Paper Trading — Teknik BBMTF

* **Tarikh Kemaskini**: 2026-11-30 21:42
* **Akaun TradingView**: **Stock Paper Trade BBMTF** (`MYR`)
* **Status Auto-Beli (`setup_beli.md`)**: `AKTIF_SETUP_RASMI` (`auto_trade_enabled=True`)
* **Tetapan R:R Semasa**: R:R `1 : 2.0` | SL `-5.0%` | TP `+10.0%` | Modal/Trade `RM10,000.00` | Maks Posisi `5` (Buffer RM50k)
* **Syarat Masuk 5-Minit**: Wajib Candle #1 Lower Shadow Rejection -> Beli di Candle #2

---

## 1. Ringkasan Akaun & Prestasi

| Modal Awal | Ekuiti Semasa | Baki Tunai | Realized PnL | Unrealized PnL | Jumlah Dagangan | Posisi Terbuka | Win Rate (%) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| RM100,000.00 | **RM99,537.00** | RM89,889.00 | RM-271.00 | RM+48.00 | 2 | 1 | **0.0%** |

---

## 2. Posisi Terbuka & Simulasi Aktif

| Masa Masuk | Kod | Kaunter | Aras BBMTF | Harga Masuk | Unit | SL | TP | R:R | Status |
|:---:|:---:|:---|:---|---:|---:|---:|---:|:---:|:---|
| 2026-11-30 10:38:40 | `4197` | **SIME** | Mid BB Monthly | RM2.050 | 4800 | RM1.950 | RM2.260 | 1:2.1 | OPEN |

---

## 3. Rekod Dagangan Selesai (Jual Automatik SL / TP)

| Masa Masuk | Masa Tutup | Kod | Kaunter | Harga Masuk | Harga Keluar | Unit | PnL (RM) | PnL (%) | Sebab Keluar |
|:---:|:---:|:---:|:---|---:|---:|---:|---:|---:|:---|
| 2026-11-30 11:11:01 | 2026-11-30 11:34:35 | `7106` | **SUPERMX** | RM0.375 | RM0.365 | 27100 | RM-271.00 | **-2.67%** | Manual Cut Loss (Tiada C1 Rejection / Bukan First Trigger) |
