"""Markdown synchronization helpers for watchlist_harian.md."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import re
from typing import Any

MALAY_DAYS = {
    "Monday": "Isnin",
    "Tuesday": "Selasa",
    "Wednesday": "Rabu",
    "Thursday": "Khamis",
    "Friday": "Jumaat",
    "Saturday": "Sabtu",
    "Sunday": "Ahad",
}


def apply_updates_to_watchlist_md(
    results: list[dict[str, Any]],
    md_path: Path,
    now_dt: datetime | None = None,
) -> int:
    """Sync watchlist_harian.md BB lines, closing prices, distances, and date header."""
    if not md_path.exists():
        return 0
    dt = now_dt or datetime.now()
    day_bm = MALAY_DAYS.get(dt.strftime("%A"), dt.strftime("%A"))
    sess_lbl = "Pasca Pasaran" if dt.hour >= 17 else ("Sesi Petang" if dt.hour >= 12 else "Sesi Pagi")
    res_map = {(str(r["code"]).strip(), str(r["level"]).strip()): r for r in results if not r.get("skipped")}

    table_rows, out_lines, insert_at, updated = [], [], None, 0
    for line in md_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("* **Tarikh Pemantauan**:"):
            out_lines.append(
                f"* **Tarikh Pemantauan**: {dt:%Y-%m-%d} *({sess_lbl} {day_bm} `W{dt.isocalendar()[1]:02d}` — Dikemas Kini `{dt:%H:%M}`)*"
            )
            continue
        if line.startswith("|") and len(cols := [c.strip() for c in line.split("|")[1:-1]]) >= 10 and re.fullmatch(r"`?\d{4}`?", cols[0]):
            if insert_at is None:
                insert_at = len(out_lines)
            r = res_map.get((cols[0].strip("` "), cols[4].replace("**", "").strip()))
            if r and "Sudah Sentuh" not in cols[7] and "Sentuh " not in cols[8]:
                new_lv, bbc, curr_px = r["new_line"], r["bb_close"], r["curr_close"]
                dist = (curr_px - new_lv) / new_lv * 100.0 if new_lv > 0 else 999.0
                cols[5] = f"**RM{new_lv:.3f}** *(Kini: {bbc:.3f})*"
                cols[6] = f"RM{curr_px:.3f}"
                cols[7] = f"🟢 **Dah Dekat** ({dist:+.1f}%)" if dist < 8.0 else f"🟡 **Masih Jauh** ({dist:+.1f}%)"
                if cols[8].startswith("Baru Ditambah") and dt.strftime("%d/%m") != "30/11":
                    cols[8] = "🟡 Menghampiri"
                updated += 1
            else:
                m_d = re.search(r"([+-]?[0-9.]+)%", cols[7])
                dist = float(m_d.group(1)) if m_d else 999.0
            table_rows.append((dist, dist < 8.0 and "Sudah Sentuh" not in cols[7], "| " + " | ".join(cols) + " |"))
            continue
        if "Belum ada sentuhan baharu hari ini" in line:
            out_lines.append(re.sub(r"hari ini \d{2}/\d{2}", f"hari ini {dt:%d/%m}", line))
            continue
        out_lines.append(line)

    if insert_at is not None:
        table_rows.sort(key=lambda x: x[0])
        near_cnt = sum(1 for _, n, _ in table_rows if n)
        out_lines[insert_at:insert_at] = [row for _, _, row in table_rows]
        for i, ln in enumerate(out_lines):
            if ln.startswith("## 🟢 Kaunter Dipantau"):
                out_lines[i] = f"## 🟢 Kaunter Dipantau (Zon Sasaran Belian — {len(table_rows)} Sasaran Fresh Touch Aktif | {near_cnt} Dah Dekat)"
                break
    md_path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    return updated
