"""Playwright automation for Threads Campaign 2.0 — Stage 2: Auto-Comment.

Membuka halaman permalink post yang telah di-like, menyemak sama ada akaun sendiri
sudah mengomen, kemudian menaip copywriting ke dalam kotak Reply dan menekan Post.
"""

from __future__ import annotations

import json
import re
import time

import config

# Status bila post yang hendak dikomen sudah dipadam / tidak wujud — satu-satunya
# kegagalan yang menjadikan post dilangkau secara kekal.
POST_DELETED_STATUS = "post telah dipadam atau tidak wujud"

# Penanda halaman Threads bila post sudah dipadam (Threads alih ke halaman ini).
_POST_GONE_MARKERS = (
    "not all who wander are lost",
    "the link’s not working or the page is gone",
    "the link's not working or the page is gone",
    "this page isn't available",
    "this content isn't available",
    "page isn't available",
)

_REPLY_VISIBLE = (
    'div[role=button]:has(svg title:text-is("Reply")):visible, '
    'button:has(svg title:text-is("Reply")):visible'
)
_DIALOG_TEXTBOX = 'div[role="dialog"] div[role="textbox"][contenteditable="true"]'
_DIALOG_WITH_TEXTBOX = (
    'div[role="dialog"]:has(div[role="textbox"][contenteditable="true"])'
)
_VISIBLE_TEXTBOX = 'div[role="textbox"][contenteditable="true"]:visible'
_JSON_SCRIPT_RE = re.compile(
    r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', re.S
)


def extract_post_id(post_url: str) -> str:
    """Ambil ID post daripada URL permalink (cth .../post/DhSpFBGI1wU -> DhSpFBGI1wU)."""
    match = re.search(r"/post/([A-Za-z0-9_-]+)", post_url or "")
    return match.group(1) if match else ""


def _post_page_gone(page, post_code: str) -> bool:
    """True jika halaman tidak lagi memaparkan post `post_code` (dipadam / tidak wujud).

    Bila post dipadam, Threads mengalih (redirect) ke halaman profil atau halaman
    "the page is gone" — URL akhir tidak lagi mengandungi `/post/<code>`.
    """
    code = (post_code or "").strip().lower()
    if not code:
        return False
    try:
        url = (page.url or "").lower()
    except Exception:
        url = ""
    if f"/post/{code}" not in url:
        return True
    try:
        text = (page.inner_text("body") or "").lower()
    except Exception:
        text = ""
    return any(marker in text for marker in _POST_GONE_MARKERS)


def _walk_posts(node, out: list) -> None:
    if isinstance(node, dict):
        if isinstance(node.get("code"), str) and node.get("pk"):
            out.append(node)
        for value in node.values():
            _walk_posts(value, out)
    elif isinstance(node, list):
        for value in node:
            _walk_posts(value, out)


def parse_thread_posts(html: str) -> dict[str, dict]:
    """Huraikan objek post daripada blok JSON dalam halaman thread.

    Returns { code: {code, pk, username, reply_to} }.
    """
    posts: dict[str, dict] = {}
    for match in _JSON_SCRIPT_RE.finditer(html or ""):
        try:
            data = json.loads(match.group(1))
        except (ValueError, TypeError):
            continue
        collected: list = []
        _walk_posts(data, collected)
        for p in collected:
            code = p.get("code") or ""
            pk = str(p.get("pk") or "")
            if not code or not pk or code in posts:
                continue
            info = p.get("text_post_app_info") or {}
            reply_to = info.get("reply_to_post_id")
            posts[code] = {
                "code": code,
                "pk": pk,
                "username": ((p.get("user") or {}).get("username") or ""),
                "reply_to": str(reply_to) if reply_to else "",
            }
    return posts


def resolve_root_post(html: str, target_code: str) -> tuple[str, str] | None:
    """Cari POST UTAMA (root) sesuatu thread daripada halaman post yang di-like.

    Jika post yang di-like itu sendiri ialah komen/balasan (reply) dalam thread,
    kita naik ke induk sehingga post teratas (reply_to kosong).
    Returns (root_code, root_username) atau None jika tidak dapat ditentukan.
    """
    posts = parse_thread_posts(html)
    cur = posts.get(target_code)
    if not cur:
        return None
    by_pk = {p["pk"]: p for p in posts.values()}
    seen: set[str] = set()
    while cur.get("reply_to"):
        if cur["code"] in seen:
            return None  # kitaran — baikan
        seen.add(cur["code"])
        parent = by_pk.get(cur["reply_to"])
        if not parent:
            return None  # rantaian tidak lengkap dalam JSON halaman
        cur = parent
    if not cur.get("username"):
        return None
    return cur["code"], cur["username"]


def _reply_button_for_post(page, post_url: str):
    """Cari butang Reply pada kad post TARGET sahaja.

    Halaman thread (post yang membalas post lain) memaparkan kad post induk di atas.
    Jika kita klik butang Reply pertama di halaman, ia membuka composer inline untuk
    post induk (tiada dialog Post). Jadi kita skop carian kepada kad yang mengandungi
    pautan post target.
    """
    post_id = extract_post_id(post_url)
    if post_id:
        cards = page.locator('div[data-pressable-container="true"]').filter(
            has=page.locator(f'a[href*="/post/{post_id}"]')
        )
        try:
            count = cards.count()
        except Exception:
            count = 0
        for idx in range(count):
            btn = cards.nth(idx).locator(_REPLY_VISIBLE)
            try:
                if btn.count() > 0:
                    return btn.first
            except Exception:
                continue
    reply_btn = page.locator(_REPLY_VISIBLE)
    if reply_btn.count() == 0:
        return None
    return reply_btn.first

_OWN_COMMENT_JS = """(own) => {
  const handle = (own || '').toLowerCase();
  if (!handle) return false;
  const cards = Array.from(document.querySelectorAll('div[data-pressable-container="true"]'));
  for (const c of cards) {
    const lines = (c.innerText || '').split('\\n').map(s => s.trim()).filter(Boolean);
    if (lines.length && lines[0].toLowerCase() === handle) return true;
    const hrefs = Array.from(c.querySelectorAll('a[href]'))
      .map(a => (a.getAttribute('href') || '').toLowerCase());
    if (hrefs.some(h => h.startsWith('/@' + handle + '/post/'))) return true;
  }
  return false;
}"""


def has_own_comment(page, own_username: str) -> bool:
    """True jika kad ulasan dalam halaman ini sudah mengandungi komen akaun sendiri."""
    own = (own_username or "").strip().lstrip("@")
    if not own:
        return False
    try:
        return bool(page.evaluate(_OWN_COMMENT_JS, own))
    except Exception:
        return False


def _type_comment(page, text: str, box=None) -> None:
    """Taip copywriting baris demi baris (Shift+Enter untuk baris baharu)."""
    box = box or _find_comment_textbox(page)
    if box is None:
        raise RuntimeError("kotak komen tidak dijumpai")
    box.click()
    page.wait_for_timeout(400)
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if line:
            box.type(line, delay=config.TYPING_DELAY_MS)
        if i < len(lines) - 1:
            page.keyboard.press("Shift+Enter")
            page.wait_for_timeout(120)


def _click_post(page) -> bool:
    """Tekan butang Post dalam dialog komen (tunggu sehingga tidak disabled)."""
    dialog = page.locator(_DIALOG_WITH_TEXTBOX).first
    for _ in range(15):
        roots = [dialog]
        try:
            if dialog.count() == 0:
                roots = [page]
        except Exception:
            roots = [page]
        for root in roots:
            try:
                buttons = root.locator('[role="button"], button')
                for i in range(buttons.count()):
                    b = buttons.nth(i)
                    try:
                        if (
                            (b.inner_text() or "").strip() == "Post"
                            and b.is_visible()
                            and b.get_attribute("aria-disabled") != "true"
                        ):
                            b.click(timeout=5000)
                            return True
                    except Exception:
                        continue
            except Exception:
                pass
        page.wait_for_timeout(700)
    return False


def _wait_dialog_closed(page, timeout_seconds: int = 25) -> bool:
    """Tunggu dialog komen tertutup atau kotak teks kosong (komen dihantar)."""
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        page.wait_for_timeout(700)
        try:
            boxes = page.locator(_DIALOG_TEXTBOX)
            if boxes.count() == 0:
                return True
            box = boxes.first
            if not box.is_visible():
                return True
            if not (box.inner_text() or "").strip():
                return True
        except Exception:
            return True
    return False


def _find_comment_textbox(page, timeout_seconds: float = 8.0):
    """Kotak komen: tunggu kotak dalam DIALOG dahulu; fallback kepada composer inline.

    Jangan terus guna textbox kelihatan pertama (composer inline) kerana selepas
    dialog dibuka, composer inline berada di belakang overlay dan klik akan disekat.
    """
    deadline = time.time() + max(0.0, timeout_seconds)
    while True:
        try:
            dialog_box = page.locator(_DIALOG_TEXTBOX)
            if dialog_box.count() > 0 and dialog_box.first.is_visible():
                return dialog_box.first
        except Exception:
            pass
        if time.time() >= deadline:
            break
        page.wait_for_timeout(400)
    try:
        inline_box = page.locator(_VISIBLE_TEXTBOX)
        if inline_box.count() > 0 and inline_box.first.is_visible():
            return inline_box.first
    except Exception:
        pass
    return None


def open_post_and_comment(
    context,
    post_url: str,
    text: str,
    own_username: str = "",
    dry_run: bool = False,
) -> tuple[bool, str]:
    """Buka post dan hantar komen `text`. Returns (ok, status).

    Status: "komen berjaya" | "sudah dikomen" | "dry-run (belum dihantar)" | ralat.
    """
    page = None
    try:
        page = context.new_page()
        page.goto(post_url, wait_until="domcontentloaded", timeout=config.PAGE_TIMEOUT_MS)
        page.wait_for_timeout(3500)

        # Post dipadam / tidak wujud? Hanya kes ini yang dilangkau secara kekal.
        target_code = extract_post_id(post_url)
        if _post_page_gone(page, target_code):
            return False, POST_DELETED_STATUS

        # Post yang di-like mungkin ialah komen (reply) dalam sesuatu thread.
        # Kita mengomen pada POST UTAMA (root) thread itu, bukan pada komen tersebut.
        target_url = post_url
        try:
            root = resolve_root_post(page.content(), target_code)
        except Exception:
            root = None
        if root and root[0] and root[0] != target_code:
            root_url = f"{config.THREADS_URL}/@{root[1]}/post/{root[0]}"
            page.goto(root_url, wait_until="domcontentloaded", timeout=config.PAGE_TIMEOUT_MS)
            page.wait_for_timeout(3500)
            if _post_page_gone(page, root[0]):
                return False, POST_DELETED_STATUS
            target_url = root_url

        own = (own_username or "").strip().lstrip("@")
        if not own:
            try:
                from liker import get_own_username

                own = get_own_username(page)
            except Exception:
                own = ""
        if own and has_own_comment(page, own):
            return True, "sudah dikomen"

        reply_btn = _reply_button_for_post(page, target_url)
        if reply_btn is None:
            return False, "butang Reply tidak dijumpai"
        if dry_run:
            return True, "dry-run (belum dihantar)"

        reply_btn.click(timeout=6000)
        page.wait_for_timeout(1500)
        box = _find_comment_textbox(page)
        if box is None:
            return False, "kotak komen tidak muncul"

        _type_comment(page, text, box)
        page.wait_for_timeout(2500)  # beri masa pautan diproses
        if not _click_post(page):
            return False, "butang Post tidak dapat ditekan"
        if not _wait_dialog_closed(page):
            return False, "dialog komen tidak tertutup selepas Post"
        return True, "komen berjaya"
    except Exception as exc:  # noqa: BLE001
        return False, f"ralat: {exc}"
    finally:
        if page is not None:
            try:
                page.close()
            except Exception:
                pass
