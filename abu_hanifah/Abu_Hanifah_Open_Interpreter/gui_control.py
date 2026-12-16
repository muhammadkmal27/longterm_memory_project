"""Kawalan GUI terhad untuk Abu Hanifah Open Interpreter.

Modul ini hanya membenarkan tindakan navigasi yang tersenarai. Tiada klik
tetikus bebas, taip teks, atau gabungan kekunci dengan modifier. Semua arahan
ditafsir secara deterministik supaya tidak perlu memanggil model untuk tugasan
rutin seperti scroll dan menukar slaid.
"""

from __future__ import annotations

from dataclasses import dataclass
import re


SCROLL_NOTCHES = 6


@dataclass(frozen=True)
class GuiAction:
    """Satu tindakan GUI yang telah lulus senarai putih."""

    name: str
    key: str | None = None


class GuiControlUnavailable(RuntimeError):
    """Pustaka kawalan GUI belum dipasang atau gagal dimuatkan."""


# Hanya kekunci navigasi/pembentangan. Tiada huruf, nombor, delete, backspace,
# atau modifier seperti Alt/Ctrl/Win.
KEY_ALIASES: dict[str, str] = {
    "right": "right",
    "kanan": "right",
    "arrow right": "right",
    "right arrow": "right",
    "left": "left",
    "kiri": "left",
    "arrow left": "left",
    "left arrow": "left",
    "up": "up",
    "atas": "up",
    "naik": "up",
    "arrow up": "up",
    "up arrow": "up",
    "down": "down",
    "bawah": "down",
    "turun": "down",
    "arrow down": "down",
    "down arrow": "down",
    "space": "space",
    "spacebar": "space",
    "space bar": "space",
    "bar ruang": "space",
    "ruang": "space",
    "enter": "enter",
    "return": "enter",
    "esc": "esc",
    "escape": "esc",
    "tab": "tab",
    "pagedown": "pagedown",
    "page down": "pagedown",
    "pgdn": "pagedown",
    "page bawah": "pagedown",
    "pageup": "pageup",
    "page up": "pageup",
    "pgup": "pageup",
    "page atas": "pageup",
    "home": "home",
    "end": "end",
}
ALLOWED_KEYS = tuple(sorted(set(KEY_ALIASES.values())))
ALLOWED_ACTIONS = ("scroll_atas", "scroll_bawah", "next_slide", "previous_slide", "press_key")

_KEY_LABELS = {
    "right": "kanan",
    "left": "kiri",
    "up": "atas",
    "down": "bawah",
    "space": "space",
    "enter": "enter",
    "esc": "esc",
    "tab": "tab",
    "pagedown": "page down",
    "pageup": "page up",
    "home": "home",
    "end": "end",
}

_PUNCT_RE = re.compile(r"[^a-z0-9\s]+")
_LEADING_FILLER_RE = re.compile(
    r"^(?:(?:abu\s+hanifah|tolong|sila|mohon|cuba|boleh(?:\s+tak)?|bolehkah|bantu(?:\s+saya)?|"
    r"saya\s+(?:nak|mahu)|aku\s+(?:nak|mahu)|nak|mahu|tuan|please|cepat|sekarang|terus|"
    r"teruskan|ya|ok|baik)\b\s*)+"
)
_TRAILING_FILLER_RE = re.compile(
    r"(?:\s+(?:sikit|sedikit|sikit\s+je|sikit\s+sahaja|sedikit\s+sahaja|sekali|sekejap|"
    r"sekarang|now|please|la|lah|ya|ok|tuan|saya|bagi\s+saya|untuk\s+saya|silahkan|sila))+\s*$"
)
_SAFE_REFUSAL_RE = re.compile(
    r"\b(?:jangan|tak\s+usah|tidak\s+usah|tak\s+payah|tidak\s+payah|usahlah)\b"
)
_SCROLL_UP_RE = re.compile(
    r"(?:scroll|skrol|tatal)(?:\s+(?:ke|untuk))?\s+(?:atas|naik|up)"
    r"|(?:scroll|skrol|tatal)\s+(?:up|naik)"
)
_SCROLL_DOWN_RE = re.compile(
    r"(?:scroll|skrol|tatal)(?:\s+(?:ke|untuk))?\s+(?:bawah|turun|down)"
    r"|(?:scroll|skrol|tatal)\s+(?:down|turun)"
)
_SLIDE = r"(?:slaid|slide|slid)"
_NEXT = r"(?:seterusnya|berikutnya|next|selepas\s+ini)"
_PREV = r"(?:sebelumnya|sebelum|previous|prev|undur|kembali)"
_NEXT_SLIDE_RE = re.compile(
    rf"(?:(?:pergi\s+ke|tukar(?:\s+ke)?|ke|tunjuk(?:kan)?|majukan|jalankan|mulakan|set|"
    rf"bawa\s+ke|skip(?:\s+ke)?)\s+)?{_SLIDE}\s+{_NEXT}"
    rf"|(?:next|seterusnya)\s+{_SLIDE}"
    rf"|(?:majukan|tunjuk(?:kan)?|jalankan)\s+{_SLIDE}"
)
_PREV_SLIDE_RE = re.compile(
    rf"(?:(?:pergi\s+ke|tukar(?:\s+ke)?|ke|tunjuk(?:kan)?|undurkan|jalankan|set|"
    rf"bawa\s+ke|kembali\s+ke)\s+)?{_SLIDE}\s+{_PREV}"
    rf"|(?:(?:previous|prev|sebelumnya|kembali)\s+){_SLIDE}"
    rf"|(?:undurkan|kembalikan)\s+{_SLIDE}"
)
_PRESS_KEY_RE = re.compile(
    r"(?:tekan|picit|press)(?:\s+key)?\s+"
    r"(?:(?:kekunci|butang|key|anak\s+panah|arrow|arrows)\s+)*(.+)$"
)


def _normalize(text: str) -> str:
    """Lowercase, buang tanda baca dan kemaskan ruang."""
    return " ".join(_PUNCT_RE.sub(" ", (text or "").lower()).split())


def _strip_conversational_filler(normalized: str) -> str:
    text = normalized
    while True:
        new = _LEADING_FILLER_RE.sub("", text, count=1).strip()
        if new == text:
            break
        text = new
    return _TRAILING_FILLER_RE.sub("", text).strip()


def parse_gui_command(text: str) -> GuiAction | None:
    """Tukar ayat arahan GUI yang mudah kepada GuiAction, atau None.

    Hanya ayat imperatif pendek yang sepadan sepenuhnya akan diterima. Ayat
    pertanyaan, penafian, atau arahan lain tidak akan mencetuskan input.
    """
    normalized = _normalize(text)
    if not normalized:
        return None
    command = _strip_conversational_filler(normalized)
    if not command or _SAFE_REFUSAL_RE.search(command):
        return None
    if command in {"scroll atas", "scroll ke atas", "skrol atas", "skrol ke atas"}:
        return GuiAction("scroll_atas")
    if command in {"scroll bawah", "scroll ke bawah", "skrol bawah", "skrol ke bawah"}:
        return GuiAction("scroll_bawah")
    if _SCROLL_UP_RE.fullmatch(command):
        return GuiAction("scroll_atas")
    if _SCROLL_DOWN_RE.fullmatch(command):
        return GuiAction("scroll_bawah")
    if _NEXT_SLIDE_RE.fullmatch(command):
        return GuiAction("next_slide")
    if _PREV_SLIDE_RE.fullmatch(command):
        return GuiAction("previous_slide")
    pressed = _PRESS_KEY_RE.fullmatch(command)
    if pressed:
        canonical = KEY_ALIASES.get(" ".join(pressed.group(1).split()))
        if canonical is not None:
            return GuiAction("press_key", canonical)
    return None


def describe_allowed_actions() -> str:
    """Senarai pendek tindakan yang dibenarkan untuk mesej bantuan."""
    return (
        "scroll atas, scroll bawah, slaid seterusnya, slaid sebelumnya, "
        "atau tekan kekunci navigasi (kanan, kiri, atas, bawah, space, enter, "
        "esc, tab, page up, page down, home, end)"
    )


def _load_pyautogui():
    """Muatkan pyautogui secara malas dengan tetapan keselamatan."""
    try:
        import pyautogui  # type: ignore[import-not-found]
    except Exception as exc:  # noqa: BLE001 - pesan mesra untuk pengguna
        raise GuiControlUnavailable(
            "pyautogui belum dipasang dalam venv Abu Hanifah"
        ) from exc
    # Gerakkan tetikus ke penjuru = hentikan segera tindakan seterusnya.
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.08
    return pyautogui


def execute_gui_action(action: GuiAction, backend=None) -> None:
    """Laksanakan tindakan tersenarai. ``backend`` membolehkan suntikan ujian."""
    if not isinstance(action, GuiAction):
        raise TypeError("action mesti GuiAction")
    if action.name not in ALLOWED_ACTIONS:
        raise ValueError(f"Tindakan GUI tidak dibenarkan: {action.name}")
    if action.name == "press_key" and action.key not in ALLOWED_KEYS:
        raise ValueError(f"Kekunci tidak dibenarkan: {action.key}")
    if action.name != "press_key" and action.key is not None:
        raise ValueError("Tindakan ini tidak menerima kekunci")

    driver = backend if backend is not None else _load_pyautogui()
    if action.name == "scroll_atas":
        driver.scroll(SCROLL_NOTCHES)
    elif action.name == "scroll_bawah":
        driver.scroll(-SCROLL_NOTCHES)
    elif action.name == "next_slide":
        driver.press("right")
    elif action.name == "previous_slide":
        driver.press("left")
    elif action.name == "press_key":
        driver.press(action.key)


def spoken_result(action: GuiAction) -> str:
    """Jawapan ringkas Bahasa Melayu untuk TTS."""
    if action.name == "scroll_atas":
        return "Baik Tuan, saya scroll ke atas."
    if action.name == "scroll_bawah":
        return "Baik Tuan, saya scroll ke bawah."
    if action.name == "next_slide":
        return "Baik Tuan, slaid seterusnya."
    if action.name == "previous_slide":
        return "Baik Tuan, slaid sebelumnya."
    label = _KEY_LABELS.get(action.key or "", action.key or "")
    return f"Baik Tuan, kekunci {label} ditekan."


def handle_gui_command(text: str, backend=None) -> str | None:
    """Tafsir dan laksanakan arahan GUI; pulangkan None jika bukan arahan GUI."""
    action = parse_gui_command(text)
    if action is None:
        return None
    try:
        execute_gui_action(action, backend=backend)
    except GuiControlUnavailable as exc:
        return f"Maaf Tuan, kawalan GUI belum tersedia: {exc}. Pasang pyautogui dalam venv dahulu."
    except Exception as exc:  # noqa: BLE001 - jangan rosakkan gelung suara
        return f"Maaf Tuan, kawalan GUI tidak berjaya: {type(exc).__name__}."
    return spoken_result(action)
