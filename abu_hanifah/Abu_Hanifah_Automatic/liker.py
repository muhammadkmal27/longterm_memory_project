"""Playwright automation for Threads Campaign 2.0 — Stage 1: Auto-Like.

Menggunakan profil Chrome kekal yang SAMA dengan kempen Threads 1.0
(`threads_profile/`). Modul ini:
  * mencari post Threads melalui carian (Playwright headless)
  * membaca status butang Like/Unlike
  * menyemak lokasi profil melalui menu "More -> About this profile -> Based in"
  * menekan Like pada post yang diluluskan AI (dan disahkan Malaysia)
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
import re
import subprocess
import time
from urllib.parse import quote_plus

from playwright.sync_api import sync_playwright

import config
from browser import open_persistent_context

_CARD_JS = """el => {
  const links = Array.from(el.querySelectorAll('a')).map(a => a.getAttribute('href') || '');
  const userLink = links.find(h => /^\\/@[^\\/]+\\/?$/.test(h)) || '';
  const postLink = links.find(h => /\\/post\\//.test(h)) || '';
  const lines = el.innerText.split('\\n').map(s => s.trim()).filter(Boolean);
  const likeBtn = Array.from(el.querySelectorAll('[role=button],button')).find(b => {
    const t = b.querySelector('svg title');
    return t && (t.textContent === 'Like' || t.textContent === 'Unlike');
  });
  const likeTitle = likeBtn && likeBtn.querySelector('svg title') ? likeBtn.querySelector('svg title').textContent : '';
  const timeEl = el.querySelector('time');
  const dateTime = timeEl ? (timeEl.getAttribute('datetime') || '') : '';
  const dateText = timeEl ? (timeEl.textContent || '').trim() : '';
  return {userLink, postLink, lines, likeTitle, dateTime, dateText};
}"""

_FIRST_LIKE_STATE_JS = """() => {
  const els = Array.from(document.querySelectorAll('[role=button],button')).filter(el => {
    const t = el.querySelector('svg title');
    return t && (t.textContent === 'Like' || t.textContent === 'Unlike')
      && el.getBoundingClientRect().width > 0 && el.getBoundingClientRect().height > 0;
  });
  return els.length ? els[0].querySelector('svg title').textContent : '';
}"""

_PROFILE_MORE = 'div[role=button]:has(svg title:text-is("More")), button:has(svg title:text-is("More"))'
_LIKE_VISIBLE = (
    'div[role=button]:has(svg title:text-is("Like")):visible, '
    'button:has(svg title:text-is("Like")):visible'
)

# Butang Like yang SKOP kepada kad post TARGET (mengandungi pautan /post/<id>).
# Halaman post jenis balasan (reply) memaparkan post induk (root) di atas; butang
# Like pertama di halaman ialah milik post induk — jangan klik butang itu.
_TARGET_LIKE_JS = """(postId) => {
  document.querySelectorAll('[data-abu-target-like]').forEach(el => el.removeAttribute('data-abu-target-like'));
  if (!postId) return '';
  const btns = Array.from(document.querySelectorAll('[role=button],button')).filter(el => {
    const t = el.querySelector('svg title');
    return t && (t.textContent === 'Like' || t.textContent === 'Unlike')
      && el.getBoundingClientRect().width > 0 && el.getBoundingClientRect().height > 0;
  });
  const target = btns.find(el => {
    const card = el.closest('div[data-pressable-container="true"]');
    if (!card) return false;
    return Array.from(card.querySelectorAll('a[href]'))
      .some(a => (a.getAttribute('href') || '').indexOf('/post/' + postId) !== -1);
  });
  if (!target) return '';
  target.setAttribute('data-abu-target-like', '1');
  return target.querySelector('svg title').textContent;
}"""
_TARGET_LIKE_SELECTOR = '[data-abu-target-like="1"]'
REPLY_SKIP_STATUS = "post balasan (reply) - bukan post utama"


def _post_id_from_url(post_url: str) -> str:
    match = re.search(r"/post/([A-Za-z0-9_-]+)", post_url or "")
    return match.group(1) if match else ""


def page_post_is_reply(page, post_url: str) -> bool:
    """True bila post_url ialah balasan (reply) dalam thread orang lain.

    Auto-like hanya untuk POST UTAMA (root) — balasan ialah 'komen orang' dan
    thread induknya belum tentu berkaitan (contoh thread tentang sekolah/kursus).
    """
    post_id = _post_id_from_url(post_url)
    if not post_id:
        return False
    try:
        from commenter import resolve_root_post

        root = resolve_root_post(page.content(), post_id)
    except Exception:
        return False
    return bool(root and root[0] and root[0] != post_id)


# ---------------------------------------------------------------------------
# Profil Chrome dikongsi dengan kempen posting (elak konflik)
# ---------------------------------------------------------------------------

def is_profile_in_use() -> bool:
    """True jika ada Chrome lain sedang menggunakan folder threads_profile."""
    script = (
        "@(Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" "
        "| Where-Object { $_.CommandLine -like '*threads_profile*' "
        "and $_.CommandLine -notlike '*--type=*' }).Count"
    )
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True,
            text=True,
            timeout=20,
        ).stdout.strip()
        return out.isdigit() and int(out) > 0
    except (OSError, subprocess.SubprocessError):
        return False


def wait_for_profile_free(wait_seconds: int = 180) -> bool:
    """Tunggu sehingga profil Threads bebas. Returns True bila bebas."""
    deadline = time.time() + max(0, wait_seconds)
    announced = False
    while time.time() < deadline:
        if not is_profile_in_use():
            return True
        if not announced:
            print(
                "[*] Profil threads_profile sedang digunakan (kempen posting berjalan). "
                "Menunggu sehingga siap...",
                flush=True,
            )
            announced = True
        time.sleep(5)
    return not is_profile_in_use()


@contextmanager
def threads_context(headless: bool = True, wait_seconds: int = 180):
    """Buka context Playwright kekal selepas memastikan profil tidak dikunci."""
    wait_for_profile_free(wait_seconds)
    with sync_playwright() as p:
        ctx = open_persistent_context(p, headless=headless)
        try:
            yield ctx
        finally:
            try:
                ctx.close()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Pencarian & penghuraian kad post
# ---------------------------------------------------------------------------

def clean_post_text(lines: list[str]) -> str:
    """Buang nama pengguna, masa, butang Translate dan kiraan daripada teks post."""
    if not lines:
        return ""
    parts = lines[2:] if len(lines) >= 3 else lines
    out: list[str] = []
    for raw in parts:
        line = (raw or "").strip()
        if not line:
            continue
        if line.lower() == "translate":
            continue
        if re.fullmatch(r"[\d.,]+[KkMm]?", line):
            break
        if line.lower() in ("follow", "following"):
            continue
        out.append(line)
    text = " ".join(out)
    text = re.sub(r"\s*Translate\s*$", "", text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip()


def get_own_username(page) -> str:
    """Cari nama pengguna akaun yang sedang log masuk daripada ikon nav Profile."""
    try:
        result = page.evaluate(
            """() => {
              for (const a of document.querySelectorAll('a[href^="/@"]')) {
                const t = a.querySelector('svg title');
                if (t && t.textContent === 'Profile') return a.getAttribute('href') || '';
              }
              return '';
            }"""
        )
    except Exception:
        return ""
    return (result or "").strip("/").lstrip("@")


def post_datetime(post: dict) -> datetime | None:
    """Pulangkan tarikh post (waktu tempatan) daripada atribut `<time datetime>`."""
    raw = (post.get("date_iso") or "").strip()
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone()
    return dt


def is_post_today(post: dict, now: datetime | None = None) -> bool:
    """True jika post bertarikh hari ini (waktu tempatan)."""
    dt = post_datetime(post)
    if dt is not None:
        now = now or datetime.now()
        return dt.date() == now.date()
    text = (post.get("date_text") or "").strip().lower()
    # Fallback jika <time> tiada datetime: masa relatif "4m"/"2h" = hari ini, "1d" = bukan.
    return bool(re.fullmatch(r"\d+\s*[smh]", text))


def _search_url(query: str, recent: bool = False) -> str:
    url = f"{config.THREADS_URL}/search?q={quote_plus(query)}"
    return f"{url}&filter=recent" if recent else url


def collect_posts(
    page,
    query: str,
    limit: int = config.LIKE_MAX_CANDIDATES_PER_QUERY,
    scroll_rounds: int = config.LIKE_SCROLL_ROUNDS,
    include_recent: bool | None = None,
) -> list[dict]:
    """Cari Threads untuk `query` dan pulangkan senarai post (tanpa pendua).

    Jika `include_recent` (lalai config.LIKE_INCLUDE_RECENT): jalankan juga carian
    `filter=recent` dan ambil post yang bertarikh HARI INI sahaja (diletakkan dahulu),
    kemudian carian lalai (Top). Post hari ini diutamakan supaya dilike lebih awal.
    """
    if include_recent is None:
        include_recent = bool(getattr(config, "LIKE_INCLUDE_RECENT", True))
    passes: list[tuple[bool, int]] = []
    if include_recent:
        recent_limit = int(getattr(config, "LIKE_RECENT_PER_QUERY", limit))
        passes.append((True, recent_limit))
    passes.append((False, limit))

    found: list[dict] = []
    seen_urls: set[str] = set()
    for recent_pass, pass_limit in passes:
        url = _search_url(query, recent=recent_pass)
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=config.PAGE_TIMEOUT_MS)
        except Exception as exc:
            print(f"[!] Gagal buka carian '{query}'{' (Recent)' if recent_pass else ''}: {exc}")
            continue
        page.wait_for_timeout(4500)

        collected = 0
        for round_idx in range(max(0, scroll_rounds) + 1):
            cards = page.locator('div[data-pressable-container="true"]')
            try:
                count = cards.count()
            except Exception:
                count = 0
            for idx in range(count):
                if collected >= pass_limit:
                    break
                try:
                    data = cards.nth(idx).evaluate(_CARD_JS)
                except Exception:
                    continue
                post_link = (data.get("postLink") or "").strip()
                user_link = (data.get("userLink") or "").strip()
                if not post_link or "/post/" not in post_link or not user_link:
                    continue
                text = clean_post_text(data.get("lines") or [])
                if not text or len(text) < 12:
                    continue
                full_url = post_link if post_link.startswith("http") else f"{config.THREADS_URL}{post_link}"
                key = full_url.rstrip("/")
                if key in seen_urls:
                    continue
                post = {
                    "username": user_link.strip("/").lstrip("@"),
                    "post_url": full_url,
                    "key": post_link.rstrip("/"),
                    "text": text,
                    "like_state": data.get("likeTitle") or "",
                    "query": query,
                    "date_iso": (data.get("dateTime") or "").strip(),
                    "date_text": (data.get("dateText") or "").strip(),
                    "source": "recent" if recent_pass else "top",
                }
                if recent_pass and not is_post_today(post):
                    continue  # carian Recent: ambil post hari ini sahaja
                seen_urls.add(key)
                found.append(post)
                collected += 1
            if collected >= pass_limit or round_idx >= scroll_rounds:
                break
            try:
                page.mouse.wheel(0, 1800)
                page.wait_for_timeout(2200)
            except Exception:
                break
    return found


# ---------------------------------------------------------------------------
# Semakan Malaysia melalui "About this profile"
# ---------------------------------------------------------------------------

def parse_based_in(dialog_text: str) -> str:
    """Ambil nilai 'Based in' daripada teks dialog About this profile."""
    text = (dialog_text or "").replace("\r", "")
    match = re.search(r"Based\s+in\s*\n\s*([^\n]+)", text, re.IGNORECASE)
    if match:
        return re.sub(r"\s+", " ", match.group(1)).strip()
    match = re.search(r"Based\s+in\s*[:\-]?\s*([A-Za-z][^\n]{1,40})", text, re.IGNORECASE)
    return re.sub(r"\s+", " ", match.group(1)).strip() if match else ""


def _read_about_profile_dialog(page) -> str:
    """Buka menu More profil -> About this profile -> baca teks dialog."""
    try:
        more = page.locator(_PROFILE_MORE)
        total = more.count()
    except Exception:
        return ""
    for idx in range(total):
        el = more.nth(idx)
        try:
            if not el.is_visible():
                continue
            box = el.bounding_box()
            if not box or box["y"] < 100:
                continue  # buang menu lajur di bar atas
            el.click(timeout=4000)
            page.wait_for_timeout(900)
        except Exception:
            continue
        try:
            about = page.get_by_text("About this profile", exact=True)
            if about.count() > 0:
                about.first.click()
                page.wait_for_timeout(1200)
                dialog = page.locator('div[role="dialog"]').first
                try:
                    dialog.wait_for(state="visible", timeout=3000)
                except Exception:
                    pass
                text = dialog.inner_text()
                if text.strip():
                    return text
                # fallback: kad dialog mungkin di portal lain
                body = page.inner_text("body")
                if "Based in" in body and "Joined" in body:
                    return body[-600:]
            try:
                page.keyboard.press("Escape")
            except Exception:
                pass
        except Exception:
            try:
                page.keyboard.press("Escape")
            except Exception:
                pass
    return ""


def _is_blank_based_in(based: str) -> bool:
    """True bila profil tidak menyiarkan lokasi (cth 'Not shared') — bukan negara lain."""
    value = (based or "").strip().lower().strip(".")
    return value in {"", "not shared", "not set", "not specified", "n/a", "na", "-", "none", "unknown", "private"}


def check_profile_based_in(context, username: str) -> tuple[str, str]:
    """Returns (status, value): status 'malaysia' | 'other' | 'unknown'."""
    handle = (username or "").strip().lstrip("@")
    if not handle:
        return "unknown", ""
    page = None
    try:
        page = context.new_page()
        page.goto(
            f"{config.THREADS_URL}/@{handle}",
            wait_until="domcontentloaded",
            timeout=config.PAGE_TIMEOUT_MS,
        )
        page.wait_for_timeout(2500)
        based = parse_based_in(_read_about_profile_dialog(page))
        if not based:
            based = parse_based_in(_read_about_profile_dialog(page))
        if _is_blank_based_in(based):
            # 'Not shared' / kosong = tiada maklumat, bukan negara lain — biar kandungan
            # berbahasa Melayu Malaysia menjadi penentu di runner.
            return "unknown", ""
        if "malaysia" in based.lower():
            return "malaysia", based
        return "other", based
    except Exception as exc:  # noqa: BLE001
        return "unknown", f"ralat: {exc}"
    finally:
        if page is not None:
            try:
                page.close()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Like pada post (melalui halaman permalink)
# ---------------------------------------------------------------------------

def open_post_and_like(context, post_url: str, dry_run: bool = False) -> tuple[bool, str]:
    """Buka halaman post dan tekan Like pada KAD POST TARGET sahaja.

    Post yang di-like mungkin ialah komen/balasan (reply) dalam sesuatu thread.
    Halaman permalinknya memaparkan post induk di atas sekali, jadi butang Like
    pertama dalam halaman ialah milik post induk — kita tidak boleh klik itu.
    Balasan (reply) terus DILANGKAU (REPLY_SKIP_STATUS): auto-like hanya untuk
    post utama (root), bukan komen orang dalam thread tak berkaitan.
    Butang Like dicari dalam kad yang mengandungi pautan /post/<id> post target.
    Returns (ok, status).

    Dalam mod dry_run: hanya semak status Like semasa tanpa menekan butang.
    """
    page = None
    try:
        page = context.new_page()
        page.goto(post_url, wait_until="domcontentloaded", timeout=config.PAGE_TIMEOUT_MS)
        page.wait_for_timeout(3500)
        post_id = _post_id_from_url(post_url)
        if page_post_is_reply(page, post_url):
            return False, REPLY_SKIP_STATUS
        state = page.evaluate(_TARGET_LIKE_JS, post_id)
        if state == "Unlike":
            return True, "sudah disukai"
        if state != "Like":
            return False, "butang Like post target tidak dijumpai"
        if dry_run:
            return True, "dry-run (belum ditekan)"

        page.locator(_TARGET_LIKE_SELECTOR).first.click(timeout=6000)
        deadline = time.time() + 6
        while time.time() < deadline:
            page.wait_for_timeout(600)
            if page.evaluate(_TARGET_LIKE_JS, post_id) == "Unlike":
                return True, "like berjaya"
        return False, "status Like tidak bertukar kepada Unlike"
    except Exception as exc:  # noqa: BLE001
        return False, f"ralat: {exc}"
    finally:
        if page is not None:
            try:
                page.close()
            except Exception:
                pass
