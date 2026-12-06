"""Configuration loader, Bursa sizing, R:R bracket math, and JSON store for Paper Trading."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP
import json
import re
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
SETUP_BELI_FILE = BASE_DIR / "setup_beli.md"
PAPER_TRADES_FILE = BASE_DIR / "paper_trades.json"

DEFAULT_STORE: dict[str, Any] = {
    "account_name": "Stock Paper Trade BBMTF",
    "currency": "MYR",
    "initial_capital": 100000.0,
    "equity": 100000.0,
    "available_funds": 100000.0,
    "realized_pnl": 0.0,
    "unrealized_pnl": 0.0,
    "last_synced": "",
    "trades": [],
    "pending_signals": [],
}


def load_setup_beli_config(path: Path | None = None) -> dict[str, Any]:
    """Parse and validate JSON configuration block inside setup_beli.md."""
    target = path or SETUP_BELI_FILE
    if not target.exists():
        raise FileNotFoundError(f"Setup config not found: {target}")
    text = target.read_text(encoding="utf-8")
    m = re.search(r"```json\s*(\{.*?\})\s*```", text, re.S)
    if not m:
        raise ValueError("Missing ```json ... ``` configuration block inside setup_beli.md.")
    cfg = json.loads(m.group(1))
    if not isinstance(cfg, dict) or not cfg.get("paper_account"):
        raise ValueError("Invalid setup_beli.md configuration schema.")
    return cfg


def round_bursa_price(price: float) -> float:
    """Round price to official Bursa Malaysia tick step (0.005 / 0.010 / 0.020)."""
    val = float(price)
    if val <= 0:
        raise ValueError(f"Invalid price for rounding: {price}")
    if val < 1.0:
        step = Decimal("0.005")
    elif val < 10.0:
        step = Decimal("0.010")
    else:
        step = Decimal("0.020")
    q = (Decimal(str(val)) / step).to_integral_value(rounding=ROUND_HALF_UP)
    return float(q * step)


def resolve_sl_tp_percentages(cfg: dict[str, Any]) -> tuple[float | None, float | None]:
    """Derive (stop_loss_pct, take_profit_pct) from setup_beli.md settings."""
    sl = cfg.get("stop_loss_pct")
    tp = cfg.get("take_profit_pct")
    rr = cfg.get("risk_reward_ratio")
    sl_val = float(sl) if sl is not None else None
    tp_val = float(tp) if tp is not None else None
    if tp_val is None and sl_val is not None and rr is not None:
        tp_val = round(sl_val * float(rr), 4)
    return sl_val, tp_val


def calculate_position_plan(entry_price: float, cfg: dict[str, Any]) -> dict[str, Any]:
    """Compute Bursa board-lot units and bracket Stop Loss / Take Profit prices."""
    entry = float(entry_price)
    if entry <= 0:
        raise ValueError(f"Entry price must be > 0, got {entry_price}")

    lot_size = int(cfg.get("bursa_lot_size", 100))
    if lot_size <= 0 or lot_size % 100 != 0:
        raise ValueError(f"Invalid Bursa lot size: {lot_size}")

    capital_rm = float(cfg.get("capital_per_trade_rm", 10000.0))
    if capital_rm <= 0:
        raise ValueError(f"capital_per_trade_rm must be > 0, got {capital_rm}")

    entry_tick = round_bursa_price(entry)
    lot_cost = Decimal(str(entry_tick)) * Decimal(str(lot_size))
    cap_dec = Decimal(str(capital_rm))
    mode = str(cfg.get("round_lot_mode", "ceil_to_min_capital")).strip().lower()
    use_ceil = mode != "floor" and bool(cfg.get("min_capital_per_trade", True))
    lots = int((cap_dec / lot_cost).to_integral_value(rounding=ROUND_CEILING) if use_ceil else (cap_dec // lot_cost))
    units = lots * lot_size
    if units < lot_size:
        return {
            "valid": False,
            "reason": f"Modal RM{capital_rm:.2f} tidak mencukupi untuk minimum {lot_size} unit pada RM{entry:.3f}",
            "units": 0,
        }

    sl_pct, tp_pct = resolve_sl_tp_percentages(cfg)
    if sl_pct is None or tp_pct is None or sl_pct <= 0 or tp_pct <= 0:
        return {
            "valid": False,
            "reason": "Nisbah Risk & Reward (stop_loss_pct / take_profit_pct) belum ditetapkan di setup_beli.md",
            "units": units,
        }

    sl_price = round_bursa_price(entry_tick * (1.0 - sl_pct / 100.0))
    tp_price = round_bursa_price(entry_tick * (1.0 + tp_pct / 100.0))
    if not (0 < sl_price < entry_tick < tp_price):
        return {
            "valid": False,
            "reason": f"Paras SL/TP tidak sah selepas pembundaran tik: SL={sl_price}, Entry={entry_tick}, TP={tp_price}",
            "units": units,
        }

    est_value = round(entry_tick * units, 2)
    risk_rm = round((entry_tick - sl_price) * units, 2)
    reward_rm = round((tp_price - entry_tick) * units, 2)
    rr_actual = round(reward_rm / risk_rm, 2) if risk_rm > 0 else 0.0
    return {
        "valid": True,
        "entry_price": entry_tick,
        "units": units,
        "lots": lots,
        "est_value_rm": est_value,
        "sl_price": sl_price,
        "tp_price": tp_price,
        "sl_pct": round(sl_pct, 2),
        "tp_pct": round(tp_pct, 2),
        "risk_rm": risk_rm,
        "reward_rm": reward_rm,
        "rr_ratio": rr_actual,
    }


def load_paper_trades(path: Path | None = None) -> dict[str, Any]:
    """Load persisted Paper Trading ledger JSON safely with default account metadata."""
    target = path or PAPER_TRADES_FILE
    if not target.exists():
        data = {
            **DEFAULT_STORE,
            "trades": [],
            "pending_signals": [],
            "last_synced": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        save_paper_trades(data, target)
        return data
    raw = json.loads(target.read_text(encoding="utf-8"))
    merged = {**DEFAULT_STORE, **raw}
    if not isinstance(merged.get("trades"), list):
        merged["trades"] = []
    if not isinstance(merged.get("pending_signals"), list):
        merged["pending_signals"] = []
    return merged


def save_paper_trades(store: dict[str, Any], path: Path | None = None) -> Path:
    """Persist Paper Trading ledger JSON atomically."""
    target = path or PAPER_TRADES_FILE
    store["last_synced"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    target.write_text(json.dumps(store, indent=2, ensure_ascii=False), encoding="utf-8")
    return target


def has_active_position(store: dict[str, Any], ticker: str, code: str | None = None) -> bool:
    """Return True if ticker/code already has an open/pending trade today or open position."""
    sym_u = ticker.strip().upper()
    today_prefix = datetime.now().strftime("%Y-%m-%d")
    for tr in store.get("trades", []):
        same_stock = tr.get("ticker", "").upper() == sym_u or (code and tr.get("code") == code)
        if not same_stock:
            continue
        if tr.get("status") in ("OPEN", "PENDING", "SIMULATED"):
            return True
        if str(tr.get("entry_time", "")).startswith(today_prefix):
            return True
    return False


def upsert_paper_trade(store: dict[str, Any], trade: dict[str, Any]) -> None:
    """Insert or update a paper trade entry in store by trade id."""
    tid = trade["id"]
    for idx, existing in enumerate(store["trades"]):
        if existing.get("id") == tid:
            store["trades"][idx] = {**existing, **trade}
            return
    store["trades"].append(trade)


def close_paper_trade(
    store: dict[str, Any],
    trade_id: str,
    exit_price: float,
    exit_reason: str,
    closed_at: str | None = None,
) -> dict[str, Any] | None:
    """Close an open paper trade and compute realized PnL MYR & percentage."""
    ex = round_bursa_price(exit_price)
    for tr in store.get("trades", []):
        if tr.get("id") == trade_id:
            entry = float(tr["entry_price"])
            units = int(tr["units"])
            pnl_rm = round((ex - entry) * units, 2)
            pnl_pct = round((ex - entry) / entry * 100.0, 2) if entry > 0 else 0.0
            tr.update({
                "status": "CLOSED",
                "exit_price": ex,
                "exit_reason": exit_reason,
                "closed_at": closed_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "pnl_rm": pnl_rm,
                "pnl_pct": pnl_pct,
            })
            return tr
    return None


def has_pending_signal(store: dict[str, Any], code: str, level: str | None = None) -> bool:
    """Return True if a Candle #1 signal for (code, level) is already queued for C2."""
    for sig in store.get("pending_signals", []):
        if str(sig.get("code", "")) == str(code):
            if level is None or str(sig.get("level", "")) == str(level):
                return True
    return False


def upsert_pending_signal(store: dict[str, Any], signal: dict[str, Any]) -> None:
    """Insert or update a pending 5m Candle #1 confirmation record in store."""
    pending = store.setdefault("pending_signals", [])
    sid = signal["id"]
    for idx, existing in enumerate(pending):
        if existing.get("id") == sid:
            pending[idx] = {**existing, **signal}
            return
    pending.append(signal)


def remove_pending_signal(store: dict[str, Any], signal_id: str) -> None:
    """Remove a processed or expired 5m Candle #1 signal from store."""
    store["pending_signals"] = [
        s for s in store.get("pending_signals", []) if s.get("id") != signal_id
    ]

