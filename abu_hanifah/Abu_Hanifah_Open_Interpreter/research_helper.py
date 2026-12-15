"""Headless web research: carian web + baca laman + rumusan DeepSeek.

Semua pelayar dijalankan secara *headless* (tiada tetingkap Chrome), jadi
tidak mengganggu skrin Tuan.
"""

from __future__ import annotations

import json
import re
import time
from urllib.parse import quote_plus, urlparse

import requests

from playwright_launcher import find_chrome_executable, is_safe_public_url

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
PAGE_FETCH_TIMEOUT = 12
SEARCH_PAGE_TIMEOUT_MS = 30000
RESEARCH_LLM_TIMEOUT = 90

_RESEARCH_TRIGGER_RE = re.compile(
    r"^\s*(?:(?:tolong|sila|ya|ok|eh|bagi|cuba|abu\s+hanifah)[\s,]+)*"
    r"(?:research|riset|web\s*search|search\s+(?:web|internet)?|google|gugel|kaji\s+selidik|kaji|selidik(?:i)?)\b"
    r"(.*)$",
    re.IGNORECASE | re.DOTALL,
)
_RESEARCH_PHRASE_RE = re.compile(
    r"\b(?:cari\s+(?:maklumat|info|informasi|berita|fakta|penerangan)|tanya\s+google|"
    r"rondaan\s+web|carikan\s+(?:maklumat|info|berita|fakta))\b",
    re.IGNORECASE,
)
_QUERY_PREFIX_RE = re.compile(
    r"^(?:(?:tentang|pasal|mengenai|berkenaan|about|on|untuk|bagi)\s+|"
    r"(?:kat|di|dalam)\s+(?:google|internet|web)\s+)",
    re.IGNORECASE,
)
_QUERY_CLEAN_RE = re.compile(r"\b(?:di|kat|dalam)\s+(?:google|internet|web)\b", re.IGNORECASE)
_SEARCH_FILLERS = re.compile(
    r"^(?:(?:tolong|sila|ya|ok|eh|bagi|cuba|abu\s+hanifah)[\s,]+)+", re.IGNORECASE
)

RESEARCH_SYSTEM_PROMPT = (
    "Anda Abu Hanifah, pembantu penyelidik Tuan. Anda diberi hasil carian web dan "
    "petikan laman web. Jawab dalam Bahasa Melayu Malaysia yang ringkas, tepat, dan "
    "berstruktur untuk dibaca kuat (tanpa Markdown, tanpa simbol). "
    "Gunakan hanya maklumat daripada sumber yang diberi; jika sumber tidak cukup, "
    "nyatakan dengan jujur. Sebut nama sumber atau laman web di akhir jawapan. "
    "Jangan reka fakta, tarikh, atau nombor yang tiada dalam sumber."
)


def is_research_request(text: str) -> bool:
    """True bila Tuan meminta carian/penyelidikan web secara eksplisit."""
    raw = (text or "").strip()
    if not raw:
        return False
    lower = raw.lower()
    if _RESEARCH_TRIGGER_RE.match(raw):
        return True
    if _RESEARCH_PHRASE_RE.search(lower):
        # Jangan rampas arahan buka pelayar ("buka google ...").
        return not any(v in lower for v in ("buka", "open"))
    return False


def extract_research_query(text: str) -> str:
    """Buang frasa pencetus supaya tinggal topik carian sahaja."""
    raw = (text or "").strip()
    m = _RESEARCH_TRIGGER_RE.match(raw)
    query = m.group(1) if m else raw
    if not m:
        query = _RESEARCH_PHRASE_RE.sub(" ", query)
    query = _SEARCH_FILLERS.sub("", query.strip())
    query = _QUERY_CLEAN_RE.sub(" ", query)
    query = _QUERY_PREFIX_RE.sub("", query.strip())
    query = re.sub(r"\s+", " ", query).strip(" ?!.,:;-–—")
    return query


def _launch_browser(playwright):
    """Lancar Chrome headless (tiada tetingkap). Guna Chrome sistem jika ada."""
    args = [
        "--disable-blink-features=AutomationControlled",
        "--no-sandbox",
        "--disable-gpu",
        "--disable-extensions",
        "--mute-audio",
    ]
    exe = find_chrome_executable()
    if exe:
        return playwright.chromium.launch(headless=True, executable_path=exe, args=args)
    return playwright.chromium.launch(headless=True, args=args)


def _clean_results(items: list[dict], max_results: int, exclude_host: str = "") -> list[dict]:
    out: list[dict] = []
    seen: set[str] = set()
    for item in items or []:
        url = str(item.get("url") or "").strip()
        title = re.sub(r"\s+", " ", str(item.get("title") or "")).strip()
        snippet = re.sub(r"\s+", " ", str(item.get("snippet") or "")).strip()
        if not url or not title:
            continue
        if not is_safe_public_url(url):
            continue
        host = urlparse(url).netloc.lower()
        if not host or host == exclude_host:
            continue
        key = url.split("#", 1)[0].rstrip("/")
        if key in seen:
            continue
        seen.add(key)
        out.append({"title": title[:160], "url": url, "snippet": snippet[:320]})
        if len(out) >= max_results:
            break
    return out


def _ddg_search(page, query: str, max_results: int) -> list[dict]:
    page.goto(
        f"https://duckduckgo.com/?q={quote_plus(query)}&ia=web",
        timeout=SEARCH_PAGE_TIMEOUT_MS,
        wait_until="domcontentloaded",
    )
    page.wait_for_timeout(2200)
    items = page.eval_on_selector_all(
        "article[data-testid='result']",
        """els => els.map(e => {
            const a = e.querySelector("a[data-testid='result-title-a']");
            const h = e.querySelector('h2');
            return {
                title: (h ? h.innerText : (e.innerText || '').split('\\n')[0]) || '',
                url: a ? a.href : '',
                snippet: e.innerText || ''
            };
        })""",
    )
    return _clean_results(items, max_results, exclude_host="duckduckgo.com")


def _google_search(page, query: str, max_results: int) -> list[dict]:
    page.goto(
        f"https://www.google.com/search?q={quote_plus(query)}&hl=ms&num=10",
        timeout=SEARCH_PAGE_TIMEOUT_MS,
        wait_until="domcontentloaded",
    )
    page.wait_for_timeout(1200)
    items = page.eval_on_selector_all(
        "a h3",
        """els => els.map(e => {
            const a = e.closest('a');
            const box = e.closest('div.g, div.MjjYud, div');
            const cite = box ? box.querySelector('cite') : null;
            return {
                title: e.innerText || '',
                url: (cite ? cite.innerText : '') || (a ? a.href : ''),
                snippet: box ? box.innerText : ''
            };
        })""",
    )
    return _clean_results(items, max_results, exclude_host="www.google.com")


def search_web(query: str, max_results: int = 5) -> list[dict]:
    """Cari di DuckDuckGo (headless), fallback Google. Pulangkan senarai hasil."""
    query = (query or "").strip()
    if not query:
        return []
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:  # noqa: BLE001
        print(f"[Research] Playwright tidak tersedia: {exc}", flush=True)
        return []

    results: list[dict] = []
    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            try:
                context = browser.new_context(
                    locale="ms-MY",
                    user_agent=USER_AGENT,
                    viewport={"width": 1366, "height": 900},
                )
                page = context.new_page()
                try:
                    results = _ddg_search(page, query, max_results)
                except Exception as exc:  # noqa: BLE001
                    print(f"[Research] DuckDuckGo gagal: {type(exc).__name__}: {exc}", flush=True)
                if not results:
                    try:
                        results = _google_search(page, query, max_results)
                    except Exception as exc:  # noqa: BLE001
                        print(f"[Research] Google gagal: {type(exc).__name__}: {exc}", flush=True)
            finally:
                browser.close()
    except Exception as exc:  # noqa: BLE001 - jangan matikan gelung suara
        print(f"[Research] Pelayar headless gagal: {type(exc).__name__}: {exc}", flush=True)
    return results


def _html_to_text(html: str) -> str:
    if not html:
        return ""
    try:
        import html2text

        conv = html2text.HTML2Text()
        conv.ignore_links = True
        conv.ignore_images = True
        conv.body_width = 0
        text = conv.handle(html)
    except Exception:  # noqa: BLE001
        text = re.sub(r"<script\b[\s\S]*?</script>", " ", html, flags=re.IGNORECASE)
        text = re.sub(r"<style\b[\s\S]*?</style>", " ", text, flags=re.IGNORECASE)
        text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"[#*_`>|]+", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def fetch_page_text(url: str, max_chars: int = 2500) -> str:
    """Ambil teks utama laman web secara senyap (requests, tiada tetingkap)."""
    if not is_safe_public_url(url):
        return ""
    try:
        resp = requests.get(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept-Language": "ms-MY,ms;q=0.9,en;q=0.8",
                "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.8",
            },
            timeout=PAGE_FETCH_TIMEOUT,
        )
    except requests.RequestException:
        return ""
    if resp.status_code >= 400:
        return ""
    ctype = (resp.headers.get("Content-Type") or "").lower()
    if ctype and not any(t in ctype for t in ("html", "text", "xhtml")):
        return ""
    if len(resp.content) > 2_500_000:
        return ""
    try:
        text = _html_to_text(resp.text)
    except Exception:  # noqa: BLE001
        return ""
    return text[:max_chars].strip()


def collect_research(query: str, max_sources: int = 3) -> list[dict]:
    """Cari web dan baca teks penuh bagi beberapa sumber teratas."""
    max_sources = max(1, min(5, int(max_sources or 3)))
    results = search_web(query, max_results=max(max_sources + 2, 5))
    sources: list[dict] = []
    seen_hosts: set[str] = set()
    for item in results:
        if len(sources) >= max_sources:
            break
        host = urlparse(item["url"]).netloc.lower()
        # Utamakan laman berbeza supaya jawapan tidak bergantung pada satu sourcesahaja.
        if host in seen_hosts:
            continue
        seen_hosts.add(host)
        text = fetch_page_text(item["url"])
        sources.append({**item, "text": text})
    if not sources:
        sources = results[:max_sources]
    return sources


def format_sources(sources: list[dict]) -> str:
    """Teks sumber untuk prompt LLM atau jawapan fallback."""
    blocks: list[str] = []
    for idx, src in enumerate(sources, 1):
        excerpt = (src.get("text") or src.get("snippet") or "").strip()[:1800]
        blocks.append(
            f"[{idx}] {src.get('title', '')}\nURL: {src.get('url', '')}\n{excerpt}"
        )
    return "\n\n".join(blocks)


def _resolve_model(settings) -> str:
    raw = (getattr(settings, "deepseek_model", "") or "deepseek-flash").strip()
    return raw.split("/")[-1] or "deepseek-flash"


def _summarize_with_deepseek(query: str, sources: list[dict], settings) -> tuple[bool, str]:
    api_key = (getattr(settings, "deepseek_api_key", "") or "").strip()
    if not api_key:
        return False, "Kunci DeepSeek belum diisi dalam .env"
    base_url = (getattr(settings, "deepseek_api_base", "") or "https://api.deepseek.com").rstrip("/")
    model = _resolve_model(settings)
    user_prompt = (
        f"Soalan Tuan: {query}\n\nHASIL CARIAN & PETIKAN LAMAN:\n{format_sources(sources)}\n\n"
        "Tulis jawapan akhir: maksimum 8 ayat, Bahasa Melayu Malaysia, tanpa Markdown, "
        "dan sebut sumber (nama laman) di hujung."
    )

    attempts = [(900, True), (2200, True), (2200, False)]
    last_error = "tiada cubaan"
    for max_tokens, disable_thinking in attempts:
        payload: dict = {
            "model": model,
            "messages": [
                {"role": "system", "content": RESEARCH_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": max_tokens,
            "temperature": 0.2,
            "stream": False,
        }
        if disable_thinking:
            payload["thinking"] = {"type": "disabled"}
        try:
            resp = requests.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=payload,
                timeout=RESEARCH_LLM_TIMEOUT,
            )
        except requests.RequestException as exc:
            last_error = f"ralat rangkaian: {exc}"
            time.sleep(1.2)
            continue

        if resp.status_code == 401:
            return False, "Kunci DeepSeek tidak sah (401)"
        if resp.status_code == 429:
            return False, "Kadar had DeepSeek (429) — cuba sebentar lagi"
        if resp.status_code >= 400:
            body = ""
            try:
                body = json.dumps(resp.json())[:200]
            except ValueError:
                body = (resp.text or "")[:200]
            if "thinking" in body.lower() and disable_thinking:
                last_error = "model tidak menyokong parameter thinking"
                continue
            last_error = f"DeepSeek HTTP {resp.status_code}: {body}"
            continue
        try:
            content = (resp.json()["choices"][0]["message"].get("content") or "").strip()
        except (KeyError, IndexError, ValueError):
            last_error = "respons DeepSeek tidak dijangka"
            continue
        if content:
            return True, content
        last_error = "respons kosong (reasoning habiskan token)"
    return False, last_error


def _fallback_answer(sources: list[dict]) -> str:
    lines = ["Ini hasil carian yang saya jumpa:"]
    for idx, src in enumerate(sources, 1):
        snippet = (src.get("snippet") or src.get("text") or "").strip()
        snippet = re.sub(r"\s+", " ", snippet)[:200]
        lines.append(f"{idx}. {src.get('title', '')} — {snippet}")
    lines.append("Sumber: " + ", ".join(urlparse(s["url"]).netloc for s in sources if s.get("url")))
    return " ".join(lines)


def run_research(query: str, settings, max_sources: int | None = None) -> tuple[bool, str]:
    """Jalankan research penuh: carian headless -> baca laman -> rumusan DeepSeek."""
    query = (query or "").strip()
    if not query:
        return False, "Apa topik yang Tuan mahu saya research?"

    if max_sources is None:
        max_sources = int(getattr(settings, "research_max_sources", 3) or 3)

    sources = collect_research(query, max_sources=max_sources)
    print(
        f"[Research] topik='{query[:70]}' sumber={len(sources)} "
        f"({', '.join(urlparse(s['url']).netloc for s in sources if s.get('url')) or '-'})",
        flush=True,
    )
    if not sources:
        return False, (
            f"Maaf Tuan, saya tak jumpa hasil carian untuk '{query}'. "
            "Cuba guna perkataan yang lebih spesifik."
        )

    ok, summary = _summarize_with_deepseek(query, sources, settings)
    if ok:
        return True, summary

    print(f"[Research] Rumusan DeepSeek gagal ({summary}) — guna hasil carian mentah", flush=True)
    return True, _fallback_answer(sources)
