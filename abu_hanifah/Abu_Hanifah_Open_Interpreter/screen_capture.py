"""On-demand screen snapshot for Classic & DeepSeek vision modes (Windows).

Captures only the monitor under the mouse cursor so 2-monitor setups stay sharp
instead of producing an ultra-wide stitched image.
"""

from __future__ import annotations

import base64
import ctypes
import io
import sys
import time
from pathlib import Path
from typing import Any

try:  # Windows-only; keeps import safe on other platforms
    from ctypes import wintypes as _wintypes
except Exception:  # pragma: no cover
    _wintypes = None

IS_WINDOWS = sys.platform == "win32"
KEEP_SNAPSHOTS = 20


class ScreenCaptureError(RuntimeError):
    """Raised when a snapshot cannot be taken."""


def _user32():
    return ctypes.windll.user32


def set_dpi_aware() -> None:
    """Match pixel coordinates to physical pixels on scaled displays."""
    if not IS_WINDOWS:
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            _user32().SetProcessDPIAware()
        except Exception:
            pass


def list_monitors() -> list[tuple[int, int, int, int]]:
    """Return (left, top, right, bottom) for every monitor on the desktop."""
    if not IS_WINDOWS:
        return []
    set_dpi_aware()
    monitors: list[tuple[int, int, int, int]] = []

    class RECT(ctypes.Structure):
        _fields_ = [
            ("left", ctypes.c_long),
            ("top", ctypes.c_long),
            ("right", ctypes.c_long),
            ("bottom", ctypes.c_long),
        ]

    proc_type = ctypes.WINFUNCTYPE(
        ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(RECT), ctypes.c_void_p
    )

    def _callback(hmonitor, hdc, lprc, data):
        rect = lprc.contents
        monitors.append((rect.left, rect.top, rect.right, rect.bottom))
        return 1

    try:
        _user32().EnumDisplayMonitors(0, 0, proc_type(_callback), 0)
    except Exception:
        return []
    return monitors


def cursor_position() -> tuple[int, int]:
    """Return the current mouse position in physical pixels."""
    if not IS_WINDOWS or _wintypes is None:
        return (0, 0)
    set_dpi_aware()
    point = _wintypes.POINT()
    try:
        _user32().GetCursorPos(ctypes.byref(point))
    except Exception:
        return (0, 0)
    return point.x, point.y


def active_monitor(
    cursor: tuple[int, int] | None = None, monitors: list[tuple[int, int, int, int]] | None = None
) -> tuple[int, int, int, int] | None:
    """Return the monitor rectangle containing the cursor (primary as fallback)."""
    boxes = monitors if monitors is not None else list_monitors()
    if not boxes:
        return None
    x, y = cursor if cursor is not None else cursor_position()
    for box in boxes:
        if box[0] <= x < box[2] and box[1] <= y < box[3]:
            return box
    return boxes[0]


def _resize(img, max_width: int):
    if not max_width or img.width <= max_width:
        return img
    from PIL import Image

    ratio = max_width / float(img.width)
    resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS")
    return img.resize((max(1, int(img.width * ratio)), max(1, int(img.height * ratio))), resample)


def capture_active_screen(max_width: int = 1400) -> tuple[Any, dict]:
    """Grab the monitor under the cursor. Returns (PIL.Image, metadata)."""
    try:
        from PIL import ImageGrab
    except ImportError as exc:  # pragma: no cover - Pillow is a declared dependency
        raise ScreenCaptureError(f"Pillow tidak tersedia: {exc}") from exc

    box = active_monitor()
    try:
        img = ImageGrab.grab(bbox=box) if box else ImageGrab.grab()
    except Exception as exc:
        raise ScreenCaptureError(str(exc)) from exc
    if img.mode != "RGB":
        img = img.convert("RGB")

    original = img.size
    img = _resize(img, max_width)
    meta = {"monitor": box, "original": original, "sent": img.size}
    return img, meta


def encode_image(img, fmt: str = "WEBP", quality: int = 80) -> tuple[str, bytes, str]:
    """Encode for the vision API. Returns (base64, raw bytes, mime type).

    WEBP keeps screenshots sharp while shrinking the payload ~8x vs PNG,
    which cuts upload + model latency significantly.
    """
    buffer = io.BytesIO()
    fmt_used = fmt.upper()
    try:
        if fmt_used == "WEBP":
            img.save(buffer, format="WEBP", quality=quality, method=4)
            mime = "image/webp"
        else:
            img.save(buffer, format="JPEG", quality=quality, optimize=True)
            mime = "image/jpeg"
    except (OSError, ValueError):
        buffer = io.BytesIO()
        img.save(buffer, format="PNG", optimize=True)
        fmt_used, mime = "PNG", "image/png"
    raw = buffer.getvalue()
    return base64.b64encode(raw).decode("ascii"), raw, mime


def to_png_base64(img) -> tuple[str, bytes]:
    """Encode a PIL image as (base64 string, raw PNG bytes). Telegram-friendly."""
    buffer = io.BytesIO()
    img.save(buffer, format="PNG", optimize=True)
    raw = buffer.getvalue()
    return base64.b64encode(raw).decode("ascii"), raw


def save_snapshot(raw: bytes, out_dir: Path, keep: int = KEEP_SNAPSHOTS) -> Path:
    """Persist a snapshot (last N only) so Telegram can send the photo."""
    directory = Path(out_dir)
    directory.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S") + f"_{int(time.time() * 1000) % 1000:03d}"
    path = directory / f"snapshot_{stamp}.png"
    path.write_bytes(raw)

    try:
        files = sorted(directory.glob("snapshot_*.png"), key=lambda p: p.stat().st_mtime_ns)
        while len(files) > keep:
            files.pop(0).unlink(missing_ok=True)
    except OSError:
        pass
    return path
