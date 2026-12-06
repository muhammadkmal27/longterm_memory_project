"""Generate detailed BBMTF + Fund Manager empirical proof archive (history.md)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
HISTORY_MD_FILE = BASE_DIR / "history.md"


def _format_event_line(ev: dict[str, Any]) -> str:
    """Format one historical BBMTF touch wave bullet matching empirical study style."""
    fresh_tag = "Fresh" if ev.get("fresh") else "Ulang"
    lvl = f"{ev['level']} RM{float(ev['entry']):.3f} {fresh_tag}"
    reb_s = f"{float(ev['reb_pct']):+.2f}%"
    dd_s = f"{float(ev['dd_pct']):.2f}%"
    tp_d = ev.get("hit_tp_day")
    sl_d = ev.get("hit_sl_day")
    if ev.get("clean_tp"):
        return f"  * `{ev['date']}` (`{lvl}`): **`{reb_s}`** *(DD `{dd_s}`, hari ke-{tp_d})* ✅"
    if float(ev["reb_pct"]) >= 10.0:
        sl_txt = f", kena SL hari ke-{sl_d} dahulu" if sl_d is not None else ""
        return f"  * `{ev['date']}` (`{lvl}`): **`{reb_s}`** *(tusuk `{dd_s}` dahulu{sl_txt})* 🟡"
    sl_txt = f"kena SL `-5%` hari ke-{sl_d}" if sl_d is not None else "tiada +10% dalam 30H"
    return f"  * `{ev['date']}` (`{lvl}`): `{reb_s}` *(DD `{dd_s}`, {sl_txt})* ❌"


def _format_stock_section(idx: int, item: dict[str, Any]) -> list[str]:
    """Render detailed multi-year + 1-year rebound proof block for one stock."""
    code, sym = item["code"], item["symbol"]
    events: list[dict[str, Any]] = item.get("events") or []
    waves, reb10, clean_tp = int(item.get("waves", 0)), int(item.get("reb10", 0)), int(item.get("clean_tp", 0))
    rate10 = float(item.get("rate10", 0.0))
    clean_pct = round(clean_tp / waves * 100.0, 1) if waves else 0.0

    w1y, r1y, c1y = int(item.get("waves_1y", 0)), int(item.get("reb10_1y", 0)), int(item.get("clean_1y", 0))
    rate1y = float(item.get("rate10_1y", 0.0))

    deep_evs = [e for e in events if e["level"] in ("Lower BB Weekly", "Mid BB Monthly", "Lower BB Monthly")]
    deep_wins = sum(1 for e in deep_evs if float(e["reb_pct"]) >= 10.0)
    deep_pct = round(deep_wins / len(deep_evs) * 100.0, 1) if deep_evs else 0.0

    funds = item.get("funds") or []
    fund_str = ", ".join(funds[:3]) if funds else "Tiada rekod ≥5% Sec138"
    verdict_icon = "✅ **YA — Pilihan Fund Managers**" if item.get("is_fund_choice") else "❌ **TIDAK — Belum Lepas Syarat**"
    label_tag = " `[PENANDA ARAS KAJIAN]`" if item.get("is_benchmark") else ""

    lines = [
        f"### {idx}. **{sym}** (`{code}`){label_tag} — *{waves} Gelombang Sentuhan Sejak 2024*",
        "",
        f"* **Status Pilihan Fund Managers**: {verdict_icon} | `MCap RM{float(item.get('mcap_m', 0)):,.1f}M` | `ROE {float(item.get('roe_val', 0)):.2f}%` | **Dana Berdaftar**: `{fund_str}`",
    ]
    if waves == 0:
        lines.extend(["* *(Data sejarah belum mencukupi `>= 2` gelombang sentuhan BB sejak 2024.)*", "", "---", ""])
        return lines

    reb_vals = [float(e["reb_pct"]) for e in events]
    hi_reb = max(reb_vals) if reb_vals else 0.0
    lines.append(
        f"* **Kadar Rebound `≥ +10%` (dalam 30 hari dagangan)**: **`{reb10} daripada {waves}` (`{rate10:.1f}%`)** *(puncak sehingga **`+{hi_reb:.2f}%`**)*"
    )
    lines.append(
        f"* **Kadar Capai `TP +10%` Bersih Tanpa Kena `SL -5%` Dahulu**: **`{clean_tp} daripada {waves}` (`{clean_pct:.1f}%`)**"
    )
    if deep_evs:
        lines.append(
            f"* **Sokongan Dalam (`Lower BB Weekly` & `Mid/Lower BB Monthly`)**: **`{deep_wins} daripada {len(deep_evs)}` gelombang (`{deep_pct:.1f}%`)** melantun `≥ +10%`"
        )

    evs_1y = [e for e in events if e.get("is_1y")]
    evs_older = [e for e in events if not e.get("is_1y")]
    lines.append(
        f"* **Khusus Dalam Setahun Terakhir (`1Y`, `12 Bulan Terkini`)**: Daripada **`{w1y}` gelombang**, **`{r1y} daripada {w1y}` (`{rate1y:.1f}%`)** melantun `≥ +10%` (`{c1y}` hit `TP +10%` bersih sebelum `SL -5%`):"
    )
    if evs_1y:
        for ev in evs_1y:
            lines.append(_format_event_line(ev))
    else:
        lines.append("  * *(Tiada sentuhan baharu dalam tempoh 12 bulan terkini.)*")

    if evs_older:
        lines.append(f"* **Rekod Terdahulu (`2024 – Sebelum 1Y`, `{len(evs_older)}` gelombang)**:")
        for ev in evs_older:
            lines.append(_format_event_line(ev))

    lines.extend(["", "---", ""])
    return lines


def build_history_markdown(items: list[dict[str, Any]], out_path: Path | None = None) -> Path:
    """Write complete empirical BBMTF + Fund Manager proof log to history.md."""
    target = out_path or HISTORY_MD_FILE
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    benchmarks = [x for x in items if x.get("is_benchmark")]
    watchlist_items = [x for x in items if not x.get("is_benchmark")]
    watchlist_items.sort(
        key=lambda x: (
            0 if x.get("is_fund_choice") else 1,
            -float(x.get("rate10_1y", 0.0)),
            -float(x.get("rate10", 0.0)),
            -float(x.get("mcap_m", 0.0)),
        )
    )

    yes_cnt = sum(1 for x in watchlist_items if x.get("is_fund_choice"))
    no_cnt = len(watchlist_items) - yes_cnt

    lines = [
        "# 📜 Bukti Sejarah Rebound BBMTF & Penilaian Pilihan Fund Managers (`history.md`)",
        "",
        f"* **Tarikh Kemaskini**: {now_str}",
        "* **Sumber Data**: KLSE Screener Real-Time / TradingView Feed (**Dividend & Corporate-Action Adjustment ON**)",
        "* **Metodologi Kajian (`2024 – Kini`)**: Setiap sentuhan garisan **Exact `Mid BB` & `Lower BB` (`Weekly` & `Monthly`)** dinilai pencapaian puncak rebound dalam **30 hari dagangan** serta prestasi **TP `+10%` vs SL `-5%`**.",
        f"* **Rumusan Watchlist Semasa (`{len(watchlist_items)}` Kaunter Unik)**: **`{yes_cnt}` ✅ Ya (`Pilihan Fund Managers`)** | **`{no_cnt}` ❌ Tidak**",
        "",
        "> [!NOTE]",
        "> Syarat lulus **`✅ Ya (Pilihan Fund Managers)`**: **(1)** Ada dana institusi berdaftar / *Mid-Large Cap* cair (`MCap >= RM500M` & `>= RM800k/hari`), **(2)** QR sihat (`ROE > 0%` & majoriti 4 suku untung), **(3)** Sejarah keseluruhan `2024–kini` `>= 50%` rebound `>= +10%`, **DAN (4)** Sejarah **1 tahun terkini (`1Y`)** juga `>= 50%` (min `2` rebound `>= +10%`).",
        "",
        "## 📊 Jadual Ringkasan Kesemua Kaunter",
        "",
        "| Bil | Kod | Kaunter | MCap (RM) | ROE (%) | Rekod 1Y (`>=10%`) | Rekod 2024-26 (`>=10%`) | Clean TP (`1Y / All`) | Pilihan Fund Managers |",
        "|:---:|:---:|:---|---:|---:|:---:|:---:|:---:|:---|",
    ]

    ordered = benchmarks + watchlist_items
    for i, it in enumerate(ordered, 1):
        w, r10, ct = int(it.get("waves", 0)), int(it.get("reb10", 0)), int(it.get("clean_tp", 0))
        w1y, r1y, c1y = int(it.get("waves_1y", 0)), int(it.get("reb10_1y", 0)), int(it.get("clean_1y", 0))
        p_all = f"{r10}/{w} ({float(it.get('rate10', 0.0)):.1f}%)" if w else "-"
        p_1y = f"{r1y}/{w1y} ({float(it.get('rate10_1y', 0.0)):.1f}%)" if w1y else "-"
        tag = " `[Benchmark]`" if it.get("is_benchmark") else ""
        fm_txt = "✅ **Ya**" if it.get("is_fund_choice") else "❌ **Tidak**"
        lines.append(
            f"| {i} | `{it['code']}` | **{it['symbol']}**{tag} | {float(it.get('mcap_m', 0)):,.1f}M | "
            f"{float(it.get('roe_val', 0)):.2f}% | {p_1y} | {p_all} | `{c1y}/{w1y}` / `{ct}/{w}` | {fm_txt} |"
        )

    lines.extend(["", "---", ""])
    if benchmarks:
        lines.extend(["## 🌟 Penanda Aras Kajian (`SCGBHD` & `MNHLDG`)", ""])
        for i, it in enumerate(benchmarks, 1):
            lines.extend(_format_stock_section(i, it))

    lines.extend([f"## 🔍 Sejarah Terperinci Setiap Kaunter Watchlist (`{len(watchlist_items)}` Kaunter)", ""])
    for i, it in enumerate(watchlist_items, 1):
        lines.extend(_format_stock_section(i, it))

    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target
