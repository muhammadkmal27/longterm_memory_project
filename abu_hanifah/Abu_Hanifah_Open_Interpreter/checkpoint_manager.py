"""Safe workspace file checkpointing & rollback before heavy edits (Hermes /rollback style)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import shutil

MYT = timezone(timedelta(hours=8))
_TRACKED_EXTS = frozenset({".py", ".js", ".html", ".md", ".json", ".bat", ".ps1"})
_SKIP_DIRS = frozenset({"venv", ".venv", "__pycache__", "browser_profile", "threads_profile", "node_modules", ".checkpoints", ".git"})
_MAX_FILE_BYTES = 1_000_000
_MAX_SNAPSHOTS = 10


def _checkpoint_root(base_dir: Path) -> Path:
    return Path(base_dir) / ".checkpoints"


def _slugify(label: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", (label or "task").lower()).strip("-")
    return (cleaned[:36] or "task")


def create_checkpoint(workspace_root: Path, checkpoint_base: Path, label: str = "heavy-task") -> Path | None:
    """Snapshot editable source files (never .env/profiles/secrets) before heavy edits."""
    ws = Path(workspace_root).resolve()
    cp_root = _checkpoint_root(checkpoint_base).resolve()
    stamp = datetime.now(MYT).strftime("%Y%m%d_%H%M%S")
    snap_dir = cp_root / f"{stamp}_{_slugify(label)}"
    snap_dir.mkdir(parents=True, exist_ok=True)
    copied = 0
    for root, dirs, files in os_walk_filtered(ws):
        for fname in files:
            if fname.startswith(".env") or fname == "memory_store.json":
                continue
            src = root / fname
            if src.suffix.lower() not in _TRACKED_EXTS:
                continue
            try:
                if src.stat().st_size > _MAX_FILE_BYTES:
                    continue
                rel = src.relative_to(ws)
                dst = snap_dir / "files" / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                copied += 1
            except OSError:
                continue
    meta = {"timestamp": datetime.now(MYT).isoformat(timespec="seconds"), "label": label[:120], "files": copied}
    (snap_dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    _prune_old_checkpoints(cp_root)
    return snap_dir


def os_walk_filtered(root: Path):
    """Yield (Path, dirs, files) while pruning virtualenv, profile, and cache folders."""
    import os

    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in _SKIP_DIRS and not d.startswith(".git")]
        yield Path(dirpath), dirs, files


def _prune_old_checkpoints(cp_root: Path) -> None:
    snaps = sorted([p for p in cp_root.iterdir() if p.is_dir()], key=lambda p: p.name)
    while len(snaps) > _MAX_SNAPSHOTS:
        oldest = snaps.pop(0)
        shutil.rmtree(oldest, ignore_errors=True)


def list_checkpoints(checkpoint_base: Path) -> list[Path]:
    """Return checkpoint directories ordered newest first."""
    cp_root = _checkpoint_root(checkpoint_base)
    if not cp_root.is_dir():
        return []
    return sorted([p for p in cp_root.iterdir() if p.is_dir() and (p / "meta.json").is_file()], key=lambda p: p.name, reverse=True)


def rollback_last_checkpoint(workspace_root: Path, checkpoint_base: Path) -> tuple[bool, str]:
    """Restore workspace files cleanly from the latest checkpoint snapshot."""
    ws = Path(workspace_root).resolve()
    snaps = list_checkpoints(checkpoint_base)
    if not snaps:
        return False, "Tiada checkpoint simpanan ditemui untuk dipulihkan, Tuan."
    latest = snaps[0]
    files_dir = latest / "files"
    if not files_dir.is_dir():
        return False, f"Checkpoint '{latest.name}' tiada fail untuk dipulihkan."
    restored = 0
    for src in files_dir.rglob("*"):
        if not src.is_file():
            continue
        rel = src.relative_to(files_dir)
        dst = (ws / rel).resolve()
        if not str(dst).startswith(str(ws)) or dst.name.startswith(".env"):
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        restored += 1
    return True, f"Berjaya pulihkan {restored} fail daripada checkpoint '{latest.name}', Tuan."
