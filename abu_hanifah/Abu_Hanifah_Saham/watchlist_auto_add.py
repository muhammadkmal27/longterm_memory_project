"""Automatic morning watchlist updater for new Fresh Touch candidates."""

from __future__ import annotations

from datetime import datetime
import html
from pathlib import Path
import re
from typing import Any

from sync_bb_lines import (
    bb_at_price,
    compute_target_zone,
    fetch_tv_safe,
    get_prev_and_curr_bar,
    solve_exact_touch_price,
)
from study_indicators import calc_atr_pct, compute_rolling_bb_bars


def _aggregate_tf_candles(d1: dict[str, Any]) -> tuple[dict[Any, dict[str, Any]], dict[Any, dict[str, Any]]]:
    """Aggregate daily OHLCV bars into Weekly and Monthly candle dictionaries."""
    weekly: dict[Any, dict[str, Any]] = {}
    monthly: dict[Any, dict[str, Any]] = {}
    for t, o, h, l, c, v in zip(d1["t"], d1["o"], d1["h"], d1["l"], d1["c"], d1["v"]):
        dt = datetime.fromtimestamp(t)
        for tf_map, key in ((weekly, dt.isocalendar()[:2]), (monthly, (dt.year, dt.month))):
            if key not in tf_map:
                tf_map[key] = {"start_ts": t, "end_ts": t, "open": o, "high": h, "low": l, "close": c, "vol": v}
            else:
                bar = tf_map[key]
                bar["end_ts"] = t
                bar["high"] = max(bar["high"], h)
                bar["low"] = min(bar["low"], l)
                bar["close"] = c
                bar["vol"] += v
    return weekly, monthly

BASE_DIR = Path(__file__).resolve().parent
TARGETS_FILE = BASE_DIR / "watchlist_targets.py"
WATCHLIST_FILE = BASE_DIR / "watchlist_harian.md"
MALAY_DAYS = {
    "Monday": "Isnin", "Tuesday": "Selasa", "Wednesday": "Rabu",
    "Thursday": "Khamis", "Friday": "Jumaat", "Saturday": "Sabtu", "Sunday": "Ahad",
}


def clean_sector_label(raw: str) -> str:
    """Normalize HTML-escaped multiline screener sector text cleanly."""
    txt = html.unescape(str(raw or "")).splitlines()[0] if raw else ""
    return re.sub(r"\s+", " ", txt).strip() or "Shariah"


def evaluate_candidate_metrics(
    item: dict[str, Any],
    d1: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Compute Exact Touch, Rule 4 touches15, turnover, and Kajian Abu Hanifah status."""
    code = str(item.get("code", "")).strip()
    symbol = str(item.get("symbol", item.get("ticker", ""))).strip().upper()
    level = str(item.get("level", item.get("setup_type", ""))).strip()
    if not code or not symbol or not level:
        return None
    if d1 is None:
        d1 = fetch_tv_safe(code, "D", 1700, adjusted=True)
    if not d1 or not d1.get("c") or len(d1["c"]) < 90:
        return None

    w, m = _aggregate_tf_candles(d1)
    tf = "Monthly" if "Monthly" in level else "Weekly"
    band = "Lower BB" if "Lower" in level else "Mid BB"
    bars = compute_rolling_bb_bars(m if tf == "Monthly" else w)
    if not bars or len(bars) < 16:
        return None

    prev_c, curr_c, _, curr_l = get_prev_and_curr_bar(d1, tf)
    mid_now, low_now, _ = bb_at_price(prev_c, curr_c)
    bb_close = round(low_now if band == "Lower BB" else mid_now, 3)
    exact = solve_exact_touch_price(prev_c, band)
    t_low, t_high, line_val = compute_target_zone(exact)
    if curr_l <= line_val or line_val < 0.20:
        return None

    c, h, v = d1["c"], d1["h"], d1["v"]
    atr = calc_atr_pct(h, d1["l"], c, 14) or 0.0
    turnover = sum(c[i] * v[i] for i in range(-20, 0)) / 20.0
    if turnover < 10_000:
        return None

    touches15 = sum(
        1 for b in bars[-15:]
        if b["low"] <= (b["lower_bb"] if band == "Lower BB" else b["mid_bb"]) * 1.003
    )
    curr_b, prev3_b = bars[-1], bars[-4]
    cur_l = curr_b["lower_bb"] if band == "Lower BB" else curr_b["mid_bb"]
    pre_l = prev3_b["lower_bb"] if band == "Lower BB" else prev3_b["mid_bb"]
    slope3 = (cur_l - pre_l) / pre_l * 100.0 if pre_l > 0 else 0.0
    room = (curr_b["mid_bb"] - line_val) / line_val * 100.0 if band == "Lower BB" else (curr_b["upper_bb"] - line_val) / line_val * 100.0
    drop90 = (line_val - max(h[-90:])) / max(h[-90:]) * 100.0
    peak_tf = max(b["high"] for b in bars[-10:])
    drop_pk = (line_val - peak_tf) / peak_tf * 100.0

    fails: list[str] = []
    if turnover < 100_000:
        fails.append("Kurang Cair")
    if atr < 3.8:
        fails.append(f"ATR Perlahan {atr:.1f}%")
    if room < 14.0:
        fails.append(f"Ruang {room:.1f}%<14%")
    if drop90 > -24.0 and drop_pk > -18.0:
        fails.append("Drop Cetek")
    if band == "Mid BB" and slope3 < 0.8:
        fails.append(f"Cerun {slope3:+.1f}%")
    if band == "Lower BB" and slope3 < -2.5:
        fails.append(f"BB Menjunam {slope3:+.1f}%")

    kajian_ok = len(fails) == 0
    kajian_txt = "✅ **Lulus Kajian Abu Hanifah** *(Potensi ≥10%)*" if kajian_ok else f"❌ **Tak Lulus Kajian Abu Hanifah** *({', '.join(fails)})*"
    drop_raw = float(item.get("drop_pct", 0.0))
    dist_pct = round((curr_c - line_val) / line_val * 100.0, 1)

    return {
        "code": code,
        "symbol": symbol,
        "sector": clean_sector_label(item.get("sector", item.get("category", ""))),
        "level": level,
        "drop_pct_val": drop_raw,
        "drop_pct": f"{round(drop_raw):d}%",
        "curr_close": round(curr_c, 3),
        "target_low": t_low,
        "target_high": t_high,
        "line_val": line_val,
        "bb_close": bb_close,
        "dist_pct": dist_pct,
        "touches15": touches15,
        "fund_choice": str(item.get("fund_choice", "Tidak")),
        "fm_badge": str(item.get("fund_badge", "❌ **Tidak**")),
        "kajian_ok": kajian_ok,
        "kajian_txt": kajian_txt,
    }


def select_new_watchlist_candidates(
    pure_results: list[dict[str, Any]],
    existing_keys: set[tuple[str, str]] | None = None,
    d1_fetcher: Any = None,
) -> list[dict[str, Any]]:
    """Select qualifying Fresh Touch setups (even if Tak Lulus Kajian / Bukan Fund Mgr)."""
    seen_keys = set(existing_keys or ())
    best_by_code: dict[str, dict[str, Any]] = {}
    for item in pure_results:
        code = str(item.get("code", "")).strip()
        lvl = str(item.get("level", item.get("setup_type", ""))).strip()
        if not code or (code, lvl) in seen_keys:
            continue
        drop_val = float(item.get("drop_pct", 0.0))
        is_fm = str(item.get("fund_choice", "")) == "Ya"
        near_heavy = drop_val <= -28.0 and float(item.get("dist_pct", 99.0)) < 8.0
        if drop_val > -30.0 and not is_fm and not near_heavy:
            continue
        d1 = d1_fetcher(code) if d1_fetcher else None
        cand = evaluate_candidate_metrics(item, d1=d1)
        if not cand:
            continue
        if cand["touches15"] > 0 and not is_fm:
            continue
        prev = best_by_code.get(code)
        if prev is None or cand["dist_pct"] < prev["dist_pct"]:
            best_by_code[code] = cand
    return sorted(best_by_code.values(), key=lambda x: x["dist_pct"])


def append_targets_to_py(
    candidates: list[dict[str, Any]],
    targets_path: Path | None = None,
    tag_label: str | None = None,
) -> int:
    """Append new targets into watchlist_targets.py without duplicating existing entries."""
    path = targets_path or TARGETS_FILE
    text = path.read_text(encoding="utf-8")
    existing_keys = set(re.findall(r'"code":\s*"(\d{4})"[^}]*"level":\s*"([^"]+)"', text))
    existing_lulus = set(re.findall(r'\("(\d{4})",\s*"([^"]+)"\)', text))

    new_cands = [c for c in candidates if (c["code"], c["level"]) not in existing_keys]
    if not new_cands:
        return 0

    lbl = tag_label or datetime.now().strftime("%d/%m/%Y")
    new_lulus = [(c["code"], c["level"]) for c in new_cands if c.get("kajian_ok") and (c["code"], c["level"]) not in existing_lulus]
    if new_lulus:
        lulus_pairs = ", ".join(f'("{c}", "{lvl}")' for c, lvl in new_lulus)
        lulus_block = f"    # Verified Morning Shariah Scan candidates ({lbl} — Fresh Touch + Lulus Kajian)\n    {lulus_pairs},\n}}"
        text = re.sub(r"\n\}", f"\n{lulus_block}", text, count=1)

    target_lines = [f"    # New verified Morning Shariah Scan candidates ({lbl} — Kriteria Setup Penuh)"]
    for c in new_cands:
        target_lines.append(
            f'    {{"symbol": "{c["symbol"]}", "code": "{c["code"]}", "target_low": {c["target_low"]:.3f}, '
            f'"target_high": {c["target_high"]:.3f}, "level": "{c["level"]}", "line_val": {c["line_val"]:.3f}, '
            f'"drop_pct": "{c["drop_pct"]}", "sasaran": "Sasaran 1"}},'
        )
    idx = text.rfind("]")
    if idx != -1:
        text = text[:idx] + "\n".join(target_lines) + "\n" + text[idx:]
    path.write_text(text, encoding="utf-8")
    return len(new_cands)


def upsert_candidates_into_watchlist_md(
    candidates: list[dict[str, Any]],
    md_path: Path | None = None,
    now_dt: datetime | None = None,
) -> int:
    """Insert new candidates into watchlist_harian.md, sort by distance, and update totals."""
    target = md_path or WATCHLIST_FILE
    if not target.exists():
        return 0
    dt = now_dt or datetime.now()
    day_bm = MALAY_DAYS.get(dt.strftime("%A"), dt.strftime("%A"))
    sess_lbl = "Pasca Pasaran" if dt.hour >= 17 else ("Sesi Petang" if dt.hour >= 12 else "Sesi Pagi")

    table_rows, out_lines, existing_keys, insert_at = [], [], set(), None
    for line in target.read_text(encoding="utf-8").splitlines():
        if line.startswith("* **Tarikh Pemantauan**:"):
            out_lines.append(f"* **Tarikh Pemantauan**: {dt:%Y-%m-%d} *({sess_lbl} {day_bm} `W{dt.isocalendar()[1]:02d}` — Dikemas Kini `{dt:%H:%M}`)*")
            continue
        if line.startswith("|") and len(cols := [c.strip() for c in line.split("|")[1:-1]]) >= 10 and re.fullmatch(r"`?\d{4}`?", cols[0]):
            if insert_at is None:
                insert_at = len(out_lines)
            key = (cols[0].strip("` "), cols[4].replace("**", "").strip())
            existing_keys.add(key)
            m_d = re.search(r"([+-]?[0-9.]+)%", cols[7])
            dist = float(m_d.group(1)) if m_d else 999.0
            table_rows.append((dist, dist < 8.0 and "Sudah Sentuh" not in cols[7], cols[9].startswith("✅"), cols[10].startswith("✅") if len(cols) >= 11 else False, line))
            continue
        out_lines.append(line)

    added = 0
    for c in candidates:
        key = (c["code"], c["level"])
        if key in existing_keys:
            continue
        existing_keys.add(key)
        dist = float(c["dist_pct"])
        near = dist < 8.0
        dist_cell = f"🟢 **Dah Dekat** ({dist:+.1f}%)" if near else f"🟡 **Masih Jauh** ({dist:+.1f}%)"
        row = (
            f"| `{c['code']}` | **{c['symbol']}** | {clean_sector_label(c['sector'])} | Sasaran 1 | **{c['level']}** | "
            f"**RM{c['line_val']:.3f}** *(Kini: {c['bb_close']:.3f})* | RM{c['curr_close']:.3f} | {dist_cell} | "
            f"Baru Ditambah ({dt:%d/%m}) | {c['kajian_txt']} | {c['fm_badge']} |"
        )
        table_rows.append((dist, near, bool(c["kajian_ok"]), c["fm_badge"].startswith("✅"), row))
        added += 1

    if insert_at is not None:
        table_rows.sort(key=lambda x: x[0])
        total_cnt = len(table_rows)
        near_cnt = sum(1 for x in table_rows if x[1])
        kaj_pass = sum(1 for x in table_rows if x[2])
        fm_yes = sum(1 for x in table_rows if x[3])
        out_lines[insert_at:insert_at] = [r[4] for r in table_rows]
        for i, ln in enumerate(out_lines):
            if ln.startswith("## 🟢 Kaunter Dipantau"):
                out_lines[i] = f"## 🟢 Kaunter Dipantau (Zon Sasaran Belian — {total_cnt} Sasaran Fresh Touch Aktif | {near_cnt} Dah Dekat)"
            elif ln.startswith("> - Kolum **Kriteria Kajian Abu Hanifah**"):
                out_lines[i] = f"> - Kolum **Kriteria Kajian Abu Hanifah** menilai potensi keupayaan kaunter untuk membuat **rebound `≥ 10%`** (**{kaj_pass} Lulus / {total_cnt - kaj_pass} Tak Lulus**)."
            elif ln.startswith("> - Kolum **Pilihan Fund Managers**"):
                out_lines[i] = re.sub(r"\(\*\*\d+\s+Ya\s*/\s*\d+\s+Tidak\*\*\)\.", f"(**{fm_yes} Ya / {total_cnt - fm_yes} Tidak**).", ln)

    target.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    return added


def auto_add_morning_candidates(
    pure_results: list[dict[str, Any]],
    existing_targets: list[dict[str, Any]] | None = None,
    md_path: Path | None = None,
    targets_path: Path | None = None,
    rebuild_docs: bool = True,
    now_dt: datetime | None = None,
) -> list[dict[str, Any]]:
    """Filter qualifying fresh setups and automatically insert them into watchlist files."""
    existing_keys = {(str(t["code"]).strip(), str(t["level"]).strip()) for t in (existing_targets or [])}
    selected = select_new_watchlist_candidates(pure_results, existing_keys=existing_keys)
    if not selected:
        return []
    append_targets_to_py(selected, targets_path=targets_path)
    upsert_candidates_into_watchlist_md(selected, md_path=md_path, now_dt=now_dt)
    if rebuild_docs:
        from generate_watchlist_docx import build_watchlist_docx
        from fund_manager_study import generate_all_fund_reports

        build_watchlist_docx(md_path)
        generate_all_fund_reports(apply_watchlist=False, build_history=True)
    return selected
