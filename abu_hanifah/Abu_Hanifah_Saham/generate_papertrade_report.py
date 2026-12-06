"""Generate report_papertrade.md and report_papertrade.docx from TradingView Paper Trade store."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

from generate_report import _format_table_header, _set_cell_bg
from paper_trade_store import load_paper_trades, load_setup_beli_config

BASE_DIR = Path(__file__).resolve().parent
REPORT_PT_MD = BASE_DIR / "report_papertrade.md"
REPORT_PT_DOCX = BASE_DIR / "report_papertrade.docx"


def summarize_paper_store(store: dict[str, Any]) -> dict[str, Any]:
    """Compute portfolio & win-rate summary statistics from paper_trades.json."""
    trades = store.get("trades", [])
    open_trades = [t for t in trades if t.get("status") in ("OPEN", "PENDING", "SIMULATED")]
    closed_trades = [t for t in trades if t.get("status") == "CLOSED"]
    wins = [t for t in closed_trades if float(t.get("pnl_rm", 0.0)) > 0]
    losses = [t for t in closed_trades if float(t.get("pnl_rm", 0.0)) <= 0]
    realized = sum(float(t.get("pnl_rm", 0.0)) for t in closed_trades)
    if float(store.get("realized_pnl", 0.0)) != 0.0 and not closed_trades:
        realized = float(store["realized_pnl"])
    win_rate = round(len(wins) / len(closed_trades) * 100.0, 1) if closed_trades else 0.0
    return {
        "total": len(trades),
        "open_count": len(open_trades),
        "closed_count": len(closed_trades),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": win_rate,
        "realized_pnl": round(realized, 2),
        "unrealized_pnl": round(float(store.get("unrealized_pnl", 0.0)), 2),
        "initial_capital": round(float(store.get("initial_capital", 100000.0)), 2),
        "equity": round(float(store.get("equity", 100000.0)), 2),
        "available_funds": round(float(store.get("available_funds", 100000.0)), 2),
        "open_trades": open_trades,
        "closed_trades": closed_trades,
    }


def write_papertrade_markdown(store: dict[str, Any], stats: dict[str, Any], cfg: dict[str, Any], out_md: Path | None = None) -> Path:
    """Write formatted report_papertrade.md tracking TradingView Paper Trading results."""
    target = out_md or REPORT_PT_MD
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    status_setup = cfg.get("notes_status", "AKTIF" if cfg.get("auto_trade_enabled") else "MENUNGGU_AJARAN_TUAN")
    rr_str = f"1 : {cfg['risk_reward_ratio']}" if cfg.get("risk_reward_ratio") else "Menunggu Tetapan Tuan"
    sl_str = f"-{cfg['stop_loss_pct']}%" if cfg.get("stop_loss_pct") else "-"
    tp_str = f"+{cfg['take_profit_pct']}%" if cfg.get("take_profit_pct") else "-"

    lines = [
        "# 📊 Laporan Paper Trading — Teknik BBMTF",
        "",
        f"* **Tarikh Kemaskini**: {now_str}",
        f"* **Akaun TradingView**: **{store.get('account_name', 'Stock Paper Trade BBMTF')}** (`{store.get('currency', 'MYR')}`)",
        f"* **Status Auto-Beli (`setup_beli.md`)**: `{status_setup}` (`auto_trade_enabled={cfg.get('auto_trade_enabled', False)}`)",
        f"* **Tetapan R:R Semasa**: R:R `{rr_str}` | SL `{sl_str}` | TP `{tp_str}` | Modal/Trade `RM{float(cfg.get('capital_per_trade_rm', 0)):,.2f}` | Maks Posisi `{cfg.get('max_open_positions', 5)}` (Buffer RM50k)",
        f"* **Syarat Masuk 5-Minit**: {'Wajib Candle #1 Lower Shadow Rejection -> Beli di Candle #2' if cfg.get('require_5m_confirmation', True) else 'Terus pada sentuhan BB'}",
        "",
        "---",
        "",
        "## 1. Ringkasan Akaun & Prestasi",
        "",
        "| Modal Awal | Ekuiti Semasa | Baki Tunai | Realized PnL | Unrealized PnL | Jumlah Dagangan | Posisi Terbuka | Win Rate (%) |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|",
        f"| RM{stats['initial_capital']:,.2f} | **RM{stats['equity']:,.2f}** | RM{stats['available_funds']:,.2f} | RM{stats['realized_pnl']:+,.2f} | RM{stats['unrealized_pnl']:+,.2f} | {stats['total']} | {stats['open_count']} | **{stats['win_rate']}%** |",
        "",
        "---",
        "",
        "## 2. Posisi Terbuka & Simulasi Aktif",
        "",
        "| Masa Masuk | Kod | Kaunter | Aras BBMTF | Harga Masuk | Unit | SL | TP | R:R | Status |",
        "|:---:|:---:|:---|:---|---:|---:|---:|---:|:---:|:---|",
    ]
    if stats["open_trades"]:
        for t in stats["open_trades"]:
            lines.append(
                f"| {t['entry_time']} | `{t['code']}` | **{t['ticker']}** | {t['level']} | "
                f"RM{float(t['entry_price']):.3f} | {t['units']} | RM{float(t['sl_price']):.3f} | "
                f"RM{float(t['tp_price']):.3f} | 1:{t.get('rr_ratio', '-')} | {t['status']} |"
            )
    else:
        lines.append("| *(Tiada posisi aktif)* | - | - | - | - | - | - | - | - | Menunggu isyarat Setup Beli |")

    lines.extend([
        "",
        "---",
        "",
        "## 3. Rekod Dagangan Selesai (Jual Automatik SL / TP)",
        "",
        "| Masa Masuk | Masa Tutup | Kod | Kaunter | Harga Masuk | Harga Keluar | Unit | PnL (RM) | PnL (%) | Sebab Keluar |",
        "|:---:|:---:|:---:|:---|---:|---:|---:|---:|---:|:---|",
    ])
    if stats["closed_trades"]:
        for t in stats["closed_trades"]:
            lines.append(
                f"| {t['entry_time']} | {t.get('closed_at', '-')} | `{t['code']}` | **{t['ticker']}** | "
                f"RM{float(t['entry_price']):.3f} | RM{float(t.get('exit_price', 0)):.3f} | {t['units']} | "
                f"RM{float(t.get('pnl_rm', 0)):+,.2f} | **{float(t.get('pnl_pct', 0)):+.2f}%** | {t.get('exit_reason', '-')} |"
            )
    else:
        lines.append("| *(Tiada rekod jualan lagi)* | - | - | - | - | - | - | - | - | - |")

    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def write_papertrade_docx(store: dict[str, Any], stats: dict[str, Any], cfg: dict[str, Any], out_docx: Path | None = None) -> Path:
    """Write formatted Microsoft Word report_papertrade.docx cleanly."""
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Inches(0.55)
        sec.bottom_margin = Inches(0.55)
        sec.left_margin = Inches(0.5)
        sec.right_margin = Inches(0.5)

    title = doc.add_heading("Laporan Paper Trading — Teknik BBMTF", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta.add_run(
        f"Tarikh: {datetime.now().strftime('%d %B %Y %H:%M')}  |  Akaun: {store.get('account_name', 'Stock Paper Trade BBMTF')} (MYR)  |  R:R 1:{cfg.get('risk_reward_ratio', 2.0)} (Modal RM{float(cfg.get('capital_per_trade_rm', 10000)):,.0f} | 5m C1 Rejection)"
    ).font.size = Pt(9.5)

    doc.add_heading("1. Ringkasan Akaun Paper Trading", level=1)
    t_sum = doc.add_table(rows=2, cols=6)
    t_sum.style = "Table Grid"
    _format_table_header(t_sum.rows[0], ["Modal Awal", "Ekuiti Semasa", "Baki Tunai", "Realized PnL", "Dagangan / Aktif", "Win Rate (%)"])
    sum_vals = [
        f"RM{stats['initial_capital']:,.2f}",
        f"RM{stats['equity']:,.2f}",
        f"RM{stats['available_funds']:,.2f}",
        f"RM{stats['realized_pnl']:+,.2f}",
        f"{stats['total']} / {stats['open_count']}",
        f"{stats['win_rate']}%",
    ]
    for i, val in enumerate(sum_vals):
        p = t_sum.rows[1].cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(val)
        r.bold = True
        r.font.size = Pt(9)

    doc.add_heading("2. Posisi Terbuka & Simulasi Aktif", level=1)
    t_open = doc.add_table(rows=1, cols=8)
    t_open.style = "Table Grid"
    _format_table_header(t_open.rows[0], ["Masa", "Kaunter", "Aras BBMTF", "Masuk", "Unit", "SL", "TP", "Status"])
    if stats["open_trades"]:
        for tr in stats["open_trades"]:
            row = t_open.add_row().cells
            vals = [
                tr["entry_time"], f"{tr['ticker']} ({tr['code']})", tr["level"],
                f"RM{float(tr['entry_price']):.3f}", str(tr["units"]),
                f"RM{float(tr['sl_price']):.3f}", f"RM{float(tr['tp_price']):.3f}", tr["status"],
            ]
            for idx, v in enumerate(vals):
                row[idx].paragraphs[0].add_run(v).font.size = Pt(8)
    else:
        row = t_open.add_row().cells
        row[0].paragraphs[0].add_run("Tiada posisi aktif — menunggu syarat Setup Beli.").font.size = Pt(8.5)

    doc.add_heading("3. Rekod Dagangan Selesai (SL / TP)", level=1)
    t_cls = doc.add_table(rows=1, cols=7)
    t_cls.style = "Table Grid"
    _format_table_header(t_cls.rows[0], ["Masuk / Tutup", "Kaunter", "Harga Masuk", "Harga Keluar", "Unit", "PnL (RM / %)", "Sebab"])
    if stats["closed_trades"]:
        for tr in stats["closed_trades"]:
            row = t_cls.add_row().cells
            pnl = float(tr.get("pnl_rm", 0.0))
            vals = [
                f"{tr['entry_time']}\n{tr.get('closed_at', '-')}", f"{tr['ticker']} ({tr['code']})",
                f"RM{float(tr['entry_price']):.3f}", f"RM{float(tr.get('exit_price', 0)):.3f}",
                str(tr["units"]), f"RM{pnl:+,.2f} ({float(tr.get('pnl_pct', 0)):+.2f}%)", tr.get("exit_reason", "-"),
            ]
            for idx, v in enumerate(vals):
                row[idx].paragraphs[0].add_run(v).font.size = Pt(8)
                if idx == 5:
                    _set_cell_bg(row[idx], "D9EAD3" if pnl > 0 else "F4CCCC")
    else:
        row = t_cls.add_row().cells
        row[0].paragraphs[0].add_run("Tiada rekod jualan selesai lagi.").font.size = Pt(8.5)

    target = out_docx or REPORT_PT_DOCX
    doc.save(str(target))
    return target


def generate_all_papertrade_reports() -> tuple[Path, Path]:
    """Generate both report_papertrade.md and report_papertrade.docx from current store."""
    store = load_paper_trades()
    cfg = load_setup_beli_config()
    stats = summarize_paper_store(store)
    md_path = write_papertrade_markdown(store, stats, cfg)
    docx_path = write_papertrade_docx(store, stats, cfg)
    return md_path, docx_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate report_papertrade.md and report_papertrade.docx.")
    parser.parse_args()
    md_path, docx_path = generate_all_papertrade_reports()
    print(f"[+] Berjaya jana {md_path.name} & {docx_path.name}.")


if __name__ == "__main__":
    main()
