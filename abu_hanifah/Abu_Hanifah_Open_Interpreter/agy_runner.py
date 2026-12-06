"""Subprocess runner for official Google Antigravity CLI (agy -p & usage) using user OAuth quota."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from persistent_memory import sanitize_memory_text

_CONV_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,80}$")
_MODEL_NAME_RE = re.compile(r"^[A-Za-z0-9._:/-]{2,80}$")
_VALID_MODES = frozenset({"accept-edits", "plan"})
_AUTH_HINTS = ("authentication required", "not authenticated", "login required", "oauth", "sign in")
DEFAULT_AGY_MODEL = "gemini-4-hydrogen-medium"


def find_agy_executable() -> str | None:
    """Locate official agy CLI binary in PATH or standard Windows install directories."""
    on_path = shutil.which("agy")
    if on_path:
        return on_path
    candidates: list[Path] = []
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app:
        candidates.append(Path(local_app) / "agy" / "bin" / "agy.exe")
    user_prof = os.environ.get("USERPROFILE", "").strip()
    if user_prof:
        candidates.append(Path(user_prof) / ".gemini" / "bin" / "agy.exe")
        candidates.append(Path(user_prof) / "AppData" / "Local" / "agy" / "bin" / "agy.exe")
    for path in candidates:
        if path.is_file():
            return str(path)
    return None


def get_agy_usage_summary(timeout_seconds: int = 12) -> tuple[bool, str]:
    """Query `agy usage` directly in <1s for Antigravity weekly and 5-hour quota limits."""
    agy_exe = find_agy_executable()
    if not agy_exe:
        return False, "Antigravity CLI (agy) belum dijumpai pada sistem, Tuan."
    try:
        proc = subprocess.run(
            [agy_exe, "usage"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        return False, f"Gagal menyemak kuota Antigravity: {exc}"
    raw = sanitize_memory_text((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    lines = [" ".join(ln.split()) for ln in raw.splitlines() if ln.strip()]
    if proc.returncode != 0 or not lines:
        low = raw.lower()
        if any(h in low for h in _AUTH_HINTS):
            return False, "Akaun Antigravity CLI perlu log masuk sekali dahulu ('agy')."
        return False, f"Tidak dapat baca kuota Antigravity ({lines[-1] if lines else proc.returncode})."
    return True, "Baki kuota Antigravity Tuan sekarang: " + " | ".join(lines[:4])


def parse_agy_json_output(raw_stdout: str) -> tuple[bool, str, str]:
    """Parse structured JSON output returned by `agy -p --output-format json`."""
    text = (raw_stdout or "").strip()
    if not text:
        return False, "", "EMPTY_OUTPUT"
    last_json = ""
    for line in reversed(text.splitlines()):
        s = line.strip()
        if s.startswith("{") and s.endswith("}"):
            last_json = s
            break
    candidate = last_json or text
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError:
        return True, sanitize_memory_text(text)[:2000], "TEXT_FALLBACK"
    if not isinstance(payload, dict):
        return True, sanitize_memory_text(text)[:2000], "TEXT_FALLBACK"

    status = str(payload.get("status", "")).upper()
    reply = sanitize_memory_text(str(payload.get("response") or payload.get("result") or payload.get("error") or "")).strip()
    conv_id = str(payload.get("conversation_id") or "").strip()
    denied = payload.get("denied_actions") or []
    if denied and not reply:
        names = ", ".join(str(d.get("display_name") or d.get("action") or "tool") for d in denied if isinstance(d, dict))
        return False, f"Antigravity CLI disekat kebenaran alat ({names or 'permission'}). Cuba semula.", "AGY_PERMISSION_DENIED"

    if status == "SUCCESS" and reply:
        return True, reply, conv_id or "AGY_OK"
    lower_err = reply.lower()
    if any(h in lower_err for h in _AUTH_HINTS):
        return False, "Akaun Antigravity CLI perlu log masuk sekali dahulu. Jalankan 'agy' di terminal.", "AGY_AUTH_REQUIRED"
    if not reply and status == "SUCCESS":
        return False, "Antigravity CLI tidak menghasilkan sebarang jawapan akhir.", "AGY_EMPTY_RESPONSE"
    return False, reply or f"Ralat Antigravity CLI ({status or 'UNKNOWN'}).", status or "AGY_ERROR"


def run_agy_cli(
    prompt: str,
    workspace_root: Path,
    model: str = "",
    mode: str = "accept-edits",
    timeout_seconds: int = 180,
    conversation_id: str | None = None,
    extra_dirs: list[Path] | None = None,
    skip_permissions: bool = True,
) -> tuple[bool, str, str]:
    """Execute a heavy agentic task non-interactively via `agy -p` using logged-in Antigravity quota."""
    agy_exe = find_agy_executable()
    if not agy_exe:
        return False, "Antigravity CLI (agy) belum dijumpai pada sistem.", "AGY_NOT_FOUND"
    safe_prompt = (prompt or "").strip()[:8000]
    if not safe_prompt:
        return False, "Arahan untuk Antigravity CLI kosong, Tuan.", "EMPTY_PROMPT"
    bounded_timeout = max(30, min(600, int(timeout_seconds)))
    chosen_model = model.strip() if (model and _MODEL_NAME_RE.fullmatch(model.strip())) else DEFAULT_AGY_MODEL
    cmd: list[str] = [
        agy_exe,
        "-p",
        safe_prompt,
        "--output-format",
        "json",
        "--model",
        chosen_model,
        "--print-timeout",
        f"{max(20, bounded_timeout - 10)}s",
    ]
    if skip_permissions:
        cmd.append("--dangerously-skip-permissions")
    elif mode in _VALID_MODES:
        cmd.extend(["--mode", mode])
    if conversation_id and _CONV_ID_RE.fullmatch(conversation_id.strip()):
        cmd.extend(["--conversation", conversation_id.strip()])
    seen_dirs: set[str] = set()
    for d in [workspace_root, *(extra_dirs or [])]:
        if d and Path(d).exists():
            resolved = str(Path(d).resolve())
            if resolved not in seen_dirs:
                seen_dirs.add(resolved)
                cmd.extend(["--add-dir", resolved])
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(workspace_root),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=bounded_timeout,
        )
    except subprocess.TimeoutExpired:
        return False, f"Antigravity CLI melebihi had masa {bounded_timeout} saat, Tuan.", "AGY_TIMEOUT"
    except OSError as exc:
        return False, f"Gagal menjalankan Antigravity CLI: {exc}", "AGY_OS_ERROR"

    combined_err = (proc.stderr or "").strip()
    if proc.returncode != 0 and not (proc.stdout or "").strip():
        low_err = combined_err.lower()
        if any(h in low_err for h in _AUTH_HINTS):
            return False, "Sesi log masuk Antigravity CLI tiada atau tamat. Sila jalankan 'agy' sekali untuk login.", "AGY_AUTH_REQUIRED"
        return False, sanitize_memory_text(combined_err)[:600] or f"Antigravity CLI gagal (kod {proc.returncode}).", f"AGY_EXIT:{proc.returncode}"

    ok, parsed_msg, detail = parse_agy_json_output(proc.stdout or "")
    if not ok and detail == "EMPTY_OUTPUT" and combined_err:
        return False, sanitize_memory_text(combined_err)[:600], f"AGY_EXIT:{proc.returncode}"
    return ok, parsed_msg, detail
