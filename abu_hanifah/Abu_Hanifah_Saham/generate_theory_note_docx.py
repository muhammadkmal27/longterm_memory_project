"""Generate formatted Microsoft Word study note on Fund Manager Favorites + Teknik BBMTF."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

from generate_report import _format_table_header, _set_cell_bg

BASE_DIR = Path(__file__).resolve().parent
THEORY_NOTE_DOCX = BASE_DIR / "nota_kajian_fund_manager_bbmtf.docx"


def _add_styled_table(
    doc: Document,
    headers: list[str],
    rows: list[list[str]],
    highlight_col: int | None = None,
    green_prefix: str = "✅",
) -> None:
    """Create a neatly formatted Word table reusing Abu Hanifah Report styling."""
    tbl = doc.add_table(rows=1, cols=len(headers))
    tbl.style = "Table Grid"
    _format_table_header(tbl.rows[0], headers)
    for row_vals in rows:
        cells = tbl.add_row().cells
        for idx, val in enumerate(row_vals):
            p = cells[idx].paragraphs[0]
            run = p.add_run(str(val))
            run.font.size = Pt(8.5)
            if idx == 0:
                run.bold = True
            if highlight_col is not None and idx == highlight_col:
                txt = str(val)
                if txt.startswith(green_prefix) or "HIT TP" in txt:
                    _set_cell_bg(cells[idx], "D9EAD3")
                elif "Rebound" in txt or "🟡" in txt:
                    _set_cell_bg(cells[idx], "FFF2CC")
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def _add_bullets(doc: Document, items: list[tuple[str, str]]) -> None:
    """Append clean bold-prefixed bullet points."""
    for label, text in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(3)
        r_lbl = p.add_run(f"{label}: ")
        r_lbl.bold = True
        r_lbl.font.size = Pt(9.5)
        r_txt = p.add_run(text)
        r_txt.font.size = Pt(9.5)


def build_theory_note_docx(out_path: Path | None = None) -> Path:
    """Build executive Word note documenting the Fund Manager + BBMTF empirical findings."""
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Inches(0.55)
        sec.bottom_margin = Inches(0.55)
        sec.left_margin = Inches(0.55)
        sec.right_margin = Inches(0.55)

    title = doc.add_heading("Nota Kajian: Saham Pilihan Fund Managers & Teknik BBMTF", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_meta = meta.add_run(
        f"Tarikh Rekod: 30 November 2026  |  Kajian Kes: SCGBHD (0225), MNHLDG (0245) & SIME (4197)  |  Dividend Adjustment ON"
    )
    r_meta.font.size = Pt(9)
    r_meta.font.color.rgb = RGBColor(0x4A, 0x55, 0x68)

    # Section 1
    doc.add_heading("1. Teras Teori & Prinsip Gabungan Teknikal + Fundamental", level=1)
    p_intro = doc.add_paragraph(
        "Teori pelaburan ini menggabungkan kekuatan Teknik BBMTF (Bollinger Band Weekly & Monthly) bersama "
        "pemilihan kaunter berkualiti tinggi yang menjadi tumpuan pengurus dana institusi (Fund Managers):"
    )
    p_intro.runs[0].font.size = Pt(9.5)
    _add_bullets(doc, [
        ("Peranan Teknikal (BBMTF)", "Menentukan BILA dan DI MANA harga murah berlaku (sentuhan Fresh pada Mid BB atau Lower BB Weekly/Monthly) serta mengawal risiko dengan SL -5% dan TP +10%."),
        ("Peranan Fundamental (QR & Fund Managers)", "Menentukan KELAJUAN lantunan (>= +10%). Apabila saham kegemaran dana institusi jatuh akibat panik sementara, dana besar cepat mengumpul semula pada harga diskaun."),
        ("Kata Kunci Guru (18 Nov 2026, 9:30 AM)", '"Sy focus favourite stocks Fund Managers sbb lebih laju bila market rebound nnt."'),
    ])

    # Section 2
    doc.add_heading("2. Kajian Kes 18 November 2026: Ketepatan Garisan Lower BB Weekly", level=1)
    p_k1 = doc.add_paragraph(
        "Semakan mengesahkan TIADA pengumuman QR keluar pada 17 atau 18 November 2026 bagi SCGBHD (QR keluar 26 Nov) "
        "mahupun MNHLDG (QR keluar 30 Nov). Sebaliknya, pada 17 Nov sektor pusat data jatuh mendadak (sehingga IDSS MNHLDG digantung), "
        "dan pagi 18 Nov kedua-dua kaunter menyentuh tepat garisan Exact Lower BB Weekly:"
    )
    p_k1.runs[0].font.size = Pt(9.5)
    _add_styled_table(
        doc,
        ["Kaunter (Kod)", "Pelan Entry Guru (18 Nov)", "Exact Lower BB Weekly", "Low & Drawdown Hari Sama", "Lantunan & TP (+10%)"],
        [
            ["SCGBHD (0225)", "Entry 2.08/2.09 | TP 2.30", "RM2.096 (Fresh Touch)", "Low RM2.07 (-1.24%)", "✅ High RM2.35 (+13.07%, Hari Ke-0)"],
            ["MNHLDG (0245)", "Entry 2.62/2.63 | TP 2.90", "RM2.606 (Fresh Touch)", "Low RM2.59 (-0.61%)", "✅ High RM2.96 (+20.49%, Hari Ke-0)"],
        ],
        highlight_col=4,
    )

    # Section 3
    doc.add_heading("3. Kajian Kes 26-27 November 2026: Panik Berita vs Kekuatan QR (SCGBHD)", level=1)
    _add_bullets(doc, [
        ("Keputusan QR 3QFY2026 (26 Nov 2026)", "Untung bersih naik +26.5% YoY kepada RM45.2 juta; hasil melonjak +58.2% kepada RM706.4 juta; untung 9 bulan RM118.9 juta (+25.5%); order book kukuh RM1.2 bilion hingga 2028."),
        ("Kenapa Jatuh -15.35% Petang 26 Nov", "Berita Financial Times mengenai arahan Nvidia menghentikan sementara penghantaran pelayan AI ke Asia Tenggara mencetuskan jualan panik sektor pusat data ke RM1.69 (tutup RM1.71, IDSS digantung), di samping ketiadaan dividen suku tersebut."),
        ("Tindakan Bijak di Support & Lantunan 27 Nov", "Guru membeli ketika panik di Support Weekly Body RM1.69 (Entry 1.71/1.72, SL 1.63, TP 1.90). Keesokan pagi (27 Nov 10:23 AM), harga melantun terus ke RM1.90 (+11.1%, +RM2,000.00 daripada kos RM1.700) dan mencecah RM2.01 pada petang 27 Nov (+17.5%)."),
    ])

    # Section 4
    doc.add_heading("4. Pembuktian Sejarah Backtest BBMTF (2024 - Nov 2026)", level=1)
    _add_styled_table(
        doc,
        ["Kaunter", "Tempoh Uji", "Jumlah Gelombang BB", "Rebound >= +10% (20 Hari)", "Capai TP +10% Bersih (Sebelum SL)", "Catatan Khas"],
        [
            ["SCGBHD (0225)", "2024 - Nov 2026", "19 sentuhan", "14 / 19 (73.7%)", "9 / 19 (47.4%)", "Konsisten di Mid BB Weekly & Lower BB Weekly"],
            ["SCGBHD (0225)", "Setahun Pra-QR (19/11/25-25/11/26)", "11 sentuhan", "7 / 11 (63.6%)", "✅ 7 / 11 (63.6%)", "Majoriti capai TP +10% dalam 0-15 hari sebelum QR keluar"],
            ["MNHLDG (0245)", "2024 - Nov 2026", "17 sentuhan", "12 / 17 (70.6%)", "6 / 17 (35.3%)", "Lantunan pantas sehingga +38.27%"],
            ["MNHLDG (0245)", "Lower BB W / Mid BB M (2024-26)", "6 sentuhan", "5 / 6 (83.3%)", "🟡 Rebound +14.65% - +30.86%", "Sokongan dalam sangat kuat untuk pantulan besar"],
        ],
        highlight_col=4,
    )

    doc.add_heading("Sampel Peristiwa Rebound Utama Sebelum QR November 2026", level=2)
    _add_styled_table(
        doc,
        ["Tarikh Sentuhan", "Kaunter", "Aras BBMTF", "Harga Exact", "DD Sebelum TP", "Max Rebound 20H", "Keputusan"],
        [
            ["2025-11-19", "SCGBHD", "Mid BB Weekly (Fresh)", "RM1.975", "-0.51%", "+10.38%", "✅ HIT TP +10% (Hari ke-4)"],
            ["2025-12-01", "SCGBHD", "Mid BB Weekly", "RM2.024", "-3.41%", "+14.62%", "✅ HIT TP +10% (Hari ke-15)"],
            ["2026-01-06", "SCGBHD", "Mid BB Weekly", "RM2.122", "-1.27%", "+15.46%", "✅ HIT TP +10% (Hari ke-8)"],
            ["2026-06-11", "SCGBHD", "Mid BB Weekly", "RM1.979", "-0.20%", "+22.28%", "✅ HIT TP +10% (Hari ke-2)"],
            ["2026-11-18", "SCGBHD", "Lower BB Weekly (Fresh)", "RM2.096", "-1.24%", "+13.07%", "✅ HIT TP +10% (Hari ke-0)"],
            ["2026-11-23", "SCGBHD", "Mid BB Monthly (Fresh)", "RM2.039", "-3.38%", "+13.29%", "✅ HIT TP +10% (Hari ke-1)"],
            ["2026-03-09", "MNHLDG", "Lower BB Weekly", "RM1.452", "-3.58%", "+30.85%", "✅ HIT TP +10% (Hari ke-2)"],
            ["2026-03-24", "MNHLDG", "Mid BB Weekly", "RM1.658", "-1.09%", "+36.91%", "✅ HIT TP +10% (Hari ke-2)"],
            ["2026-11-18", "MNHLDG", "Lower BB Weekly (Fresh)", "RM2.606", "-0.61%", "+20.49%", "✅ HIT TP +10% (Hari ke-0)"],
            ["2026-11-26", "MNHLDG", "Mid BB Monthly (Fresh)", "RM2.148", "-5.03%", "+29.89%", "🟡 Rebound +29.89%"],
        ],
        highlight_col=6,
    )

    # Section 5
    doc.add_heading("5. Bukti Penglibatan Fund Managers & Kamus Istilah Pasaran", level=1)
    _add_bullets(doc, [
        ("SCGBHD (0225) - Pemegang Saham Institusi", "KWSP / EPF memegang pegangan utama sekitar 5.6% - 5.8% (~72-74 juta unit), disertai AIA Investment Management, Manulife Investment Management, dan Kenanga Investors. Pertumbuhan keuntungan konsisten +25% hingga +50%+ YoY (2025-2026)."),
        ("MNHLDG (0245) - Pertumbuhan Teras Luar Biasa", "Untung bersih tahunan berganda dari RM16.9j (FY24) -> RM47.7j (FY25) -> RM92.14j (FY26) -> RM38.66j pada 1QFY27 (+79% YoY, hasil +140% RM514.59j, order book RM2.62 bilion) dengan nilai pasaran melepasi RM1.5 bilion."),
        ("Rumah Penyelidikan vs Pemegang Saham Utama (Jerung >= 5%)", "Firma penyelidikan (cth: UOB Kay Hian 'Hold' TP RM2.25 pada SIME) hanyalah pengulas analisis dan bukan bermakna broker itu membeli saham tersebut. 'Jerung' sebenar yang diwajibkan melapor kepada Bursa Malaysia bagi SIME (4197) ialah dana PNB (36.3% + 4.3% langsung), KWSP (16.5%), dan KWAP (6.8%)."),
    ])

    # Section 6
    doc.add_heading("6. Peringatan Disiplin Risiko (Perisai Anti Pisau Jatuh)", level=1)
    _add_bullets(doc, [
        ("Jangan Abai Garisan Lebih Dalam", "Walaupun saham kegemaran dana institusi kuat melantun, sentuhan awal Mid BB Weekly ketika berita panik baharu bermula (cth: SCGBHD 12 Nov RM2.576 & MNHLDG 16 Nov RM3.515) masih boleh ditembusi turun ke Lower BB Weekly."),
        ("Wajib Patuhi SOP BBMTF & Setup Beli", "Sentiasa guna syarat Fresh Touch (Rule 3 & 4), tunggu pengesahan Candle #1 Lower Shadow Rejection di carta 5-minit sebelum masuk pada Candle #2, kunci First Trigger Only, pastikan modal >= RM10,000 (+1 lot), dan pasang SL -5% bersama TP +10% secara serentak."),
    ])

    target = out_path or THEORY_NOTE_DOCX
    doc.save(str(target))
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate nota_kajian_fund_manager_bbmtf.docx.")
    parser.parse_args()
    saved = build_theory_note_docx()
    print(f"[+] Berjaya jana nota kajian Word: {saved.name}")


if __name__ == "__main__":
    main()
