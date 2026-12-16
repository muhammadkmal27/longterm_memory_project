"""Smart task router separating lightweight DeepSeek commands from heavy Antigravity tasks."""

from __future__ import annotations

from dataclasses import dataclass
import re

from playwright_launcher import detect_playwright_launch

_LIGHT_BYPASS_RE = re.compile(
    r"\b(?:baca\s+watchlist|semak\s+watchlist|harga\s+saham|cdp_chart_tool\.py\s+price|"
    r"hidupkan\s+(?:monitor|scan|iklan\s+threads)|jalankan\s+(?:monitor|scan|iklan)|"
    r"status\s+memori|apa\s+yang\s+awak\s+ingat|rollback|undo\s+perubahan)\b",
    re.IGNORECASE,
)

_HEAVY_CODING_RE = re.compile(
    r"\b(?:baiki|betulkan|fix|debug|refactor|audit|pentest|naik\s+taraf|upgrade|"
    r"bina\s+(?:ciri|modul|skrip|sistem|fitur)|tambah\s+(?:fungsi|ciri|modul|skrip)|"
    r"cipta\s+skill|ajar\s+skill|buat\s+ujian|unit\s+test|kod\s+berbilang|semak\s+log\s+ralat)\b",
    re.IGNORECASE,
)

_HEAVY_VISUAL_WEB_RE = re.compile(
    r"\b(?:screenshot|tangkap\s+skrin|isi\s+borang|fill\s+form|baca\s+komen|balas\s+komen|"
    r"kawal\s+(?:threads|instagram|gmail)|analisa\s+carta\s+visual|kanvas\s+tradingview|"
    r"post\s+threads\s+(?:baharu|baru|khas)|tugasan\s+web\s+kompleks)\b",
    re.IGNORECASE,
)

# Mod eksplisit mengatasi semua skill dan pengesanan lalai.
_EXPLICIT_MODE_RE = re.compile(
    r"^\s*(?:(?:abu\s+hanifah|tuan|tolong|sila)[\s,:-]+)*"
    r"(?:guna(?:kan)?|pakai|mod|mode|use)\s+"
    r"(?P<mode>playwright|kawalan\s+gui|gui|skil|skill)\b"
    r"[\s:,;\-–—]*(?P<payload>.*)$",
    re.IGNORECASE | re.DOTALL,
)
_MODE_ALIASES = {
    "playwright": "playwright",
    "gui": "gui",
    "kawalan gui": "gui",
    "skill": "skill",
    "skil": "skill",
}

# Tugasan laman web baharu/umum: laluan Playwright, bukan skrip custom sedia ada.
_WEB_TARGET_RE = re.compile(
    r"\b(?:shopee|lazada|zalora|carousell|tokopedia|amazon|ebay|tiktok\s+shop|"
    r"facebook|instagram|threads|tiktok|youtube|website|laman\s+web|laman|web|"
    r"browser|pelayar|chrome|firefox|microsoft\s+edge|edge)\b",
    re.IGNORECASE,
)
_WEB_ACTION_RE = re.compile(
    r"\b(?:buka|open|lawat|pergi\s+ke|semak|baca|cari|klik|click|tambah|add|"
    r"masukkan|troli|cart|checkout|borang|form|isi|hantar|muat\s+turun|download|"
    r"log\s*in|login|daftar|register|banding|beli|tempah|book|post|balas|reply|"
    r"ulasan|review|komen)\b",
    re.IGNORECASE,
)
_QUESTION_START_RE = re.compile(
    r"^\s*(?:apa|apakah|macam\s+mana|bagaimana|kenapa|mengapa|boleh\s+ke|adakah|"
    r"terangkan|jelaskan|ceritakan|siapa|bila|mana\s+satu|di\s+mana)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ExplicitMode:
    """Mod yang diminta Tuan secara eksplisit bersama payload selepas awalan."""

    name: str
    payload: str


def extract_explicit_mode(text: str) -> ExplicitMode | None:
    """Kesan awalan 'Guna Playwright:', 'Guna GUI:', atau 'Guna skill:'."""
    match = _EXPLICIT_MODE_RE.match((text or "").strip())
    if not match:
        return None
    return ExplicitMode(
        name=_MODE_ALIASES[" ".join(match.group("mode").lower().split())],
        payload=match.group("payload").strip(),
    )


def is_general_web_task(text: str) -> bool:
    """True untuk arahan web berasaskan tindakan yang bukan sekadar soalan."""
    raw = (text or "").strip()
    if not raw or _QUESTION_START_RE.search(raw):
        return False
    return bool(_WEB_TARGET_RE.search(raw) and _WEB_ACTION_RE.search(raw))


def classify_task_route(text: str) -> str:
    """Pilih laluan: ``gui``, ``playwright``, ``skill``, ``heavy`` atau ``light``.

    Skill hanya diutamakan apabila pengguna memintanya secara eksplisit atau
    apabila pemadanan yakin dibuat kemudian oleh AgentBrain. Tugasan web umum
    dihantar ke Playwright supaya skrip custom lama tidak mengganggu.
    """
    explicit = extract_explicit_mode(text)
    if explicit is not None:
        return explicit.name
    raw = (text or "").strip()
    if not raw:
        return "light"
    if _LIGHT_BYPASS_RE.search(raw):
        return "light"
    if _HEAVY_CODING_RE.search(raw):
        return "heavy"
    if _HEAVY_VISUAL_WEB_RE.search(raw):
        return "playwright"
    if is_general_web_task(raw):
        return "playwright"
    if len(raw) > 220 and any(w in raw.lower() for w in ("fail", "file", "kod", "code", "skrip", "threads")):
        return "heavy"
    return "light"


def classify_task_complexity(text: str) -> str:
    """Return 'heavy' for Antigravity (`agy`) orchestration or 'light' for fast DeepSeek."""
    raw = (text or "").strip()
    if not raw:
        return "light"
    if detect_playwright_launch(raw) is not None:
        return "light"
    if _LIGHT_BYPASS_RE.search(raw):
        return "light"
    if _HEAVY_CODING_RE.search(raw) or _HEAVY_VISUAL_WEB_RE.search(raw):
        return "heavy"
    if len(raw) > 220 and any(w in raw.lower() for w in ("fail", "file", "kod", "code", "skrip", "browser", "threads")):
        return "heavy"
    return "light"
