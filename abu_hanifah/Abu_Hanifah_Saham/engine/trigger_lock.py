"""Persistent first-trigger lock manager for Abu Hanifah Saham BBMTF targets."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import re
from typing import Any

from config import BASE_DIR

TRIGGERED_LOCK_FILE = BASE_DIR / "triggered_targets.json"


def trigger_lock_key(code: str, level: str) -> str:
    """Build normalized composite key for a specific counter code and BBMTF level."""
    clean_lvl = str(level or "").split("[")[0].strip()
    return f"{str(code or '').strip()}_{clean_lvl}"


def load_triggered_locks(path: Path | None = None) -> dict[str, dict[str, Any]]:
    """Load persisted first-trigger locks from disk safely."""
    target = path or TRIGGERED_LOCK_FILE
    if not target.exists():
        return {}
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except Exception:
        return {}


def save_triggered_locks(locks: dict[str, dict[str, Any]], path: Path | None = None) -> Path:
    """Persist first-trigger lock dictionary cleanly to JSON."""
    target = path or TRIGGERED_LOCK_FILE
    target.write_text(json.dumps(locks, indent=2, ensure_ascii=False), encoding="utf-8")
    return target


def is_target_locked(locks: dict[str, Any] | None, code: str, level: str) -> bool:
    """Return True if this (code, level) has already emitted its first trigger."""
    if not locks:
        return False
    return trigger_lock_key(code, level) in locks


def mark_target_triggered(
    locks: dict[str, Any],
    code: str,
    symbol: str,
    level: str,
    price: float,
    status: str = "TRIGGERED",
    note: str = "",
    triggered_at: str | None = None,
    path: Path | None = TRIGGERED_LOCK_FILE,
    save: bool = True,
) -> dict[str, Any]:
    """Record first-ever trigger metadata for (code, level) and optionally save."""
    key = trigger_lock_key(code, level)
    existing = locks.get(key) or {}
    entry = {
        "code": str(code).strip(),
        "symbol": str(symbol).strip().upper(),
        "level": str(level).split("[")[0].strip(),
        "first_price": existing.get("first_price", round(float(price), 4)),
        "first_triggered_at": existing.get(
            "first_triggered_at",
            triggered_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
        "status": status,
        "note": note or existing.get("note", ""),
    }
    locks[key] = entry
    if save and path is not None:
        save_triggered_locks(locks, path)
    return entry


def read_watchlist_triggered_entries(watchlist_path: Path) -> list[tuple[str, str, str]]:
    """Extract (symbol, code, clean_level) entries already recorded in watchlist_harian.md alerts."""
    if not watchlist_path.exists():
        return []
    text = watchlist_path.read_text(encoding="utf-8")
    marker = "## 🔔 Rekod Isyarat Belian"
    if marker not in text:
        return []
    sec = text.split(marker, 1)[-1]
    entries: list[tuple[str, str, str]] = []
    for m in re.finditer(r"`([A-Z0-9&._-]+)`\s*\(`(\d{4})`\)\s*(?:cecah|—)\s*\*\*([^*]+)\*\*", sec):
        sym = m.group(1).strip().upper()
        code = m.group(2).strip()
        lvl = m.group(3).split("[")[0].strip()
        entries.append((sym, code, lvl))
    return entries


def seed_triggered_locks(
    locks: dict[str, Any],
    targets: list[dict[str, Any]],
    watchlist_path: Path,
    path: Path | None = TRIGGERED_LOCK_FILE,
) -> int:
    """Ensure any target already marked touched_date or logged in watchlist_harian.md stays locked."""
    added = 0
    for t in targets:
        if t.get("touched_date") and not is_target_locked(locks, t["code"], t["level"]):
            mark_target_triggered(
                locks,
                t["code"],
                t["symbol"],
                t["level"],
                float(t.get("line_val", t.get("target_high", 0.0))),
                status="TOUCHED_TARGET",
                triggered_at=f"{t['touched_date']} 09:00:00",
                path=None,
                save=False,
            )
            added += 1

    for sym, code, lvl in read_watchlist_triggered_entries(watchlist_path):
        if not is_target_locked(locks, code, lvl):
            mark_target_triggered(
                locks,
                code,
                sym,
                lvl,
                0.0,
                status="LOGGED_WATCHLIST",
                path=None,
                save=False,
            )
            added += 1

    if added > 0 and path is not None:
        save_triggered_locks(locks, path)
    return added
