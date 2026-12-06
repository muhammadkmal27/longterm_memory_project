"""Automated End-of-Day ('Abu Hanifah, rehat untuk hari ini.') routine & Fund status diff tracker."""

from __future__ import annotations

import argparse
from datetime import date, datetime
import json
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
SNAPSHOT_FILE = BASE_DIR / "fund_status_snapshot.json"


def load_fund_snapshot(path: Path | None = None) -> dict[str, dict[str, Any]]:
    """Load previous day's Fund Manager status snapshot from disk safely."""
    target = path or SNAPSHOT_FILE
    if not target.exists():
        return {}
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        items = raw.get("items") if isinstance(raw, dict) else None
        return items if isinstance(items, dict) else {}
    except Exception:
        return {}


def save_fund_snapshot(
    verdicts: dict[str, dict[str, Any]],
    path: Path | None = None,
    now_str: str | None = None,
) -> Path:
    """Persist lightweight Fund Manager status & QR snapshot for next EOD comparison."""
    target = path or SNAPSHOT_FILE
    ts = now_str or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    snap_items: dict[str, dict[str, Any]] = {}
    for code, v in verdicts.items():
        if v.get("is_benchmark"):
            continue
        snap_items[str(code)] = {
            "symbol": str(v.get("symbol", "")),
            "label": str(v.get("label", "Tidak")),
            "rate10_1y": float(v.get("rate10_1y", 0.0)),
            "rate10": float(v.get("rate10", 0.0)),
            "latest_qr_date": str(v.get("latest_qr_date", "")),
            "roe_val": float(v.get("roe_val", 0.0)),
        }
    payload = {"updated_at": ts, "items": snap_items}
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return target


def is_recent_qr_date(qr_date_str: str, ref_date: date | None = None, window_days: int = 3) -> bool:
    """Return True when a YYYY-MM-DD QR announcement date falls within window_days of ref_date."""
    if not qr_date_str:
        return False
    try:
        qr_d = datetime.strptime(qr_date_str.strip(), "%Y-%m-%d").date()
        base_d = ref_date or datetime.now().date()
        return 0 <= (base_d - qr_d).days <= int(window_days)
    except ValueError:
        return False


def compute_fund_status_diff(
    prev_snap: dict[str, dict[str, Any]],
    verdicts: dict[str, dict[str, Any]],
    ref_date: date | None = None,
) -> dict[str, Any]:
    """Compare previous Fund Manager snapshot vs current verdicts and detect upgrades, downgrades, and new QRs."""
    upgrades, downgrades, new_counters, recent_qrs = [], [], [], []
    yes_cnt = no_cnt = 0

    for code, cur in sorted(verdicts.items(), key=lambda kv: str(kv[1].get("symbol", kv[0]))):
        if cur.get("is_benchmark"):
            continue
        cur_lbl = str(cur.get("label", "Tidak"))
        if cur_lbl == "Ya":
            yes_cnt += 1
        else:
            no_cnt += 1

        sym = str(cur.get("symbol", code))
        prev = prev_snap.get(code)
        qr_dt = str(cur.get("latest_qr_date", ""))
        entry = {
            "code": code,
            "symbol": sym,
            "label": cur_lbl,
            "prev_label": prev.get("label") if prev else None,
            "rate10_1y": float(cur.get("rate10_1y", 0.0)),
            "rate10": float(cur.get("rate10", 0.0)),
            "latest_qr_date": qr_dt,
            "summary": str(cur.get("summary", cur_lbl)),
        }

        if prev is None and prev_snap:
            new_counters.append(entry)
        elif prev is not None and prev.get("label") != cur_lbl:
            if cur_lbl == "Ya":
                upgrades.append(entry)
            else:
                downgrades.append(entry)

        qr_changed = bool(prev and qr_dt and qr_dt != str(prev.get("latest_qr_date", "")))
        if qr_changed or is_recent_qr_date(qr_dt, ref_date=ref_date, window_days=3):
            recent_qrs.append(entry)

    return {
        "has_baseline": bool(prev_snap),
        "total_yes": yes_cnt,
        "total_no": no_cnt,
        "upgrades": upgrades,
        "downgrades": downgrades,
        "new_counters": new_counters,
        "recent_qrs": recent_qrs,
    }


def format_eod_diff_summary(diff: dict[str, Any]) -> str:
    """Format human-readable Bahasa Melayu EOD summary of status shifts and new QRs."""
    lines = [
        f"=== SEMAKAN HARIAN PILIHAN FUND MANAGERS ({diff['total_yes']} Ya / {diff['total_no']} Tidak) ==="
    ]
    if not diff.get("has_baseline"):
        lines.append("[*] Snapshot asas berjaya disimpan hari ini sebagai rujukan esok dan seterusnya.")
    if diff["upgrades"]:
        lines.append("[+] NAIK TARAF (Tidak -> Ya):")
        for x in diff["upgrades"]:
            lines.append(f"    - {x['symbol']} ({x['code']}) | 1Y: {x['rate10_1y']:.1f}% | All: {x['rate10']:.1f}%")
    if diff["downgrades"]:
        lines.append("[!] TURUN TARAF (Ya -> Tidak):")
        for x in diff["downgrades"]:
            lines.append(f"    - {x['symbol']} ({x['code']}) | {x['summary']}")
    if not diff["upgrades"] and not diff["downgrades"] and diff.get("has_baseline"):
        lines.append("[=] Tiada perubahan status (Ya <-> Tidak) berbanding sesi lalu.")
    if diff["recent_qrs"]:
        lines.append("[QR BARU] Pengumuman QR dikesan dalam 3 hari terkini:")
        for x in diff["recent_qrs"]:
            lines.append(f"    - {x['symbol']} ({x['code']}) | QR: {x['latest_qr_date']} | Status: {x['label']}")
    return "\n".join(lines)


def run_eod_closure(
    fund_only: bool = False,
    headless: bool = True,
    snapshot_path: Path | None = None,
) -> dict[str, Any]:
    """Execute complete End-of-Day closure: BB sync, reports, Paper Trade sync, and Fund study + diff."""
    results: dict[str, Any] = {}
    if not fund_only:
        try:
            from sync_bb_lines import apply_updates_to_main, apply_updates_to_watchlist_md, calibrate_all
            bb_res = calibrate_all(include_triggered=False)
            results["bb_updated"] = apply_updates_to_main(bb_res)
            results["md_updated"] = apply_updates_to_watchlist_md(bb_res)
        except Exception as exc:
            results["bb_error"] = str(exc)

        try:
            from generate_report import main as run_rep
            import sys as _sys
            old_argv = _sys.argv
            _sys.argv = ["generate_report.py"]
            try:
                run_rep()
                results["report_ok"] = True
            finally:
                _sys.argv = old_argv
        except Exception as exc:
            results["report_error"] = str(exc)

        try:
            from generate_papertrade_report import generate_all_papertrade_reports
            from tv_paper_trader import sync_tv_paper_session
            results["tv_sync"] = sync_tv_paper_session(headless=headless, keep_open=False)
            md_p, docx_p = generate_all_papertrade_reports()
            results["paper_reports"] = [md_p.name, docx_p.name]
        except Exception as exc:
            results["tv_error"] = str(exc)

    from fund_manager_study import generate_all_fund_reports
    prev_snap = load_fund_snapshot(snapshot_path)
    fund_out = generate_all_fund_reports(apply_watchlist=True, build_history=True)
    diff = compute_fund_status_diff(prev_snap, fund_out["verdicts"])
    save_fund_snapshot(fund_out["verdicts"], snapshot_path)
    summary = format_eod_diff_summary(diff)
    results.update({"fund_out": fund_out, "diff": diff, "summary": summary})
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Execute Abu Hanifah EOD closure & Fund Manager diff check.")
    parser.add_argument("--fund-only", action="store_true", help="Only update Fund Manager watchlist, history.md & snapshot.")
    parser.add_argument("--no-headless", action="store_true", help="Show Chrome window when syncing TradingView.")
    args = parser.parse_args()
    out = run_eod_closure(fund_only=args.fund_only, headless=not args.no_headless)
    print(out["summary"])


if __name__ == "__main__":
    main()
