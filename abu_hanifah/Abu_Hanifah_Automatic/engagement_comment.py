"""Threads Campaign 2.0 — Fasa 2: Auto-Komen selepas Like (satu copywriting tetap).

Aliran setiap pusingan:
  1. Baca senarai post yang telah di-LIKE (engagement_history.json).
  2. Tapis post yang belum dikomen (comment_history.json). Gagal sementara (rangkaian,
     butang Post, kotak komen, dll.) TIDAK menggagalkan post secara kekal — ia dicuba
     semula setiap pusingan. Hanya post yang telah DIPADAM dilangkau kekal.
  3. Kawal kadar seperti manusia: waktu aktif, had harian, had per pusingan,
     jeda rawak 4-10 minit antara komen (elak dianggap spam).
  4. Dalam mod --live: buka setiap post, taip copywriting dalam kotak Reply, tekan Post.
     Tanpa --live: hanya semak (dry-run) — tiada komen dihantar.

Contoh:
  python engagement_comment.py --dry-run
  python engagement_comment.py --live --max-comments 3
  python engagement_comment.py --status
  python engagement_comment.py --history
"""

from __future__ import annotations

import argparse
import json
import logging
import random
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)

import config
from commenter import POST_DELETED_STATUS, open_post_and_comment
from liker import threads_context

# Logger khas kempen 2.0 (komen) — asing daripada bot_activity.log kempen 1.0.
logger = logging.getLogger("abu_comment")
logger.setLevel(logging.INFO)
logger.propagate = False
if not logger.handlers:
    _handler = logging.FileHandler(config.COMMENT_LOG_FILE, encoding="utf-8")
    _handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(_handler)

DONE_STATUSES = {"komen berjaya", "sudah dikomen"}


# ---------------------------------------------------------------------------
# Sejarah like & komen
# ---------------------------------------------------------------------------

def load_like_history() -> dict:
    try:
        data = json.loads(Path(config.ENGAGEMENT_FILE).read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("likes", [])
            return data
    except (OSError, ValueError):
        pass
    return {"likes": []}


def load_comment_history() -> dict:
    try:
        data = json.loads(Path(config.COMMENT_HISTORY_FILE).read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("comments", [])
            data.setdefault("attempts", {})
            return data
    except (OSError, ValueError):
        pass
    return {"comments": [], "attempts": {}}


def save_comment_history(data: dict) -> None:
    try:
        Path(config.COMMENT_HISTORY_FILE).write_text(
            json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    except OSError as exc:
        print(f"[!] Gagal simpan sejarah komen: {exc}")


def _key(url: str) -> str:
    return (url or "").rstrip("/")


def _short(text: str, length: int = 150) -> str:
    clean = " ".join((text or "").split())
    return clean if len(clean) <= length else clean[: length - 1] + "…"


def commented_keys(data: dict) -> set[str]:
    """Set URL post yang sudah berjaya dikomen (atau sudah ada komen kita)."""
    return {
        _key(c.get("post_url", ""))
        for c in data.get("comments", [])
        if c.get("status") in DONE_STATUSES
    }


def comments_today(data: dict, now: datetime | None = None) -> int:
    """Bilangan komen berjaya yang dihantar hari ini (waktu tempatan)."""
    now = now or datetime.now()
    today = now.strftime("%Y-%m-%d")
    return sum(
        1
        for c in data.get("comments", [])
        if c.get("status") in DONE_STATUSES and str(c.get("timestamp", "")).startswith(today)
    )


def is_deleted_failure(status: str) -> bool:
    """True bila status bermaksud post telah dipadam / tidak wujud."""
    return "dipadam" in (status or "").lower()


def _attempt_is_permanent(attempt: dict | None) -> bool:
    """True jika cubaan lepas mengesahkan post telah dipadam (dilangkau kekal)."""
    if not isinstance(attempt, dict):
        return False
    return bool(attempt.get("permanent")) or is_deleted_failure(attempt.get("status", ""))


def _attempt_count(attempts: dict, url: str) -> int:
    entry = attempts.get(url)
    if not isinstance(entry, dict):
        return 0
    try:
        return int(entry.get("count", 0))
    except (TypeError, ValueError):
        return 0


def pending_likes(like_data: dict, comment_data: dict) -> list[dict]:
    """Post di-like yang belum dikomen.

    Gagal SEMENTARA (rangkaian, butang Post, kotak komen, dll.) tidak menghalang
    cubaan semula — post kekal dalam senarai sehingga berjaya dikomen. Hanya post
    yang disahkan telah DIPADAM (post_permanent) dilangkau kekal. Post yang belum
    pernah dicuba didahulukan; post yang kerap gagal diletakkan ke belakang.
    """
    done = commented_keys(comment_data)
    attempts = comment_data.get("attempts", {})
    out: list[dict] = []
    seen: set[str] = set()
    for like in like_data.get("likes", []):
        url = _key(like.get("post_url", ""))
        if not url or url in seen or url in done:
            continue
        if _attempt_is_permanent(attempts.get(url)):
            continue
        seen.add(url)
        out.append(like)
    out.sort(key=lambda item: _attempt_count(attempts, _key(item.get("post_url", ""))))
    return out


# ---------------------------------------------------------------------------
# Pusingan auto-komen
# ---------------------------------------------------------------------------

def run_once(
    dry_run: bool = True,
    max_comments: int = config.COMMENT_MAX_PER_RUN,
    delay_min: float | None = None,
    delay_max: float | None = None,
    respect_hours: bool = True,
    ignore_daily_cap: bool = False,
    headless: bool = True,
    text: str | None = None,
) -> bool:
    """Jalankan satu pusingan auto-komen. Returns True jika pusingan selesai."""
    started = datetime.now()
    mode = "DRY-RUN (tiada komen)" if dry_run else "LIVE (akan komen)"
    print(f"\n{'=' * 68}")
    print(f"  KEMPEN THREADS 2.0 — FASA 2: AUTO-KOMEN  |  {mode}")
    print(f"  {started.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'=' * 68}")

    comment_text = text or config.COMMENT_TEXT
    like_data = load_like_history()
    likes = like_data.get("likes", [])
    comment_data = load_comment_history()
    pending = pending_likes(like_data, comment_data)
    done_total = len(commented_keys(comment_data))

    print(f"[i] Post di-like: {len(likes)} | Sudah dikomen: {done_total} | Belum dikomen: {len(pending)}")
    if not pending:
        print("[i] Tiada post yang perlu dikomen. Pusingan selesai.")
        return True

    if respect_hours:
        start_h, end_h = config.COMMENT_ACTIVE_HOURS
        if not (start_h <= started.hour < end_h):
            print(
                f"[i] Di luar waktu aktif ({start_h:02d}:00–{end_h:02d}:00). "
                "Komen tidak dihantar sekarang."
            )
            return True

    done_today = comments_today(comment_data, started)
    daily_cap = int(config.COMMENT_DAILY_MAX or 0)
    if not ignore_daily_cap and daily_cap > 0 and done_today >= daily_cap:
        print(f"[i] Had harian komen dicapai ({done_today}/{daily_cap}). Cuba lagi esok.")
        return True

    limit = len(pending) if max_comments <= 0 else min(max_comments, len(pending))
    if not ignore_daily_cap and daily_cap > 0:
        limit = min(limit, max(0, daily_cap - done_today))
    selected = pending[:limit]
    daily_text = f"{done_today}/{daily_cap}" if daily_cap > 0 else f"{done_today} (tanpa had)"
    print(
        f"[i] Akan proses {len(selected)} post "
        f"(had pusingan: {max_comments if max_comments > 0 else 'tanpa had'} | "
        f"komen hari ini: {daily_text})"
    )

    dmin = config.COMMENT_DELAY_MIN_SECONDS if delay_min is None else delay_min
    dmax = config.COMMENT_DELAY_MAX_SECONDS if delay_max is None else delay_max
    if dmax < dmin:
        dmax = dmin

    stats = {"berjaya": 0, "sudah": 0, "gagal": 0, "dipadam": 0, "dry": 0}
    for idx, post in enumerate(selected, 1):
        username = post.get("username", "")
        url = post.get("post_url", "")
        print(f"\n--- [{idx}/{len(selected)}] @{username} ---")
        print(f"    Post : \"{_short(post.get('text', ''), 140)}\"")
        print(f"    URL  : {url}")

        with threads_context(headless=headless) as ctx:
            ok, status = open_post_and_comment(
                ctx, url, comment_text, dry_run=dry_run
            )

        if dry_run:
            print(f"    [DRY ] @{username} — {status}")
            stats["dry"] += 1
            continue

        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if ok and status in DONE_STATUSES:
            comment_data["comments"].append(
                {
                    "timestamp": stamp,
                    "username": username,
                    "post_url": url,
                    "post_text": (post.get("text") or "")[:300],
                    "comment_text": comment_text,
                    "status": status,
                    "intent": post.get("intent"),
                }
            )
            comment_data["attempts"].pop(_key(url), None)
            save_comment_history(comment_data)
            if status == "sudah dikomen":
                stats["sudah"] += 1
                print(f"    [SKIP] @{username} — sudah dikomen sebelum ini")
                logger.info("Sudah dikomen %s (%s)", url, username)
            else:
                stats["berjaya"] += 1
                print(f"    [KOMEN] @{username} — {status} | {url}")
                logger.info("Komen %s (%s)", url, username)
        else:
            key = _key(url)
            prev = comment_data["attempts"].get(key, {})
            deleted = is_deleted_failure(status)
            comment_data["attempts"][key] = {
                "count": _attempt_count(comment_data["attempts"], key) + 1,
                "last_attempt": stamp,
                "status": status,
                "permanent": deleted,
            }
            save_comment_history(comment_data)
            stats["gagal"] += 1
            if deleted:
                stats["dipadam"] += 1
                print(f"    [GAGAL KEKAL] @{username} — {status} (post dipadam — dilangkau kekal)")
                logger.warning("Post dipadam, langkau kekal %s (%s): %s", url, username, status)
            else:
                print(f"    [GAGAL] @{username} — {status} (akan cuba semula pada pusingan seterusnya)")
                logger.warning("Gagal komen %s: %s", url, status)

        if idx < len(selected):
            delay = random.uniform(dmin, dmax)
            print(
                f"    menunggu {delay:.0f}s ({delay / 60:.1f} minit) sebelum komen seterusnya..."
            )
            time.sleep(delay)

    print(
        f"\n[+] Pusingan selesai. Diproses: {len(selected)} | Komen berjaya: {stats['berjaya']} | "
        f"Sudah dikomen: {stats['sudah']} | Gagal: {stats['gagal']}"
        + (f" (post dipadam: {stats['dipadam']})" if stats["dipadam"] else "")
        + (f" | dry-run cadangan: {stats['dry']}" if dry_run else "")
    )
    return True


# ---------------------------------------------------------------------------
# Status & sejarah
# ---------------------------------------------------------------------------

def _last_run_summary() -> str:
    log_path = Path(config.COMMENT_LOG_FILE).parent / "logs" / "comment_run.log"
    try:
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return "(tiada log)"
    for line in reversed(lines):
        if "Pusingan selesai" in line:
            return line.strip()
    return "(tiada ringkasan dalam log)"


def _next_schedule_text() -> str:
    script = (
        "$t = Get-ScheduledTask -TaskName 'AbuHanifahThreadsComment' -ErrorAction SilentlyContinue; "
        "if ($t) { $i = $t | Get-ScheduledTaskInfo; "
        "Write-Output (\"{0}|{1}|{2}\" -f $t.State, $i.NextRunTime, $i.LastTaskResult) }"
    )
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True, text=True, timeout=20,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""
    parts = out.split("|")
    if len(parts) == 3 and parts[0]:
        state, next_run, code = parts
        return f"Jadual Windows : {state} | Seterusnya: {next_run} | Kod terakhir: {code}"
    return ""


def print_status() -> None:
    """Ringkasan pendek status auto-komen (untuk bot suara / semakan pantas)."""
    like_data = load_like_history()
    likes = like_data.get("likes", [])
    comment_data = load_comment_history()
    done = commented_keys(comment_data)
    attempts = comment_data.get("attempts", {})
    pending = pending_likes(like_data, comment_data)
    deleted = sum(
        1
        for l in likes
        if _key(l.get("post_url", "")) not in done
        and _attempt_is_permanent(attempts.get(_key(l.get("post_url", ""))))
    )
    retry = sum(1 for l in pending if _attempt_count(attempts, _key(l.get("post_url", ""))) > 0)
    successes = [c for c in comment_data.get("comments", []) if c.get("status") in DONE_STATUSES]
    last_comment = (
        f"@{successes[-1].get('username')} pada {successes[-1].get('timestamp')}"
        if successes else "(belum ada)"
    )
    print("=== STATUS KEMPEN THREADS 2.0 (AUTO-KOMEN) ===")
    print(f"Post di-like        : {len(likes)}")
    print(f"Sudah dikomen       : {len(done)}")
    print(f"Belum dikomen       : {len(pending)}")
    if retry:
        print(f"  (cuba semula)     : {retry} post gagal sementara — akan dicuba lagi")
    print(f"Gagal kekal (dipadam): {deleted}")
    daily_cap = int(config.COMMENT_DAILY_MAX or 0)
    daily_text = f"/{daily_cap}" if daily_cap > 0 else " (tanpa had)"
    print(f"Komen hari ini      : {comments_today(comment_data)}{daily_text}")
    print(f"Komen terakhir      : {last_comment}")
    print(f"Larian terakhir     : {_last_run_summary()}")
    sched = _next_schedule_text()
    if sched:
        print(sched)


def print_history_summary() -> None:
    """Senarai setiap post yang di-like bersama status komen."""
    like_data = load_like_history()
    comment_data = load_comment_history()
    done_map: dict[str, dict] = {}
    for c in comment_data.get("comments", []):
        if c.get("status") in DONE_STATUSES:
            done_map[_key(c.get("post_url", ""))] = c
    attempts = comment_data.get("attempts", {})
    likes = like_data.get("likes", [])
    print("\n=== SEJARAH KEMPEN THREADS 2.0 (LIKE → KOMEN) ===")
    print(f"Jumlah post di-like : {len(likes)}")
    print(f"Sudah dikomen       : {len(done_map)}")
    print(f"Belum dikomen       : {len(pending_likes(like_data, comment_data))}")
    deleted = sum(
        1
        for l in likes
        if _key(l.get("post_url", "")) not in done_map
        and _attempt_is_permanent(attempts.get(_key(l.get("post_url", ""))))
    )
    if deleted:
        print(f"Gagal kekal (dipadam): {deleted}")
    if likes:
        print("\nSenarai (terbaharu di bawah):")
        for like in likes:
            key = _key(like.get("post_url", ""))
            c = done_map.get(key)
            if c:
                mark = f"KOMEN {c.get('timestamp', '')}"
            else:
                att = attempts.get(key) or {}
                if _attempt_is_permanent(att):
                    mark = "DIPADAM (dilangkau kekal)"
                elif _attempt_count(attempts, key) > 0:
                    mark = f"CUBA SEMULA (gagal {_attempt_count(attempts, key)}x)"
                else:
                    mark = "BELUM"
            print(f"  [{mark}] @{like.get('username')} — {_short(like.get('text', ''), 80)}")
    print()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Kempen Threads 2.0 — Fasa 2: Auto-Komen pada post yang telah di-like."
    )
    parser.add_argument("--live", action="store_true", help="Hantar komen sebenar.")
    parser.add_argument("--dry-run", action="store_true", help="Semak sahaja (lalai jika --live tiada).")
    parser.add_argument("--max-comments", type=int, default=config.COMMENT_MAX_PER_RUN,
                        help=f"Maksimum komen setiap pusingan (lalai {config.COMMENT_MAX_PER_RUN}; 0 = tanpa had).")
    parser.add_argument("--delay-min", type=float, default=None,
                        help=f"Jeda minimum antara komen dalam saat (lalai {config.COMMENT_DELAY_MIN_SECONDS}).")
    parser.add_argument("--delay-max", type=float, default=None,
                        help=f"Jeda maksimum antara komen dalam saat (lalai {config.COMMENT_DELAY_MAX_SECONDS}).")
    parser.add_argument("--no-hours-check", action="store_true",
                        help="Abaikan sekatan waktu aktif (lalai: tiada sekatan waktu).")
    parser.add_argument("--ignore-daily-cap", action="store_true",
                        help="Abaikan had harian komen (tidak disyorkan).")
    parser.add_argument("--show-browser", action="store_true", help="Tunjukkan tetingkap Chrome (debug).")
    parser.add_argument("--text", default=None, help="Ganti copywriting lalai untuk larian ini sahaja.")
    parser.add_argument("--history", action="store_true",
                        help="Senarai post di-like bersama status komen, kemudian keluar.")
    parser.add_argument("--status", action="store_true",
                        help="Ringkasan pendek status auto-komen (untuk bot suara).")
    args = parser.parse_args()

    if args.status:
        print_status()
        return 0
    if args.history:
        print_history_summary()
        return 0

    dry_run = not args.live
    headless = config.HEADLESS_MODE and not args.show_browser
    ok = run_once(
        dry_run=dry_run,
        max_comments=max(0, args.max_comments),
        delay_min=args.delay_min,
        delay_max=args.delay_max,
        respect_hours=not args.no_hours_check,
        ignore_daily_cap=args.ignore_daily_cap,
        headless=headless,
        text=args.text,
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
