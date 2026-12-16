"""Smart task router separating lightweight DeepSeek commands from heavy Antigravity tasks."""

from __future__ import annotations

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
