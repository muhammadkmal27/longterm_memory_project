"""Queue and execute 5m Candle #1 Rejection -> Candle #2 Auto-Buy workflow."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys
from typing import Any

ENGINE_DIR = Path(__file__).resolve().parent / "engine"
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from paper_trade_rules import (
    calc_c1_block_ts,
    check_5m_candle_rejection,
    evaluate_setup_beli,
    find_5m_candle,
    has_earlier_touch_5m,
)
from paper_trade_store import (
    has_pending_signal,
    load_paper_trades,
    load_setup_beli_config,
    remove_pending_signal,
    save_paper_trades,
    upsert_pending_signal,
)
from trigger_lock import trigger_lock_key


def _record_evaluated_trigger(
    ledger: dict[str, Any],
    code: str,
    symbol: str,
    level: str,
    status: str,
    note: str = "",
) -> None:
    """Persist final trigger outcome so a consumed BBMTF level never re-triggers."""
    ev = ledger.setdefault("evaluated_triggers", {})
    ev[trigger_lock_key(code, level)] = {
        "code": str(code).strip(),
        "symbol": str(symbol).strip().upper(),
        "level": str(level).split("[")[0].strip(),
        "status": status,
        "note": note,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def dispatch_paper_trade_trigger(
    target: dict[str, Any],
    live_price: float,
    lulus_kajian_keys: set[tuple[str, str]] | None = None,
    cfg: dict[str, Any] | None = None,
    store_path: Any = None,
    now_dt: datetime | None = None,
    check_session: bool = True,
    buyer: Any = None,
    touch_ts: int | None = None,
) -> dict[str, Any]:
    """Queue first-triggered stock for 5m C1 rejection check without ever re-triggering."""
    config = cfg if cfg is not None else load_setup_beli_config()
    ledger = load_paper_trades(store_path)
    dt = now_dt or datetime.now()
    code, level = str(target["code"]).strip(), str(target["level"]).strip()
    decision = evaluate_setup_beli(
        target, live_price, lulus_kajian_keys, cfg=config, store=ledger, now_dt=dt, check_session=check_session
    )
    if trigger_lock_key(code, level) in (ledger.get("evaluated_triggers") or {}):
        return {"status": "ALREADY_TRIGGERED", "decision": decision}
    if not decision["eligible"]:
        return {"status": "BLOCKED", "decision": decision}

    if not config.get("require_5m_confirmation", True):
        if not decision["should_execute"]:
            return {"status": "BLOCKED", "decision": decision}
        if buyer is None:
            from tv_paper_trader import execute_paper_buy as buyer
        res = buyer(target["symbol"], target["code"], target["level"], decision)
        return {"status": "EXECUTED" if res.get("ok") else "ERROR", "decision": decision, "result": res}

    eff_ts = int(touch_ts) if touch_ts is not None else int(dt.timestamp())
    c1_ts = calc_c1_block_ts(eff_ts)
    if has_pending_signal(ledger, code, level):
        return {"status": "ALREADY_QUEUED", "decision": decision}

    sig = {
        "id": f"{c1_ts}_{code}_{level}",
        "code": code,
        "symbol": str(target["symbol"]).strip().upper(),
        "level": level,
        "touch_price": float(live_price),
        "target_high": float(target.get("target_high") if target.get("target_high") is not None else live_price),
        "line_val": float(target.get("line_val") if target.get("line_val") is not None else live_price),
        "c1_block_ts": c1_ts,
        "c1_close_ts": c1_ts + 300,
        "kajian_lulus": bool(target.get("kajian_lulus", (code, level) in (lulus_kajian_keys or set()))),
        "queued_at": dt.strftime("%Y-%m-%d %H:%M:%S"),
    }
    upsert_pending_signal(ledger, sig)
    save_paper_trades(ledger, store_path)
    return {"status": "QUEUED_C1", "signal": sig, "decision": decision}


def process_pending_c2_signals(
    lulus_kajian_keys: set[tuple[str, str]] | None = None,
    cfg: dict[str, Any] | None = None,
    store_path: Any = None,
    now_dt: datetime | None = None,
    check_session: bool = True,
    history_fetcher: Any = None,
    price_fetcher: Any = None,
    buyer: Any = None,
) -> list[dict[str, Any]]:
    """Inspect closed 5m Candle #1 bars and auto-buy at Candle #2 only on verified first touch."""
    config = cfg if cfg is not None else load_setup_beli_config()
    ledger = load_paper_trades(store_path)
    pending = list(ledger.get("pending_signals", []))
    if not pending:
        return []

    dt = now_dt or datetime.now()
    now_ts = int(dt.timestamp())
    if history_fetcher is None:
        from price_adjustment import fetch_tv_history as history_fetcher
    if buyer is None:
        from tv_paper_trader import execute_paper_buy as buyer

    outcomes: list[dict[str, Any]] = []
    dirty = False
    for sig in pending:
        c1_ts = int(sig["c1_block_ts"])
        c1_close = int(sig.get("c1_close_ts", c1_ts + 300))
        if now_ts < c1_close + 5:
            continue
        if now_ts > c1_close + 1800:
            remove_pending_signal(ledger, sig["id"])
            _record_evaluated_trigger(ledger, sig["code"], sig["symbol"], sig["level"], "EXPIRED", "Tamat tempoh tetingkap C1")
            dirty = True
            outcomes.append({"symbol": sig["symbol"], "status": "EXPIRED"})
            continue

        candles = history_fetcher(sig["code"], "5", 3, adjusted=True)
        bar = find_5m_candle(candles, c1_ts)
        if bar is None:
            if now_ts >= c1_close + 360:
                remove_pending_signal(ledger, sig["id"])
                _record_evaluated_trigger(ledger, sig["code"], sig["symbol"], sig["level"], "BAR_MISSING", "Data lilin 5m C1 tidak diterima")
                dirty = True
                outcomes.append({"symbol": sig["symbol"], "status": "BAR_MISSING"})
            continue

        max_touch = float(sig.get("target_high", sig["touch_price"]))
        prior_touch = has_earlier_touch_5m(candles, c1_ts, max_touch)
        if prior_touch is not None:
            remove_pending_signal(ledger, sig["id"])
            note = f"Bukan lilin sentuhan pertama hari ini (sudah sentuh @ {prior_touch['time_str']} L=RM{prior_touch['l']:.3f})"
            _record_evaluated_trigger(ledger, sig["code"], sig["symbol"], sig["level"], "NOT_FIRST_TOUCH", note)
            save_paper_trades(ledger, store_path)
            dirty = False
            outcomes.append({"symbol": sig["symbol"], "status": "NOT_FIRST_TOUCH", "prior": prior_touch, "note": note})
            continue

        raw_line = sig.get("line_val")
        support_line = float(raw_line) if raw_line is not None else float(sig.get("touch_price", 0.0))
        rej = check_5m_candle_rejection(
            bar,
            support_line=support_line,
            require_close_above_line=bool(config.get("require_close_above_line", True)),
        )
        remove_pending_signal(ledger, sig["id"])
        if not rej["rejected"]:
            reason_txt = rej.get("fail_reason") or f"Tiada lower shadow (C={rej['c']:.3f}, L={rej['l']:.3f})"
            note = f"Dibatalkan pada C1 {rej['c1_time_str']}: {reason_txt}"
            _record_evaluated_trigger(ledger, sig["code"], sig["symbol"], sig["level"], "NO_REJECTION", note)
            save_paper_trades(ledger, store_path)
            dirty = False
            outcomes.append({"symbol": sig["symbol"], "status": "NO_REJECTION", "c1": rej, "note": note})
            continue

        save_paper_trades(ledger, store_path)
        dirty = False
        entry_px = price_fetcher(sig["code"]) if price_fetcher else bar["c"]
        buy_px = float(entry_px) if entry_px else float(bar["c"])
        counter = {"code": sig["code"], "symbol": sig["symbol"], "level": sig["level"], "kajian_lulus": sig.get("kajian_lulus")}
        decision = evaluate_setup_beli(
            counter, buy_px, lulus_kajian_keys, cfg=config, store=ledger, now_dt=dt, check_session=check_session
        )
        if decision["should_execute"]:
            res = buyer(sig["symbol"], sig["code"], sig["level"], decision, c1_info=rej)
            status = "EXECUTED" if res.get("ok") else "ERROR"
            if res.get("trade"):
                ledger = load_paper_trades(store_path)
            _record_evaluated_trigger(ledger, sig["code"], sig["symbol"], sig["level"], status, res.get("message", res.get("error", "")))
            save_paper_trades(ledger, store_path)
            outcomes.append({"symbol": sig["symbol"], "status": status, "c1": rej, "result": res})
        else:
            note = ", ".join(decision["reasons"])
            _record_evaluated_trigger(ledger, sig["code"], sig["symbol"], sig["level"], "BLOCKED_C2", note)
            save_paper_trades(ledger, store_path)
            outcomes.append({"symbol": sig["symbol"], "status": "BLOCKED_C2", "c1": rej, "reasons": decision["reasons"]})

    if dirty:
        save_paper_trades(ledger, store_path)
    return outcomes


def log_trigger_result(symbol: str, res: dict[str, Any]) -> None:
    """Print concise console audit message for Paper Trade trigger handling."""
    st = res.get("status", "")
    if st == "QUEUED_C1":
        sig = res["signal"]
        print(f"[PAPER-TRADE] {symbol} ({sig['level']}) @ RM{sig['touch_price']:.3f} -> menunggu penutupan C1 (5m).")
    elif st == "ALREADY_TRIGGERED":
        print(f"[PAPER-TRADE] {symbol} diabaikan (sentuhan pertama sudah dinilai sebelum ini).")
    elif st == "EXECUTED":
        print(f"[PAPER-TRADE] {symbol} -> {res['result'].get('message', 'OK')}")
    elif st == "BLOCKED":
        print(f"[PAPER-TRADE] {symbol} disekat: {', '.join(res['decision'].get('reasons', []))}")
    elif st == "ERROR":
        print(f"[PAPER-TRADE] {symbol} ralat: {res.get('result', {}).get('error', 'Unknown')}")


def run_pending_paper_checks(lulus_kajian_keys: set[tuple[str, str]], price_fetcher: Any) -> None:
    """Check closed 5m C1 queues on monitor cycle and log outcomes safely."""
    try:
        for out in process_pending_c2_signals(lulus_kajian_keys=lulus_kajian_keys, price_fetcher=price_fetcher):
            sym, st = out.get("symbol", ""), out.get("status", "")
            if st == "EXECUTED":
                print(f"[PAPER-TRADE C2] {sym} sah rejection -> {out['result'].get('message', 'OK')}")
            elif st == "NO_REJECTION":
                c1 = out["c1"]
                reason = out.get("note") or c1.get("fail_reason") or f"tiada lower shadow: C={c1['c']:.3f}, L={c1['l']:.3f}"
                print(f"[PAPER-TRADE C1] {sym} DITOLAK ({reason})")
            elif st == "NOT_FIRST_TOUCH":
                print(f"[PAPER-TRADE C1] {sym} DITOLAK ({out.get('note', 'Bukan sentuhan pertama hari ini')})")
            elif st in ("BLOCKED_C2", "EXPIRED", "ERROR", "BAR_MISSING"):
                print(f"[PAPER-TRADE] {sym} -> {st}: {out.get('reasons') or out.get('result', {}).get('error', '')}")
    except Exception as exc:
        print(f"[!] Ralat semak pending Paper Trade C2: {exc}")
