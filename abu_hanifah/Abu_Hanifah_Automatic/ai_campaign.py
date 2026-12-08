"""AI-generated hourly Threads campaign runner (one post per invocation).

Direka untuk Windows Task Scheduler: setiap panggilan = satu post baharu.
Fallback ke template sedia ada jika DeepSeek gagal, supaya kempen tidak terhenti.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from datetime import datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from ai_copywriter import generate
from browser import post_to_threads
from config import HEADLESS_MODE
from generator import HISTORY_FILE, VARIATIONS, get_next_post, load_history_data


def _recent_texts(limit: int = 4) -> list[str]:
    """Return most recent post bodies so the AI avoids repeating itself."""
    data = load_history_data()
    rows = data.get("history", [])[-limit:]
    return [str(r.get("content", "")) for r in rows if r.get("content")]


def _record(content: str, angle: str, variation: int, source: str) -> None:
    """Append published post without disturbing the template rotation cycle."""
    data = load_history_data()
    history = data.get("history", [])
    record = {
        "id": len(history) + 1,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "variation": variation,
        "template_index": -1,
        "template_name": f"{source}:{angle[:40]}",
        "hook": content[:90],
        "content": content,
        "status": "published",
    }
    history.append(record)
    data.update(
        {
            "active_variation": variation,
            "total_published": data.get("total_published", 0) + 1,
            "history": history[-50:],
        }
    )
    try:
        HISTORY_FILE.write_text(
            json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    except OSError as exc:
        print(f"[!] Gagal menulis sejarah: {exc}")


def _pick_images(variation: int) -> list[str]:
    cfg = VARIATIONS.get(variation) or {}
    return [str(p) for p in cfg.get("images", []) if Path(p).is_file()]


def run_once(variation: int, headless: bool, dry_run: bool, allow_fallback: bool) -> bool:
    """Generate one post, publish it, and record it. Returns True on success."""
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"\n[{stamp}] Pusingan kempen AI (Variasi {variation})")

    ok, text, meta = generate(recent_texts=_recent_texts(), variation=variation)
    source, angle = "ai", meta

    if not ok:
        print(f"[!] DeepSeek gagal: {text}")
        if not allow_fallback:
            print("[!] Fallback dimatikan — pusingan dilangkau.")
            return False
        print("[*] Menggunakan template sedia ada sebagai fallback selamat.")
        idx, name, _hook, text, _imgs = get_next_post(variation)
        source, angle = "template", name
        if "bijakenglish.imat.my" not in text.lower():
            print("[!] Template fallback tidak sah. Pusingan dibatalkan.")
            return False
    else:
        label = "Hook AI dijana" if variation == 3 else "Core AI dijana"
        print(f"[+] {label} (sudut: {angle})")

    # Lapor panjang ayat berbanding had Threads
    print(f"[i] Panjang ayat: {len(text)} / 500 aksara")

    print("-" * 60)
    print(text)
    print("-" * 60)

    if dry_run:
        print("[INFO] Dry run — tiada hantaran ke Threads.")
        return True

    images = _pick_images(variation)
    if images:
        print(f"[*] Lampiran: {[Path(i).name for i in images]}")

    if not post_to_threads(text, image_paths=images, headless=headless):
        print("[!] Hantaran ke Threads gagal.")
        return False

    _record(text, angle, variation, source)
    print("[+] Berjaya dipos dan direkod ke posts_history.json")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Kempen Threads dijana AI setiap jam.")
    parser.add_argument("--variation", type=int, default=2, help="Variasi iklan (1, 2 atau 3).")
    parser.add_argument("--headless", action="store_true", help="Chrome tanpa paparan (lalai).")
    parser.add_argument(
        "--show-browser", action="store_true", help="Paksa paparkan tetingkap Chrome (untuk debugging)."
    )
    parser.add_argument("--dry-run", action="store_true", help="Jana ayat sahaja, jangan pos.")
    parser.add_argument("--loop", action="store_true", help="Berjalan berterusan setiap jam.")
    parser.add_argument(
        "--interval-minutes", type=int, default=60, help="Selang antara post dalam mod --loop."
    )
    parser.add_argument("--no-fallback", action="store_true", help="Jangan guna template jika AI gagal.")
    args = parser.parse_args()

    kw = dict(
        variation=args.variation,
        headless=(args.headless or HEADLESS_MODE) and not args.show_browser,
        dry_run=args.dry_run,
        allow_fallback=not args.no_fallback,
    )

    if not args.loop:
        return 0 if run_once(**kw) else 1

    iteration = 1
    try:
        while True:
            ok = run_once(**kw)
            jitter = random.randint(-300, 300)
            wait = max(1800, args.interval_minutes * 60 + jitter)
            nxt = datetime.fromtimestamp(time.time() + wait).strftime("%Y-%m-%d %I:%M %p")
            print(f"\n[*] Pusingan #{iteration} {'selesai' if ok else 'gagal'}. Seterusnya: {nxt}")
            iteration += 1
            time.sleep(wait)
    except KeyboardInterrupt:
        print("\n[!] Kempen dihentikan (Ctrl+C).")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
