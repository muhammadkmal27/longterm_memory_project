"""Lapisan 'Python Custom' Abu Hanifah — semua dalam satu fail, satu suis `.env`.

Python custom = skrip Python tersuai projek Tuan yang Abu Hanifah tahu guna
(laluan + arahan CLI) DAN panduan yang disuntik ke dalam system prompt supaya
Open Interpreter tahu cara memanggilnya.

Suis `.env`:

    USE_CUSTOM_PYTHON=true    (lalai) -> python custom AKTIF
    USE_CUSTOM_PYTHON=false             -> python custom DIMATIKAN

Bila `USE_CUSTOM_PYTHON=false`:
  * `build_custom_python_guide()` memulangkan arahan "MOD TANPA PYTHON CUSTOM"
    (bukan senarai laluan/skrip custom) untuk system prompt.
  * `AgentBrain._handle_memory_or_shortcut()` melangkau semua shortcut Python
    custom (buka laman/aplikasi, snapshot, research, Playwright launcher,
    monitor/scan saham, Threads, watchlist) — arahan terus dihantar kepada
    Open Interpreter yang hanya berpandukan fail `abu_hanifah/skills/*.md`.
"""

from dataclasses import dataclass
from pathlib import Path

CUSTOM_PYTHON_ENV = "USE_CUSTOM_PYTHON"


@dataclass(frozen=True)
class CustomPythonScript:
    """Satu skrip/aplikasi Python custom Tuan yang Abu Hanifah tahu guna."""

    nama: str
    laluan: str  # templat laluan; {root} = folder abu_hanifah
    butiran: str = ""  # arahan/skrip ringkas (diletak dalam kurungan)


# SENARAI UTAMA python custom Tuan (satu-satunya sumber untuk system prompt).
CUSTOM_PYTHON_SCRIPTS: tuple[CustomPythonScript, ...] = (
    CustomPythonScript(
        nama="Monitor Saham BBMTF",
        laluan=r"{root}\Abu_Hanifah_Saham",
        butiran="skrip utama: main.py --monitor, scan: scan_rolling_pure_bb.py --auto-add, watchlist: watchlist_harian.md",
    ),
    CustomPythonScript(
        nama="Browser Playwright Utama (Saham + Gmail + TradingView + KLSE)",
        laluan=r"{root}\Abu_Hanifah_Saham",
        butiran=(
            'buka_browser_login.py --url "<URL>", cdp_chart_tool.py '
            "`open --site klse|tv --query <NAMA_ATAU_KOD>`, `draw --mode trendline|hline`, "
            "`price --query <NAMA_ATAU_KOD>`; URL carta KLSE sebenar ialah "
            "https://www.klsescreener.com/v2/charting/chart/<KOD> bukan /v2/stocks/chart; "
            "sentiasa UTAMAKAN profil browser_profile & sambung CDP http://127.0.0.1:9222 "
            "menggunakan blok bahasa `python` secara langsung — DILARANG guna PowerShell "
            "untuk tulis fail `.py`"
        ),
    ),
    CustomPythonScript(
        nama="Browser Playwright Threads (khusus bila disebut Threads)",
        laluan=r"{root}\Abu_Hanifah_Automatic",
        butiran="buka_browser_threads.py; profil kekal: threads_profile",
    ),
    CustomPythonScript(
        nama="Automasi Threads",
        laluan=r"{root}\Abu_Hanifah_Automatic",
        butiran="skrip utama: main.py --post-now --variation 2",
    ),
    CustomPythonScript(
        nama="Projek Parameters / Safeguard",
        laluan=r"{root}\Abu_Hanifah_Parameters dan {root}\Abu_Hanifah_Safeguard",
    ),
)

_GUIDE_HEADER = """Laluan Sistem Tempatan Tuan:
- Otak & Memori Kekal: {root}"""

_CUA_LINE = (
    "- Output CUA (khusus Abu Hanifah Live): {cua_dir} — SEMUA screenshot, state JSON, "
    "accessibility tree, log dan script cua WAJIB disimpan di sini sahaja."
)

# Panduan ganti bila python custom dimatikan: arahkan AI guna skill sahaja.
SKILL_ONLY_GUIDE = """MOD TANPA PYTHON CUSTOM (USE_CUSTOM_PYTHON=false):
- Semua skrip Python custom projek Tuan DIMATIKAN sepenuhnya. JANGAN jalankan, cari, atau reka skrip Python custom untuk menyiapkan tugasan.
- Selesaikan tugasan menggunakan keupayaan asas Open Interpreter (shell, PowerShell, CLI) dan IKUT skill Abu Hanifah dalam [Rujukan Skill] / [Indeks Skill Abu Hanifah] sepenuhnya.
- Jika tiada skill yang sepadan, ambil langkah paling asas dan beritahu Tuan dengan jujur jika tidak berjaya.
""" + _CUA_LINE


def is_custom_python_enabled(settings) -> bool:
    """True bila `USE_CUSTOM_PYTHON` (.env) membenarkan python custom."""
    return bool(getattr(settings, "use_custom_python", True))


def list_custom_python_scripts() -> tuple[str, ...]:
    """Nama-nama python custom yang didaftarkan (untuk rujukan/log)."""
    return tuple(script.nama for script in CUSTOM_PYTHON_SCRIPTS)


def build_custom_python_guide(settings, cua_dir) -> str:
    """Teks panduan python custom untuk system prompt (atau mod skill sahaja)."""
    if not is_custom_python_enabled(settings):
        return SKILL_ONLY_GUIDE.format(cua_dir=cua_dir)
    root = Path(settings.memory_root)
    lines = [_GUIDE_HEADER.format(root=root)]
    for script in CUSTOM_PYTHON_SCRIPTS:
        line = f"- {script.nama}: {script.laluan.format(root=root)}"
        if script.butiran:
            line += f" ({script.butiran})"
        lines.append(line)
    lines.append(_CUA_LINE.format(cua_dir=cua_dir))
    return "\n".join(lines)
