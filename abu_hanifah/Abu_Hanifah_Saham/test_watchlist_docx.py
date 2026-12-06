"""Unit tests for teacher-facing watchlist.docx generator."""

import tempfile
import unittest
from pathlib import Path

from docx import Document

from generate_theory_note_docx import build_theory_note_docx
from generate_watchlist_docx import build_watchlist_docx, parse_watchlist_targets


class TestWatchlistDocx(unittest.TestCase):
    """Verify clean parsing and Word export without internal Kajian column leaks."""

    def test_parse_watchlist_strips_kajian_column_and_keeps_all_targets(self):
        ref_date, targets = parse_watchlist_targets()
        self.assertRegex(ref_date, r"^\d{4}-\d{2}-\d{2}$")
        self.assertGreaterEqual(len(targets), 34)
        codes = {t["code"] for t in targets}
        self.assertIn("5084", codes)  # IBRACO
        self.assertIn("4197", codes)  # SIME
        for t in targets:
            for val in t.values():
                if isinstance(val, str):
                    self.assertNotIn("Kajian Abu Hanifah", val)

    def test_build_watchlist_docx_excludes_internal_study_phrases(self):
        sample_md = (
            "* **Tarikh Pemantauan**: 2026-11-27\n\n"
            "| Kod | Nama Kaunter | Sektor | Sasaran | Aras | Garis | Harga | Jarak | Status | Kriteria Kajian Abu Hanifah |\n"
            "|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---|\n"
            "| `0223` | **SAMAIDEN** | Renewable | Sasaran 1 | **Mid BB Weekly** | **RM2.252** *(1m: 2.252)* | RM2.330 | **Sudah Sentuh** | Sentuh 27/11 @ RM2.252 (09:01) | ✅ Lulus Kajian Abu Hanifah |\n"
            "| `4197` | **SIME** | Automotive | Sasaran 1 | **Mid BB Monthly** | **RM2.014** *(Kini: 2.016)* | RM2.050 | **Dah Dekat** (+1.8%) | Menghampiri | ✅ Lulus Kajian Abu Hanifah |\n"
        )
        with tempfile.TemporaryDirectory() as td:
            in_md = Path(td) / "watchlist.md"
            out_docx = Path(td) / "watchlist.docx"
            in_md.write_text(sample_md, encoding="utf-8")

            saved, cnt = build_watchlist_docx(in_md, out_docx)
            self.assertTrue(saved.exists())
            self.assertEqual(cnt, 1)

            doc = Document(str(saved))
            self.assertEqual(len(doc.tables), 2)
            all_text = "\n".join([p.text for p in doc.paragraphs])
            for tbl in doc.tables:
                for row in tbl.rows:
                    for cell in row.cells:
                        all_text += "\n" + cell.text

            self.assertIn("Teknik BBMTF", all_text)
            self.assertNotIn("Teknik Bollinger Band", all_text)
            self.assertNotIn("Kaunter Baru Sentuh", all_text)
            self.assertNotIn("SAMAIDEN", all_text)
            self.assertIn("SIME", all_text)
            self.assertIn("RM2.015", all_text)
            self.assertNotIn("2.016", all_text)
            self.assertNotIn("Kini:", all_text)
            self.assertNotIn("1m:", all_text)
            self.assertNotIn("Kajian Abu Hanifah", all_text)
            self.assertNotIn("Lulus Kajian", all_text)

    def test_build_theory_note_docx_contains_verified_findings(self):
        with tempfile.TemporaryDirectory() as td:
            out_p = build_theory_note_docx(Path(td) / "nota.docx")
            self.assertTrue(out_p.exists())
            doc = Document(str(out_p))
            self.assertEqual(len(doc.tables), 3)
            txt = "\n".join(p.text for p in doc.paragraphs)
            txt += "\n" + "\n".join(c.text for tbl in doc.tables for r in tbl.rows for c in r.cells)
            for expected in ["SCGBHD", "MNHLDG", "RM2.096", "RM2.606", "KWSP / EPF", "Teknik BBMTF"]:
                self.assertIn(expected, txt)

    def test_build_watchlist_docx_renders_pilihan_fund_managers_column(self):
        sample_md = (
            "* **Tarikh Pemantauan**: 2026-11-30\n\n"
            "| Kod | Nama Kaunter | Sektor | Sasaran | Aras | Garis | Harga | Jarak | Status | Kriteria Kajian Abu Hanifah | Pilihan Fund Managers |\n"
            "|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---|:---|\n"
            "| `0215` | **SLVEST** | Solar | Sasaran 1 | **Mid BB Monthly** | **RM2.769** | RM3.450 | **Masih Jauh** (+24.6%) | Menghampiri | ✅ Lulus | ✅ **Ya** *(BB 61.1% [11/18], Dana: 2 Institusi)* |\n"
            "| `5140` | **TASCO** | Logistics | Sasaran 1 | **Lower BB Weekly** | **RM0.328** | RM0.350 | **Dah Dekat** (+6.7%) | Menghampiri | ❌ Tak Lulus | ❌ **Tidak** *(BB 30.0% [6/20], Kecil RM280M)* |\n"
        )
        with tempfile.TemporaryDirectory() as td:
            in_md = Path(td) / "wl.md"
            out_docx = Path(td) / "wl.docx"
            in_md.write_text(sample_md, encoding="utf-8")
            saved, cnt = build_watchlist_docx(in_md, out_docx)
            self.assertEqual(cnt, 2)
            doc = Document(str(saved))
            tbl_txt = "\n".join(c.text for c in [cell for r in doc.tables[1].rows for cell in r.cells])
            self.assertIn("Pilihan Fund Managers", tbl_txt)
            self.assertIn("Ya", tbl_txt)
            self.assertIn("Tidak", tbl_txt)
            self.assertNotIn("Kajian Abu Hanifah", tbl_txt)


if __name__ == "__main__":
    unittest.main()
