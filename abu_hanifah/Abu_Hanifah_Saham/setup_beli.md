# 🛒 Peraturan Setup Beli & Jual Automatik (TradingView Paper Trading)

Fail ini mengawal sistem **Auto-Buy & Auto-Sell** pada akaun Paper Trading TradingView **`Stock Paper Trade BBMTF`**.  
Tetapan di bawah dikemas kini terus berdasarkan ajaran **Setup Beli & Money Management Tuan (29/11/2026)**.

---

## ⚙️ Tetapan Teknikal & Money Management Rasmi

```json
{
  "paper_account": "Stock Paper Trade BBMTF",
  "currency": "MYR",
  "initial_capital_rm": 100000.0,
  "auto_trade_enabled": true,
  "dry_run_only": false,
  "require_watchlist_triggered": true,
  "require_kajian_lulus": false,
  "allow_levels": [
    "Mid BB Monthly",
    "Lower BB Weekly",
    "Mid BB Weekly",
    "Lower BB Monthly"
  ],
  "capital_per_trade_rm": 10000.0,
  "min_capital_per_trade": true,
  "round_lot_mode": "ceil_to_min_capital",
  "max_open_positions": 5,
  "max_trades_per_day": 5,
  "bursa_lot_size": 100,
  "stop_loss_pct": 5.0,
  "take_profit_pct": 10.0,
  "risk_reward_ratio": 2.0,
  "auto_sell_on_tp_sl": true,
  "trading_windows": [
    ["09:00", "12:30"],
    ["14:30", "16:50"]
  ],
  "require_5m_confirmation": true,
  "entry_candle_timeframe": "5",
  "min_lower_wick_ticks": 1,
  "require_close_above_line": true,
  "min_entry_price_rm": 0.20,
  "notes_status": "AKTIF_SETUP_RASMI"
}
```

---

## 📋 Syarat Wajib Setup Beli *(Watchlist Triggered + 5m Candle Rejection)*

1. **Sumber Kaunter**: Kaunter aktif di dalam `watchlist_harian.md` / `main.py` yang menyentuh garisan BB tepat (*Exact Touch*, *Dividend Adjustment ON*).
2. **Syarat Lilin Pertama (`Candle #1 @ 5 Minit`) — *Wajib Candle Rejection & Bertahan Di Atas Garisan***:
   * Semasa lilin `5m` pertama (*Candle #1*) menyentuh garisan BB sasaran, enjin **tunggu sehingga lilin `5m` tersebut siap menutup** (cth: lilin `09:45` tutup pada `09:50`).
   * Lilin `Candle #1` tersebut **MESTI memenuhi kedua-dua syarat penolakan ini serentak**:
     1. **Ada *lower shadow* (bayang di bawah badan lilin)** yang menandakan penolakan harga naik daripada paras rendah:
        $$\text{Lower Shadow} = \min(\text{Open}, \text{Close}) - \text{Low} > 0$$
     2. **Ditutup tanpa memecah garisan BB ke bawah**: harga penutupan `Candle #1` mesti bertahan sekurang-kurangnya pada atau di atas garisan BB sasaran (`Close >= line_val`).
   * Jika `Close == Low` *(tiada bayang bawah)* **ATAU** `Close < line_val` *(lilin tembus dan ditutup di bawah garisan sokongan BB — contohnya garisan BB `RM1.00`, buka `RM1.00`, jatuh `RM0.94`, tutup `RM0.95`)*, isyarat **DITOLAK / DIBATALKAN & TIDAK BELI**.
3. **Waktu Masuk Beli (`Candle #2 @ 5 Minit`)**:
   * Sebaik sahaja `Candle #1` ditutup dengan *candle rejection* sah, sistem menghantar pesanan **Auto-Buy pada `Candle #2` (`5m`)** secara serta-merta di **`Stock Paper Trade BBMTF`**.

---

## 💰 Money Management, Duit Buffer & Auto-Jual (`SL` + `TP` Serentak)

* **Nisbah Risk & Reward (`R:R`)**: **`1 : 2`**
* **Modal Minimum Per Dagangan**: **`>= RM10,000`** dibundarkan **ke atas (`ceil` / tambah `+1 lot`)** kepada gandaan board-lot Bursa Malaysia (`100` unit) sekiranya kiraan asal berada di bawah `RM10,000` *(contoh: pada `RM2.05`, `48 lot = RM9,840` dinaikkan kepada `49 lot = 4,900 unit = RM10,045.00`)*.
* **Stop Loss / Cut Loss (`SL`)**: **`-5.0%` (`-RM500` setiap dagangan)**
* **Take Profit (`TP`)**: **`+10.0%` (`+RM1,000` setiap dagangan)**
* **Pesanan Serentak (*Bracket Order*)**: Setiap pesanan Beli automatik wajib menyertakan kedua-dua **`Take Profit (+10%)`** dan **`Stop Loss (-5%)`** serentak di panel pesanan TradingView.
* **Perlindungan Duit Buffer**: Had serentak dikekalkan pada maksimum `5` posisi (`RM50,000` daripada modal `RM100,000`) supaya sekurang-kurangnya **`RM50,000` baki buffer** sentiasa tersedia untuk mengekalkan saiz posisi `RM10,000` yang konsisten.
