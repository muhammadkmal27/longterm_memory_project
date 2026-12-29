"""Fasa 8 — AI-Assisted QA & Visual Audit (Playwright + AI visual check).

Feature utama Abu Hanifah (folder utama `abu_hanifah/Abu_Hanifah_QA`) — standalone,
tidak bergantung pada Abu Hanifah Live (`Abu_Hanifah_Open_Interpreter`). Tool ini:
  1. Cari projek & fail docker-compose (utamakan `docker-compose.prod.yml`).
  2. Hidupkan perkhidmatan dalam Docker (production-like) — tiada fallback ke dev server.
  3. Playwright headless menangkap skrin setiap halaman + telemetri DOM (READ-ONLY).
  4. AI visual (DeepSeek vision) menilai setiap tangkapan skrin seperti pengguna manusia.
  5. Tulis `ai_assisted_qa.md` di root projek (TIDAK mengubah kod / tidak fix bug).
  6. Bersihkan kesan Docker (container, volume, imej baharu, build cache) selepas laporan siap.

Arahan prompting: "Abu Hanifah jalankan fasa 8" (dijalankan dari projek sasaran) atau
"Abu Hanifah jalankan fasa 8 pada projek <nama>".
CLI: python qa_audit.py [--project "<folder_projek>"] [--max-pages 12] [--no-ai] [--keep-docker]
    [--roles guest,free,paid] [--prod-url https://domain-production/]
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)

from qa_docker import (
    candidate_base_urls,
    cleanup_docker,
    compose_info,
    compose_project_name,
    compose_up,
    detect_compose_file,
    docker_df_text,
    ensure_docker_running,
    extract_debug_hint,
    find_project_dir,
    projects_with_compose,
    select_services,
    snapshot_image_ids,
    wait_for_base_url,
)
from qa_visual import audit_site
from qa_config import load_qa_settings, resolve_vision_model
from qa_roles import parse_roles, prepare_role_sessions, ROLE_LABELS

REPORT_NAME = "ai_assisted_qa.md"
EVIDENCE_DIR = ".qa_audit"

_FASA8_RE = re.compile(
    r"\b(?:fasa\s*8|fasa\s+kelapan|phase\s*8|ai[\s-]?assisted\s+qa|visual\s+audit|qa\s+visual)\b",
    re.IGNORECASE,
)
_SAFEGUARD_RE = re.compile(r"\bsafeguard\b", re.IGNORECASE)
_PROJECT_STOPWORDS = frozenset({
    "yang", "untuk", "dan", "dengan", "guna", "pakai", "menggunakan", "supaya",
    "sebab", "kerana", "pada", "di", "ni", "saya", "aku", "ini", "dalam",
    "jalankan", "jalan", "bagi", "serta", "tapi", "tetapi", "pula", "tu",
})


# ---------------------------------------------------------------------------
# Pencetus arahan & pengesanan projek
# ---------------------------------------------------------------------------

def is_fasa8_request(text: str) -> bool:
    """True bila Tuan meminta Fasa 8 (kecuali Fasa 8 Safeguard yang ada 4 fasa sahaja)."""
    raw = (text or "").strip()
    if not raw:
        return False
    if _SAFEGUARD_RE.search(raw):
        return False
    return bool(_FASA8_RE.search(raw))


def extract_project_spec(text: str) -> str:
    """Ambil nama/laluan projek daripada ayat arahan."""
    raw = text or ""
    quoted = re.search(r'["\']([A-Za-z]:[\\/][^"\']+)["\']', raw)
    if quoted:
        return quoted.group(1).strip()
    drive = re.search(r"([A-Za-z]:[\\/][^\r\n]+)", raw)
    if drive:
        candidate = drive.group(1).strip()
        tokens = candidate.split()
        for n in range(len(tokens), 0, -1):
            trial = " ".join(tokens[:n]).strip(" \"'.,;")
            if Path(trial).is_dir():
                return trial
        return candidate.split(" dan ")[0].split(" untuk ")[0].strip(" \"'.,;")
    project = re.search(r"\b(?:projek|project)\s+(.+)", raw, re.IGNORECASE)
    if project:
        keep: list[str] = []
        for word in project.group(1).strip().split():
            if word.lower().strip(".,;:!?'\"") in _PROJECT_STOPWORDS:
                break
            keep.append(word)
        spec = " ".join(keep).strip(" \"'.,;:!?")
        if spec:
            return spec
    return ""


def _match_project_in_text(text: str, roots: list[Path]) -> list[Path]:
    """Cari nama projek (yang ada docker-compose) disebut terus dalam ayat."""
    words = set(re.findall(r"[a-z0-9]+", (text or "").lower()))
    if not words:
        return []
    hits: list[Path] = []
    for project in projects_with_compose(roots):
        tokens = re.findall(r"[a-z0-9]+", project.name.lower())
        if tokens and all(tok in words for tok in tokens):
            hits.append(project)
    return hits


def _search_roots(settings) -> list[Path]:
    roots: list[Path] = []
    ws = getattr(settings, "workspace_root", None) if settings else None
    candidates: list = [ws]
    if ws:
        try:
            candidates.append(Path(ws).parent)
        except Exception:  # noqa: BLE001
            pass
    candidates.append(Path.cwd())
    for candidate in candidates:
        if not candidate:
            continue
        p = Path(candidate)
        if p.is_dir() and p not in roots:
            roots.append(p)
    return roots


def resolve_project_for_command(text: str, settings) -> tuple[Path | None, str]:
    """Pulangkan (folder_projek, mesej_ralat_kepada_Tuan)."""
    roots = _search_roots(settings)
    spec = extract_project_spec(text) or os.getenv("QA_PROJECT", "").strip()
    if spec:
        project = find_project_dir(spec, roots)
        if project is None:
            return None, f"Maaf Tuan, saya tak jumpa projek '{spec}' dengan fail docker-compose."
        return project, ""
    hits = _match_project_in_text(text, roots)
    if len(hits) == 1:
        return hits[0], ""
    if len(hits) > 1:
        names = ", ".join(p.name for p in hits[:5])
        return None, f"Maaf Tuan, nama projek kurang jelas ({names}). Sila sebut nama penuh projek."
    available = projects_with_compose(roots)
    if len(available) == 1:
        return available[0], ""
    if available:
        names = ", ".join(p.name for p in available[:6])
        return None, (
            "Tuan nak saya jalankan Fasa 8 pada projek yang mana? "
            f"Contoh: 'Abu Hanifah jalankan fasa 8 pada projek {available[0].name}'. "
            f"Projek yang ada docker-compose: {names}."
        )
    return None, "Maaf Tuan, saya tak jumpa sebarang folder projek yang mempunyai fail docker-compose."


# ---------------------------------------------------------------------------
# Laporan markdown
# ---------------------------------------------------------------------------

def _esc(value) -> str:
    text = " ".join(str(value or "").split())
    return text.replace("|", "\\|")


def _verdict_badge(verdict: str) -> str:
    return {
        "ok": "OK",
        "warning": "AMARAN",
        "broken": "DISYAKI ROSAK",
    }.get(verdict, "TIDAK DINILAI")


def _page_label(result: dict) -> str:
    metrics = result.get("metrics") or {}
    for key in ("h1", "h2"):
        values = metrics.get(key) or []
        if values and str(values[0]).strip():
            return str(values[0]).strip()[:60]
    title = str(metrics.get("title") or result.get("title") or "").strip()
    if title:
        return title[:60]
    path = str(result.get("final_url") or result.get("url") or "")
    path = re.sub(r"^https?://[^/]+", "", path) or "/"
    return path[:60]


def _technical_signals(result: dict) -> list[str]:
    metrics = result.get("metrics") or {}
    telemetry = result.get("telemetry") or {}
    signals: list[str] = []
    if result.get("error"):
        signals.append(f"Ralat navigasi Playwright: {result['error']}")
    status = result.get("http_status")
    if isinstance(status, int) and status >= 400:
        signals.append(f"HTTP {status}")
    if telemetry.get("console_errors"):
        signals.append(f"Ralat konsol ({len(telemetry['console_errors'])}): " + "; ".join(telemetry["console_errors"][:2]))
    if telemetry.get("page_errors"):
        signals.append("Ralat JS tidak tertangani: " + "; ".join(telemetry["page_errors"][:2]))
    if telemetry.get("failed_requests"):
        signals.append(f"Permintaan rangkaian gagal ({len(telemetry['failed_requests'])}): " + "; ".join(telemetry["failed_requests"][:2]))
    if telemetry.get("http_errors"):
        signals.append(
            f"Respons HTTP >= 400 ({len(telemetry['http_errors'])}): "
            + "; ".join(f"{e.get('status')} {e.get('url')}" for e in telemetry["http_errors"][:2])
        )
    if metrics.get("brokenImages"):
        signals.append(f"Imej rosak kelihatan ({len(metrics['brokenImages'])})")
    if metrics.get("overflowX"):
        signals.append(
            f"Overflow mendatar (lebar {metrics.get('scrollWidth')} > viewport {metrics.get('innerWidth')})"
        )
    if metrics.get("errorMarkers"):
        signals.append("Penanda teks mencurigakan: " + ", ".join(metrics["errorMarkers"]))
    return signals


def _counts(pages: list[dict]) -> dict:
    verdicts = {"ok": 0, "warning": 0, "broken": 0, "unknown": 0}
    severity = {"blocking": 0, "major": 0, "minor": 0}
    pages_with_signals = 0
    for page in pages:
        verdict = str((page.get("ai") or {}).get("verdict") or "").lower()
        if verdict in ("ok", "warning", "broken"):
            verdicts[verdict] += 1
        else:
            verdicts["unknown"] += 1
        for finding in (page.get("ai") or {}).get("findings") or []:
            sev = str(finding.get("severity") or "minor").lower()
            severity[sev if sev in severity else "minor"] += 1
        if _technical_signals(page):
            pages_with_signals += 1
    return {
        "total": len(pages),
        **verdicts,
        "severity": severity,
        "findings_total": sum(severity.values()),
        "pages_with_signals": pages_with_signals,
    }


def _role_order(pages: list[dict]) -> list[tuple[str, str]]:
    """Senarai (role_key, role_label) mengikut susunan muncul dalam hasil."""
    seen: dict[str, str] = {}
    for page in pages:
        key = str(page.get("role") or "guest")
        if key not in seen:
            seen[key] = str(page.get("role_label") or key)
    return list(seen.items())


def _counts_by_role(pages: list[dict]) -> list[dict]:
    """Kiraan ringkas per peranan: jumlah halaman + verdict + isu."""
    rows: list[dict] = []
    for key, label in _role_order(pages):
        subset = [p for p in pages if str(p.get("role") or "guest") == key]
        c = _counts(subset)
        rows.append({"key": key, "label": label, **c})
    return rows


def _overall_status(counts: dict) -> str:
    if counts["broken"]:
        return f"DISYAKI ROSAK — {counts['broken']} halaman perlu disemak segera"
    if counts["warning"]:
        return f"PERLU SEMAKAN — {counts['warning']} halaman mempunyai amaran"
    if counts["total"] and counts["unknown"] == counts["total"]:
        return "TIDAK DINILAI — tiada penilaian AI visual"
    return "OK — tiada masalah visual ketara dikesan"


def _cleanup_line(result: dict) -> str:
    cleanup = result.get("cleanup") or {}
    if cleanup.get("skipped"):
        return "TIDAK dibersihkan (`--keep-docker` / `QA_KEEP_DOCKER=true`)"
    if not cleanup:
        return "Tidak dijalankan"
    errs = cleanup.get("errors") or []
    return "Dibersihkan (container, volume, rangkaian, imej baharu & build cache)" + (
        f" — {len(errs)} amaran kecil" if errs else ""
    )


def _prod_page_url(page_url: str, base_url: str, prod_url: str) -> str:
    """Peta URL halaman QA (cth http://localhost/promo) -> URL production yang sepadan."""
    if not prod_url:
        return ""
    prod = prod_url.strip().rstrip("/")
    page_path = urlparse(page_url or "").path or "/"
    base_path = urlparse(base_url or "").path.rstrip("/")
    if base_path and page_path.startswith(base_path):
        page_path = page_path[len(base_path):] or "/"
    if not page_path.startswith("/"):
        page_path = "/" + page_path
    return prod + page_path


def build_report(result: dict) -> str:
    """Jana kandungan `ai_assisted_qa.md` daripada hasil audit (fungsi tulen)."""
    pages = result.get("pages") or []
    counts = _counts(pages)
    timestamp = result.get("timestamp") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    project_name = result.get("project_name") or Path(str(result.get("project_dir", ""))).name
    model = result.get("model") or "(tidak diketahui)"
    prod_url = str(result.get("prod_url") or "").strip().rstrip("/")
    base_url = str(result.get("base_url") or "")
    lines: list[str] = []
    lines.append(f"# AI-Assisted QA & Visual Audit — {project_name}")
    lines.append("")
    lines.append(
        f"> **Fasa 8 Abu Hanifah** · {timestamp}  "
    )
    lines.append(
        "> Audit adalah **READ-ONLY**: tool ini hanya menangkap skrin, menilai secara visual, dan menulis "
        f"laporan ini berserta bukti dalam `.qa_audit/`. **Tiada kod projek diubah dan tiada pepijat "
        "dibaiki secara automatik** — sila semak setiap dapatan dahulu sebelum membaiki."
    )
    lines.append("")
    lines.append("## Ringkasan Eksekutif")
    lines.append("")
    role_rows = _counts_by_role(pages)
    lines.append(f"- **Status keseluruhan:** {_overall_status(counts)}")
    lines.append(
        f"- **Halaman diuji:** {counts['total']} "
        f"(OK: {counts['ok']} · Perlu semakan: {counts['warning']} · "
        f"Disyaki rosak: {counts['broken']} · Tidak dinilai: {counts['unknown']})"
    )
    if len(role_rows) > 1 or (role_rows and role_rows[0]["key"] != "guest"):
        lines.append(
            "- **Peranan diuji:** "
            + " · ".join(
                f"{r['label']} ({r['key']}): {r['total']} halaman — OK {r['ok']}, "
                f"amaran {r['warning']}, disyaki rosak {r['broken']}"
                for r in role_rows
            )
        )
    lines.append(
        f"- **Jumlah dapatan AI:** {counts['findings_total']} "
        f"(blocking: {counts['severity']['blocking']} · major: {counts['severity']['major']} · "
        f"minor: {counts['severity']['minor']})"
    )
    lines.append(f"- **Halaman dengan isyarat teknikal (konsol/rangkaian/HTTP/imej):** {counts['pages_with_signals']}")
    lines.append("")
    lines.append("| Perkara | Nilai |")
    lines.append("| :--- | :--- |")
    lines.append(f"| Tarikh audit | {timestamp} |")
    lines.append(f"| Projek | `{result.get('project_dir', '')}` |")
    lines.append(f"| URL asas | `{result.get('base_url', '')}` |")
    if prod_url:
        lines.append(f"| URL production (semakan manual) | [{prod_url}]({prod_url}) |")
    lines.append(f"| Fail Docker Compose | `{result.get('compose_file', '')}` |")
    lines.append(f"| Nama projek Docker | `{result.get('compose_project_name', '')}` |")
    lines.append(f"| Model AI visual | {model} |")
    lines.append(f"| Tempoh audit | {result.get('duration_seconds', 0)} saat |")
    lines.append(f"| Pembersihan Docker | {_cleanup_line(result)} |")
    lines.append("")
    if prod_url:
        lines.append(
            "> **Semakan production (manual):** pautan production di bawah adalah untuk Tuan semak sendiri. "
            "Tool ini **tidak** melawat production — tiada trafik atau data analitik production terjejas. "
            "Halaman dinamik ber-UUID (cth `video/<uuid>`, `quiz/<lang>/<uuid>`, `special/<uuid>`) menggunakan "
            "ID DB QA, jadi ID itu mungkin tiada di production — semak halaman senarai sepadan (`/video`, "
            "`/special`) atau halaman statik."
        )
        lines.append("")

    lines.append("## Senarai Halaman")
    lines.append("")
    multi_role = len(role_rows) > 1 or (role_rows and role_rows[0]["key"] != "guest")
    role_cols = " Peranan |" if multi_role else ""
    role_sep = " :--- |" if multi_role else ""
    prod_cols = " URL Production |" if prod_url else ""
    prod_sep = " :--- |" if prod_url else ""
    lines.append(
        f"| # |{role_cols} Halaman | URL |{prod_cols} HTTP | Verdict AI | Isu | Isyarat teknikal | Bukti skrin |"
    )
    lines.append(f"| :- |{role_sep} :--- | :--- |{prod_sep} :--- | :--- | :--- | :--- | :--- |")
    for page in pages:
        ai = page.get("ai") or {}
        findings = ai.get("findings") or []
        signals = _technical_signals(page)
        shot = page.get("screenshot") or ""
        shot_cell = f"[{Path(shot).name}]({shot})" if shot else "-"
        role_cell = (
            f" {_esc(page.get('role_label') or page.get('role') or 'guest')} |" if multi_role else ""
        )
        prod_cell = ""
        if prod_url:
            prod_link = _prod_page_url(
                str(page.get("final_url") or page.get("url") or ""), base_url, prod_url
            )
            prod_cell = f" [buka]({prod_link})" if prod_link else " -"
        lines.append(
            f"| {page.get('index', '')} |{role_cell} {_esc(_page_label(page))} "
            f"| `{_esc(page.get('final_url') or page.get('url'))}` |{prod_cell} "
            f"| {page.get('http_status') if page.get('http_status') is not None else '-'} "
            f"| **{_verdict_badge(str(ai.get('verdict') or 'tidak dinilai'))}** "
            f"| {len(findings)} | {len(signals)} | {shot_cell} |"
        )
    lines.append("")
    if result.get("role_notes"):
        lines.append("**Catatan peranan ujian:**")
        lines.append("")
        for note in result["role_notes"]:
            lines.append(f"- {note}")
        lines.append("")

    lines.append("## Dapatan Perincian")
    lines.append("")
    for page in pages:
        ai = page.get("ai") or {}
        verdict = str(ai.get("verdict") or "tidak dinilai")
        role_tag = (
            f"[{page.get('role_label') or page.get('role') or 'guest'}] " if multi_role else ""
        )
        lines.append(
            f"### {page.get('index', '')}. {role_tag}{_page_label(page)} — {_verdict_badge(verdict)}"
        )
        lines.append("")
        lines.append(f"- **URL:** `{page.get('final_url') or page.get('url')}`")
        if prod_url:
            prod_link = _prod_page_url(
                str(page.get("final_url") or page.get("url") or ""), base_url, prod_url
            )
            if prod_link:
                lines.append(f"- **Semak di production (manual):** [{prod_link}]({prod_link})")
        http_status = page.get("http_status")
        metrics = page.get("metrics") or {}
        lines.append(
            f"- **HTTP:** {http_status if http_status is not None else '-'} · "
            f"**Tajuk:** {metrics.get('title') or '(kosong)'}"
        )
        if page.get("error"):
            lines.append(f"- **Ralat Playwright:** {page['error']}")
        summary_text = str(ai.get("summary") or "").strip()
        if summary_text:
            lines.append(f"- **Ringkasan AI:** {summary_text}")
        else:
            lines.append("- **Ringkasan AI:** (tiada)")
        findings = ai.get("findings") or []
        if ai.get("error"):
            lines.append(f"- **Catatan AI:** tidak dinilai sepenuhnya — {ai['error']}")
        if findings:
            lines.append("- **Dapatan AI (perlu disemak manusia):**")
            for finding in findings:
                lines.append(
                    f"  - `{str(finding.get('severity', 'minor')).upper()}` "
                    f"**{finding.get('title', '')}** "
                    f"(keyakinan {finding.get('confidence', 50)}%) — {finding.get('evidence', '')}"
                )
        else:
            lines.append("- **Dapatan AI:** Tiada dapatan.")
        signals = _technical_signals(page)
        if signals:
            lines.append("- **Isyarat teknikal (fakta, bukan semestinya pepijat):**")
            for sig in signals:
                lines.append(f"  - {sig}")
        else:
            lines.append("- **Isyarat teknikal:** Tiada")
        if page.get("screenshot"):
            lines.append(f"- **Bukti skrin:** [`{page['screenshot']}`]({page['screenshot']})")
        metrics_excerpt = str(metrics.get("excerpt") or "").strip()
        if metrics_excerpt:
            lines.append(f"- **Petikan teks halaman:** {metrics_excerpt[:280]}")
        lines.append("")

    lines.append("## Status Docker & Pembersihan")
    lines.append("")
    lines.append(
        f"- **Persekitaran:** Docker (production-like) menggunakan `{result.get('compose_file', '')}` "
        f"dengan nama projek `{result.get('compose_project_name', '')}`. "
        "Tiada fallback kepada pelayan dev tempatan."
    )
    lines.append(f"- **Status pembersihan:** {_cleanup_line(result)}")
    if result.get("docker_log_tail"):
        lines.append("- **Log ringkas `docker compose up` (hujung):**")
        lines.append("")
        lines.append("```text")
        lines.append(str(result["docker_log_tail"])[-1200:].strip())
        lines.append("```")
        lines.append("")
    cleanup = result.get("cleanup") or {}
    if cleanup and not cleanup.get("skipped"):
        lines.append("- **Arahan pembersihan dijalankan:**")
        for cmd in cleanup.get("commands") or []:
            status = "OK" if cmd.get("ok") else "AMARAN"
            lines.append(f"  - `{_esc(cmd.get('cmd', ''))}` — {status}")
        if cleanup.get("stopped_desktop"):
            lines.append("- **Docker Desktop:** dihentikan semula kerana tool ini yang menghidupkannya.")
        lines.append("")
        lines.append("**Penggunaan cakera Docker SEBELUM audit:**")
        lines.append("")
        lines.append("```text")
        lines.append(str(cleanup.get("df_before") or result.get("df_before") or "(tiada data)").strip())
        lines.append("```")
        lines.append("")
        lines.append("**Penggunaan cakera Docker SELEPAS pembersihan:**")
        lines.append("")
        lines.append("```text")
        lines.append(str(cleanup.get("df_after") or "(tiada data)").strip())
        lines.append("```")
        lines.append("")
    elif cleanup.get("skipped"):
        lines.append("- Docker dibiarkan hidup atas permintaan (`--keep-docker`).")
        lines.append("")

    lines.append("## Metodologi & Had Semakan")
    lines.append("")
    lines.append(
        "1. **Persekitaran Docker (production-like):** projek dijalankan melalui `docker compose up -d --build` "
        "seperti yang ditetapkan dalam fail compose projek. Jika Docker gagal, audit tidak diteruskan "
        "(tidak guna `npm run dev` / `php artisan serve` sebagai ganti)."
    )
    lines.append(
        "2. **Playwright (read-only):** Chrome headless, viewport 1440×900, tangkapan skrin penuh "
        "(full-page) selepas scroll untuk memuatkan elemen lazy. Tool hanya **melayari pautan** — "
        "tidak mengisi/menghantar borang, tidak menekan butang yang mengubah data, dan tidak log masuk "
        "dengan akaun sebenar (kecuali peranan ujian khas di bawah)."
    )
    if multi_role:
        lines.append(
            "3. **Peranan diuji (--roles):** setiap peranan di-crawl dalam konteks pelayar berasingan "
            "(storage_state Playwright) — "
            + ", ".join(f"**{r['label']}** (`{r['key']}`)" for r in role_rows)
            + ". Untuk peranan `free`/`paid`, tool mendaftar **satu akaun ujian baharu** melalui borang "
            "pendaftaran aplikasi, kemudian (jika `paid`) menaik taraf akaun itu melalui aliran "
            "pembayaran **sandbox** aplikasi (cth. ToyyibPay `dev.toyyibpay.com`). Akaun ujian ini "
            "ialah satu-satunya data yang diubah dalam audit ini."
        )
    lines.append(
        "4. **AI visual check:** setiap tangkapan skrin dinilai oleh model vision DeepSeek "
        f"(`{model}`) seperti pengguna manusia. Prompt menetapkan supaya AI **tidak** menganggap reka bentuk "
        "sengaja, empty state, atau ciri yang tiada sebagai pepijat — hanya kerosakan yang benar-benar "
        "kelihatan (halaman ralat, halaman kosong, teks bertindih/terpotong, imej rosak, kontras tidak "
        "boleh dibaca, susun atur pecah)."
    )
    lines.append(
        "5. **Bukan ujian fungsi mendalam:** aliran seperti muat naik fail, semakan e-mel, atau kuiz "
        "interaktif tidak diuji secara terperinci. Senarai halaman terhad kepada pautan yang ditemui "
        "(lihat `--max-pages`)."
    )
    lines.append(
        "6. **Had AI:** penilaian visual AI boleh tersilap anggap. Setiap dapatan di bawah adalah "
        "**disyaki**, bukan pengesahan muktamad — Tuan perlu semak bukti skrin dahulu."
    )
    lines.append("")

    lines.append("## Langkah Seterusnya (Untuk Tuan Semak)")
    lines.append("")
    lines.append(f"1. Buka folder `{EVIDENCE_DIR}/screenshots/` dalam projek dan semak setiap bukti skrin.")
    lines.append(
        "   - Jika preview Markdown masih menunjukkan laporan lama (nama fail gambar tidak dijumpai), "
        "tutup & buka semula preview atau jalankan `Developer: Reload Window`."
    )
    lines.append("2. Tandakan dapatan AI yang benar-benar pepijat; abaikan cadangan kosmetik jika ia reka bentuk sengaja.")
    lines.append("3. Baiki secara manual (atau minta AI lain) — tool ini sengaja **tidak** membaiki apa-apa.")
    lines.append("4. Selepas pembaikan, jalankan semula: *\"Abu Hanifah jalankan fasa 8\"* untuk audit baharu.")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Orkestrasi penuh
# ---------------------------------------------------------------------------

def _env_bool(name: str, default: bool) -> bool:
    raw = (os.getenv(name, "") or "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "ya", "on"}


def _write_evidence_ignore(evidence_dir: Path) -> None:
    try:
        evidence_dir.mkdir(parents=True, exist_ok=True)
        ignore = evidence_dir / ".gitignore"
        if not ignore.exists():
            ignore.write_text("*\n", encoding="utf-8")
    except OSError:
        pass


def run_qa_audit(
    project_dir: Path | str,
    settings=None,
    *,
    max_pages: int | None = None,
    base_url: str | None = None,
    compose_file: str | None = None,
    use_ai: bool | None = None,
    keep_docker: bool | None = None,
    wait_seconds: int | None = None,
    roles: list[str] | None = None,
    prod_url: str | None = None,
    progress=None,
) -> dict:
    """Jalankan Fasa 8 penuh. Returns dict hasil (ok, report_path, pages, error, cleanup...)."""
    say = progress or (lambda msg: print(msg, flush=True))
    started = time.time()
    project_dir = Path(project_dir).expanduser().resolve()
    result: dict = {
        "ok": False,
        "project_dir": str(project_dir),
        "project_name": project_dir.name,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "base_url": "",
        "prod_url": (prod_url or os.getenv("QA_PROD_URL", "") or "").strip(),
        "compose_file": "",
        "compose_project_name": "",
        "docker_version": "",
        "model": "",
        "pages": [],
        "error": "",
        "cleanup": {},
        "docker_log_tail": "",
        "duration_seconds": 0,
    }
    if settings is not None:
        result["model"] = resolve_vision_model(settings)
        if max_pages is None:
            max_pages = settings.max_pages
        if use_ai is None:
            use_ai = settings.use_ai
        if keep_docker is None:
            keep_docker = settings.keep_docker
        if wait_seconds is None:
            wait_seconds = settings.wait_seconds
        if base_url is None:
            base_url = settings.base_url or None
        if compose_file is None:
            compose_file = settings.compose_file or None
    if max_pages is None:
        max_pages = int(os.getenv("QA_MAX_PAGES", "12") or 12)
    if use_ai is None:
        use_ai = _env_bool("QA_USE_AI", True)
    if keep_docker is None:
        keep_docker = _env_bool("QA_KEEP_DOCKER", False)
    if wait_seconds is None:
        wait_seconds = int(os.getenv("QA_WAIT_SECONDS", "180") or 180)

    if not project_dir.is_dir():
        result["error"] = f"Folder projek tidak dijumpai: {project_dir}"
        return result

    compose = detect_compose_file(project_dir, compose_file)
    if compose is None:
        result["error"] = (
            "Tiada fail docker-compose (.yml/.yaml) dijumpai dalam folder projek. "
            "Fasa 8 memerlukan persekitaran Docker."
        )
        return result
    result["compose_file"] = str(compose)
    info = compose_info(compose)
    urls = candidate_base_urls(info, env_url=base_url)
    project_name = compose_project_name(project_dir)
    result["compose_project_name"] = project_name
    services = select_services(info, excluded=getattr(settings, "exclude_services", None))
    result["services"] = services
    result["df_before"] = ""

    evidence_dir = project_dir / EVIDENCE_DIR
    screenshots_dir = evidence_dir / "screenshots"
    _write_evidence_ignore(evidence_dir)
    docker_log = evidence_dir / "docker_up.log"

    say(f"[Fasa 8] Projek : {project_dir.name}")
    say(f"[Fasa 8] Compose: {compose.name} | calon URL: {', '.join(urls)}")
    ok_docker, docker_detail, started_desktop = ensure_docker_running(timeout=max(60, wait_seconds))
    if not ok_docker:
        result["error"] = f"Docker tidak dapat dihidupkan: {docker_detail}"
        result["duration_seconds"] = round(time.time() - started, 1)
        return result
    result["docker_version"] = docker_detail
    df_before = docker_df_text()
    result["df_before"] = df_before
    images_before = snapshot_image_ids()

    compose_ok = False
    try:
        say(
            "[Fasa 8] Docker: membina & menghidupkan perkhidmatan "
            f"({', '.join(services) or 'semua'}) (production-like)..."
        )
        compose_ok, up_out, _cmd = compose_up(compose, project_name, project_dir, services=services)
        try:
            docker_log.write_text(up_out, encoding="utf-8")
        except OSError:
            pass
        result["docker_log_tail"] = up_out[-1500:] if up_out else ""
        if not compose_ok:
            hint = extract_debug_hint(up_out)
            result["error"] = "Docker compose gagal dihidupkan" + (f": {hint}" if hint else "")
            return result

        say("[Fasa 8] Menunggu pelayan sedia...")
        chosen_url, status, err = wait_for_base_url(urls, timeout=float(wait_seconds))
        if not chosen_url:
            result["error"] = (
                f"Pelayan tidak sedia pada {', '.join(urls)} dalam {wait_seconds}s ({err})"
            )
            return result
        result["base_url"] = chosen_url
        say(f"[Fasa 8] Pelayan sedia: {chosen_url} (HTTP {status})")

        role_keys = [k for k in (roles or ["guest"]) if k in ROLE_LABELS] or ["guest"]
        role_specs, role_notes = prepare_role_sessions(
            chosen_url, evidence_dir, role_keys, progress=say
        )
        result["role_notes"] = role_notes
        say(
            "[Fasa 8] Peranan: "
            + ", ".join(f"{s['label']} ({s['key']})" for s in role_specs)
        )
        pages = audit_site(
            chosen_url,
            screenshots_dir,
            max_pages=max_pages,
            use_ai=use_ai,
            settings=settings,
            progress=say,
            roles=role_specs,
        )
        result["pages"] = pages
        if not pages:
            result["error"] = "Tiada halaman berjaya ditangkap oleh Playwright."
            return result
        result["ok"] = True
        return result
    except Exception as exc:  # noqa: BLE001
        result["error"] = f"Ralat audit: {type(exc).__name__}: {exc}"[:400]
        return result
    finally:
        # Pembersihan Docker WAJIB berlaku (berjaya atau gagal) supaya tiada sisa makan ruang.
        if not keep_docker:
            say("[Fasa 8] Membersihkan kesan Docker (container, volume, imej, build cache)...")
            try:
                result["cleanup"] = cleanup_docker(
                    compose, project_name, project_dir,
                    images_before=images_before, df_before=df_before,
                    started_docker=started_desktop, keep_docker=False,
                )
            except Exception as exc:  # noqa: BLE001
                result["cleanup"] = {"errors": [f"gagal bersih: {exc}"], "df_before": df_before, "df_after": df_before}
        else:
            result["cleanup"] = {"skipped": True, "df_before": df_before, "df_after": df_before}
        result["duration_seconds"] = round(time.time() - started, 1)
        if result.get("ok"):
            try:
                report_path = project_dir / REPORT_NAME
                report_path.write_text(build_report(result), encoding="utf-8")
                result["report_path"] = str(report_path)
            except OSError as exc:
                result["ok"] = False
                result["error"] = f"Gagal tulis laporan {REPORT_NAME}: {exc}"


def _cleanup_voice_line(result: dict) -> str:
    cleanup = result.get("cleanup") or {}
    if cleanup.get("skipped"):
        return "Docker dibiarkan hidup seperti diminta."
    if not result.get("ok") and not cleanup.get("commands"):
        return ""
    return "Docker sudah dibersihkan."


def voice_summary(result: dict) -> str:
    """Ringkasan pendek & mesra TTS dalam Bahasa Melayu."""
    if not result.get("ok"):
        cleanup_txt = _cleanup_voice_line(result)
        msg = f"Maaf Tuan, Fasa 8 tidak berjaya. {result.get('error', 'punca tidak diketahui')}."
        msg += " Tiada kod projek diubah."
        return f"{msg} {cleanup_txt}".strip()
    pages = result.get("pages") or []
    counts = _counts(pages)
    name = result.get("project_name") or "projek"
    parts = [
        f"Baik Tuan, Fasa 8 selesai. Saya uji {counts['total']} halaman dalam Docker: "
        f"{counts['ok']} OK, {counts['warning']} perlu semakan, {counts['broken']} disyaki rosak."
    ]
    role_rows = _counts_by_role(pages)
    if len(role_rows) > 1 or (role_rows and role_rows[0]["key"] != "guest"):
        parts.append(
            "Peranan: "
            + ", ".join(f"{r['label']} {r['total']} halaman ({r['broken']} rosak)" for r in role_rows)
            + "."
        )
    if counts["unknown"]:
        parts.append(f"{counts['unknown']} halaman tidak dinilai AI.")
    top_finding = next(
        (
            finding
            for page in pages
            for finding in ((page.get("ai") or {}).get("findings") or [])
            if finding.get("severity") in ("blocking", "major")
        ),
        None,
    )
    if top_finding and top_finding.get("title"):
        parts.append(f"Isu utama: {top_finding['title']}.")
    parts.append(f"Laporan penuh ada di fail ai_assisted_qa.md dalam projek {name}.")
    cleanup_txt = _cleanup_voice_line(result)
    if cleanup_txt:
        parts.append(cleanup_txt)
    return " ".join(parts)


def run_fasa8_command(text: str, settings, progress=None) -> str:
    """Entry programatik: huraikan 'Abu Hanifah jalankan fasa 8 [pada projek X]' dan jalankan."""
    project, error = resolve_project_for_command(text, settings)
    if project is None:
        return error
    result = run_qa_audit(project, settings, progress=progress)
    return voice_summary(result)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fasa 8 — AI-Assisted QA & Visual Audit (Playwright + AI visual, Docker, read-only)."
    )
    parser.add_argument(
        "--project",
        default=None,
        help="Folder projek atau nama projek. Lalai: QA_PROJECT, kemudian folder semasa (cwd).",
    )
    parser.add_argument("--max-pages", type=int, default=None, help="Had halaman (lalai 12; 0 = semua sehingga 60).")
    parser.add_argument("--base-url", default=None, help="URL asas khusus (lalai: teka dari port compose).")
    parser.add_argument(
        "--prod-url",
        default=None,
        help="URL production (cth https://bijakenglish.imat.my/) untuk dipautkan dalam laporan sebagai "
        "semakan manual Tuan. Tool TIDAK melawat production.",
    )
    parser.add_argument("--compose-file", default=None, help="Fail compose khusus (lalai: *.prod.yml, kemudian *.yml).")
    parser.add_argument("--no-ai", action="store_true", help="Matikan semakan visual AI (DOM/telemetry sahaja).")
    parser.add_argument("--keep-docker", action="store_true", help="Jangan bersihkan Docker selepas audit.")
    parser.add_argument("--wait-seconds", type=int, default=None, help="Had masa menunggu pelayan sedia.")
    parser.add_argument(
        "--roles",
        default=None,
        help="Peranan untuk diaudit, dipisah koma: guest (lalai), free, paid, admin. "
        "free/paid mendaftar satu akaun ujian baharu; paid menaik tarafnya melalui pembayaran sandbox; "
        "admin log masuk melalui API menggunakan env QA_ADMIN_EMAIL/QA_ADMIN_PASSWORD (DB QA sahaja).",
    )
    parser.add_argument("--quiet", action="store_true", help="Kurangkan cetakan kemajuan.")
    args = parser.parse_args(argv)

    settings = load_qa_settings()
    project_arg = (args.project or os.getenv("QA_PROJECT") or "").strip()
    if project_arg:
        project = Path(project_arg)
        if not project.is_dir():
            candidate = find_project_dir(project_arg, _search_roots(settings))
            if candidate is not None:
                project = candidate
    else:
        project = Path.cwd()

    result = run_qa_audit(
        project,
        settings,
        max_pages=args.max_pages,
        base_url=args.base_url,
        compose_file=args.compose_file,
        use_ai=False if args.no_ai else None,
        keep_docker=True if args.keep_docker else None,
        wait_seconds=args.wait_seconds,
        roles=parse_roles(args.roles),
        prod_url=args.prod_url,
        progress=None if args.quiet else (lambda msg: print(msg, flush=True)),
    )
    print("\n" + voice_summary(result))
    if result.get("report_path"):
        print(f"Laporan: {result['report_path']}")
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
