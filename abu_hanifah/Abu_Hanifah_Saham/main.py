"""Main CLI and Monitoring Engine for Abu Hanifah Saham."""

import sys
import time
import json
import argparse
import urllib.request
from pathlib import Path
from datetime import datetime

ENGINE_DIR = Path(__file__).resolve().parent / "engine"
sys.path.append(str(ENGINE_DIR))

from notifier import send_desktop_notification
from config import BASE_DIR
from trigger_lock import (
    TRIGGERED_LOCK_FILE,
    is_target_locked,
    load_triggered_locks,
    mark_target_triggered,
    read_watchlist_triggered_entries,
    seed_triggered_locks,
    trigger_lock_key,
)

WATCHLIST_FILE = BASE_DIR / "watchlist_harian.md"
DONE_WATCHLIST_FILE = BASE_DIR / "done_watchlist.md"
CRITERIA_FILE = BASE_DIR / "kriteria_setup.md"

from watchlist_targets import DEFAULT_TARGETS, LULUS_KAJIAN_KEYS

ALERT_CACHE = {}


def check_price_touch(current_price: float, target_low: float, target_high: float) -> bool:
    """Return True ONLY if current price genuinely reaches or touches the target line."""
    return target_low <= current_price <= target_high


def fetch_live_quote_pair(code: str) -> tuple[float | None, float | None, int | None]:
    """Fetch real-time (close, 1m_low, bar_ts) via authenticated 1m feed with /search fallback."""
    from price_adjustment import build_tv_headers, fetch_realtime_quote_1m

    close_1m, low_1m, bar_ts = fetch_realtime_quote_1m(code)
    if close_1m is not None:
        return close_1m, low_1m, bar_ts
    try:
        url = f"https://www.klsescreener.com/v2/trading_view/search?query={code}&limit=1"
        req = urllib.request.Request(url, headers=build_tv_headers(adjusted=True))
        data = json.loads(urllib.request.urlopen(req, timeout=8).read().decode("utf-8"))
        if data and "price" in data[0]:
            px = float(data[0]["price"])
            return px, px, None
    except Exception:
        pass
    return None, None, None


def fetch_live_price(code: str) -> float:
    """Fetch live quote (Real-Time 1m close when available, else /search fallback)."""
    px, _, _ = fetch_live_quote_pair(code)
    return px


def evaluate_counter(
    counter: dict,
    current_price: float,
    locks: dict | None = None,
    lock_path: Path | None = None,
) -> bool:
    """Evaluate counter and fire FIRST trigger ONLY once per (code, level) permanently."""
    sym = counter["symbol"]
    code = counter["code"]
    t_low = counter["target_low"]
    t_high = counter["target_high"]
    lvl = counter["level"]
    target_key = trigger_lock_key(code, lvl)

    if check_price_touch(current_price, t_low, t_high):
        if target_key in ALERT_CACHE or is_target_locked(locks, code, lvl):
            return False

        ALERT_CACHE[target_key] = time.time()
        if locks is not None:
            mark_target_triggered(
                locks,
                code,
                sym,
                lvl,
                current_price,
                status="TRIGGERED",
                path=lock_path,
                save=lock_path is not None,
            )

        is_lulus = counter.get("kajian_lulus", (code, lvl) in LULUS_KAJIAN_KEYS)
        tag = "✅ LULUS KAJIAN (>=10%)" if is_lulus else "⚠️ Tak Lulus Kajian (<10%)"
        msg = f"[{tag}] {sym} ({code}) cecah {lvl} pada RM{current_price:.3f}! (Garisan: RM{counter.get('line_val', t_high):.3f})"
        send_desktop_notification(f"BELIAN: {sym} ({code})", msg, sound=True)
        record_alert(sym, code, current_price, f"{lvl} [{tag}]")
        return True
    return False


def record_alert(symbol: str, code: str, price: float, level: str) -> None:
    """Append FIRST triggered alert with exact time to watchlist_harian.md without duplicates."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    clean_lvl = level.split("[")[0].strip()
    entry = f"- 🚨 **[{timestamp}]** `{symbol}` (`{code}`) cecah **{level}** pada **RM{price:.3f}** (Sedia Belian!)\n"
    try:
        if WATCHLIST_FILE.exists():
            existing = {(c, l) for _, c, l in read_watchlist_triggered_entries(WATCHLIST_FILE)}
            if (str(code).strip(), clean_lvl) in existing:
                return
            content = WATCHLIST_FILE.read_text(encoding="utf-8")
            header = "## 🔔 Rekod Isyarat Belian (Alerts Triggered Hari Ini)\n"
            if header in content:
                new_content = content.replace(header, f"{header}\n{entry}")
                WATCHLIST_FILE.write_text(new_content, encoding="utf-8")
    except Exception as e:
        print(f"[!] Ralat menyimpan rekod amaran: {e}")


def display_watchlist() -> None:
    """Display active monitoring targets with separated rows for Weekly and Monthly."""
    print("\n" + "=" * 84)
    print("      ABU HANIFAH SAHAM: SENARAI PANTAUAN SASARAN MID & LOWER BB")
    print("=" * 84)
    print(f"{'KOD':<6} {'SIMBOL':<9} {'SASARAN':<11} {'PENURUNAN':<11} {'GARISAN BB':<15} {'ARAS TEKNIKAL'}")
    print("-" * 84)
    for c in DEFAULT_TARGETS:
        line_str = f"RM{c.get('line_val', c['target_high']):.3f}"
        print(f"{c['code']:<6} {c['symbol']:<9} {c.get('sasaran',''):<11} {c['drop_pct']:<11} {line_str:<15} {c['level']}")
    print("=" * 84 + "\n")


def handle_paper_trade_trigger(target: dict, live_price: float, touch_ts: int | None = None) -> None:
    """Dispatch triggered counter into setup_beli.md 5m C1->C2 Paper Trade queue."""
    try:
        from paper_trade_runner import dispatch_paper_trade_trigger, log_trigger_result

        res = dispatch_paper_trade_trigger(target, live_price, LULUS_KAJIAN_KEYS, touch_ts=touch_ts)
        log_trigger_result(target["symbol"], res)
    except Exception as exc:
        print(f"[!] Ralat semakan Paper Trade {target.get('symbol')}: {exc}")


def monitor_loop(interval_sec: int = 60) -> None:
    """Continuous monitoring loop with real-time KLSE cookies, First-Trigger lock, and C1->C2."""
    from concurrent.futures import ThreadPoolExecutor
    from klse_session import load_klse_session_cookie
    from paper_trade_runner import run_pending_paper_checks
    from price_adjustment import set_session_cookie

    print("[*] Enjin Pemantauan Saham Abu Hanifah Aktif (Pagi -> Malam).")
    print("[*] Memuatkan sesi Real-Time KLSE Screener daripada profil Chrome...")
    sess_ck = load_klse_session_cookie()
    if sess_ck:
        set_session_cookie(sess_ck)
        print("[+] Sesi Real-Time KLSE Screener aktif (0-saat delay).")
    else:
        print("[!] Kuki sesi KLSE tidak ditemui; menggunakan suapan sandaran.")
    print(f"[*] Sela masa semakan: setiap {interval_sec} saat. Tekan Ctrl+C untuk rehat/tutup.\n")
    display_watchlist()

    locks = load_triggered_locks(TRIGGERED_LOCK_FILE)
    seeded = seed_triggered_locks(locks, DEFAULT_TARGETS, WATCHLIST_FILE, path=TRIGGERED_LOCK_FILE)
    if seeded:
        print(f"[+] Mengunci {seeded} sasaran yang sudah pernah triggered (First Trigger Only).")

    active_targets = [
        c for c in DEFAULT_TARGETS
        if not c.get("touched_date") and not is_target_locked(locks, c["code"], c["level"])
    ]
    print(f"[*] Memantau {len(active_targets)} sasaran Fresh Touch aktif (sasaran yang sudah sentuh/triggered dikunci kekal).")
    unique_codes = sorted(list({c["code"] for c in active_targets}))
    poll_started_ts = int(time.time())

    try:
        while True:
            t_now = datetime.now().strftime("%H:%M:%S")
            price_log = []

            with ThreadPoolExecutor(max_workers=8) as pool:
                quotes = dict(zip(unique_codes, pool.map(fetch_live_quote_pair, unique_codes)))

            for code in unique_codes:
                live_price, bar_low, bar_ts = quotes.get(code, (None, None, None))
                if live_price is not None:
                    matching = [t for t in active_targets if t["code"] == code]
                    recent_bar = bar_ts is not None and bar_ts >= poll_started_ts - 90
                    check_px = bar_low if (recent_bar and bar_low is not None) else live_price
                    for target in matching:
                        used_bar = recent_bar and bar_low is not None and check_price_touch(check_px, target["target_low"], target["target_high"])
                        trig_px = check_px if used_bar else live_price
                        if evaluate_counter(target, trig_px, locks=locks, lock_path=TRIGGERED_LOCK_FILE):
                            handle_paper_trade_trigger(target, trig_px, touch_ts=bar_ts if used_bar else None)
                    price_log.append(f"{matching[0]['symbol']}: RM{live_price:.3f}")

            run_pending_paper_checks(LULUS_KAJIAN_KEYS, fetch_live_price)
            log_str = " | ".join(price_log) if price_log else "Tiada data pasaran"
            print(f"[{t_now}] Semakan Harga: {log_str}")
            time.sleep(interval_sec)
    except KeyboardInterrupt:
        print("\n[+] Pemantauan dihentikan dengan selamat. Selamat berehat!")


def main():
    parser = argparse.ArgumentParser(description="Abu Hanifah Saham Screener & Alert Engine")
    parser.add_argument("--scan", action="store_true", help="Papar senarai kaunter sasaran terkini")
    parser.add_argument("--monitor", action="store_true", help="Mulakan pemantauan aktif dengan amaran bunyi")
    parser.add_argument("--test-alert", action="store_true", help="Uji amaran bunyi dan notifikasi Windows")
    args = parser.parse_args()

    if args.test_alert:
        print("[*] Menguji amaran bunyi dan notifikasi...")
        send_desktop_notification("WELLCHIP (5325)", "Ujian Isyarat: Cecah Lower BB Monthly RM0.837! Amaran aktif.", sound=True)
    elif args.scan:
        display_watchlist()
    elif args.monitor:
        monitor_loop(interval_sec=60)
    else:
        display_watchlist()
        print("Gunakan '--monitor' untuk pemantauan berterusan atau '--test-alert' untuk menguji amaran.")


if __name__ == "__main__":
    main()
