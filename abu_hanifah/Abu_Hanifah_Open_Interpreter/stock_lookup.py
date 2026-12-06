"""Dynamic Bursa Malaysia stock resolver via local datasets and live KLSE Screener search."""

import functools
import json
from pathlib import Path
import re
import urllib.parse
import urllib.request

KLSE_SEARCH_API = "https://www.klsescreener.com/v2/trading_view/search?query="
PLAIN_BROWSER_RE = re.compile(r"\b(browser\s+biasa|chrome\s+biasa|bukan\s+playwright|tanpa\s+playwright)\b")
_EXPLICIT_CODE_RE = re.compile(r"\b(?:saham|kaunter|kod|code|chart|carta)\s+(\d{4})\b", re.IGNORECASE)

_STOP_WORDS = frozenset({
    "buka", "membuka", "dibuka", "tengok", "lihat", "papar", "paparkan", "memaparkan",
    "cari", "search", "navigasi", "menavigasi", "pergi", "lancarkan", "melancarkan",
    "jalankan", "menjalankan", "hidupkan", "menghidupkan", "open", "launch", "start",
    "chart", "carta", "stock", "stocks", "saham", "kaunter", "harga", "punya",
    "dekat", "di", "dalam", "pada", "ke", "dari", "guna", "menggunakan", "pakai",
    "browser", "pelayar", "playwright", "playlot", "chrome", "antigravity", "google",
    "klse", "screener", "tradingview", "bursa", "laman", "page", "web",
    "tab", "baru", "baharu", "profil", "kekal", "gmail", "threads", "login", "ni",
    "ini", "itu", "tu", "yang", "tolong", "saya", "nak", "awak", "minta", "cuba",
    "untuk", "atau", "dan", "sila", "akan", "sedang", "utama", "biasa", "sahaja",
    "sedia", "ada", "sudah", "berjalan", "aktif", "url", "link", "pautan", "dengan",
    "chat", "apa", "lagi", "sekali", "je", "boleh", "kalau", "sahamnya", "kaunternya",
})

_COMMON_STOCKS: dict[str, tuple[str, str]] = {
    "nestle": ("4707", "NESTLE"), "maybank": ("1155", "MAYBANK"), "pbbank": ("1295", "PBBANK"),
    "public bank": ("1295", "PBBANK"), "tenaga": ("5347", "TENAGA"), "cimb": ("1023", "CIMB"),
    "ihh": ("5225", "IHH"), "pmetal": ("8869", "PMETAL"), "gamuda": ("5398", "GAMUDA"),
    "sunway": ("5211", "SUNWAY"), "ytl": ("4677", "YTL"), "ytlpowr": ("6742", "YTLPOWR"),
    "ytl power": ("6742", "YTLPOWR"), "inari": ("0166", "INARI"), "topglov": ("7113", "TOPGLOV"),
    "harta": ("5168", "HARTA"), "hartalega": ("5168", "HARTA"), "supermx": ("7106", "SUPERMX"),
    "sime": ("4197", "SIME"), "pwrwell": ("0217", "PWRWELL"), "powerwell": ("0217", "PWRWELL"),
    "wellchip": ("5325", "WELLCHIP"), "natgate": ("0270", "NATGATE"), "eca": ("0267", "ECA"),
}


def has_plain_browser_hint(text: str) -> bool:
    """Return True when user explicitly asks for regular Chrome instead of Playwright."""
    return bool(PLAIN_BROWSER_RE.search((text or "").lower()))


def extract_stock_query(text: str) -> str | None:
    """Extract 4-digit KLSE code or company/ticker phrase from natural-language chart requests."""
    raw = (text or "").strip()
    if not raw:
        return None
    m_code = _EXPLICIT_CODE_RE.search(raw)
    if m_code:
        return m_code.group(1)
    cleaned = re.sub(r"https?://\S+", " ", raw)
    cleaned = re.sub(r"\bbursa\s+malaysia\b", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"[^A-Za-z0-9 &.-]", " ", cleaned)
    tokens = [t for t in cleaned.split() if t.lower() not in _STOP_WORDS and len(t) >= 2]
    candidate = " ".join(tokens).strip()
    return candidate[:48] if candidate and not candidate.isdigit() else None


def _load_local_bursa_map() -> dict[str, tuple[str, str]]:
    """Load known Bursa codes/tickers from sibling Abu_Hanifah_Saham JSON datasets if present."""
    mapping = dict(_COMMON_STOCKS)
    saham_dir = Path(__file__).resolve().parent.parent / "Abu_Hanifah_Saham"
    for fname in ("pure_rolling_setups.json", "fresh_setups_v2.json", "approaching_candidates.json"):
        fpath = saham_dir / fname
        if not fpath.is_file():
            continue
        try:
            items = json.loads(fpath.read_text(encoding="utf-8", errors="replace"))
            if isinstance(items, list):
                for row in items:
                    code = str(row.get("code", "")).strip()
                    ticker = str(row.get("ticker", "")).strip().upper()
                    if re.fullmatch(r"\d{4}", code) and ticker:
                        mapping.setdefault(ticker.lower(), (code, ticker))
        except (OSError, ValueError):
            continue
    return mapping


def _query_klse_search_api(term: str) -> tuple[str, str] | None:
    """Query KLSE Screener UDF search endpoint for exact 4-digit parent Bursa stock."""
    safe_term = re.sub(r"[^A-Za-z0-9 &.-]", "", term).strip()[:48]
    if len(safe_term) < 2:
        return None
    url = f"{KLSE_SEARCH_API}{urllib.parse.quote(safe_term)}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            rows = json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception:
        return None
    if not isinstance(rows, list):
        return None
    parents = [
        r for r in rows
        if isinstance(r, dict) and re.fullmatch(r"\d{4}", str(r.get("symbol", "")).strip())
    ]
    if not parents:
        return None
    upper_term = safe_term.replace(" ", "").upper()
    for p in parents:
        if str(p.get("full_name", "")).strip().upper() == upper_term:
            return str(p["symbol"]).strip(), str(p["full_name"]).strip().upper()
    top = parents[0]
    sym = str(top.get("full_name", "") or top["symbol"]).strip().upper()
    return str(top["symbol"]).strip(), sym


@functools.lru_cache(maxsize=256)
def lookup_bursa_stock(query: str) -> tuple[str, str] | None:
    """Resolve any Bursa Malaysia stock name, ticker, or 4-digit code to (code, symbol)."""
    q = (query or "").strip()
    if not q:
        return None
    local_map = _load_local_bursa_map()
    if re.fullmatch(r"\d{4}", q):
        for code, sym in local_map.values():
            if code == q:
                return code, sym
        return _query_klse_search_api(q) or (q, q)

    lower = q.lower()
    compact = lower.replace(" ", "")
    if lower in local_map:
        return local_map[lower]
    if compact in local_map:
        return local_map[compact]

    candidates = [q]
    if " " in q:
        candidates.append(q.replace(" ", ""))
        first_word = q.split()[0]
        if len(first_word) >= 3:
            candidates.append(first_word)
    for cand in candidates:
        found = _query_klse_search_api(cand)
        if found:
            return found
    return None
