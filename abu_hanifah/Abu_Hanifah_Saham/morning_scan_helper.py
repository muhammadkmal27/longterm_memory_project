"""Helpers for morning Fresh Touch candidate scanning and summary reporting."""

REJECTED_AND_LEGACY_EXCLUDED = {
    # Legacy monitored / dropped non-fresh (including 3794 MCEMENT)
    "0217", "0339", "0292", "0270", "0245", "5325", "0338", "0225",
    "0267", "0251", "7544", "4243", "6742", "3794", "5147", "5084",
    "5340", "0318", "0208", "0311", "7233", "0215", "7230",
    # Rejected by user previously
    "0263", "0366", "5249", "0345", "5220", "6971", "7062", "1171",
    "5789", "7088", "6483", "7216", "5878", "6888", "0089", "5255",
    "5185", "5211", "6599",
}


def build_excluded_codes(targets=None, extra=None):
    """Build combined set of excluded stock codes from active targets and history."""
    monitored = {str(t["code"]).strip() for t in (targets or []) if t.get("code")}
    custom = {str(c).strip() for c in (extra or []) if c}
    return monitored | REJECTED_AND_LEGACY_EXCLUDED | custom


def format_morning_scan_summary(results):
    """Format morning scan Fresh Touch results into a concise summary report."""
    if not results:
        return "[!] Tiada kaunter berpotensi baharu dijumpai hari ini mengikut setup Fresh Touch."

    lines = [
        f"\n[+] Selesai! {len(results)} kaunter/setup berpotensi baharu dijumpai pagi ini:",
        f"{'KOD':<6} {'TICKER':<10} {'SETUP':<18} {'HARGA':<8} {'GARIS':<8} {'JARAK':<9} {'STATUS':<15} {'PILIHAN FUND MGR'}",
        "-" * 96,
    ]
    for item in results:
        code = str(item.get("code", ""))
        ticker = str(item.get("ticker", ""))
        setup = str(item.get("setup_type", item.get("level", "")))
        price = item.get("price")
        target = item.get("target_line", item.get("line_val"))
        dist = item.get("dist_pct")
        status = str(item.get("status_jarak", ""))
        fund_mgr = str(item.get("fund_summary", item.get("fund_choice", "-")))

        price_str = f"RM{price:.3f}" if isinstance(price, (int, float)) else "-"
        target_str = f"RM{target:.3f}" if isinstance(target, (int, float)) else "-"
        dist_str = f"+{dist:.2f}%" if isinstance(dist, (int, float)) else "-"
        lines.append(f"{code:<6} {ticker:<10} {setup:<18} {price_str:<8} {target_str:<8} {dist_str:<9} {status:<15} {fund_mgr}")
    return "\n".join(lines)
