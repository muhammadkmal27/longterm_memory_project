"""Run full historical Fresh Touch empirical study across ~908 Shariah Bursa stocks."""

import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from parse_all_shariah import parsed_stocks
from study_indicators import compute_rolling_bb_bars
from study_collector import aggregate_tf, fetch_tv, find_fresh_touch_events
from study_5m_extractor import analyze_5m_touch_and_outcome


def fix_5m_keys(d5):
    """Normalize KLSE Screener OHLCV keys from single letters to full names."""
    return {
        "t": d5["t"],
        "open": d5["o"],
        "high": d5["h"],
        "low": d5["l"],
        "close": d5["c"],
        "volume": d5["v"],
    }


def process_stock(stock):
    sym = stock["code"]
    ticker = stock["ticker"]
    sector = stock["category"].split("·")[0].strip() if "·" in stock["category"] else stock["category"]

    d1 = fetch_tv(sym, "D", 1700)
    if not d1 or len(d1.get("t", [])) < 150:
        return []

    weekly, monthly = aggregate_tf(d1)
    w_bars = compute_rolling_bb_bars(weekly)
    m_bars = compute_rolling_bb_bars(monthly)

    events = []
    if w_bars:
        events.extend(find_fresh_touch_events(w_bars, "Weekly", other_bars=m_bars))
    if m_bars:
        events.extend(find_fresh_touch_events(m_bars, "Monthly", other_bars=w_bars))

    if not events:
        return []

    # Fetch 5m candles ONCE per stock with events!
    d5_raw = fetch_tv(sym, "5", 185)
    if not d5_raw or len(d5_raw.get("t", [])) < 50:
        return []
    d5 = fix_5m_keys(d5_raw)

    results = []
    seen_touches = set()
    for ev in events:
        rec = analyze_5m_touch_and_outcome(d5, d1, ev, {})
        if rec:
            # Deduplicate identical day+setup
            dk = (sym, rec["touch_date"], rec["setup_type"])
            if dk not in seen_touches:
                seen_touches.add(dk)
                results.append({
                    "code": sym,
                    "ticker": ticker,
                    "sector": sector,
                    **rec,
                })
    return results


def main():
    t0 = time.time()
    candidates = [s for s in parsed_stocks if s["price"] >= 0.15]
    print(f"[*] Memulakan Kajian Sejarah Besar-Besaran across {len(candidates)} kaunter Syariah...", flush=True)

    all_records = []
    done_cnt = 0
    with ThreadPoolExecutor(max_workers=16) as executor:
        fmap = {executor.submit(process_stock, s): s for s in candidates}
        for f in as_completed(fmap):
            done_cnt += 1
            try:
                res = f.result()
                if res:
                    all_records.extend(res)
            except Exception:
                pass
            if done_cnt % 100 == 0:
                print(f"    Progres: {done_cnt}/{len(candidates)} kaunter | Peristiwa dijumpai: {len(all_records)}", flush=True)

    out_path = "fresh_touch_dataset.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(all_records, f, indent=2)

    elapsed = time.time() - t0
    wins = sum(1 for r in all_records if r["outcome_group"] == "WIN_10PLUS")
    near = sum(1 for r in all_records if r["outcome_group"] == "NEAR_4_TO_9")
    fail = sum(1 for r in all_records if r["outcome_group"] == "FAIL_UNDER_4")
    print(f"\n[+] Selesai dalam {elapsed:.1f}s! Jumlah sampel sah: {len(all_records)}")
    print(f"    - BERJAYA (>=10%): {wins}")
    print(f"    - HAMPIR (4% - 9.9%): {near}")
    print(f"    - GAGAL (<4%): {fail}")


if __name__ == "__main__":
    main()
