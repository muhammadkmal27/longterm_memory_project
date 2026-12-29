"""Playwright read-only page capture + AI visual audit for Fasa 8.

Setiap halaman:
  1. Dibuka secara headless (Chrome sistem) — tiada tetingkap, tiada klik yang mengubah data.
  2. Tangkapan skrin penuh (full-page) disimpan ke `.qa_audit/screenshots/`.
  3. Telemetri DOM dikumpul: status HTTP, tajuk, heading, imej rosak, overflow,
     ralat konsol, permintaan rangkaian gagal, HTTP >= 400.
  4. AI vision menilai tangkapan skrin seperti pengguna manusia — hanya laporkan
     kerosakan yang benar-benar kelihatan (elak tersalah anggap reka bentuk sengaja).
"""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse, urlunparse

import requests

from qa_config import resolve_vision_model

VISION_TIMEOUT = 90
VISION_SYSTEM_PROMPT = (
    "Anda Abu Hanifah, jurutera QA kanan. Anda melihat tangkapan skrin satu halaman web "
    "dan menilai sama ada halaman itu mempunyai kerosakan yang benar-benar kelihatan. "
    "Jawab dalam Bahasa Melayu Malaysia yang ringkas dan tepat. "
    "Jangan reka elemen yang tiada dalam imej. Jika teks kabur, nyatakan tidak jelas."
)
MAX_HARD_PAGES = 60
SHOT_RETENTION_DAYS = 14
VIEWPORT = {"width": 1440, "height": 900}
EMBED_SELECTOR = 'iframe[src*="youtube.com/embed"], iframe[src*="youtube-nocookie.com/embed"]'
EMBED_READY_TIMEOUT_MS = 15000
EMBED_SETTLE_MS = 4000
# Had halaman detail dinamik setiap bahagian (/video/<uuid>, /special/<uuid>, /quiz/...) per peranan
# supaya crawl mendalam merata ke semua feature dan tidak menghabiskan kuota pada senarai video.
_DETAIL_PATH_RE = re.compile(r"^/(video|special|quiz)/", re.IGNORECASE)
MAX_DETAIL_PER_SECTION = 3
_ASSET_EXT_RE = re.compile(
    r"\.(?:png|jpe?g|gif|svg|webp|ico|bmp|css|js|mjs|map|json|xml|txt|pdf|zip|rar|7z|"
    r"mp[34]|wav|ogg|webm|woff2?|ttf|eot|otf|docx?|xlsx?|pptx?)(?:$|[?#])",
    re.IGNORECASE,
)
_SKIP_PATH_RE = re.compile(
    r"/(?:logout|log-out|signout|sign-out|keluar|api|storage|_next|static)(?:/|$)",
    re.IGNORECASE,
)

_METRICS_JS = """() => {
  const norm = s => (s || '').replace(/\\s+/g, ' ').trim();
  const bodyText = norm(document.body ? document.body.innerText : '');
  const h1 = Array.from(document.querySelectorAll('h1')).map(e => norm(e.innerText)).filter(Boolean).slice(0, 3);
  const h2 = Array.from(document.querySelectorAll('h2')).map(e => norm(e.innerText)).filter(Boolean).slice(0, 6);
  const imgs = Array.from(document.images || []);
  const broken = imgs.filter(i => {
    const r = i.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && i.complete && i.naturalWidth === 0;
  }).map(i => ({src: (i.currentSrc || i.src || '').slice(0, 300), alt: (i.alt || '').slice(0, 120)})).slice(0, 10);
  const lower = bodyText.toLowerCase();
  const markers = [
    'application error', 'internal server error', 'something went wrong',
    'page not found', '404 not found', 'traceback', 'lorem ipsum',
    'coming soon', 'undefined undefined', 'terjadi ralat', 'ralat dalaman'
  ];
  const found = markers.filter(m => lower.includes(m));
  const links = Array.from(document.querySelectorAll('a[href]'))
    .map(a => a.href).filter(h => h && /^https?:/i.test(h));
  return {
    title: document.title || '',
    h1, h2,
    textLength: bodyText.length,
    excerpt: bodyText.slice(0, 700),
    imageCount: imgs.length,
    brokenImages: broken,
    buttonCount: document.querySelectorAll('button, [role="button"], input[type="submit"]').length,
    inputCount: document.querySelectorAll('input:not([type="hidden"]), textarea, select').length,
    linkCount: links.length,
    links: Array.from(new Set(links)).slice(0, 150),
    overflowX: document.documentElement.scrollWidth > window.innerWidth + 2,
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
    errorMarkers: found,
  };
}"""


# ---------------------------------------------------------------------------
# URL helpers
# ---------------------------------------------------------------------------

def normalize_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    if not parsed.scheme or not parsed.netloc:
        return ""
    path = parsed.path or "/"
    # `/index.html` sama dengan `/` (elak halaman utama ditangkap dua kali).
    path = re.sub(r"/index\.html?$", "/", path, flags=re.IGNORECASE)
    path = path.rstrip("/") or "/"
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, "", "", ""))


def _url_host_key(url: str) -> str:
    """host[:port] tanpa port lalai (http:80 / https:443) supaya localhost:80 == localhost."""
    parsed = urlparse(url or "")
    host = (parsed.hostname or "").lower()
    try:
        port = parsed.port
    except ValueError:
        port = None
    default_port = 443 if parsed.scheme == "https" else 80
    if port and port != default_port:
        return f"{host}:{port}"
    return host


def _detail_section(url: str) -> str:
    """Bahagian detail dinamik bagi URL (cth '/video/abc' -> 'video'), atau '' jika bukan detail."""
    path = urlparse(url or "").path or ""
    m = _DETAIL_PATH_RE.match(path)
    return m.group(1).lower() if m else ""


def is_crawlable(url: str, base_url: str) -> bool:
    """Hanya pautan dalam origin sama yang munasabah untuk halaman UI."""
    if not url:
        return False
    if not url.startswith(("http://", "https://")):
        return False
    base = urlparse(base_url)
    target = urlparse(url)
    if _url_host_key(url) != _url_host_key(base_url):
        return False
    if _SKIP_PATH_RE.search(target.path or ""):
        return False
    if _ASSET_EXT_RE.search(target.path or ""):
        return False
    return True


def discover_sitemap_urls(base_url: str, limit: int = 40) -> list[str]:
    """Ambil URL halaman daripada /sitemap.xml jika ada (read-only).

    URL sitemap yang ditulis dengan domain produksi (cth `https://domain.com/promo`) tetapi
    audit dijalankan pada host lain (cth `http://localhost`) akan dipetakan ke origin `base_url`
    supaya halaman statik penting (cth `/promo`) tetap ditemui.
    """
    try:
        resp = requests.get(urljoin(base_url.rstrip("/") + "/", "sitemap.xml"), timeout=8)
    except requests.RequestException:
        return []
    if resp.status_code != 200:
        return []
    base = urlparse(base_url)
    out: list[str] = []
    for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", resp.text):
        u = normalize_url(loc)
        if not u:
            continue
        parsed = urlparse(u)
        if _url_host_key(u) != _url_host_key(base_url):
            u = normalize_url(urlunparse((base.scheme or "http", base.netloc, parsed.path or "/", "", "", "")))
        if u and is_crawlable(u, base_url) and u not in out:
            out.append(u)
        if len(out) >= limit:
            break
    return out


# ---------------------------------------------------------------------------
# AI visual audit
# ---------------------------------------------------------------------------

def build_visual_prompt(result: dict) -> str:
    """Bina prompt visual audit yang ketat (elak false positive)."""
    metrics = result.get("metrics") or {}
    telemetry = result.get("telemetry") or {}
    signals: list[str] = []
    if telemetry.get("console_errors"):
        signals.append(
            f"console errors ({len(telemetry['console_errors'])}): "
            + " | ".join(str(x)[:160] for x in telemetry["console_errors"][:3])
        )
    if telemetry.get("page_errors"):
        signals.append(
            "uncaught JS errors: " + " | ".join(str(x)[:160] for x in telemetry["page_errors"][:2])
        )
    if telemetry.get("failed_requests"):
        signals.append(
            f"failed network requests ({len(telemetry['failed_requests'])}): "
            + " | ".join(str(x)[:160] for x in telemetry["failed_requests"][:3])
        )
    if telemetry.get("http_errors"):
        signals.append(
            "HTTP >= 400: "
            + " | ".join(f"{e.get('status')} {e.get('url')}" for e in telemetry["http_errors"][:3])
        )
    if metrics.get("brokenImages"):
        signals.append(
            "broken images visible: "
            + " | ".join((b.get("alt") or b.get("src") or "?")[:80] for b in metrics["brokenImages"][:3])
        )
    if metrics.get("overflowX"):
        signals.append(
            f"horizontal overflow detected (scrollWidth {metrics.get('scrollWidth')} > viewport {metrics.get('innerWidth')})"
        )
    if metrics.get("errorMarkers"):
        signals.append("suspicious visible text markers: " + ", ".join(metrics["errorMarkers"]))
    if result.get("error"):
        signals.append(f"playwright navigation error: {result['error']}")
    signal_text = "\n".join("- " + s for s in signals) if signals else "- (tiada isyarat teknikal)"
    headings = " | ".join((metrics.get("h1") or []) + (metrics.get("h2") or [])) or "(tiada heading)"
    return f"""You are a meticulous senior QA engineer doing a VISUAL audit of ONE web page captured from a production-like Docker build of a web application.
Look at the screenshot like a real human user would, and decide whether this page has visible problems.

Page URL: {result.get('final_url') or result.get('url')}
Page title: {metrics.get('title') or '(kosong)'}
Visible headings: {headings[:300]}
HTTP status: {result.get('http_status')}
Browser signals from the same page load (facts, may include harmless noise):
{signal_text}

Report a finding ONLY when it is visibly evident in the screenshot (or a hard error signal that clearly matches what is shown).
DO NOT report:
- intentional design choices (minimal layout, dark theme, generous whitespace, brand colours, marketing copy)
- deliberate empty states or "no data" sections
- features you merely assume should exist but cannot be verified from this screenshot
- mixed Malay/English copy or informal tone
- minor styling opinions

DO report as suspected issues when clearly visible:
- error pages ("500 Internal Server Error", "404", "Application error", stack trace, raw JSON/HTML dumped as page content)
- blank white page with no meaningful content
- text overlapping, clipped, cut off by its container, or badly overflowing horizontally
- broken image placeholder (alt text in place of image) that visibly damages the layout
- unreadable text contrast (text blends into its background)
- misaligned grids / overlapping components / elements covering buttons
- obviously broken primary action (e.g. button hidden behind footer or overlay)

Severity: "blocking" = page unusable (error/blank/crash); "major" = clearly broken visible UI that blocks understanding/action; "minor" = visible cosmetic defect.
confidence: number 0-100.
Write summary and evidence in Bahasa Melayu Malaysia.
Return STRICT JSON ONLY (no markdown, no code fences):
{{"verdict":"ok|warning|broken","summary":"...","findings":[{{"severity":"blocking|major|minor","title":"...","evidence":"...","confidence":0}}]}}
"""


def _confidence(value) -> int:
    try:
        return max(0, min(100, int(round(float(value)))))
    except (TypeError, ValueError):
        return 50


def parse_ai_verdict(text: str) -> dict | None:
    """Huraikan JSON verdict daripada respons AI (tahan code fence / teks tambahan)."""
    if not text:
        return None
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(cleaned[start : end + 1])
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    verdict = str(data.get("verdict") or "").lower().strip()
    findings: list[dict] = []
    for item in data.get("findings") or []:
        if not isinstance(item, dict):
            continue
        severity = str(item.get("severity") or "").lower().strip()
        if severity not in ("blocking", "major", "minor"):
            severity = "minor"
        title = str(item.get("title") or "").strip()[:160]
        evidence = str(item.get("evidence") or "").strip()[:500]
        if not title and not evidence:
            continue
        findings.append(
            {
                "severity": severity,
                "title": title or "Isu tanpa tajuk",
                "evidence": evidence,
                "confidence": _confidence(item.get("confidence")),
            }
        )
    if verdict not in ("ok", "warning", "broken"):
        verdict = "warning"
    if any(f["severity"] == "blocking" for f in findings):
        verdict = "broken"
    elif findings and verdict == "ok":
        verdict = "warning"
    elif verdict == "broken" and not findings:
        verdict = "warning"
    return {
        "verdict": verdict,
        "summary": str(data.get("summary") or "").strip()[:500],
        "findings": findings,
    }


def _image_for_vision(path: Path) -> tuple[str, str]:
    """Baca PNG; jika besar, kecilkan salinan dalam memori untuk vision (fail bukti kekal)."""
    raw = path.read_bytes()
    try:
        from io import BytesIO

        from PIL import Image

        img = Image.open(BytesIO(raw)).convert("RGB")
        if img.width > 1400 or img.height > 7000:
            scale = min(1400 / img.width, 7000 / img.height)
            img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))))
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=82)
        data = buf.getvalue()
        if len(data) < len(raw):
            return base64.b64encode(data).decode("ascii"), "image/jpeg"
    except Exception:  # noqa: BLE001 - PIL tiada / gagal: guna PNG asal
        pass
    return base64.b64encode(raw).decode("ascii"), "image/png"


def _vision_payload(
    model: str, prompt: str, b64_image: str, max_tokens: int, disable_thinking: bool, mime: str
) -> dict:
    payload: dict = {
        "model": model,
        "messages": [
            {"role": "system", "content": VISION_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{b64_image}"},
                    },
                ],
            },
        ],
        "max_tokens": max_tokens,
        "temperature": 0.2,
        "stream": False,
    }
    if disable_thinking:
        payload["thinking"] = {"type": "disabled"}
    return payload


def describe_image(
    b64_image: str, prompt: str, settings, max_tokens: int = 1200, mime: str = "image/png"
) -> tuple[bool, str]:
    """Hantar tangkapan skrin ke DeepSeek vision. Returns (ok, jawapan_atau_ralat)."""
    api_key = (getattr(settings, "deepseek_api_key", "") or "").strip()
    if not api_key:
        return False, "Kunci DeepSeek belum diisi dalam .env (Abu_Hanifah_QA/.env)"
    if not b64_image:
        return False, "Imej kosong"
    model = resolve_vision_model(settings)
    base_url = (getattr(settings, "deepseek_api_base", "") or "https://api.deepseek.com").rstrip("/")
    attempts = [
        (max_tokens, True),
        (max_tokens * 3, True),
        (max_tokens * 3, False),
    ]
    last_error = "tiada cubaan"
    for tokens, disable_thinking in attempts:
        payload = _vision_payload(model, prompt, b64_image, tokens, disable_thinking, mime)
        try:
            resp = requests.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=payload,
                timeout=VISION_TIMEOUT,
            )
        except requests.RequestException as exc:
            last_error = f"ralat rangkaian: {exc}"
            time.sleep(1.5)
            continue
        if resp.status_code == 401:
            return False, "Kunci DeepSeek tidak sah (401)"
        if resp.status_code == 429:
            return False, "Kadar had DeepSeek (429) — cuba sebentar lagi"
        if resp.status_code == 400:
            try:
                body = json.dumps(resp.json())[:200]
            except ValueError:
                body = (resp.text or "")[:200]
            if "thinking" in body.lower() and disable_thinking:
                last_error = "model tidak menyokong parameter thinking"
                continue
            return False, f"DeepSeek menolak permintaan imej: {body}"
        if resp.status_code >= 400:
            last_error = f"DeepSeek HTTP {resp.status_code}"
            continue
        try:
            message = resp.json()["choices"][0]["message"]
        except (KeyError, IndexError, ValueError):
            last_error = "respons DeepSeek tidak dijangka"
            continue
        content = (message.get("content") or "").strip()
        if content:
            return True, content
        last_error = "respons kosong (reasoning habiskan token)"
    return False, last_error


def evaluate_page_visual(
    result: dict, settings, use_ai: bool = True, timeout_error: str = ""
) -> dict:
    """Hantar tangkapan skrin halaman ke DeepSeek vision; pulangkan verdict AI."""
    if not use_ai:
        return {
            "verdict": "tidak dinilai",
            "summary": "Semakan AI visual dimatikan (--no-ai).",
            "findings": [],
            "error": "",
            "model": "",
        }
    if settings is None:
        return {
            "verdict": "tidak dinilai",
            "summary": "Tetapan AI tidak tersedia.",
            "findings": [],
            "error": "settings tiada",
            "model": "",
        }
    shot = result.get("screenshot_path")
    if not shot or not Path(shot).is_file():
        return {
            "verdict": "tidak dinilai",
            "summary": "Tiada tangkapan skrin untuk dinilai.",
            "findings": [],
            "error": "screenshot tiada",
            "model": "",
        }
    model = resolve_vision_model(settings)
    if timeout_error:
        return {
            "verdict": "tidak dinilai",
            "summary": timeout_error,
            "findings": [],
            "error": timeout_error,
            "model": model,
        }
    b64, mime = _image_for_vision(Path(shot))
    ok, reply = describe_image(
        b64, build_visual_prompt(result), settings, max_tokens=1200, mime=mime
    )
    if not ok:
        return {
            "verdict": "tidak dinilai",
            "summary": f"AI visual gagal: {reply}",
            "findings": [],
            "error": reply,
            "model": model,
        }
    parsed = parse_ai_verdict(reply)
    if not parsed:
        return {
            "verdict": "tidak dinilai",
            "summary": "Respons AI tidak dapat dihuraikan sebagai JSON.",
            "findings": [],
            "error": "format respons AI tidak sah",
            "model": model,
        }
    parsed["error"] = ""
    parsed["model"] = model
    return parsed


# ---------------------------------------------------------------------------
# Playwright capture
# ---------------------------------------------------------------------------

def find_chrome_executable() -> str | None:
    """Cari Google Chrome sistem (fallback: Playwright bundled Chromium)."""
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


def _launch_browser(playwright):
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


def _slug(url: str) -> str:
    path = urlparse(url).path.strip("/")
    if not path:
        return "home"
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", path).strip("-").lower()
    return slug[:48] or "page"


def _wait_for_embeds(page, timeout_ms: int = EMBED_READY_TIMEOUT_MS) -> bool:
    """Tunggu iframe YouTube siap (jika ada) + beri masa render tambahan sebelum tangkapan skrin.

    Pelayar headless menutup halaman dengan cepat; iframe YouTube yang lambat dimuatkan boleh
    kelihatan sebagai pemutar berputar ("Memuatkan video...") walaupun ia berfungsi di pelayar biasa.
    Pulangkan True jika iframe video dikesan.
    """
    try:
        embeds = page.locator(EMBED_SELECTOR)
        total = min(int(embeds.count()), 3)
    except Exception:  # noqa: BLE001
        return False
    if total <= 0:
        return False
    deadline = time.time() + max(1.0, timeout_ms / 1000.0)
    pending = set(range(total))
    while pending and time.time() < deadline:
        for i in list(pending):
            try:
                handle = embeds.nth(i).element_handle()
                frame = handle.content_frame() if handle else None
                if frame is not None and frame.evaluate("() => document.readyState") in ("interactive", "complete"):
                    pending.discard(i)
            except Exception:  # noqa: BLE001
                pass
        if pending:
            try:
                page.wait_for_timeout(500)
            except Exception:  # noqa: BLE001
                break
    try:
        page.wait_for_timeout(EMBED_SETTLE_MS)
    except Exception:  # noqa: BLE001
        pass
    return True


def capture_page(
    context, url: str, index: int, screenshots_dir: Path, timeout_ms: int = 25000, shot_prefix: str = ""
) -> dict:
    """Buka satu halaman (read-only), simpan tangkapan skrin + kumpul telemetri."""
    started = time.time()
    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[str] = []
    http_errors: list[dict] = []
    result: dict = {
        "index": index,
        "url": url,
        "final_url": url,
        "http_status": None,
        "title": "",
        "screenshot": "",
        "screenshot_path": "",
        "metrics": {},
        "telemetry": {
            "console_errors": console_errors,
            "page_errors": page_errors,
            "failed_requests": failed_requests,
            "http_errors": http_errors,
        },
        "error": "",
        "duration_ms": 0,
        "ai": {},
    }
    page = context.new_page()
    try:
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text[:300])
            if getattr(msg, "type", "") == "error" and msg.text and msg.text[:300] not in console_errors
            else None,
        )
        page.on("pageerror", lambda err: page_errors.append(str(err)[:300]))
        page.on(
            "requestfailed",
            lambda req: failed_requests.append(
                f"{getattr(req, 'method', '?')} {req.url} ({getattr(req, 'failure', '') or ''})"[:300]
            ),
        )

        def _on_response(resp) -> None:
            try:
                if resp.status >= 400:
                    rtype = getattr(resp.request, "resource_type", "")
                    if rtype in ("document", "xhr", "fetch", "script", "stylesheet", "image", "font"):
                        http_errors.append(
                            {"status": resp.status, "url": resp.url[:300], "type": rtype}
                        )
            except Exception:  # noqa: BLE001
                pass

        page.on("response", _on_response)

        resp = page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
        result["http_status"] = resp.status if resp is not None else None
        try:
            page.wait_for_load_state("networkidle", timeout=min(6000, timeout_ms))
        except Exception:  # noqa: BLE001
            pass
        page.wait_for_timeout(800)
        try:
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_timeout(600)
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(300)
        except Exception:  # noqa: BLE001
            pass
        _wait_for_embeds(page, timeout_ms=min(timeout_ms, EMBED_READY_TIMEOUT_MS))

        metrics = page.evaluate(_METRICS_JS) or {}
        result["metrics"] = metrics
        result["title"] = metrics.get("title") or page.title() or ""
        result["final_url"] = page.url
        shot_name = f"{shot_prefix}{index:02d}_{_slug(result['final_url'])}.png"
        shot_path = screenshots_dir / shot_name
        page.screenshot(path=str(shot_path), full_page=True)
        result["screenshot"] = f".qa_audit/screenshots/{shot_name}"
        result["screenshot_path"] = str(shot_path)
    except Exception as exc:  # noqa: BLE001
        result["error"] = f"{type(exc).__name__}: {exc}"[:400]
    finally:
        try:
            page.close()
        except Exception:  # noqa: BLE001
            pass
    result["duration_ms"] = int((time.time() - started) * 1000)
    return result


def _crawl_role(
    browser,
    base_url: str,
    screenshots_dir: Path,
    role: dict,
    hard_cap: int,
    timeout_ms: int,
    progress=None,
) -> list[dict]:
    """Crawl satu peranan (guest / user biasa / user berbayar) dalam konteks berasingan."""
    start = normalize_url(base_url)
    if not start:
        return []
    role_key = str(role.get("key") or "guest")
    role_label = str(role.get("label") or role_key)
    shot_prefix = f"{role_key}_"
    results: list[dict] = []

    context_kwargs = {"viewport": VIEWPORT, "locale": "ms-MY", "ignore_https_errors": True}
    state_path = role.get("storage_state")
    if state_path:
        context_kwargs["storage_state"] = str(state_path)
    context = browser.new_context(**context_kwargs)
    try:
        queue: list[tuple[str, int]] = [(start, 0)]
        queued: set[str] = {start}
        visited: set[str] = set()
        detail_counts: dict[str, int] = {}
        for sitemap_url in discover_sitemap_urls(base_url):
            if sitemap_url not in queued and len(queued) < hard_cap * 2:
                queued.add(sitemap_url)
                queue.append((sitemap_url, 1))

        while queue and len(results) < hard_cap:
            url, depth = queue.pop(0)
            if url in visited:
                continue
            visited.add(url)
            result = capture_page(
                context, url, len(results) + 1, screenshots_dir, timeout_ms, shot_prefix=shot_prefix
            )
            result["role"] = role_key
            result["role_label"] = role_label
            results.append(result)
            if progress:
                preview = result.get("metrics", {}).get("h1") or [result.get("title") or ""]
                label = (preview[0] if preview else "").strip()[:50]
                progress(
                    f"[Fasa 8] [{role_key}] ({len(results)}/{hard_cap}) {url} "
                    f"-> HTTP {result.get('http_status')} {('| ' + label) if label else ''}"
                    + (f" | RALAT: {result['error'][:80]}" if result.get("error") else "")
                )
            final_norm = normalize_url(result.get("final_url") or "")
            if final_norm:
                visited.add(final_norm)
            if depth < 2:
                for link in (result.get("metrics") or {}).get("links") or []:
                    cand = normalize_url(urljoin(result.get("final_url") or url, link))
                    if (
                        cand
                        and cand not in queued
                        and cand not in visited
                        and is_crawlable(cand, base_url)
                        and len(queued) < hard_cap * 3
                    ):
                        section = _detail_section(cand)
                        if section and detail_counts.get(section, 0) >= MAX_DETAIL_PER_SECTION:
                            continue
                        if section:
                            detail_counts[section] = detail_counts.get(section, 0) + 1
                        queued.add(cand)
                        queue.append((cand, depth + 1))
    finally:
        try:
            context.close()
        except Exception:  # noqa: BLE001
            pass
    return results


def prune_old_screenshots(screenshots_dir: Path, retention_days: int | None = None) -> int:
    """Buang tangkapan skrin yang lebih tua daripada tempoh simpanan. Pulangkan bilangan dibuang.

    Tangkapan skrin terkini **tidak** dipadam di awal audit supaya pautan dalam laporan lama
    (atau preview Markdown yang belum di-refresh) tidak menjadi "file not found". Fail yang
    sama nama akan ditimpa oleh audit baharu.
    """
    days = SHOT_RETENTION_DAYS if retention_days is None else retention_days
    if days <= 0:
        return 0
    cutoff = time.time() - days * 86400
    removed = 0
    for old_shot in Path(screenshots_dir).glob("*.png"):
        try:
            if old_shot.stat().st_mtime < cutoff:
                old_shot.unlink()
                removed += 1
        except OSError:
            pass
    return removed


def audit_site(
    base_url: str,
    screenshots_dir: Path,
    max_pages: int = 12,
    timeout_ms: int = 25000,
    use_ai: bool = True,
    settings=None,
    progress=None,
    roles: list[dict] | None = None,
) -> list[dict]:
    """Crawl halaman UI dari URL asas (same-origin), tangkap skrin & nilai AI.

    `roles` (pilihan): senarai peranan, setiap satu `{"key", "label", "storage_state"}`.
    Jika tiada, audit dijalankan sebagai pelawat (guest) tanpa log masuk seperti biasa.
    """
    screenshots_dir = Path(screenshots_dir)
    screenshots_dir.mkdir(parents=True, exist_ok=True)
    prune_old_screenshots(screenshots_dir)
    from playwright.sync_api import sync_playwright

    hard_cap = MAX_HARD_PAGES if max_pages <= 0 else min(max_pages, MAX_HARD_PAGES)
    if not normalize_url(base_url):
        return []
    role_specs = [r for r in (roles or []) if isinstance(r, dict)] or [{"key": "guest", "label": "Pelawat"}]
    results: list[dict] = []

    with sync_playwright() as p:
        browser = _launch_browser(p)
        try:
            for role in role_specs:
                if progress and len(role_specs) > 1:
                    progress(f"[Fasa 8] === Peranan: {role.get('label') or role.get('key')} ===")
                results.extend(
                    _crawl_role(browser, base_url, screenshots_dir, role, hard_cap, timeout_ms, progress)
                )
        finally:
            browser.close()

    # Penilaian visual AI dijalankan selepas pelayar ditutup (screenshot sudah disimpan).
    for result in results:
        if progress:
            progress(
                f"[Fasa 8] Semakan visual AI untuk {result.get('final_url') or result.get('url')}"
                f" [{result.get('role', 'guest')}]..."
            )
        result["ai"] = evaluate_page_visual(result, settings, use_ai=use_ai)
    return results
