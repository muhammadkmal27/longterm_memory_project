"""Automatic Bollinger Band Line Calibrator (Exact Candle-Touch Solver & 5m Verifier).

Computes both:
1. BB @ Current Close (what TradingView displays right now)
2. Exact Candle-Touch Intersection Price P* where P* == Mid_BB(P*) or Lower_BB(P*)
   (ensuring alerts trigger ONLY when the forming candle genuinely touches the line).
"""

import argparse
import math
import re
from datetime import datetime
from pathlib import Path

from price_adjustment import fetch_tv_history

BASE_DIR = Path(__file__).resolve().parent
MAIN_FILE = BASE_DIR / "watchlist_targets.py"
WATCHLIST_FILE = BASE_DIR / "watchlist_harian.md"


def fetch_tv_safe(symbol: str, resolution: str, days: int, adjusted: bool = True):
    """Fetch KLSE Screener candles with Dividend & Corporate-Action Adjustment ON."""
    return fetch_tv_history(symbol, resolution, days, adjusted=adjusted, retries=3, timeout=15)


def get_prev_and_curr_bar(d1, timeframe: str):
    """Aggregate daily data to Weekly/Monthly and return (prev_closes, curr_c, curr_h, curr_l)."""
    groups = {}
    for t, h, l, c in zip(d1["t"], d1["h"], d1["l"], d1["c"]):
        dt = datetime.fromtimestamp(t)
        key = dt.isocalendar()[:2] if timeframe == "Weekly" else (dt.year, dt.month)
        if key not in groups:
            groups[key] = {"h": h, "l": l, "c": c}
        else:
            groups[key]["h"] = max(groups[key]["h"], h)
            groups[key]["l"] = min(groups[key]["l"], l)
            groups[key]["c"] = c
    keys = sorted(groups.keys())
    closes = [groups[k]["c"] for k in keys]
    prev_n = closes[-20:-1] if len(closes) >= 20 else closes[:-1]
    return prev_n, closes[-1], groups[keys[-1]]["h"], groups[keys[-1]]["l"]


def bb_at_price(prev_closes, p: float):
    win = prev_closes + [p]
    n = len(win)
    sma = sum(win) / n
    std = math.sqrt(sum((x - sma) ** 2 for x in win) / n)
    return sma, sma - 2.0 * std, sma + 2.0 * std


def solve_exact_touch_price(prev_closes, band: str) -> float:
    """Solve P = BB(P) so alerts align precisely with candle touching the BB line."""
    if band == "Mid BB":
        return sum(prev_closes) / len(prev_closes)
    lo, hi = 0.01, max(0.05, sum(prev_closes) / len(prev_closes))
    for _ in range(60):
        mid = (lo + hi) / 2.0
        _, lbb, _ = bb_at_price(prev_closes, mid)
        if mid > lbb:
            hi = mid
        else:
            lo = mid
    fixed = (lo + hi) / 2.0
    _, lbb_f, _ = bb_at_price(prev_closes, fixed)
    if abs(fixed - lbb_f) <= 0.01:
        return fixed
    best_p, best_diff = fixed, 999.0
    step_hi = int(round((sum(prev_closes) / len(prev_closes)) * 1000))
    for milli in range(step_hi, 10, -1):
        p = milli / 1000.0
        _, lbb, _ = bb_at_price(prev_closes, p)
        if abs(p - lbb) < best_diff:
            best_diff, best_p = abs(p - lbb), p
    return best_p


def compute_target_zone(exact_line: float):
    """Compute tight capture zone [target_low, target_high] around exact intersection price."""
    tick = 0.005 if exact_line < 1.0 else 0.010
    tol = max(tick * 2, round(exact_line * 0.012, 3))
    t_low = round(exact_line - tol, 3)
    t_high = round(exact_line + (0.002 if exact_line < 1.0 else 0.005), 3)
    return t_low, t_high, round(exact_line, 3)


def check_5m_touch_on_date(sym: str, prev_closes, band: str, target_date: str):
    """Verify exact 5m touch moment & BB line value for a specific date (YYYY-MM-DD)."""
    d5 = fetch_tv_safe(sym, "5", 7)
    if not d5 or not d5.get("t"):
        return None
    for t, l in zip(d5["t"], d5["l"]):
        dt = datetime.fromtimestamp(t)
        if dt.strftime("%Y-%m-%d") == target_date:
            mid_l, low_l, _ = bb_at_price(prev_closes, l)
            line_l = low_l if band == "Lower BB" else mid_l
            if l <= line_l:
                return {"time": dt.strftime("%H:%M"), "bar_low": round(l, 3), "line_at_touch": round(line_l, 3)}
    return None


def read_triggered_today_from_watchlist() -> set:
    """Return set of (code, level_prefix) that already triggered in watchlist_harian.md."""
    triggered = set()
    if not WATCHLIST_FILE.exists():
        return triggered
    text = WATCHLIST_FILE.read_text(encoding="utf-8")
    sec = text.split("## 🔔 Rekod Isyarat Belian")[-1]
    for m in re.finditer(r"`([A-Z0-9]+)`\s*\(`(\d{4})`\)\s*(?:cecah|—)\s*\*\*([^*]+)\*\*", sec):
        code = m.group(2)
        lvl = m.group(3).split("[")[0].strip()
        triggered.add((code, lvl))
    return triggered


def calibrate_all(include_triggered: bool = False):
    from main import DEFAULT_TARGETS

    try:
        from engine.klse_session import load_klse_session_cookie
        from price_adjustment import set_session_cookie
        ck = load_klse_session_cookie()
        if ck:
            set_session_cookie(ck)
    except Exception:
        pass

    triggered = read_triggered_today_from_watchlist()
    today_str = datetime.now().strftime("%Y-%m-%d")
    cache_d1 = {}
    updates = []

    for t in DEFAULT_TARGETS:
        code, lvl = t["code"], t["level"]
        is_trig = (code, lvl) in triggered or bool(t.get("touched_date"))
        if is_trig and not include_triggered:
            updates.append({**t, "skipped": True, "old_line": t["line_val"], "new_line": t["line_val"]})
            continue

        if code not in cache_d1:
            cache_d1[code] = fetch_tv_safe(code, "D", 1700)
        d1 = cache_d1[code]
        tf = "Monthly" if "Monthly" in lvl else "Weekly"
        band = "Lower BB" if "Lower" in lvl else "Mid BB"
        prev_c, curr_c, _, curr_l = get_prev_and_curr_bar(d1, tf)
        mid_now, low_now, _ = bb_at_price(prev_c, curr_c)
        bb_close = round(low_now if band == "Lower BB" else mid_now, 3)
        exact = solve_exact_touch_price(prev_c, band)
        t_low, t_high, line_val = compute_target_zone(exact)

        touch_5m = check_5m_touch_on_date(code, prev_c, band, today_str) if curr_l <= max(exact, t["line_val"]) * 1.015 else None
        updates.append({
            **t,
            "skipped": False,
            "curr_close": round(curr_c, 3),
            "old_line": t["line_val"],
            "bb_close": bb_close,
            "new_line": line_val,
            "target_low": t_low,
            "target_high": t_high,
            "touch_5m": touch_5m,
            "was_triggered": is_trig,
        })
    return updates


def apply_updates_to_main(results):
    """Persist calibrated line_val, target_low, target_high directly into main.py."""
    content = MAIN_FILE.read_text(encoding="utf-8")
    updated = 0
    for r in results:
        if r.get("skipped"):
            continue
        pat = (
            rf'(\{{"symbol":\s*"{re.escape(r["symbol"])}",\s*"code":\s*"{re.escape(r["code"])}",\s*'
            rf'"target_low":\s*)[0-9.]+(,\s*"target_high":\s*)[0-9.]+(,\s*"level":\s*"{re.escape(r["level"])}",\s*'
            rf'"line_val":\s*)[0-9.]+(,)'
        )
        repl = rf'\g<1>{r["target_low"]:.3f}\g<2>{r["target_high"]:.3f}\g<3>{r["new_line"]:.3f}\g<4>'
        new_content, cnt = re.subn(pat, repl, content, count=1)
        if cnt:
            content = new_content
            updated += 1
    MAIN_FILE.write_text(content, encoding="utf-8")
    return updated


def apply_updates_to_watchlist_md(results, md_path: Path | None = None, now_dt: datetime | None = None) -> int:
    """Delegate watchlist_harian.md synchronization to watchlist_md_sync helper."""
    from watchlist_md_sync import apply_updates_to_watchlist_md as _sync_md

    return _sync_md(results, md_path or WATCHLIST_FILE, now_dt=now_dt)


def main():
    parser = argparse.ArgumentParser(description="Calibrate exact dynamic Bollinger Band targets.")
    parser.add_argument("--include-triggered", action="store_true", help="Also recalibrate counters that already triggered today.")
    parser.add_argument("--apply", action="store_true", help="Write calibrated lines into watchlist_targets.py and watchlist_harian.md.")
    args = parser.parse_args()

    results = calibrate_all(include_triggered=args.include_triggered)
    print(f"\n=== HASIL KALIBRASI GARISAN BOLLINGER BAND ({datetime.now().strftime('%Y-%m-%d %H:%M')}) ===")
    for r in results:
        if r.get("skipped"):
            print(f"  [SKIP-TRIGGERED] {r['symbol']:<9} ({r['code']}) {r['level']:<16} | Kekal: RM{r['old_line']:.3f}")
        else:
            t5 = f" | 5m Touch {r['touch_5m']['time']} @ RM{r['touch_5m']['line_at_touch']:.3f}" if r.get("touch_5m") else ""
            print(
                f"  {r['symbol']:<9} ({r['code']}) {r['level']:<16} | Lama: RM{r['old_line']:.3f} -> "
                f"BB@Close: RM{r['bb_close']:.3f} | ExactTouch: RM{r['new_line']:.3f} [{r['target_low']:.3f}-{r['target_high']:.3f}]{t5}"
            )
    if args.apply:
        cnt = apply_updates_to_main(results)
        md_cnt = apply_updates_to_watchlist_md(results)
        print(f"\n[+] Berjaya kemas kini {cnt} sasaran dalam watchlist_targets.py & {md_cnt} baris watchlist_harian.md.")


if __name__ == "__main__":
    main()
