"""Evaluate 'Pilihan Fund Managers' (Ya/Tidak) via institutional data & BBMTF rebound study."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import re
import sys
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
ENGINE_DIR = BASE_DIR / "engine"
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from bb_backtest import backtest_bb_rebounds
from klse_fundamentals import fetch_klse_fundamentals, parse_num_unit
from klse_session import load_klse_session_cookie
from price_adjustment import set_session_cookie

WATCHLIST_FILE = BASE_DIR / "watchlist_harian.md"


def evaluate_fund_manager_choice(fund: dict[str, Any], bb: dict[str, Any]) -> dict[str, Any]:
    """Classify a stock as 'Ya' only when institutional/liquid + healthy QR + >=50% BB rebound (2024 & 1Y)."""
    mcap_m = float(fund.get("mcap_m", 0.0))
    daily_val_k = round(int(fund.get("avg_vol", 0)) * float(bb.get("last_px", 0.0)) / 1000.0, 1)
    roe_val = float(fund.get("roe_val", 0.0))
    q_pl = fund.get("q_pl_m") or []
    pos_q = sum(1 for v in q_pl if float(v) > 0)
    funds = fund.get("funds") or []
    waves, reb10, rate10 = int(bb.get("waves", 0)), int(bb.get("reb10", 0)), float(bb.get("rate10", 0.0))
    waves_1y, reb10_1y, rate10_1y = int(bb.get("waves_1y", 0)), int(bb.get("reb10_1y", 0)), float(bb.get("rate10_1y", 0.0))

    has_fund_or_cap = len(funds) >= 1 or (mcap_m >= 500.0 and daily_val_k >= 800.0)
    healthy_qr = roe_val > 0.0 and (len(q_pl) == 0 or pos_q >= min(3, len(q_pl)))
    strong_all = waves >= 2 and rate10 >= 50.0
    strong_1y = waves_1y >= 2 and reb10_1y >= 2 and rate10_1y >= 50.0
    passed = has_fund_or_cap and healthy_qr and strong_all and strong_1y

    inst_note = f"Dana: {len(funds)} Institusi" if funds else f"MCap RM{mcap_m:,.0f}M"
    if passed:
        return {
            "is_fund_choice": True,
            "label": "Ya",
            "badge": f"✅ **Ya** *(1Y: {rate10_1y:.1f}% [{reb10_1y}/{waves_1y}], 24-26: {rate10:.1f}% [{reb10}/{waves}], {inst_note})*",
            "summary": f"Ya (1Y:{rate10_1y:.0f}% | All:{rate10:.0f}%)",
        }

    reasons = []
    if not healthy_qr:
        reasons.append(f"QR/ROE {roe_val:.1f}%")
    if not strong_1y:
        reasons.append(f"1Y BB {rate10_1y:.1f}% [{reb10_1y}/{waves_1y}]" if waves_1y else "1Y Tiada/Kurang Data")
    if not strong_all:
        reasons.append(f"24-26 BB {rate10:.1f}% [{reb10}/{waves}]" if waves else "Tiada data BB")
    if not has_fund_or_cap:
        reasons.append(f"Kurang Cair RM{daily_val_k:.0f}k/hari" if mcap_m >= 500.0 else f"Kecil RM{mcap_m:,.0f}M")
    return {
        "is_fund_choice": False,
        "label": "Tidak",
        "badge": f"❌ **Tidak** *({', '.join(reasons)})*",
        "summary": f"Tidak ({', '.join(reasons)})",
    }


def analyze_fund_manager_stock(code: str, symbol: str = "", cookie: str = "") -> dict[str, Any]:
    """Fetch fundamentals + BB history and classify one stock cleanly."""
    fund = fetch_klse_fundamentals(code, cookie=cookie)
    bb = backtest_bb_rebounds(code)
    verdict = evaluate_fund_manager_choice(fund, bb)
    return {"code": code, "symbol": symbol, **fund, **bb, **verdict}


def evaluate_fund_manager_batch(items: list[tuple[str, str]]) -> dict[str, dict[str, Any]]:
    """Concurrently analyze a list of unique (code, symbol) stocks for Fund Manager status."""
    ck = load_klse_session_cookie() or ""
    set_session_cookie(ck)
    unique: dict[str, str] = {}
    for code, sym in items:
        c = str(code).strip()
        if c and c not in unique:
            unique[c] = str(sym).strip()

    out: dict[str, dict[str, Any]] = {}
    if not unique:
        return out
    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = {pool.submit(analyze_fund_manager_stock, c, s, ck): c for c, s in unique.items()}
        for fut in as_completed(futs):
            c = futs[fut]
            try:
                out[c] = fut.result()
            except Exception as exc:
                out[c] = {"code": c, "is_fund_choice": False, "label": "Tidak", "badge": f"❌ **Tidak** *(Ralat: {exc})*", "summary": "Tidak"}
    return out


def _extract_watchlist_items(lines: list[str]) -> list[tuple[str, str]]:
    """Extract (code, symbol) tuples from Markdown watchlist table rows."""
    items = []
    for line in lines:
        if line.startswith("|"):
            cols = [c.strip() for c in line.split("|")[1:-1]]
            if len(cols) >= 10 and re.fullmatch(r"`?\d{4}`?", cols[0]):
                items.append((cols[0].strip("` "), cols[1].replace("**", "").strip()))
    return items


def update_watchlist_fund_column(md_path: Path | None = None, verdicts: dict[str, dict[str, Any]] | None = None) -> tuple[int, int]:
    """Update 'Pilihan Fund Managers' column & counts in watchlist_harian.md cleanly."""
    target = md_path or WATCHLIST_FILE
    lines = target.read_text(encoding="utf-8").splitlines()
    items = _extract_watchlist_items(lines)
    verdicts = verdicts if verdicts is not None else evaluate_fund_manager_batch(items)

    row_cnt = yes_rows = 0
    for code, _ in items:
        row_cnt += 1
        if verdicts.get(code, {}).get("is_fund_choice"):
            yes_rows += 1
    no_rows = row_cnt - yes_rows

    updated_lines = []
    for line in lines:
        if line.startswith("> - Kolum **Pilihan Fund Managers**"):
            updated_lines.append(
                f"> - Kolum **Pilihan Fund Managers** (`Ya` / `Tidak`) menilai dana institusi / MCap cair (`>= RM500j`), "
                f"QR untung, serta sejarah rebound `>= 10%` di `Mid/Lower BB` **`>= 50.0%`** bagi tempoh `2024-kini` **dan `1Y` terkini** (**{yes_rows} Ya / {no_rows} Tidak**)."
            )
        elif line.startswith("| Kod |") and "Kriteria Kajian Abu Hanifah" in line:
            cols = [c.strip() for c in line.split("|")[1:-1]][:10] + ["Pilihan Fund Managers"]
            updated_lines.append("| " + " | ".join(cols) + " |")
        elif line.startswith("|:---:") and line.count("|") >= 10:
            cols = [c.strip() for c in line.split("|")[1:-1]][:10]
            updated_lines.append("|" + "|".join(cols + ([":---"] if len(cols) == 10 else [])) + "|")
        elif line.startswith("|"):
            cols = [c.strip() for c in line.split("|")[1:-1]]
            if len(cols) >= 10 and re.fullmatch(r"`?\d{4}`?", cols[0]):
                badge = verdicts[cols[0].strip("` ")]["badge"]
                updated_lines.append("| " + " | ".join(cols[:10] + [badge]) + " |")
            else:
                updated_lines.append(line)
        else:
            updated_lines.append(line)

    target.write_text("\n".join(updated_lines) + "\n", encoding="utf-8")
    return row_cnt, yes_rows


def generate_all_fund_reports(apply_watchlist: bool = True, build_history: bool = True) -> dict[str, Any]:
    """Run batch study once and generate history.md, watchlist_harian.md, and watchlist.docx."""
    wl_items = _extract_watchlist_items(WATCHLIST_FILE.read_text(encoding="utf-8").splitlines())
    benchmarks = [("0225", "SCGBHD"), ("0245", "MNHLDG")]
    verdicts = evaluate_fund_manager_batch(benchmarks + wl_items)
    for bc, _ in benchmarks:
        if bc in verdicts:
            verdicts[bc]["is_benchmark"] = True

    res: dict[str, Any] = {"unique_total": len(wl_items), "verdicts": verdicts}
    if apply_watchlist:
        rows, yes_cnt = update_watchlist_fund_column(WATCHLIST_FILE, verdicts=verdicts)
        from generate_watchlist_docx import build_watchlist_docx
        saved_docx, active_cnt = build_watchlist_docx()
        res.update({"rows": rows, "yes_rows": yes_cnt, "docx": saved_docx.name, "active_cnt": active_cnt})
    if build_history:
        from generate_history_report import build_history_markdown
        seen_order = [bc for bc, _ in benchmarks] + list(dict.fromkeys(c for c, _ in wl_items if c not in ("0225", "0245")))
        hist_path = build_history_markdown([verdicts[c] for c in seen_order if c in verdicts])
        res["history_file"] = hist_path.name
    return res


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze & update 'Pilihan Fund Managers' and history.md.")
    parser.add_argument("--apply-watchlist", action="store_true", help="Update watchlist_harian.md & watchlist.docx.")
    parser.add_argument("--history", action="store_true", help="Generate complete history.md proof file.")
    args = parser.parse_args()
    if args.apply_watchlist or args.history:
        out = generate_all_fund_reports(apply_watchlist=args.apply_watchlist, build_history=args.history or args.apply_watchlist)
        print(f"[+] Selesai: {out.get('rows', '-')} baris watchlist ({out.get('yes_rows', '-')} Ya) | History: {out.get('history_file', '-')} | Docx: {out.get('docx', '-')}")
    else:
        print("Gunakan '--apply-watchlist' atau '--history'.")


if __name__ == "__main__":
    main()
