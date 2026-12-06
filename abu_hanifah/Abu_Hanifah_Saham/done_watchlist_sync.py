"""Synchronize done_watchlist.md automatically with Kajian Abu Hanifah criteria."""

from datetime import datetime
from pathlib import Path
import re

BASE_DIR = Path(__file__).resolve().parent
DONE_WATCHLIST_FILE = BASE_DIR / "done_watchlist.md"
WATCHLIST_FILE = BASE_DIR / "watchlist_harian.md"

HISTORICAL_KAJIAN_MAP = {
    ("0217", "Lower BB Weekly"): "✅ **Lulus Kajian Abu Hanifah** *(ATR 10.9%, Ruang 37.6%, Drop90 -41.5%)*",
    ("0225", "Mid BB Monthly"): "✅ **Lulus Kajian Abu Hanifah** *(ATR 8.3%, Ruang 44.6%, Cerun +12.7%)*",
    ("0245", "Mid BB Monthly"): "✅ **Lulus Kajian Abu Hanifah** *(Potensi ≥10%)*",
    ("0208", "Mid BB Monthly"): "✅ **Lulus Kajian Abu Hanifah** *(Potensi ≥10%)*",
    ("0339", "Mid BB Monthly"): "✅ **Lulus Kajian Abu Hanifah** *(Potensi ≥10%)*",
    ("0339", "Lower BB Weekly"): "❌ **Tak Lulus Kajian Abu Hanifah** *(Lower BB Menjunam -10.3%)*",
    ("5147", "Mid BB Monthly"): "❌ **Tak Lulus Kajian Abu Hanifah** *(ATR 2.5%<3.8%)*",
    ("6742", "Lower BB Weekly"): "❌ **Tak Lulus Kajian Abu Hanifah** *(Lower BB Menjunam -4.7%)*",
    ("0251", "Mid BB Monthly"): "❌ **Tak Lulus Kajian Abu Hanifah** *(Cerun Mid -12.2%)*",
    ("0167", "Mid BB Monthly"): "✅ **Lulus Kajian Abu Hanifah** *(Potensi ≥10%)*",
    ("0292", "Mid BB Monthly"): "✅ **Lulus Kajian Abu Hanifah** *(Potensi ≥10%)*",
    ("0217", "Mid BB Monthly"): "✅ **Lulus Kajian Abu Hanifah** *(Potensi ≥10%)*",
}

MONTH_NAMES_BM = {
    "01": "Januari", "02": "Februari", "03": "Mac", "04": "April",
    "05": "Mei", "06": "Jun", "07": "Julai", "08": "Ogos",
    "09": "September", "10": "Oktober", "11": "November", "12": "Disember",
}


def extract_watchlist_kajian_reasons(watchlist_path: Path | None = None) -> dict:
    """Read Kajian Abu Hanifah status badges and reasons from watchlist_harian.md."""
    path = watchlist_path or WATCHLIST_FILE
    reasons = {}
    if not path.exists():
        return reasons
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cols = [c.strip() for c in line.split("|")[1:-1]]
        if len(cols) >= 10 and re.fullmatch(r"`?\d{4}`?", cols[0]):
            code = cols[0].strip("` ")
            level = cols[4].replace("**", "").strip()
            reasons[(code, level)] = cols[9]
    return reasons


def resolve_kajian_status(code: str, level: str, watchlist_reasons: dict | None = None) -> str:
    """Resolve explicit Kriteria Kajian Abu Hanifah pass/fail label for a target."""
    from main import LULUS_KAJIAN_KEYS

    key = (code, level)
    if key in HISTORICAL_KAJIAN_MAP:
        return HISTORICAL_KAJIAN_MAP[key]
    if watchlist_reasons and key in watchlist_reasons:
        return watchlist_reasons[key]
    if key in LULUS_KAJIAN_KEYS:
        return "✅ **Lulus Kajian Abu Hanifah** *(Potensi ≥10%)*"
    return "❌ **Tak Lulus Kajian Abu Hanifah**"


def _summarize_kajian_groups(enriched_rows: list) -> tuple[dict, dict]:
    """Compute live empirical stats comparing Lulus vs Tak Lulus Kajian Abu Hanifah."""
    groups = {"lulus": [], "tak_lulus": []}
    for r in enriched_rows:
        bucket = "lulus" if r["kajian"].startswith("✅") else "tak_lulus"
        groups[bucket].append(r)

    stats = {}
    for k, items in groups.items():
        n = len(items)
        win10 = sum(1 for x in items if x["rebound_pct"] >= 10.0)
        reb4 = sum(1 for x in items if x["rebound_pct"] >= 4.0)
        fail = sum(1 for x in items if x["status"].startswith("Gagal"))
        stats[k] = {
            "n": n, "win10": win10, "reb4": reb4, "fail": fail,
            "rate10": round(win10 / n * 100.0, 1) if n else 0.0,
        }
    return stats["lulus"], stats["tak_lulus"]


def format_done_watchlist_markdown(rows: list, watchlist_reasons: dict | None = None) -> str:
    """Build complete done_watchlist.md content with Kriteria Kajian Abu Hanifah column."""
    enriched = [
        {**r, "kajian": resolve_kajian_status(r["code"], r["level"], watchlist_reasons)}
        for r in rows
    ]
    st_pass, st_fail = _summarize_kajian_groups(enriched)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    lines = [
        "# 📜 Arkib Kaunter Selesai & Rekod Kajian Abu Hanifah (Done Watchlist)",
        "",
        f"* **Tarikh Kemaskini Automatik**: {now_str}",
        "* **Tujuan**: Menyimpan arkib sejarah lengkap kesemua kaunter yang telah menyentuh garisan sokongan **Mid/Lower BB (Weekly & Monthly)** berserta penilaian **Kriteria Kajian Abu Hanifah** (rebound `≥ 10%`).",
        "",
        "## 📊 Ringkasan Pembuktian Kriteria Kajian Abu Hanifah (Kes Sebenar)",
        "",
        "| Kumpulan Penilaian | Jumlah Kes | Berjaya TP (≥10%) | Rebound ≥4% | Gagal / Tembus | Kadar Kejayaan ≥10% |",
        "|:---|---:|---:|---:|---:|---:|",
        f"| ✅ **Lulus Kajian Abu Hanifah** | {st_pass['n']} | **{st_pass['win10']}** | {st_pass['reb4']} | {st_pass['fail']} | **{st_pass['rate10']}%** |",
        f"| ❌ **Tak Lulus Kajian Abu Hanifah** | {st_fail['n']} | **{st_fail['win10']}** | {st_fail['reb4']} | {st_fail['fail']} | **{st_fail['rate10']}%** |",
        "",
        "---",
        "",
    ]

    # Group rows by YYYY-MM
    by_month = {}
    for r in enriched:
        ym = r["date"][:7]
        by_month.setdefault(ym, []).append(r)

    for ym in sorted(by_month.keys(), reverse=True):
        yr, mo = ym.split("-")
        mo_name = MONTH_NAMES_BM.get(mo, mo)
        m_rows = by_month[ym]
        winners = [x for x in m_rows if x["rebound_pct"] >= 10.0 or x["status"].startswith("Berjaya")]

        lines.extend([
            f"## 📅 {mo_name} {yr}",
            "",
            "### 🏆 Rekod Kejayaan Penuh (Capai TP ≥ 10%)",
            "",
            "| Tarikh Sentuh | Waktu Hit (5m) | Kod | Nama Kaunter | Aras Teknikal Khusus | Harga Entry | Harga Puncak / TP | Keuntungan (%) | Nisbah R:R | Status | Kriteria Kajian Abu Hanifah |",
            "|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---|",
        ])
        if winners:
            for w in winners:
                lines.append(
                    f"| {w['date']} | **{w['time']}** | `{w['code']}` | **{w['ticker']}** | "
                    f"**{w['level']}** | RM{w['entry_price']:.3f} | RM{w['max_high']:.3f} *(+{w['rebound_pct']:.2f}%)* | "
                    f"**+{w['rebound_pct']:.2f}%** | 1 : 2 | ✅ Capai TP Penuh | {w['kajian']} |"
                )
        else:
            lines.append("| *(Tiada lagi)* | - | - | - | - | - | - | - | - | ⏳ Menunggu | - |")

        lines.extend([
            "",
            "*(Nota audit Dividend Adjustment ON 29/11/2026: 1) `PWRWELL` Lower BB Weekly 23 Nov [RM0.745] tidak menyentuh garis diselaraskan Dividen RM0.732 — sentuhan sebenar berlaku pada 26 Nov jam 14:39 [RM0.732]; 2) `SAMCHEM` Mid BB Monthly 26 Nov [RM0.400] tidak menyentuh RM0.377 lalu dikembalikan ke watchlist aktif; 3) `MNHLDG` Lower BB Weekly 24 Nov digugurkan kerana lilin minggu 16 Nov telah menyentuh garisan lebih awal).*",
            "",
            "### 📋 Arkib Keseluruhan Sentuhan Harian & Keputusan Kajian",
            "",
            "| Tarikh | Jam (5m) | Kod | Kaunter | Aras Teknikal Khusus | Harga Sentuh | Puncak Rebound | % Rebound | Low% Sblm Rebound | Status Terkini | Kriteria Kajian Abu Hanifah |",
            "|:---:|:---:|:---:|:---|:---|---:|---:|---:|---:|:---|:---|",
        ])
        for r in m_rows:
            lines.append(
                f"| {r['date']} ({r['day_bm']}) | {r['time']} | `{r['code']}` | **{r['ticker']}** | {r['level']} | "
                f"RM{r['entry_price']:.3f} | RM{r['max_high']:.3f} | **{r['rebound_pct']:+.2f}%** | {r['drawdown_pct']:+.2f}% | "
                f"{r['status']} | {r['kajian']} |"
            )
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def write_done_watchlist(rows: list, output_path: Path | None = None, watchlist_path: Path | None = None) -> Path:
    """Generate and persist updated done_watchlist.md with Kajian Abu Hanifah status."""
    target = output_path or DONE_WATCHLIST_FILE
    reasons = extract_watchlist_kajian_reasons(watchlist_path)
    content = format_done_watchlist_markdown(rows, reasons)
    target.write_text(content, encoding="utf-8")
    return target
