"""Playwright automation for Threads Campaign 2.0 — Stage 2: Auto-Comment.

Membuka halaman permalink post yang telah di-like, menyemak sama ada akaun sendiri
sudah mengomen, kemudian menaip copywriting ke dalam kotak Reply dan menekan Post.
"""

from __future__ import annotations

import time

import config

_REPLY_VISIBLE = (
    'div[role=button]:has(svg title:text-is("Reply")):visible, '
    'button:has(svg title:text-is("Reply")):visible'
)
_DIALOG_TEXTBOX = 'div[role="dialog"] div[role="textbox"][contenteditable="true"]'
_DIALOG_WITH_TEXTBOX = (
    'div[role="dialog"]:has(div[role="textbox"][contenteditable="true"])'
)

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


def _type_comment(page, text: str) -> None:
    """Taip copywriting baris demi baris (Shift+Enter untuk baris baharu)."""
    box = page.locator(_DIALOG_TEXTBOX).first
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
        try:
            buttons = dialog.locator('[role="button"], button')
            for i in range(buttons.count()):
                b = buttons.nth(i)
                try:
                    if (
                        (b.inner_text() or "").strip() == "Post"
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

        own = (own_username or "").strip().lstrip("@")
        if not own:
            try:
                from liker import get_own_username

                own = get_own_username(page)
            except Exception:
                own = ""
        if own and has_own_comment(page, own):
            return True, "sudah dikomen"

        reply_btn = page.locator(_REPLY_VISIBLE)
        if reply_btn.count() == 0:
            return False, "butang Reply tidak dijumpai"
        if dry_run:
            return True, "dry-run (belum dihantar)"

        reply_btn.first.click(timeout=6000)
        page.wait_for_timeout(1500)
        try:
            page.wait_for_selector(_DIALOG_TEXTBOX, state="visible", timeout=6000)
        except Exception:
            return False, "kotak komen tidak muncul"

        _type_comment(page, text)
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
