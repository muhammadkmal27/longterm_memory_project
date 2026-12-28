"""Integrasi Open Interpreter baharu (Rust/Codex CLI) untuk otak suara Abu Hanifah.

Versi baharu dipasang melalui `irm https://www.openinterpreter.com/install.ps1 | iex`
dan memberi arahan `interpreter exec`. Modul ini memanggilnya secara tidak interaktif
(DeepSeek + harness deepseek-tui) dan memulangkan jawapan akhir.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import tempfile

CLI_DEFAULT_TIMEOUT = 240
CLI_HARNESS = "deepseek-tui"
# Semua output CLI (termasuk cua-driver: screenshot, state, script) mesti kekal
# dalam folder Abu_Hanifah_Open_Interpreter — bukan workspace root / folder projek lain.
APP_DIR = Path(__file__).resolve().parent
CUA_OUTPUT_DIR = APP_DIR / "cua"
_CLI_CACHE: dict[str, str | None] = {}


def _candidate_cli_paths() -> list[str]:
    cands: list[str] = []
    env_cli = os.environ.get("OPEN_INTERPRETER_CLI", "").strip()
    if env_cli:
        cands.append(env_cli)
    local = os.environ.get("LOCALAPPDATA", "")
    if local:
        cands.append(os.path.join(local, "Programs", "Open Interpreter", "bin", "interpreter.exe"))
        cands.append(os.path.join(local, "Programs", "Open Interpreter", "bin", "i.exe"))
    home = os.path.expanduser("~")
    cands.append(
        os.path.join(
            home, ".openinterpreter", "packages", "standalone", "current", "bin", "interpreter.exe"
        )
    )
    which = shutil.which("interpreter")
    if which:
        cands.append(which)
    return cands


def _looks_like_legacy_python_shim(path: str) -> bool:
    low = path.lower().replace("/", "\\")
    return "\\venv\\" in low or "\\.venv\\" in low or "site-packages" in low


def _is_new_cli(path: str) -> bool:
    """True bila `interpreter --version` memulangkan format CLI baharu ("interpreter x.y.z")."""
    try:
        proc = subprocess.run(
            [path, "--version"], capture_output=True, text=True, timeout=15
        )
    except (OSError, subprocess.SubprocessError):
        return False
    out = (proc.stdout or "").strip().lower()
    return out.startswith("interpreter ") and "open interpreter" not in out


def find_interpreter_cli(use_cache: bool = True) -> str | None:
    """Cari laluan CLI Open Interpreter baharu (Rust). Pulangkan None jika tiada.

    Shim pip legasi (`venv\\Scripts\\interpreter.exe`) dikecualikan kerana ia
    menjalankan pakej Python lama, bukan CLI baharu.
    """
    if use_cache and "cli" in _CLI_CACHE:
        return _CLI_CACHE["cli"]
    found: str | None = None
    seen: set[str] = set()
    for cand in _candidate_cli_paths():
        if not cand:
            continue
        path = os.path.abspath(cand)
        if path in seen or _looks_like_legacy_python_shim(path):
            continue
        seen.add(path)
        if os.path.isfile(path) and _is_new_cli(path):
            found = path
            break
    _CLI_CACHE["cli"] = found
    return found


def normalize_cli_model(model: str) -> str:
    """Tukar DEEPSEEK_MODEL (cth 'deepseek/deepseek-flash') kepada ID CLI DeepSeek."""
    raw = (model or "").strip().lower()
    tail = raw.split("/")[-1] if raw else ""
    if "pro" in tail:
        return "deepseek-v4-pro"
    if "flash" in tail or not tail:
        return "deepseek-flash"
    return tail


def build_cli_command(
    cli: str,
    model: str,
    sandbox: str,
    out_file: str,
) -> list[str]:
    """Bina hujung arahan `interpreter exec` untuk DeepSeek + harness deepseek-tui."""
    return [
        cli,
        "exec",
        "--skip-git-repo-check",
        "--chat-completions",
        "--sandbox",
        sandbox,
        "-c",
        f'harness="{CLI_HARNESS}"',
        "-c",
        'model_provider="deepseek"',
        "-c",
        f'model="{model}"',
        "-c",
        'approval_policy="never"',
        "-o",
        out_file,
        "-",
    ]


def _read_last_message(out_file: str) -> str:
    try:
        text = Path(out_file).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""
    return text


def _stdout_fallback(stdout: str) -> str:
    lines = [ln.strip() for ln in (stdout or "").splitlines() if ln.strip()]
    if not lines:
        return ""
    # Baris terakhir selalunya jawapan akhir; buang baris statistik CLI.
    noise = ("tokens used", "tokens:", "session id", "user", "interpreter")
    for ln in reversed(lines):
        low = ln.lower()
        if low in noise or low.startswith("session id:") or low.startswith("tokens used"):
            continue
        return ln
    return lines[-1]


def run_cli_task(
    prompt: str,
    settings,
    timeout: int | None = None,
) -> tuple[bool, str]:
    """Jalankan satu tugasan melalui `interpreter exec`. Pulangkan (ok, teks)."""
    api_key = (getattr(settings, "deepseek_api_key", "") or "").strip()
    if not api_key:
        return False, "Kunci DeepSeek belum diisi dalam .env"

    cli = find_interpreter_cli()
    if not cli:
        return False, "CLI Open Interpreter baharu tidak dijumpai."

    model = normalize_cli_model(getattr(settings, "deepseek_model", "deepseek-flash"))
    sandbox = str(getattr(settings, "interpreter_cli_sandbox", "danger-full-access") or "danger-full-access")
    if timeout is None:
        timeout = int(getattr(settings, "interpreter_cli_timeout", CLI_DEFAULT_TIMEOUT) or CLI_DEFAULT_TIMEOUT)

    env = os.environ.copy()
    env["DEEPSEEK_API_KEY"] = api_key
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env["ABU_HANIFAH_CUA_DIR"] = str(CUA_OUTPUT_DIR)

    # Jalankan CLI di dalam folder Abu_Hanifah_Open_Interpreter (bukan workspace root)
    # supaya sebarang fail relatif cua (script/screenshot/dump) kekal di dalam folder ini.
    try:
        CUA_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    workdir = str(APP_DIR)

    out_file = ""
    try:
        with tempfile.NamedTemporaryFile(
            prefix="abu_oi_", suffix=".txt", delete=False, mode="w", encoding="utf-8"
        ) as tmp:
            out_file = tmp.name
        cmd = build_cli_command(cli, model, sandbox, out_file)
        try:
            proc = subprocess.run(
                cmd,
                input=prompt,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                cwd=workdir,
                env=env,
            )
        except subprocess.TimeoutExpired:
            return False, f"Open Interpreter CLI melebihi had masa {timeout} saat."
        except OSError as exc:
            return False, f"Gagal menjalankan CLI: {exc}"

        answer = _read_last_message(out_file)
        if not answer:
            answer = _stdout_fallback(proc.stdout)
        if proc.returncode == 0 and answer:
            return True, answer
        detail = (proc.stderr or "").strip().splitlines()[-3:]
        err = " | ".join(detail) if detail else f"kod keluar {proc.returncode}"
        return False, err or "CLI tidak memulangkan jawapan."
    finally:
        if out_file:
            try:
                os.unlink(out_file)
            except OSError:
                pass
