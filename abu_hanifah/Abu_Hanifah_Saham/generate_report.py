"""Generate clean report.md and Microsoft Word report.docx for the trading teacher."""

import argparse
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from done_watchlist_sync import write_done_watchlist
from report_data import sync_report_database

BASE_DIR = Path(__file__).resolve().parent
REPORT_MD = BASE_DIR / "report.md"
REPORT_DOCX = BASE_DIR / "report.docx"


def summarize_stats(rows: list) -> dict:
    """Compute mutually exclusive overall, by-day, QR-season, and T+2/T+3 statistics."""
    total = len(rows)
    win = sum(1 for r in rows if r["status"].startswith("Berjaya"))
    partial = sum(1 for r in rows if "Separa" in r["status"])
    fail = sum(1 for r in rows if r["status"].startswith("Gagal"))
    pending = sum(1 for r in rows if r["status"].startswith("Baru Sentuh"))

    by_day = defaultdict(list)
    by_t2 = defaultdict(list)
    by_qr = defaultdict(list)
    for r in rows:
        by_day[r["day_bm"]].append(r)
        by_t2["Tekanan T+2/T+3 Aktif" if r["t2_t3_context"].startswith("Aktif") else "Hari Normal (Tanpa Lonjakan T-2/T-3)"].append(r)
        by_qr["Musim Laporan QR" if r["qr_season"].startswith("Ya") else "Luar Musim QR"].append(r)

    return {
        "total": total, "win": win, "partial": partial, "fail": fail, "pending": pending,
        "win_rate": round(win / total * 100, 1) if total else 0.0,
        "by_day": by_day, "by_t2": by_t2, "by_qr": by_qr,
    }


def write_markdown_report(rows: list, stats: dict) -> None:
    """Write structured report.md strictly aligned with teacher's BB methodology."""
    today_str = datetime.now().strftime("%d %B %Y")
    lines = [
        "# 📊 Laporan Prestasi & Kajian Pasaran Teknik Bollinger Band",
        "",
        f"* **Tarikh Kemaskini Terkini**: {today_str}",
        "* **Data Harga & Carta**: **Dividend & Corporate-Action Adjustment ON** *(Diselaraskan Dividen, Right Issue, Bonus & Share Split)*",
        "* **Strategi Dipantau**: *Fresh Touch* Mid BB & Lower BB (Weekly & Monthly)",
        "* **Fokus Penjejakan Tambahan**: Kesan Hari Dagangan, Musim Laporan Suku Tahun (*QR Report*), dan Kitaran Penyelesaian Kontra (`T+2 / T+3`).",
        "",
        "---",
        "",
        "## 1. Ringkasan Prestasi Keseluruhan",
        "",
        f"| Jumlah Sentuhan Dipantau | Berjaya Rebound (≥10%) | Rebound Separa (4%–9.9%) | Gagal / Tembus | Baru Sentuh (Dalam Pantauan) | Kadar Kejayaan ≥10% |",
        "|:---:|:---:|:---:|:---:|:---:|:---:|",
        f"| **{stats['total']}** | **{stats['win']}** | {stats['partial']} | {stats['fail']} | {stats['pending']} | **{stats['win_rate']}%** |",
        "",
        "---",
        "",
        "## 2. Rekod Lengkap Kaunter Sentuh Garisan BB (Mengikut Tarikh & Hari)",
        "",
        "| Tarikh | Hari | Jam (5m) | Kaunter | Aras BB Khusus | Harga Sentuh | Puncak Rebound | % Rebound | Low% Sblm Rebound | Status | Konteks QR & T+2/T+3 |",
        "|:---:|:---:|:---:|:---|:---|---:|---:|---:|---:|:---|:---|",
    ]

    for r in rows:
        lines.append(
            f"| {r['date']} | {r['day_bm']} | {r['time']} | **{r['ticker']}** (`{r['code']}`) | {r['level']} | "
            f"RM{r['entry_price']:.3f} | RM{r['max_high']:.3f} | **{r['rebound_pct']:+.2f}%** | {r['drawdown_pct']:+.2f}% | "
            f"{r['status']} | {r['qr_season']} · {r['t2_t3_context']} |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 3. Analisis Faktor Masa: Hari Dagangan, Musim QR & Tekanan Kontra (T+2 / T+3)",
        "",
        "### A. Prestasi Mengikut Hari dalam Seminggu",
        "| Hari | Bilangan Kes | Berjaya (≥10%) | Gagal / Tembus | Kadar Kejayaan (≥10%) | Purata Rebound (%) |",
        "|:---|---:|---:|---:|---:|---:|",
    ])
    for day in ["Isnin", "Selasa", "Rabu", "Khamis", "Jumaat"]:
        grp = stats["by_day"].get(day, [])
        if not grp:
            continue
        w = sum(1 for x in grp if x["status"].startswith("Berjaya"))
        f = sum(1 for x in grp if x["status"].startswith("Gagal"))
        avg_r = sum(x["rebound_pct"] for x in grp) / len(grp)
        lines.append(f"| **{day}** | {len(grp)} | {w} | {f} | {w/len(grp)*100:.1f}% | {avg_r:+.2f}% |")

    lines.extend([
        "",
        "### B. Kesan Tekanan Kontra `T+2 / T+3` & Musim Laporan QR",
        "| Faktor Pasaran | Bilangan Kes | Berjaya (≥10%) | Gagal / Tembus | Kadar Kejayaan (≥10%) | Purata Low% Sblm Rebound |",
        "|:---|---:|---:|---:|---:|---:|",
    ])
    for label, grp in list(stats["by_t2"].items()) + list(stats["by_qr"].items()):
        if not grp:
            continue
        w = sum(1 for x in grp if x["status"].startswith("Berjaya"))
        f = sum(1 for x in grp if x["status"].startswith("Gagal"))
        avg_dd = sum(x["drawdown_pct"] for x in grp) / len(grp)
        lines.append(f"| **{label}** | {len(grp)} | {w} | {f} | {w/len(grp)*100:.1f}% | {avg_dd:+.2f}% |")

    winners_list = [r for r in rows if r["status"].startswith("Berjaya")]
    winners_txt = ", ".join(f"`{r['ticker']}` {r['level']} (`{r['rebound_pct']:+.1f}%`)" for r in winners_list) or "Tiada"
    pending_syms = ", ".join(dict.fromkeys(r["ticker"] for r in rows if r["status"].startswith("Baru Sentuh"))) or "Tiada"
    lines.extend([
        "",
        "### 📝 Pemerhatian Utama Untuk Semakan Cikgu:",
        "1. **Kesan Hari Khamis + T+2/T+3**: Pada Khamis `26/11/2026` (tepat `T+3` dari Isnin `23/11` dan `T+2` dari Selasa `24/11`), berlaku gelombang jualan serentak sekitar jam `14:30–15:15` apabila pedagang kontra/kredit perlu menyelesaikan posisi dalam tempoh 2–3 hari bekerja.",
        f"2. **Kesan Musim Pengumuman QR (`18–30 Nov`) & Pelarasan Dividen (Div ON)**: Minggu akhir pelaporan suku tahunan Q3 menyaksikan turun naik lebih tajam. Menggunakan data harga *Dividend Adjustment ON*, kaunter yang berjaya membuat lantunan penuh `≥10%` ialah {winners_txt}.",
        f"3. **Keutamaan Sesi Pemantauan Lanjutan**: Kaunter bertanda *Baru Sentuh (Pantau Lanjutan)* (`{pending_syms}`) akan terus dikemas kini hasil akhirnya sepanjang sesi dagangan.",
    ])
    REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _set_cell_bg(cell, hex_color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), hex_color)
    tc_pr.append(shd)


def _format_table_header(row, headers, bg_hex="1F4E79") -> None:
    for idx, text in enumerate(headers):
        cell = row.cells[idx]
        _set_cell_bg(cell, bg_hex)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(text)
        run.bold = True
        run.font.size = Pt(8.5)
        run.font.color.rgb = RGBColor(255, 255, 255)


def write_word_report(rows: list, stats: dict) -> None:
    """Generate clean, formatted Microsoft Word report.docx for the teacher."""
    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(0.6)
        section.bottom_margin = Inches(0.6)
        section.left_margin = Inches(0.55)
        section.right_margin = Inches(0.55)

    title = doc.add_heading("Laporan Prestasi & Kajian Pasaran Teknik Bollinger Band", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_meta = doc.add_paragraph()
    p_meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_meta.add_run(
        f"Tarikh Kemaskini: {datetime.now().strftime('%d %B %Y')}  |  "
        "Teknik: Fresh Touch Mid BB & Lower BB (Weekly & Monthly)  |  Dividend Adjustment ON"
    ).font.size = Pt(9.5)

    # 1. Summary KPI Table
    doc.add_heading("1. Ringkasan Prestasi Keseluruhan", level=1)
    t_sum = doc.add_table(rows=2, cols=6)
    t_sum.style = "Table Grid"
    _format_table_header(t_sum.rows[0], ["Jumlah Kes", "Berjaya (>=10%)", "Separa (4-9.9%)", "Gagal / Tembus", "Baru Sentuh", "Kadar Berjaya >=10%"])
    vals = [str(stats["total"]), str(stats["win"]), str(stats["partial"]), str(stats["fail"]), str(stats["pending"]), f"{stats['win_rate']}%"]
    for i, v in enumerate(vals):
        p = t_sum.rows[1].cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(v)
        r.bold = True
        r.font.size = Pt(9.5)

    # 2. Trade Log Table
    doc.add_heading("2. Rekod Harian Sentuhan Garisan BB (Tarikh, Hari & Prestasi)", level=1)
    headers = ["Tarikh & Hari", "Jam", "Kaunter", "Aras BB", "Sentuh", "Puncak", "Rebound%", "Low% Sblm Rebound", "Status", "Konteks QR & T+2/T+3"]
    t_log = doc.add_table(rows=1, cols=len(headers))
    t_log.style = "Table Grid"
    _format_table_header(t_log.rows[0], headers)
    for r in rows:
        row_cells = t_log.add_row().cells
        row_vals = [
            f"{r['date']}\n({r['day_bm']})", r["time"], f"{r['ticker']}\n({r['code']})",
            r["level"], f"{r['entry_price']:.3f}", f"{r['max_high']:.3f}",
            f"{r['rebound_pct']:+.1f}%", f"{r['drawdown_pct']:+.1f}%",
            r["status"], f"{r['qr_season']}\n{r['t2_t3_context']}",
        ]
        for idx, val in enumerate(row_vals):
            p = row_cells[idx].paragraphs[0]
            run = p.add_run(val)
            run.font.size = Pt(8)
            if idx == 8:
                if r["status"].startswith("Berjaya"):
                    _set_cell_bg(row_cells[idx], "D9EAD3")
                elif r["status"].startswith("Gagal"):
                    _set_cell_bg(row_cells[idx], "F4CCCC")

    # 3. Day / QR / T+2-T+3 Breakdown Table
    doc.add_heading("3. Analisis Mengikut Hari, Musim QR & Tekanan Kontra (T+2 / T+3)", level=1)
    t_day = doc.add_table(rows=1, cols=5)
    t_day.style = "Table Grid"
    _format_table_header(t_day.rows[0], ["Kategori / Hari", "Jumlah Kes", "Berjaya (>=10%)", "Gagal", "Kadar Berjaya (%)"])
    groups = [(d, stats["by_day"][d]) for d in ["Isnin", "Selasa", "Rabu", "Khamis", "Jumaat"] if stats["by_day"].get(d)]
    groups += list(stats["by_t2"].items()) + list(stats["by_qr"].items())
    for label, grp in groups:
        if not grp:
            continue
        w = sum(1 for x in grp if x["status"].startswith("Berjaya"))
        f = sum(1 for x in grp if x["status"].startswith("Gagal"))
        rc = t_day.add_row().cells
        for idx, val in enumerate([label, str(len(grp)), str(w), str(f), f"{w/len(grp)*100:.1f}%"]):
            run = rc[idx].paragraphs[0].add_run(val)
            run.font.size = Pt(8.5)

    doc.add_heading("4. Catatan Pembelajaran & Pemerhatian", level=1)
    for note in [
        "1. Kesan T+2 / T+3 (Penyelesaian Had Kredit Broker): Pembelian besar pada awal minggu (Isnin/Selasa) cenderung mencetuskan jualan paksa pada hari bekerja ke-2 dan ke-3 (Rabu/Khamis, seperti petang 26 Nov jam 14:30).",
        "2. Kesan Musim Laporan Suku Tahun (QR Season): Minggu terakhir bulan laporan (Feb, Mei, Ogos, Nov) mempunyai turun naik intraday yang lebih tinggi.",
        "3. Rekod ini akan dikemas kini secara berterusan setiap hari dagangan bagi mengenal pasti hari dan fasa pasaran paling berkesan untuk teknik Bollinger Band.",
    ]:
        p = doc.add_paragraph(note)
        p.runs[0].font.size = Pt(9.5)

    for candidate in (REPORT_DOCX, BASE_DIR / "report_terkini.docx"):
        try:
            doc.save(str(candidate))
            return candidate
        except PermissionError:
            continue
    ts_docx = BASE_DIR / f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"
    doc.save(str(ts_docx))
    return ts_docx


def main():
    parser = argparse.ArgumentParser(description="Generate teacher's report.md and report.docx.")
    parser.parse_args()
    rows = sync_report_database()
    stats = summarize_stats(rows)
    write_markdown_report(rows, stats)
    saved_docx = write_word_report(rows, stats)
    saved_done = write_done_watchlist(rows)
    print(f"[+] Report berjaya dijana ({saved_docx.name}) & {saved_done.name} dikemas kini: {len(rows)} rekod | Berjaya >=10%: {stats['win']} ({stats['win_rate']}%)")


if __name__ == "__main__":
    main()
