"""Konfigurasi standalone Fasa 8 — AI-Assisted QA & Visual Audit.

Tool ini ialah feature utama Abu Hanifah (bukan sebahagian Abu Hanifah Live).
Ia membaca tetapan QA daripada:
  1. pemboleh ubah persekitaran Windows (QA_*, DEEPSEEK_API_KEY, ...)
  2. fail `.env` dalam folder ini (Abu_Hanifah_QA/.env) — lihat .env.example
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
WORKSPACE_ROOT = BASE_DIR.parent.parent


def _read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return values
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        if not key:
            continue
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        values[key] = val
    return values


def _parse_bool(value: str, default: bool = True) -> bool:
    if value is None or str(value).strip() == "":
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "ya", "on"}


def _parse_int(value: str, default: int, minimum: int | None = None, maximum: int | None = None) -> int:
    try:
        num = int(str(value).strip())
    except (TypeError, ValueError):
        num = default
    if minimum is not None:
        num = max(minimum, num)
    if maximum is not None:
        num = min(maximum, num)
    return num


@dataclass(frozen=True)
class QaSettings:
    """Tetapan runtime Fasa 8 (standalone, tiada kebergantungan pada modul lain)."""

    deepseek_api_key: str = ""
    deepseek_api_base: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-flash"
    vision_model: str = ""
    max_pages: int = 12
    base_url: str = ""
    compose_file: str = ""
    use_ai: bool = True
    keep_docker: bool = False
    wait_seconds: int = 180
    exclude_services: tuple[str, ...] = ()
    workspace_root: Path = WORKSPACE_ROOT
    env_file: str = ""


def load_qa_settings(env_path: Path | None = None) -> QaSettings:
    """Muat tetapan QA daripada OS env + `.env` dalam folder Abu_Hanifah_QA."""
    target = env_path or (BASE_DIR / ".env")
    file_values = _read_env_file(target)

    def get(key: str, default: str = "") -> str:
        os_val = os.environ.get(key)
        if os_val is not None and os_val.strip() != "":
            return os_val.strip()
        return (file_values.get(key, default) or "").strip()

    excluded_raw = get("QA_EXCLUDE_SERVICES", "")
    excluded = tuple(s.strip() for s in excluded_raw.split(",") if s.strip())
    return QaSettings(
        deepseek_api_key=get("DEEPSEEK_API_KEY", ""),
        deepseek_api_base=get("DEEPSEEK_API_BASE", "https://api.deepseek.com") or "https://api.deepseek.com",
        deepseek_model=get("DEEPSEEK_MODEL", "deepseek-flash") or "deepseek-flash",
        vision_model=get("QA_VISION_MODEL", "") or get("VISION_MODEL", ""),
        max_pages=_parse_int(get("QA_MAX_PAGES", "12"), 12, 0, 60),
        base_url=get("QA_BASE_URL", ""),
        compose_file=get("QA_COMPOSE_FILE", ""),
        use_ai=_parse_bool(get("QA_USE_AI", "true"), True),
        keep_docker=_parse_bool(get("QA_KEEP_DOCKER", "false"), False),
        wait_seconds=_parse_int(get("QA_WAIT_SECONDS", "180"), 180, 15, 900),
        exclude_services=excluded,
        workspace_root=WORKSPACE_ROOT,
        env_file=str(target) if target.is_file() else "",
    )


def resolve_vision_model(settings) -> str:
    """Nama model vision: QA_VISION_MODEL -> VISION_MODEL -> DEEPSEEK_MODEL."""
    override = (getattr(settings, "vision_model", "") or "").strip()
    if override:
        return override.split("/")[-1]
    raw = (getattr(settings, "deepseek_model", "") or "deepseek-flash").strip()
    return raw.split("/")[-1] or "deepseek-flash"
