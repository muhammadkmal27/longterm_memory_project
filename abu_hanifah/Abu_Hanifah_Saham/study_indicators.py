"""Technical indicators and rolling Bollinger Band utilities for historical study."""

from datetime import datetime
import math


def calc_sma(values, period):
    if len(values) < period:
        return None
    return sum(values[-period:]) / period


def calc_ema_series(values, period):
    if len(values) < period:
        return []
    k = 2.0 / (period + 1)
    ema = [sum(values[:period]) / period]
    for v in values[period:]:
        ema.append(v * k + ema[-1] * (1.0 - k))
    return ema


def calc_rsi(closes, period=14):
    if len(closes) < period + 1:
        return None
    gains, losses = [], []
    for i in range(1, len(closes)):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0.0))
        losses.append(max(-diff, 0.0))
    avg_g = sum(gains[:period]) / period
    avg_l = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        avg_g = (avg_g * (period - 1) + gains[i]) / period
        avg_l = (avg_l * (period - 1) + losses[i]) / period
    if avg_l == 0:
        return 100.0
    return 100.0 - (100.0 / (1.0 + avg_g / avg_l))


def calc_mfi(highs, lows, closes, vols, period=14):
    if len(closes) < period + 1:
        return None
    tp = [(h + l + c) / 3.0 for h, l, c in zip(highs, lows, closes)]
    pos_mf, neg_mf = 0.0, 0.0
    for i in range(len(tp) - period, len(tp)):
        rmf = tp[i] * vols[i]
        if tp[i] > tp[i - 1]:
            pos_mf += rmf
        elif tp[i] < tp[i - 1]:
            neg_mf += rmf
    if neg_mf == 0:
        return 100.0 if pos_mf > 0 else 50.0
    return 100.0 - (100.0 / (1.0 + pos_mf / neg_mf))


def calc_cmf(highs, lows, closes, vols, period=20):
    if len(closes) < period:
        return None
    mfv_sum, vol_sum = 0.0, 0.0
    for i in range(len(closes) - period, len(closes)):
        rng = highs[i] - lows[i]
        mult = ((closes[i] - lows[i]) - (highs[i] - closes[i])) / rng if rng > 0 else 0.0
        mfv_sum += mult * vols[i]
        vol_sum += vols[i]
    return (mfv_sum / vol_sum) if vol_sum > 0 else 0.0


def calc_stochastic(highs, lows, closes, k_period=14):
    if len(closes) < k_period:
        return None
    hh = max(highs[-k_period:])
    ll = min(lows[-k_period:])
    if hh == ll:
        return 50.0
    return (closes[-1] - ll) / (hh - ll) * 100.0


def calc_atr_pct(highs, lows, closes, period=14):
    if len(closes) < period + 1 or closes[-1] <= 0:
        return None
    trs = []
    for i in range(len(closes) - period, len(closes)):
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
        trs.append(tr)
    return (sum(trs) / period) / closes[-1] * 100.0


def calc_macd_hist_pct(closes):
    if len(closes) < 35 or closes[-1] <= 0:
        return None, None
    ema12 = calc_ema_series(closes, 12)
    ema26 = calc_ema_series(closes, 26)
    offset = len(ema12) - len(ema26)
    macd_line = [ema12[offset + i] - ema26[i] for i in range(len(ema26))]
    if len(macd_line) < 10:
        return None, None
    sig = calc_ema_series(macd_line, 9)
    hist_now = macd_line[-1] - sig[-1]
    hist_prev = macd_line[-2] - sig[-2]
    return (hist_now / closes[-1] * 100.0), (hist_now > hist_prev)


def calc_obv_series(closes, vols):
    obv = [0.0]
    for i in range(1, len(closes)):
        if closes[i] > closes[i - 1]:
            obv.append(obv[-1] + vols[i])
        elif closes[i] < closes[i - 1]:
            obv.append(obv[-1] - vols[i])
        else:
            obv.append(obv[-1])
    return obv


def compute_rolling_bb_bars(candle_dict, period=20):
    sorted_keys = sorted(candle_dict.keys())
    if len(sorted_keys) < period + 2:
        return []
    bars = []
    for i in range(period, len(sorted_keys) + 1):
        win = [candle_dict[sorted_keys[j]]["close"] for j in range(i - period, i)]
        sma = sum(win) / period
        std = math.sqrt(sum((x - sma) ** 2 for x in win) / period)
        k = sorted_keys[i - 1]
        c_bar = candle_dict[k]
        bars.append({
            "key": k,
            "start_ts": c_bar["start_ts"],
            "end_ts": c_bar["end_ts"],
            "open": c_bar["open"],
            "high": c_bar["high"],
            "low": c_bar["low"],
            "close": c_bar["close"],
            "vol": c_bar["vol"],
            "mid_bb": sma,
            "lower_bb": sma - 2.0 * std,
            "upper_bb": sma + 2.0 * std,
            "prev19_closes": win[:-1],
        })
    return bars


def aggregate_ohlc_tf(d1: dict) -> tuple[dict, dict]:
    """Aggregate TradingView daily OHLC dictionary into Weekly and Monthly candle maps."""
    weekly, monthly = {}, {}
    for t, o, h, l, c, v in zip(d1["t"], d1["o"], d1["h"], d1["l"], d1["c"], d1["v"]):
        dt = datetime.fromtimestamp(t)
        for bucket, key in ((weekly, dt.isocalendar()[:2]), (monthly, (dt.year, dt.month))):
            if key not in bucket:
                bucket[key] = {"open": o, "high": h, "low": l, "close": c, "vol": v, "start_ts": t, "end_ts": t}
            else:
                bucket[key]["high"] = max(bucket[key]["high"], h)
                bucket[key]["low"] = min(bucket[key]["low"], l)
                bucket[key]["close"] = c
                bucket[key]["vol"] += v
                bucket[key]["end_ts"] = t
    return weekly, monthly
