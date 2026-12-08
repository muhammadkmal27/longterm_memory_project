"""Playwright persistent Chrome launcher with CDP reuse and SSRF-safe URL matching."""

import ipaddress
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import time
from urllib.parse import quote, urlparse

from stock_lookup import extract_stock_query, has_plain_browser_hint, lookup_bursa_stock

DEFAULT_CDP_PORT = 9222
DEFAULT_SAHAM_URL = "https://www.klsescreener.com/v2/screener"

_VERB_RE = re.compile(
    r"\b(?:(?:mem?|di)?buka|open|launch|(?:me)?lancarkan|(?:meng)?hidupkan|(?:me)?mulakan|"
    r"start|run|(?:men)?jalankan|(?:me)?navigasi|pergi|tengok|lihat|(?:me)?papar(?:kan)?)\b"
)
_THREADS_RE = re.compile(
    r"buka_browser_threads|(?:\bthreads\b.*\b(?:browser|pelayar|chrome|login|profil|playwright)\b|"
    r"\b(?:browser|pelayar|chrome|login|profil|playwright)\b.*\bthreads\b)"
)
_TV_LOGIN_RE = re.compile(r"buka_tradingview_login|tradingview_login|\btradingview\b.*\blogin\b|\blogin\b.*\btradingview\b")
_SAHAM_BROWSER_RE = re.compile(
    r"buka_browser_login|\bplaywright\b|\bplaylot\b|\bgmail\b|profil\s+chrome\s+kekal|"
    r"(?:\b(?:klse|screener|tradingview|chrome|saham|kaunter)\b.*\b(?:browser|pelayar|chrome|login|profil|carta|chart|chat|screener)\b|"
    r"\b(?:browser|pelayar|chrome|login|profil|carta|chart|chat)\b.*\b(?:klse|screener|tradingview|chrome|saham|kaunter)\b)"
)
_CHART_INTENT_RE = re.compile(r"\b(?:carta|chart)\b", re.IGNORECASE)
_EXCLUDED_RE = re.compile(
    r"\b(harga|price|semak|cari|volum|volume|scan|imbas|tulis|edit|ubah|baiki|fix|kod|code|"
    r"skrip\s+baru|padam|delete|tutup|close|lukis|garisan|line|trendline|indikator|indicator|timeframe)\b"
)
_URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.IGNORECASE)
_SKILL_INTENT_RE = re.compile(
    r"\b(?:simpan|rekod|ajar|buat|bina|cipta|tulis|tambah|save|add|create)\s+(?:skill|kemahiran)\b",
    re.IGNORECASE,
)
_WEB_SHORTCUTS: dict[str, str] = {
    "gemini": "https://gemini.google.com/",
    "google gemini": "https://gemini.google.com/",
    "bard": "https://gemini.google.com/",
    "claude": "https://claude.ai/",
    "copilot": "https://copilot.microsoft.com/",
    "perplexity": "https://www.perplexity.ai/",
    "grok": "https://grok.com/",
    "gmail": "https://mail.google.com/",
    "youtube": "https://www.youtube.com/",
    "whatsapp": "https://web.whatsapp.com/",
    "telegram web": "https://web.telegram.org/",
    "deepseek": "https://chat.deepseek.com/",
    "chatgpt": "https://chatgpt.com/",
    "facebook": "https://www.facebook.com/",
    "instagram": "https://www.instagram.com/",
    "tiktok": "https://www.tiktok.com/",
}

# Laman yang dibuka terus dalam Google Chrome BIASA (profil peribadi Tuan),
# bukan profil Playwright. Ini mengikut skill: "buka ... melalui pelayar Google Chrome".
_PLAIN_CHROME_KEYS = frozenset({
    "gemini", "google gemini", "bard", "claude", "copilot",
    "perplexity", "grok", "chatgpt", "deepseek", "youtube",
})

# Laman yang perlu profil Playwright kekal (login/sesi/CDP).
_PLAYWRIGHT_KEYS = frozenset({
    "gmail", "whatsapp", "telegram web", "instagram", "facebook", "tiktok",
})


def find_chrome_executable() -> str | None:
    """Locate Google Chrome (regular install) for plain-browser launches."""
    for candidate in (
        shutil.which("chrome.exe"),
        shutil.which("chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ):
        if candidate and os.path.isfile(candidate):
            return candidate
    return None


def match_plain_chrome_site(text: str) -> str | None:
    """Return URL when the request targets a site that must open in regular Chrome."""
    lower = (text or "").lower()
    if not lower:
        return None
    for key in sorted(_PLAIN_CHROME_KEYS, key=len, reverse=True):
        if re.search(rf"(?<![a-z0-9]){re.escape(key)}(?![a-z0-9])", lower):
            return _WEB_SHORTCUTS[key]
    return None


def open_in_plain_chrome(url: str) -> tuple[bool, str]:
    """Open a URL in the user's regular Google Chrome (detached, non-blocking)."""
    if not is_safe_public_url(url):
        return False, "Pautan tidak selamat untuk dibuka."
    chrome = find_chrome_executable()
    if not chrome:
        return False, "Google Chrome tidak dijumpai pada komputer ini, Tuan."
    try:
        creation_flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
        subprocess.Popen(
            [chrome, url],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creation_flags,
        )
    except OSError as exc:
        return False, f"Gagal membuka Chrome: {exc}"
    return True, f"Baik Tuan, saya dah buka {url} dalam Google Chrome biasa."


def is_cdp_open(port: int = DEFAULT_CDP_PORT) -> bool:
    """Return True if Playwright Chrome remote debugging port is listening locally."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.35):
            return True
    except OSError:
        return False


def is_safe_public_url(url: str) -> bool:
    """Allow only public http/https URLs and block private/loopback/metadata IPs."""
    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return False
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return False
    host = (parsed.hostname or "").lower()
    if not host or host == "localhost":
        return False
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return False
    except ValueError:
        pass
    return True


def _is_cli_tool_command(lower: str) -> bool:
    """Ignore direct CLI flags or non-launcher .py script instructions meant for DeepSeek."""
    if re.search(r"\s--(?:site|query|mode|tf)\b", lower):
        return True
    for m in re.finditer(r"([a-z0-9_.-]+\.py)\b", lower):
        if m.group(1) not in {"buka_browser_login.py", "buka_tradingview_login.py", "buka_browser_threads.py"}:
            return True
    return False


def _match_web_shortcut(lower: str) -> str | None:
    """Return canonical URL when text names a known web shortcut (gemini, gmail, ...)."""
    for key in sorted(_WEB_SHORTCUTS, key=len, reverse=True):
        if re.search(rf"(?<![a-z0-9]){re.escape(key)}(?![a-z0-9])", lower):
            return _WEB_SHORTCUTS[key]
    return None


def extract_playwright_url(text: str) -> str | None:
    """Extract safe target URL or dynamically resolve any Bursa Malaysia stock chart URL."""
    raw = (text or "").strip()
    if not raw or has_plain_browser_hint(raw) or _is_cli_tool_command(raw.lower()):
        return None
    m = _URL_RE.search(raw)
    if m:
        candidate = m.group(0).rstrip(".,;)")
        candidate = re.sub(r"https?://(?:www\.)?klsescreener\.com/v2/stocks/chart/(\d+)", r"https://www.klsescreener.com/v2/charting/chart/\1", candidate, flags=re.I)
        return candidate if is_safe_public_url(candidate) else None
    lower = raw.lower()
    if not _VERB_RE.search(lower) or _EXCLUDED_RE.search(lower):
        return None
    shortcut = _match_web_shortcut(lower)
    if shortcut:
        return shortcut

    stock_query = extract_stock_query(raw)
    if stock_query:
        resolved = lookup_bursa_stock(stock_query)
        if resolved:
            code, sym = resolved
            if "tradingview" in lower:
                return f"https://www.tradingview.com/chart/?symbol=MYX%3A{quote(sym, safe='')}"
            return f"https://www.klsescreener.com/v2/charting/chart/{code}"
        if _CHART_INTENT_RE.search(lower) or "saham" in lower or "kaunter" in lower:
            return f"https://www.klsescreener.com/v2/stocks?q={quote(stock_query, safe='')}"

    if "tradingview" in lower:
        return "https://www.tradingview.com/accounts/signin/" if "login" in lower else "https://www.tradingview.com/chart/"
    if "klse" in lower or "screener" in lower:
        return "https://www.klsescreener.com/v2/members/login" if "login" in lower else DEFAULT_SAHAM_URL
    return None


def detect_playwright_launch(text: str) -> str | None:
    """Detect requests to open/navigate local Playwright browser (prioritizing Saham/Gmail profile)."""
    lower = (text or "").lower().strip()
    if not lower or _EXCLUDED_RE.search(lower) or has_plain_browser_hint(lower) or _is_cli_tool_command(lower):
        return None
    if _SKILL_INTENT_RE.search(lower):
        return None
    if not _VERB_RE.search(lower):
        return None
    if _THREADS_RE.search(lower):
        return "playwright_threads"
    if _TV_LOGIN_RE.search(lower):
        return "playwright_tv"
    if match_plain_chrome_site(lower):
        # Laman AI/video dibuka dalam Chrome biasa, bukan profil Playwright.
        return None
    if _match_web_shortcut(lower):
        return "playwright_saham"
    if (
        _SAHAM_BROWSER_RE.search(lower)
        or (_URL_RE.search(lower) and "browser" in lower)
        or (_CHART_INTENT_RE.search(lower) and extract_stock_query(text) is not None)
    ):
        return "playwright_saham"
    return None


def clean_subprocess_env() -> dict[str, str]:
    """Remove parent venv/Store Python vars so C:\\Python313 resolves user-site playwright."""
    env = os.environ.copy()
    for key in ("__PYVENV_LAUNCHER__", "VIRTUAL_ENV", "PYTHONHOME", "PYTHONPATH", "PYTHONUSERBASE", "PYTHONNOUSERSITE"):
        env.pop(key, None)
    return env


def resolve_project_python(project_dir: Path) -> str:
    """Prefer project venv python, else external Python outside current interpreter venv."""
    for candidate in (project_dir / "venv" / "Scripts" / "python.exe", project_dir / ".venv" / "Scripts" / "python.exe"):
        if candidate.exists():
            return str(candidate)
    which_py = shutil.which("python")
    if which_py and Path(which_py).resolve() != Path(sys.executable).resolve():
        return which_py
    for sys_py in (Path(r"C:\Python313\python.exe"), Path(r"C:\Python312\python.exe")):
        if sys_py.exists():
            return str(sys_py)
    return which_py or sys.executable


def is_profile_locked(profile_dir: Path) -> bool:
    """Check Chrome user_data_dir lock markers."""
    return any((profile_dir / name).exists() for name in ("SingletonLock", "lockfile"))


def spawn_detached_process(cmd: list[str], cwd: Path, label: str, reuse_cdp: bool = False) -> tuple[bool, str, str]:
    """Launch subprocess cleanly with optional CDP-reuse completion wait or crash check."""
    try:
        creation_flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
        proc = subprocess.Popen(cmd, cwd=str(cwd), stdin=subprocess.DEVNULL, env=clean_subprocess_env(), creationflags=creation_flags)
        if reuse_cdp:
            try:
                rc = proc.wait(timeout=12)
            except subprocess.TimeoutExpired:
                return True, f"Baik Tuan, tab sedang dibuka pada {label} sedia ada (PID {proc.pid}).", f"pid={proc.pid}"
            if rc == 0:
                return True, f"Baik Tuan, tab baharu dah dibuka dan difokuskan pada {label} sedia ada.", "cdp_reused"
            return False, f"Maaf Tuan, {label} gagal disambung (kod {rc}).", f"EARLY_EXIT:{rc}"
        time.sleep(0.6)
        poll_fn = getattr(proc, "poll", None)
        if callable(poll_fn) and poll_fn() is not None:
            return False, f"Maaf Tuan, {label} tertutup semula sejurus dilancarkan (kod {proc.returncode}).", f"EARLY_EXIT:{proc.returncode}"
        return True, f"Baik Tuan, saya dah hidupkan {label} (profil kekal Gmail & Saham) di skrin dengan PID {proc.pid}.", f"pid={proc.pid}"
    except OSError as exc:
        return False, f"Maaf Tuan, gagal menghidupkan {label}.", str(exc)
