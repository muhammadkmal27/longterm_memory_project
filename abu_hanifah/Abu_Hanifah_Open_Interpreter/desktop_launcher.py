"""Launch Windows desktop applications recorded in skills (non-blocking)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time

_APP_SUFFIX_RE = re.compile(r"\.(exe|lnk|msc|bat|cmd)$", re.IGNORECASE)
_HIDDEN_WINDOW_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def is_appsfolder_target(target: str) -> bool:
    return target.lower().startswith("shell:appsfolder\\")


def _find_hidden_processes(key: str) -> list[int]:
    """Return PIDs of app processes (matched by `key`) that have no visible window.

    `key` is either an exe name ("WhatsApp.Root.exe") or a package family name
    taken from an AppsFolder id ("5319275A.WhatsAppDesktop_cv1g1gvanyjgm").

    Apps like WhatsApp Desktop often leave a headless "root" process alive in
    Task Manager. Launching again does nothing while it is stuck, so we detect
    it via MainWindowHandle == 0 and restart the app.
    """
    key = (key or "").strip().replace("'", "")
    if not key:
        return []
    if key.lower().endswith(".exe"):
        ps_name = key[:-4]
        script = (
            f"Get-Process -Name '{ps_name}' -ErrorAction SilentlyContinue "
            "| Select-Object Id,MainWindowHandle | ConvertTo-Json -Compress"
        )
    else:
        # Nama pakej "Nama_publisherHash" -> laluan WindowsApps guna
        # "Nama_versi_arch__publisherHash", jadi padan guna publisherHash.
        match = key.split("_")[-1] if "_" in key else key
        script = (
            "Get-Process -ErrorAction SilentlyContinue "
            f"| Where-Object {{ $_.Path -like '*{match}*' }} "
            "| Select-Object Id,MainWindowHandle | ConvertTo-Json -Compress"
        )
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=_HIDDEN_WINDOW_FLAGS,
        )
    except (OSError, subprocess.SubprocessError):
        return []

    raw = (out.stdout or "").strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except ValueError:
        return []
    if isinstance(data, dict):
        data = [data]

    hidden: list[int] = []
    for row in data:
        try:
            pid = int(row.get("Id"))
            handle = int(row.get("MainWindowHandle") or 0)
        except (TypeError, ValueError, AttributeError):
            continue
        if handle == 0:
            hidden.append(pid)
    return hidden


def _kill_pids(pids: list[int], wait_seconds: float = 4.0) -> None:
    for pid in pids:
        if sys.platform == "win32":
            try:
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(pid)],
                    capture_output=True,
                    timeout=8,
                    creationflags=_HIDDEN_WINDOW_FLAGS,
                )
            except (OSError, subprocess.SubprocessError):
                continue
        else:
            try:
                os.kill(pid, 9)
            except OSError:
                continue

    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        alive = [p for p in pids if _pid_alive(p)]
        if not alive:
            return
        time.sleep(0.2)


def _pid_alive(pid: int) -> bool:
    if sys.platform == "win32":
        try:
            out = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                capture_output=True,
                text=True,
                timeout=5,
                creationflags=_HIDDEN_WINDOW_FLAGS,
            )
        except (OSError, subprocess.SubprocessError):
            return False
        return str(pid) in (out.stdout or "")
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _process_key(target: str) -> str:
    if is_appsfolder_target(target):
        aumid = target.split("\\", 1)[-1]
        return aumid.split("!", 1)[0]
    return os.path.basename(target)


def restart_if_hidden(target: str) -> bool:
    """Kill a stuck background instance (no window) of the target app.

    Returns True when at least one hidden process was killed.
    """
    if sys.platform != "win32":
        return False
    key = _process_key(target)
    if not is_appsfolder_target(target) and not key.lower().endswith(".exe"):
        return False
    hidden_pids = _find_hidden_processes(key)
    if not hidden_pids:
        return False
    _kill_pids(hidden_pids)
    return True


def launch_desktop_app(target: str) -> tuple[bool, str]:
    """Start a desktop application given an .exe/.lnk path or shell:AppsFolder id.

    Returns (ok, message). Never raises: the voice loop must stay alive.
    """
    target = (target or "").strip().strip('"').strip("'")
    if not target:
        return False, "Laluan aplikasi kosong."

    if is_appsfolder_target(target):
        restarted = restart_if_hidden(target)
        try:
            subprocess.Popen(["explorer.exe", target], stdin=subprocess.DEVNULL)
        except OSError as exc:
            return False, f"Gagal membuka aplikasi itu: {exc}"
        if restarted:
            return (
                True,
                "Baik Tuan, proses aplikasi yang tersangkut dah ditutup, "
                "dan saya dah buka semula di skrin.",
            )
        return True, f"Baik Tuan, saya dah buka aplikasi ({target.split('!')[-1]}) di skrin."

    if not os.path.isfile(target):
        return False, (
            f"Laluan aplikasi tidak dijumpai: {target}. "
            "Mungkin versi aplikasi sudah bertukar — kemas kini fail skill."
        )

    # Buang proses latar yang tersangkut (tiada tetingkap) supaya aplikasi
    # benar-benar terbuka semula, bukan senyap di Task Manager.
    restarted = restart_if_hidden(target)

    # os.startfile handles MSIX/Store apps cleanly without a console window.
    if sys.platform == "win32" and hasattr(os, "startfile"):
        try:
            os.startfile(target)  # type: ignore[attr-defined]
            if restarted:
                return (
                    True,
                    f"Baik Tuan, proses {os.path.basename(target)} yang tersangkut dah ditutup, "
                    f"dan saya dah buka semula di skrin.",
                )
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
