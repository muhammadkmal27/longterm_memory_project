"""Threads Campaign 2.0 — Fasa 1: Auto-Like berpandukan AI (DeepSeek).

Aliran setiap pusingan:
  1. Cari beberapa query Threads (Playwright headless, profil threads_profile) —
     carian "Recent" (post bertarikh hari ini sahaja, diutamakan) + carian Top.
  2. Kumpul post baharu (buang pendua & yang pernah dinilai).
  3. DeepSeek nilai setiap post: LIKE (cari kelas English / macam mana nak
     praktis English - individu Malaysia) atau SKIP (iklan/promosi, bukan English,
     bukan Malaysia).
  4. Semak "Based in: Malaysia" melalui menu More -> About this profile.
  5. Dalam mod --live: tekan Like pada post lulus (had --max-likes; 0 = tanpa had),
     dengan jeda manusia sebenar. Tanpa --live: hanya lapor cadangan (dry-run) — tiada like.

Contoh:
  python engagement_campaign.py --dry-run --query "nak cari kelas english"
  python engagement_campaign.py --live --max-likes 2
  python engagement_campaign.py --live --max-likes 0 --queries-per-run 999   # sebanyak mungkin
  python engagement_campaign.py --loop --interval-minutes 90
  python engagement_campaign.py --history
  python engagement_campaign.py --status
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
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import config
from engagement_filter import classify_posts, content_looks_malaysian
from liker import (
    REPLY_SKIP_STATUS,
    check_profile_based_in,
    collect_posts,
    get_own_username,
    is_post_today,
    open_post_and_like,
    threads_context,
)

# Logger khas kempen 2.0 — JANGAN guna logging root kerana browser.py (kempen 1.0)
# sudah menetapkan root ke bot_activity.log. Tanpa ini, log auto-like bercampur
# dengan log posting dan engagement_activity.log tidak pernah dicipta.
logger = logging.getLogger("abu_engagement")
logger.setLevel(logging.INFO)
logger.propagate = False
if not logger.handlers:
    _handler = logging.FileHandler(config.ENGAGEMENT_LOG_FILE, encoding="utf-8")
    _handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(_handler)

DEFAULT_HISTORY = {"run_count": 0, "seen": {}, "likes": []}
MAX_DRY_RUN_MALAYSIA_CHECKS = 6


def load_history() -> dict:
    try:
        data = json.loads(Path(config.ENGAGEMENT_FILE).read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("run_count", 0)
            data.setdefault("seen", {})
            data.setdefault("likes", [])
            return data
    except (OSError, ValueError):
        pass
    return {**DEFAULT_HISTORY, "seen": {}, "likes": []}


def save_history(data: dict) -> None:
    try:
        Path(config.ENGAGEMENT_FILE).write_text(
            json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    except OSError as exc:
        print(f"[!] Gagal simpan sejarah: {exc}")


def pick_queries(data: dict, count: int, custom: list[str] | None = None) -> list[str]:
    """Pilih query untuk pusingan ini (putaran tetap supaya semua topik diliputi)."""
    if custom:
        return custom
    total = len(config.LIKE_QUERIES)
    count = max(1, min(count, total))
    start = (int(data.get("run_count", 0)) * count) % total
    return [config.LIKE_QUERIES[(start + i) % total] for i in range(count)]


def _short(text: str, length: int = 150) -> str:
    clean = " ".join((text or "").split())
    return clean if len(clean) <= length else clean[: length - 1] + "…"


def run_once(
    dry_run: bool = True,
    max_likes: int = config.LIKE_MAX_PER_RUN,
    custom_queries: list[str] | None = None,
    queries_per_run: int = config.LIKE_QUERIES_PER_RUN,
    headless: bool = True,
    malaysia_check: bool = True,
) -> bool:
    """Jalankan satu pusingan kempen like. Returns True jika pusingan selesai."""
    started = datetime.now()
    mode = "DRY-RUN (tiada like)" if dry_run else "LIVE (akan like)"
    print(f"\n{'=' * 68}")
    print(f"  KEMPEN THREADS 2.0 — FASA 1: AUTO-LIKE  |  {mode}")
    print(f"  {started.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'=' * 68}")

    data = load_history()
    seen: dict = data["seen"]
    chosen = pick_queries(data, queries_per_run, custom_queries)
    print("[*] Query carian: " + " | ".join(chosen))

    candidates: list[dict] = []
    with threads_context(headless=headless) as ctx:
        page = ctx.new_page()
        try:
            page.goto(config.THREADS_URL, wait_until="domcontentloaded", timeout=config.PAGE_TIMEOUT_MS)
            page.wait_for_timeout(2000)
        except Exception:
            pass
        own = get_own_username(page)
        for query in chosen:
            posts = collect_posts(page, query, limit=config.LIKE_MAX_CANDIDATES_PER_QUERY)
            today_count = sum(1 for p in posts if is_post_today(p))
            fresh = 0
            for post in posts:
                key = post["key"]
                if key in seen:
                    continue
                if own and post["username"].lower() == own.lower():
                    continue
                if any(c["key"] == key for c in candidates):
                    continue
                candidates.append(post)
                fresh += 1
            print(f"    - '{query}': {len(posts)} hasil ({today_count} hari ini), {fresh} baharu")
        try:
            page.close()
        except Exception:
            pass

        if not candidates:
            print("[i] Tiada post baharu untuk dinilai. Pusingan selesai.")
            data["run_count"] = int(data.get("run_count", 0)) + 1
            save_history(data)
            return True

        print(f"\n[i] {len(candidates)} post baharu dihantar kepada DeepSeek untuk penilaian AI...")
        payload = [
            {"id": idx, "username": c["username"], "text": c["text"]}
            for idx, c in enumerate(candidates, 1)
        ]
        decisions = classify_posts(payload)

        approved: list[dict] = []
        print("\n--- KEPUTUSAN AI ---")
        for idx, c in enumerate(candidates, 1):
            dec = decisions.get(
                idx,
                {"like": False, "intent": "error", "reason": "Tiada keputusan", "source": "none"},
            )
            c["decision"] = dec
            tag = "LIKE" if dec["like"] else "SKIP"
            src = "AI" if dec.get("source") == "ai" else "heuristik"
            today_mark = " [HARI INI]" if is_post_today(c) else ""
            print(f"[{tag}] ({src}) @{c['username']}{today_mark} — {dec['intent']}")
            print(f"        Post : \"{_short(c['text'], 170)}\"")
            print(f"        Sebab: {_short(dec['reason'], 170)}")
            if dec["like"]:
                approved.append(c)

        print(f"\n[i] AI cadang LIKE: {len(approved)} / {len(candidates)} post")

        # ---- Semakan Malaysia + Like / lapor dry-run ----
        liked_now = 0
        checks = 0
        print("\n--- SEMAKAN MALAYSIA & TINDAKAN ---")
        for c in approved:
            if not malaysia_check:
                c["malaysia"] = {"status": "skipped", "value": "semakan dimatikan", "pass": True}
            else:
                if dry_run and checks >= MAX_DRY_RUN_MALAYSIA_CHECKS:
                    c["malaysia"] = {"status": "unknown", "value": "tidak disemak (had)", "pass": False}
                    c["action"] = "tidak disemak (had dry-run)"
                    print(f"    [SKIP] @{c['username']} — tidak disemak (had dry-run)")
                    continue
                if not dry_run and max_likes > 0 and liked_now >= max_likes:
                    c["malaysia"] = {"status": "unknown", "value": "tidak disemak (had)", "pass": False}
                    c["action"] = "skip (had like dicapai)"
                    print(f"    [SKIP] @{c['username']} — had like dicapai")
                    continue
                checks += 1
                status, value = check_profile_based_in(ctx, c["username"])
                if status == "malaysia":
                    passed, detail = True, value
                elif status == "other":
                    passed, detail = False, value
                elif content_looks_malaysian(c["text"]):
                    passed, detail = True, "tidak diset (teks BM Malaysia)"
                else:
                    passed, detail = False, "lokasi tidak diketahui"
                c["malaysia"] = {"status": status, "value": detail, "pass": passed}
                print(
                    f"    [MY {'LULUS' if passed else 'TOLAK'}] @{c['username']} "
                    f"-> Based in: {detail}"
                )

            my = c.get("malaysia") or {}
            if not my.get("pass"):
                c["action"] = f"skip (bukan Malaysia: {my.get('value') or 'tidak diketahui'})"
                print(f"    [SKIP] @{c['username']} — {c['action']}")
                continue
            if dry_run:
                c["action"] = "akan LIKE (dry-run)"
                print(f"    [DRY ] @{c['username']} — akan LIKE: \"{_short(c['text'], 110)}\"")
                continue

            ok, status = open_post_and_like(ctx, c["post_url"], dry_run=False)
            if not ok and status == REPLY_SKIP_STATUS:
                c["action"] = "skip (post balasan/reply, bukan post utama)"
                print(f"    [SKIP] @{c['username']} â€” post balasan (reply) dalam thread orang lain â€” dilangkau")
                continue
            if ok and status == "sudah disukai":
                c["action"] = "sudah disukai (tiada klik)"
                print(f"    [SKIP] @{c['username']} — sudah disukai sebelum ini")
                continue
            if ok:
                liked_now += 1
                c["action"] = f"LIKED ({status})"
                data["likes"].append(
                    {
                        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "username": c["username"],
                        "post_url": c["post_url"],
                        "text": c["text"][:300],
                        "intent": c["decision"].get("intent"),
                        "reason": c["decision"].get("reason"),
                        "based_in": my.get("value"),
                        "post_date": c.get("date_iso") or c.get("date_text") or "",
                    }
                )
                print(f"    [LIKE] @{c['username']} — {status} | {c['post_url']}")
                logger.info("Liked %s (%s)", c["post_url"], c["username"])
                # Simpan serta-merta supaya like tidak hilang jika proses terhenti di tengah jalan
                save_history(data)
                if max_likes <= 0 or liked_now < max_likes:
                    delay = random.uniform(config.LIKE_DELAY_MIN_SECONDS, config.LIKE_DELAY_MAX_SECONDS)
                    print(f"           menunggu {delay:.0f}s sebelum tindakan seterusnya...")
                    time.sleep(delay)
            else:
                c["action"] = f"gagal: {status}"
                print(f"    [FAIL] @{c['username']} — {status}")
                logger.warning("Gagal like %s: %s", c["post_url"], status)

    # ---- Simpan semua keputusan ke sejarah ----
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for c in candidates:
        seen[c["key"]] = {
            "first_seen": stamp,
            "username": c["username"],
            "post_url": c["post_url"],
            "text": c["text"][:300],
            "query": c.get("query", ""),
            "post_date": c.get("date_iso") or c.get("date_text") or "",
            "decision": c.get("decision"),
            "malaysia": c.get("malaysia"),
            "action": c.get("action", ""),
        }
    data["run_count"] = int(data.get("run_count", 0)) + 1
    save_history(data)

    print(f"\n[+] Pusingan selesai. Dinilai: {len(candidates)} | AI LIKE: {len(approved)} | "
          f"Like dibuat: {liked_now if not dry_run else 0} (dry-run: {sum(1 for c in candidates if c.get('action', '').startswith('akan LIKE'))} cadangan)")
    if dry_run:
        print("[i] Ini DRY-RUN — tiada Like ditekan. Untuk mula like sebenar: "
              "python engagement_campaign.py --live --max-likes 2")
    return True


def print_history_summary() -> None:
    data = load_history()
    likes = data.get("likes", [])
    seen = data.get("seen", {})
    print("\n=== SEJARAH KEMPEN THREADS 2.0 (AUTO-LIKE) ===")
    print(f"Pusingan dijalankan : {data.get('run_count', 0)}")
    print(f"Post dinilai        : {len(seen)}")
    print(f"Jumlah like dibuat  : {len(likes)}")
    if likes:
        print("\nLike terbaharu:")
        for row in likes[-10:]:
            print(f"  - {row.get('timestamp')} @{row.get('username')} "
                  f"[{row.get('intent')}] {_short(row.get('text', ''), 90)}")
    by_action: dict[str, int] = {}
    for row in seen.values():
        act = str(row.get("action", "")).split(" ")[0] if row.get("action") else "-"
        by_action[act] = by_action.get(act, 0) + 1
    if by_action:
        print("\nRingkasan tindakan:", ", ".join(f"{k}={v}" for k, v in sorted(by_action.items())))
    print()


def _last_run_summary() -> str:
    """Baris ringkasan terakhir daripada logs/engagement_run.log (jika ada)."""
    log_path = Path(config.ENGAGEMENT_LOG_FILE).parent / "logs" / "engagement_run.log"
    try:
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return "(tiada log)"
    for line in reversed(lines):
        if "Pusingan selesai" in line:
            return line.strip()
    return "(tiada ringkasan dalam log)"


def _next_schedule_text() -> str:
    """Masa larian seterusnya daripada Windows Task Scheduler (jika wujud)."""
    script = (
        "$t = Get-ScheduledTask -TaskName 'AbuHanifahThreadsLike' -ErrorAction SilentlyContinue; "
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
    """Ringkasan pendek & mudah dibaca (untuk bot suara / semakan pantas)."""
    data = load_history()
    likes = data.get("likes", [])
    last_like = (
        f"@{likes[-1].get('username')} pada {likes[-1].get('timestamp')}" if likes else "(belum ada)"
    )
    print("=== STATUS KEMPEN THREADS 2.0 (AUTO-LIKE) ===")
    print(f"Pusingan dijalankan : {data.get('run_count', 0)}")
    print(f"Post dinilai        : {len(data.get('seen', {}))}")
    print(f"Jumlah like dibuat  : {len(likes)}")
    print(f"Like terakhir       : {last_like}")
    print(f"Larian terakhir     : {_last_run_summary()}")
    sched = _next_schedule_text()
    if sched:
        print(sched)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Kempen Threads 2.0 — Fasa 1: Auto-Like berpandukan AI (deepseek)."
    )
    parser.add_argument("--live", action="store_true", help="Tekan Like sebenar pada post lulus.")
    parser.add_argument("--dry-run", action="store_true", help="Hanya nilai & lapor (lalai jika --live tiada).")
    parser.add_argument("--max-likes", type=int, default=config.LIKE_MAX_PER_RUN,
                        help=f"Maksimum like setiap pusingan (lalai {config.LIKE_MAX_PER_RUN}; 0 = tanpa had).")
    parser.add_argument("--query", action="append", default=None,
                        help="Query carian khusus (boleh ulang). Contoh: --query \"nak cari kelas english\"")
    parser.add_argument("--queries-per-run", type=int, default=config.LIKE_QUERIES_PER_RUN,
                        help=f"Bilangan query setiap pusingan (lalai {config.LIKE_QUERIES_PER_RUN}).")
    parser.add_argument("--show-browser", action="store_true", help="Tunjukkan tetingkap Chrome (debug).")
    parser.add_argument("--no-malaysia-check", action="store_true",
                        help="Matikan semakan 'Based in: Malaysia' (tidak disyorkan).")
    parser.add_argument("--loop", action="store_true", help="Berjalan berulang setiap --interval-minutes.")
    parser.add_argument("--interval-minutes", type=int, default=90,
                        help="Selang antara pusingan dalam mod --loop (lalai 90 minit).")
    parser.add_argument("--history", action="store_true", help="Papar ringkasan sejarah like dan keluar.")
    parser.add_argument("--status", action="store_true",
                        help="Ringkasan pendek status auto-like (jumlah like, larian terakhir, jadual).")
    args = parser.parse_args()

    if args.status:
        print_status()
        return 0
    if args.history:
        print_history_summary()
        return 0

    dry_run = not args.live
    headless = config.HEADLESS_MODE and not args.show_browser
    kw = dict(
        dry_run=dry_run,
        max_likes=max(0, args.max_likes),
        custom_queries=args.query,
        queries_per_run=args.queries_per_run,
        headless=headless,
        malaysia_check=not args.no_malaysia_check,
    )

    if not args.loop:
        return 0 if run_once(**kw) else 1

    iteration = 1
    try:
        while True:
            ok = run_once(**kw)
            jitter = random.randint(-300, 300)
            wait = max(900, args.interval_minutes * 60 + jitter)
            nxt = datetime.fromtimestamp(time.time() + wait).strftime("%Y-%m-%d %I:%M %p")
            print(f"\n[*] Pusingan #{iteration} {'selesai' if ok else 'gagal'}. Seterusnya: {nxt}")
            iteration += 1
            time.sleep(wait)
    except KeyboardInterrupt:
        print("\n[!] Kempen auto-like dihentikan (Ctrl+C).")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
