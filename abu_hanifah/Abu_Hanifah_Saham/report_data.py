"""Collect, merge, and update historical & daily trade performance for teacher's report."""

import json
import re
from datetime import datetime
from pathlib import Path

from sync_bb_lines import fetch_tv_safe

BASE_DIR = Path(__file__).resolve().parent
DONE_FILE = BASE_DIR / "done_watchlist.md"
WATCHLIST_FILE = BASE_DIR / "watchlist_harian.md"
REPORT_DB_FILE = BASE_DIR / "report_trades.json"

MALAY_DAYS = {
    "Monday": "Isnin",
    "Tuesday": "Selasa",
    "Wednesday": "Rabu",
    "Thursday": "Khamis",
    "Friday": "Jumaat",
    "Saturday": "Sabtu",
    "Sunday": "Ahad",
}


def detect_qr_season(date_str: str) -> str:
    """Identify Bursa Malaysia quarterly reporting months (Feb, May, Aug, Nov)."""
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    if dt.month in (2, 5, 8, 11):
        if dt.day >= 18:
            return f"Ya (Puncak Musim QR Suku {_qr_label(dt.month)})"
        return f"Ya (Awal Musim QR Suku {_qr_label(dt.month)})"
    return "Luar Musim QR"


def _qr_label(month: int) -> str:
    return {2: "Q4", 5: "Q1", 8: "Q2", 11: "Q3"}.get(month, "")


def parse_done_watchlist_records() -> list:
    """Parse completed TP trades archived in done_watchlist.md."""
    records = []
    if not DONE_FILE.exists():
        return records
    text = DONE_FILE.read_text(encoding="utf-8")
    for line in text.splitlines():
        if "✅ Capai TP" not in line:
            continue
        m = re.match(
            r"\|\s*(\d{4}-\d{2}-\d{2})\s*\|\s*([^|]+)\|\s*`(\d{4})`\s*\|\s*\*\*([^*]+)\*\*\s*\|"
            r"\s*([^|]+)\|\s*RM([0-9.]+)\s*\|\s*([^|]+)\|\s*\*\*([+0-9.%]+)\*\*\s*\|",
            line,
        )
        if m:
            dt_str = m.group(1)
            time_raw = re.sub(r"[*]", "", m.group(2)).strip()
            tm_m = re.search(r"(\d{2}:\d{2})", time_raw)
            time_hm = tm_m.group(1) if tm_m else "09:30"
            lvl_clean = re.sub(r"[*]", "", m.group(5)).split("(")[0].strip()
            tp_pct = float(m.group(8).replace("%", "").replace("+", ""))
            tp_m = re.search(r"RM([0-9.]+)", m.group(7))
            tp_val = float(tp_m.group(1)) if tp_m else float(m.group(6))
            records.append({
                "id": f"{dt_str}_{m.group(3)}_{lvl_clean}",
                "date": dt_str,
                "time": time_hm,
                "code": m.group(3),
                "ticker": m.group(4).strip(),
                "level": lvl_clean,
                "entry_price": float(m.group(6)),
                "recorded_tp_price": tp_val,
                "recorded_tp_pct": tp_pct,
                "source": "done_watchlist",
            })
    return records


def parse_watchlist_5m_touches() -> list:
    """Parse genuine 5m BB line touches logged in watchlist_harian.md (excluding false early alerts)."""
    records = []
    if not WATCHLIST_FILE.exists():
        return records
    text = WATCHLIST_FILE.read_text(encoding="utf-8")
    # 1. Read table rows marked Sentuh DD/MM @ RMx.xxx (HH:MM)
    date_prefix = "2026-11-"
    year_m = re.search(r"\*\*Tarikh Pemantauan\*\*:\s*(\d{4}-\d{2})-", text)
    if year_m:
        date_prefix = year_m.group(1) + "-"
    for line in text.splitlines():
        if "Sentuh " not in line or not line.startswith("|"):
            continue
        cols = [c.strip() for c in line.split("|")[1:-1]]
        if len(cols) < 9:
            continue
        code = cols[0].strip("` ")
        ticker = cols[1].replace("**", "").strip()
        level = cols[4].replace("**", "").strip()
        status_col = cols[8]
        sm = re.search(r"Sentuh\s+(\d{2})/(\d{2})\s*@\s*RM([0-9.]+)\s*\((\d{2}:\d{2})\)", status_col)
        if sm:
            day_str = f"{date_prefix[:5]}{sm.group(2)}-{sm.group(1)}"
            records.append({
                "id": f"{day_str}_{code}_{level}",
                "date": day_str,
                "time": sm.group(4),
                "code": code,
                "ticker": ticker,
                "level": level,
                "entry_price": float(sm.group(3)),
                "source": "watchlist_touch",
            })
    # Also include 25 Nov done_watchlist touches if any
    if DONE_FILE.exists():
        dtext = DONE_FILE.read_text(encoding="utf-8")
        if "2026-11-25 14:3" in dtext or "2026-11-25 14:46" in dtext:
            records.append({"id": "2026-11-25_0208_Mid BB Monthly", "date": "2026-11-25", "time": "14:31", "code": "0208", "ticker": "GREATEC", "level": "Mid BB Monthly", "entry_price": 2.082, "source": "done_log_25"})
    return records


def _compute_pre_rebound_window(d1m, touch_dt: datetime, entry: float, is_done: bool = False):
    """Evaluate 1m bars starting at exact touch (low<=entry), taking rebound ONLY from next 5m block."""
    if not d1m or not d1m.get("t"):
        return entry, entry, entry, entry, touch_dt.strftime("%H:%M")

    ts_search = int(touch_dt.replace(hour=9, minute=0).timestamp())
    # Find exact 1m touch bar (low <= entry) on the touch date
    start_idx = next((i for i, (t, l) in enumerate(zip(d1m["t"], d1m["l"])) if t >= ts_search and l <= entry), None)
    if start_idx is None:
        ts_start = int(touch_dt.timestamp())
        start_idx = next((i for i, t in enumerate(d1m["t"]) if t >= ts_start), len(d1m["t"]) - 1)

    win_days = 2 if is_done else 5
    ts_limit = d1m["t"][start_idx] + win_days * 86400
    bars = [(t, o, h, l, c) for t, o, h, l, c in zip(d1m["t"][start_idx:], d1m["o"][start_idx:], d1m["h"][start_idx:], d1m["l"][start_idx:], d1m["c"][start_idx:]) if t <= ts_limit]
    if not bars:
        return entry, entry, entry, entry, touch_dt.strftime("%H:%M")

    # Skip pre-touch High inside the falling 5m candle block! Start rebound peak search at next 5m boundary.
    reb_start = next((i for i in range(1, len(bars)) if datetime.fromtimestamp(bars[i][0]).minute % 5 == 0), 1 if len(bars) > 1 else 0)
    peak_idx, max_h = reb_start, bars[reb_start][2] if bars[reb_start][1] <= entry else bars[reb_start][2]
    for i in range(reb_start, len(bars)):
        if bars[i][2] > max_h:
            max_h, peak_idx = bars[i][2], i

    low_before_peak = min(entry, *(b[3] for b in bars[: peak_idx + 1]))
    low_overall = min(entry, *(b[3] for b in bars))
    exact_hhmm = datetime.fromtimestamp(bars[0][0]).strftime("%H:%M")
    return max_h, low_before_peak, low_overall, bars[-1][4], exact_hhmm


def refresh_trade_metrics(trades: list) -> list:
    """Fetch 1m (fallback 5m) & Daily prices to measure true post-touch rebound%, Low% before rebound, and T+2/T+3."""
    cache_intraday, cached = {}, {}
    enriched = []
    for tr in trades:
        code = tr["code"]
        if code not in cache_intraday:
            cache_intraday[code] = fetch_tv_safe(code, "1", 10) or fetch_tv_safe(code, "5", 14)
            cached[code] = fetch_tv_safe(code, "D", 45)
        d1m, d1 = cache_intraday[code], cached[code]
        touch_dt = datetime.strptime(f"{tr['date']} {tr['time']}", "%Y-%m-%d %H:%M")
        entry = tr["entry_price"]
        is_done = tr.get("source") == "done_watchlist"

        res = _compute_pre_rebound_window(d1m, touch_dt, entry, is_done)
        max_h, low_before, low_overall, last_c, exact_hm = res
        reb_pct = round((max_h - entry) / entry * 100.0, 2)
        dd_before_pct = round((low_before - entry) / entry * 100.0, 2)
        dd_overall_pct = round((low_overall - entry) / entry * 100.0, 2)

        if tr.get("recorded_tp_pct") and tr["recorded_tp_pct"] >= 10.0:
            reb_pct = max(reb_pct, tr["recorded_tp_pct"])
            max_h = max(max_h, tr.get("recorded_tp_price", max_h))

        # Check T+2 / T+3 contra settlement pressure (Vol T-2 or T-3 >= 1.5x avg 20d)
        t2_t3_flag = "Normal"
        vol_t2, vol_t3, vol_t0 = 0.0, 0.0, 0.0
        if d1 and d1.get("t"):
            dates_d = [datetime.fromtimestamp(t).strftime("%Y-%m-%d") for t in d1["t"]]
            idx = next((i for i, ds in enumerate(dates_d) if ds == tr["date"]), len(dates_d) - 1)
            base_v = d1["v"][max(0, idx - 22) : max(1, idx - 2)]
            avg_v = sum(base_v) / len(base_v) if base_v else 1.0
            vol_t2 = round(d1["v"][idx - 2] / avg_v, 1) if idx >= 2 and avg_v > 0 else 0.0
            vol_t3 = round(d1["v"][idx - 3] / avg_v, 1) if idx >= 3 and avg_v > 0 else 0.0
            vol_t0 = round(d1["v"][idx] / avg_v, 1) if avg_v > 0 else 0.0
            if vol_t2 >= 1.5 or vol_t3 >= 1.5:
                t2_t3_flag = f"Aktif T+2/T+3 (Vol T-3:{vol_t3}x, T-2:{vol_t2}x)"

        # Classify outcome cleanly (account for same-day vs >1 day elapsed)
        last_dt_str = datetime.fromtimestamp(d1m["t"][-1]).strftime("%Y-%m-%d") if (d1m and d1m.get("t")) else tr["date"]
        if reb_pct >= 10.0:
            status = "Berjaya Rebound (>=10%)"
        elif dd_overall_pct <= -8.0:
            status = f"Gagal / Tembus ({dd_overall_pct:.1f}% slps pantul)"
        elif tr["date"] == last_dt_str:
            status = "Baru Sentuh (Pantau Lanjutan)"
        elif reb_pct >= 4.0:
            status = "Rebound Separa (<10%)"
        else:
            status = "Gagal / Rebound Lemah (<4%)"

        day_bm = MALAY_DAYS.get(touch_dt.strftime("%A"), touch_dt.strftime("%A"))
        enriched.append({
            **tr,
            "time": exact_hm,
            "day_bm": day_bm,
            "qr_season": detect_qr_season(tr["date"]),
            "t2_t3_context": t2_t3_flag,
            "vol_t0": vol_t0,
            "max_high": round(max_h, 3),
            "rebound_pct": reb_pct,
            "min_low": round(low_before, 3),
            "drawdown_pct": dd_before_pct,
            "low_overall_pct": dd_overall_pct,
            "last_close": round(last_c, 3),
            "status": status,
        })
    return enriched


def sync_report_database() -> list:
    """Merge existing JSON log with done_watchlist and watchlist_harian, deduplicating consecutive days."""
    existing = {}
    if REPORT_DB_FILE.exists():
        for r in json.loads(REPORT_DB_FILE.read_text(encoding="utf-8")):
            existing[r["id"]] = r

    incoming = sorted(parse_done_watchlist_records() + parse_watchlist_5m_touches(), key=lambda x: (x["date"], x["time"]))
    for r in incoming:
        # Skip duplicate touch on same (code, level) within 5 days of an earlier recorded touch
        is_dup = False
        r_dt = datetime.strptime(r["date"], "%Y-%m-%d")
        for eid, er in existing.items():
            if er["code"] == r["code"] and er["level"] == r["level"]:
                e_dt = datetime.strptime(er["date"], "%Y-%m-%d")
                if 0 < (r_dt - e_dt).days <= 5:
                    is_dup = True
                    break
        if is_dup:
            continue
        if r["id"] not in existing:
            existing[r["id"]] = r
        else:
            existing[r["id"]].update({k: v for k, v in r.items() if k in ("entry_price", "time", "recorded_tp_pct", "recorded_tp_price")})

    merged = sorted(existing.values(), key=lambda x: (x["date"], x["time"], x["ticker"]))
    refreshed = refresh_trade_metrics(merged)
    REPORT_DB_FILE.write_text(json.dumps(refreshed, indent=2), encoding="utf-8")
    return refreshed
