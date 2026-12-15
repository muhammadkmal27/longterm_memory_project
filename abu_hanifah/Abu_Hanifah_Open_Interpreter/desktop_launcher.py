"""Launch Windows desktop applications recorded in skills (non-blocking)."""

from __future__ import annotations

import os
import re
import subprocess
import sys

_APP_SUFFIX_RE = re.compile(r"\.(exe|lnk|msc|bat|cmd)$", re.IGNORECASE)


def is_appsfolder_target(target: str) -> bool:
    return target.lower().startswith("shell:appsfolder\\")


def launch_desktop_app(target: str) -> tuple[bool, str]:
    """Start a desktop application given an .exe/.lnk path or shell:AppsFolder id.

    Returns (ok, message). Never raises: the voice loop must stay alive.
    """
    target = (target or "").strip().strip('"').strip("'")
    if not target:
        return False, "Laluan aplikasi kosong."

    if is_appsfolder_target(target):
        try:
            subprocess.Popen(["explorer.exe", target], stdin=subprocess.DEVNULL)
        except OSError as exc:
            return False, f"Gagal membuka aplikasi itu: {exc}"
        return True, f"Baik Tuan, saya dah buka aplikasi ({target.split('!')[-1]}) di skrin."

    if not os.path.isfile(target):
        return False, (
            f"Laluan aplikasi tidak dijumpai: {target}. "
            "Mungkin versi aplikasi sudah bertukar — kemas kini fail skill."
        )

    # os.startfile handles MSIX/Store apps cleanly without a console window.
    if sys.platform == "win32" and hasattr(os, "startfile"):
        try:
            os.startfile(target)  # type: ignore[attr-defined]
            return True, f"Baik Tuan, saya dah buka {os.path.basename(target)} di skrin."
        except OSError:
            pass

    try:
        creation_flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
        subprocess.Popen(
            [target],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creation_flags,
        )
    except OSError as exc:
        return False, f"Gagal membuka {os.path.basename(target)}: {exc}"

    return True, f"Baik Tuan, saya dah buka {os.path.basename(target)} di skrin."
