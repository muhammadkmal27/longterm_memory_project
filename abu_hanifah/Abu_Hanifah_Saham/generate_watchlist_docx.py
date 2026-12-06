"""Generate clean Microsoft Word watchlist.docx for the trading teacher (without internal Kajian column)."""

import argparse
from decimal import Decimal, ROUND_HALF_UP
import re
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

from generate_report import _format_table_header, _set_cell_bg

BASE_DIR = Path(__file__).resolve().parent
WATCHLIST_MD = BASE_DIR / "watchlist_harian.md"
WATCHLIST_DOCX = BASE_DIR / "watchlist.docx"

EMOJI_CLEAN_RE = re.compile(r"[🟢🟡🔴🚨✅❌⏳📋🏆🔔]+")


def _clean_cell(text: str) -> str:
    """Strip markdown emphasis, backticks, and decorative emojis for Word output."""
    cleaned = text.replace("**", "").replace("*", "").replace("`", "")
    cleaned = EMOJI_CLEAN_RE.sub("", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def round_to_visual_tick(price: float) -> float:
    """Round visual chart BB price to nearest 0.005 step (e.g. 2.016 -> 2.015)."""
    step = Decimal("0.005")
    q = (Decimal(str(price)) / step).to_integral_value(rounding=ROUND_HALF_UP)
    return float(q * step)


def _format_visual_bb_and_dist(line_cell: str, curr_cell: str, dist_raw: str, status_raw: str, is_touched: bool):
    """Extract single visual BB value (Kini when present), round to 0.005, and recompute distance."""
    kini_m = re.search(r"Kini:\s*([0-9.]+)", line_cell)
    main_m = re.search(r"RM([0-9.]+)", line_cell)
    curr_m = re.search(r"RM([0-9.]+)", curr_cell)

    raw_bb = float(kini_m.group(1)) if kini_m else (float(main_m.group(1)) if main_m else None)
    curr_val = float(curr_m.group(1)) if curr_m else None
    if raw_bb is None:
        return line_cell, dist_raw, status_raw, ("Dah Dekat" in dist_raw), 999.0

    rounded_bb = round_to_visual_tick(raw_bb)
    line_str = f"RM{rounded_bb:.3f}"
    clean_status = re.sub(r"@\s*RM[0-9.]+", f"@ {line_str}", status_raw) if is_touched else status_raw

    if curr_val is None or rounded_bb <= 0:
        return line_str, dist_raw, clean_status, ("Dah Dekat" in dist_raw), 999.0

    dist_pct = (curr_val - rounded_bb) / rounded_bb * 100.0
    if is_touched:
        dist_txt = "Sudah Sentuh" if dist_pct < 2.0 else f"Sudah Sentuh ({dist_pct:+.1f}%)"
        return line_str, dist_txt, clean_status, False, dist_pct

    is_near = dist_pct < 8.0
    label = "Dah Dekat" if is_near else "Masih Jauh"
    return line_str, f"{label} ({dist_pct:+.1f}%)", clean_status, is_near, dist_pct


def parse_watchlist_targets(md_path: Path | None = None) -> tuple[str, list[dict]]:
    """Parse watchlist targets using single rounded visual BB prices, excluding Kajian Abu Hanifah."""
    path = md_path or WATCHLIST_MD
    text = path.read_text(encoding="utf-8")
    date_m = re.search(r"\*\*Tarikh Pemantauan\*\*:\s*([0-9-]+)", text)
    ref_date = date_m.group(1) if date_m else datetime.now().strftime("%Y-%m-%d")

    targets = []
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cols = [c.strip() for c in line.split("|")[1:-1]]
        if len(cols) >= 9 and re.fullmatch(r"`?\d{4}`?", cols[0]):
            line_cell = _clean_cell(cols[5])
            curr_cell = _clean_cell(cols[6])
            dist_raw = _clean_cell(cols[7])
            status_raw = _clean_cell(cols[8])
            fm_raw = _clean_cell(cols[10]) if len(cols) >= 11 else "-"
            fm_label = "Ya" if fm_raw.startswith("Ya") else ("Tidak" if fm_raw.startswith("Tidak") else "-")
            is_touched = "Sudah Sentuh" in dist_raw or "Sentuh " in status_raw
            line_str, dist_str, clean_status, is_near, dist_pct = _format_visual_bb_and_dist(
                line_cell, curr_cell, dist_raw, status_raw, is_touched
            )
            targets.append({
                "code": _clean_cell(cols[0]),
                "ticker": _clean_cell(cols[1]),
                "sector": _clean_cell(cols[2]),
                "sasaran": _clean_cell(cols[3]),
                "level": _clean_cell(cols[4]),
                "line_price": line_str,
                "curr_price": curr_cell,
                "dist": dist_str,
                "dist_pct": dist_pct,
                "status": clean_status,
                "fund_manager": fm_label,
                "is_touched": is_touched,
                "is_near": is_near,
            })
    return ref_date, targets


def _add_targets_table(doc: Document, items: list[dict]) -> None:
    """Render a cleanly formatted Word table of watchlist stocks."""
    headers = [
        "Kod", "Kaunter", "Sektor", "Sasaran", "Aras BB Khusus",
        "Paras Garisan BB", "Harga Penutup", "Jarak & Status", "Pilihan Fund Managers",
    ]
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    _format_table_header(table.rows[0], headers)

    for item in items:
        cells = table.add_row().cells
        status_txt = f"{item['dist']}\n{item['status']}" if item["status"] and item["status"] != "Menghampiri" else item["dist"]
        fm_val = item.get("fund_manager", "-")
        vals = [
            item["code"], item["ticker"], item["sector"], item["sasaran"],
            item["level"], item["line_price"], item["curr_price"], status_txt, fm_val,
        ]
        for idx, val in enumerate(vals):
            p = cells[idx].paragraphs[0]
            if idx in (0, 3, 5, 6, 8):
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(val)
            run.font.size = Pt(8)
            if idx == 1 or (idx == 8 and val == "Ya"):
                run.bold = True
            if idx == 7:
                if item["is_touched"]:
                    _set_cell_bg(cells[idx], "D9EAD3")
                elif item["is_near"]:
                    _set_cell_bg(cells[idx], "FFF2CC")
            elif idx == 8 and val == "Ya":
                _set_cell_bg(cells[idx], "D9EAD3")


def build_watchlist_docx(md_path: Path | None = None, output_path: Path | None = None) -> tuple[Path, int]:
    """Generate clean Microsoft Word watchlist.docx for teacher review."""
    ref_date, targets = parse_watchlist_targets(md_path)
    active = sorted((t for t in targets if not t["is_touched"]), key=lambda x: x["dist_pct"])
    near_cnt = sum(1 for t in active if t["is_near"])
    far_cnt = len(active) - near_cnt

    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Inches(0.55)
        sec.bottom_margin = Inches(0.55)
        sec.left_margin = Inches(0.5)
        sec.right_margin = Inches(0.5)

    title = doc.add_heading("Senarai Watchlist Saham Patuh Syariah — Teknik BBMTF", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta.add_run(
        f"Tarikh Rujukan: {ref_date}  |  Strategi: Teknik BBMTF — Fresh Touch Mid BB & Lower BB (Weekly & Monthly)  |  Dividend Adjustment ON"
    ).font.size = Pt(9.5)

    # 1. Summary KPI Table
    doc.add_heading("1. Ringkasan Watchlist Semasa", level=1)
    t_sum = doc.add_table(rows=2, cols=3)
    t_sum.style = "Table Grid"
    _format_table_header(t_sum.rows[0], ["Jumlah Sasaran Aktif", "Menghampiri (Dah Dekat)", "Masih Jauh"])
    for idx, val in enumerate([str(len(active)), str(near_cnt), str(far_cnt)]):
        p = t_sum.rows[1].cells[idx].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(val)
        r.bold = True
        r.font.size = Pt(9.5)

    # 2. Active Untouched Fresh Touch Targets
    doc.add_heading(f"2. Senarai Sasaran Aktif (Menunggu Fresh Touch — {len(active)} Sasaran)", level=1)
    _add_targets_table(doc, active)

    doc.add_heading("Nota Kaedah Penapisan", level=1)
    for note in [
        "1. Pemilihan kaunter berasaskan saham patuh Syariah yang mengalami penurunan ketara dari paras puncak dan sedang menghampiri garisan sokongan Mid BB atau Lower BB pada carta Weekly / Monthly.",
        "2. Hanya sentuhan pertama kali (Fresh Touch) selepas perubahan kitaran dipilih — sebarang kaunter yang pernah menyentuh garisan tersebut lebih awal ditolak bagi menjaga ketepatan setup.",
        "3. Paras garisan BB dipaparkan mengikut nilai carta semasa (Dividend Adjustment ON) yang dibundarkan kepada julat tik 0.005 terdekat bagi memudahkan rujukan visual.",
    ]:
        p = doc.add_paragraph(note)
        p.runs[0].font.size = Pt(9)

    out = output_path or WATCHLIST_DOCX
    doc.save(str(out))
    return out, len(active)


def main():
    parser = argparse.ArgumentParser(description="Generate teacher-facing watchlist.docx.")
    parser.parse_args()
    saved, count = build_watchlist_docx()
    print(f"[+] Berjaya jana {saved.name}: {count} sasaran watchlist (bebas status kajian dalaman).")


if __name__ == "__main__":
    main()
