"""Extract 5-minute, Daily, and forward rebound outcome metrics for Fresh Touch events."""

from datetime import datetime
from study_indicators import (
    calc_atr_pct,
    calc_cmf,
    calc_ema_series,
    calc_macd_hist_pct,
    calc_mfi,
    calc_obv_series,
    calc_rsi,
    calc_sma,
    calc_stochastic,
)


def extract_daily_features(d1, touch_ts: int):
    """Compute Daily indicators at exact day of touch without future lookahead."""
    times = d1["t"]
    touch_dt_str = datetime.fromtimestamp(touch_ts).strftime("%Y-%m-%d")
    d_idx = None
    for i, t in enumerate(times):
        if datetime.fromtimestamp(t).strftime("%Y-%m-%d") == touch_dt_str:
            d_idx = i
            break
        if t > touch_ts and d_idx is None:
            d_idx = max(0, i - 1)
            break
    if d_idx is None:
        d_idx = len(times) - 1
    if d_idx < 35:
        return None

    o = d1["o"][: d_idx + 1]
    h = d1["h"][: d_idx + 1]
    l = d1["l"][: d_idx + 1]
    c = d1["c"][: d_idx + 1]
    v = d1["v"][: d_idx + 1]

    # Note: Use prior completed day for end-of-day volume vs touch-day volume
    vol_sma20 = sum(v[-21:-1]) / 20.0 if len(v) >= 21 else 0.0
    vol_ratio_d = v[-1] / vol_sma20 if vol_sma20 > 0 else 0.0
    vol_ratio_3d = (sum(v[-4:-1]) / 3.0) / vol_sma20 if vol_sma20 > 0 else 0.0

    # Daily Turnover in RM (20d avg)
    turnover_20d = sum(c[i] * v[i] for i in range(-21, -1)) / 20.0 if len(c) >= 21 else 0.0

    # Price & Momentum before/at touch
    rsi14_d = calc_rsi(c, 14)
    rsi14_prev5 = calc_rsi(c[:-5], 14) if len(c) > 20 else None
    mfi14_d = calc_mfi(h, l, c, v, 14)
    cmf20_d = calc_cmf(h, l, c, v, 20)
    stoch_k = calc_stochastic(h, l, c, 14)
    atr14_pct = calc_atr_pct(h, l, c, 14)
    macd_hist_pct, macd_turning_up = calc_macd_hist_pct(c)

    # 10d OBV divergence: price dropped but OBV held/rose
    obv = calc_obv_series(c[-15:], v[-15:])
    price_chg_10d = (c[-1] - c[-11]) / c[-11] * 100.0 if c[-11] > 0 else 0.0
    obv_chg_10d = obv[-1] - obv[-11]
    obv_bull_div = (price_chg_10d < -3.0) and (obv_chg_10d > 0)

    # RSI bullish divergence (price lower than 10d ago, RSI higher than 5-10d ago)
    rsi_prev10 = calc_rsi(c[:-10], 14) if len(c) > 25 else None
    rsi_bull_div = (
        price_chg_10d < -3.0
        and rsi14_d is not None
        and rsi_prev10 is not None
        and rsi14_d > rsi_prev10
    )

    ret_5d = (l[-1] - c[-6]) / c[-6] * 100.0 if len(c) >= 6 and c[-6] > 0 else 0.0
    red_streak = 0
    for k in range(len(c) - 2, max(0, len(c) - 10), -1):
        if c[k] < o[k]:
            red_streak += 1
        else:
            break

    ema50_list = calc_ema_series(c, 50)
    ema50 = ema50_list[-1] if ema50_list else None
    sma200 = calc_sma(c, 200) if len(c) >= 200 else None

    hi90 = max(h[-90:]) if len(h) >= 90 else max(h)
    drop_90d_pct = (l[-1] - hi90) / hi90 * 100.0 if hi90 > 0 else 0.0
    rng_d = h[-1] - l[-1]
    daily_clv = (c[-1] - l[-1]) / rng_d if rng_d > 0 else 0.5

    # Forward daily outcomes (up to 10 trading days after touch day)
    future_slice = min(len(d1["t"]), d_idx + 11)
    avail_days = future_slice - (d_idx + 1)

    return {
        "d_idx": d_idx,
        "touch_date": touch_dt_str,
        "avail_future_days": avail_days,
        "vol_ratio_daily": round(vol_ratio_d, 2),
        "vol_ratio_3d_pre": round(vol_ratio_3d, 2),
        "turnover_20d_rm": round(turnover_20d, 0),
        "rsi14_daily": round(rsi14_d, 1) if rsi14_d is not None else None,
        "rsi14_prev5": round(rsi14_prev5, 1) if rsi14_prev5 is not None else None,
        "mfi14_daily": round(mfi14_d, 1) if mfi14_d is not None else None,
        "cmf20_daily": round(cmf20_d, 3) if cmf20_d is not None else None,
        "stoch_k_daily": round(stoch_k, 1) if stoch_k is not None else None,
        "atr14_pct": round(atr14_pct, 2) if atr14_pct is not None else None,
        "macd_hist_pct": round(macd_hist_pct, 3) if macd_hist_pct is not None else None,
        "macd_turning_up": macd_turning_up,
        "obv_bull_div": obv_bull_div,
        "rsi_bull_div": rsi_bull_div,
        "ret_5d_pre_pct": round(ret_5d, 2),
        "red_streak_pre": red_streak,
        "above_sma200": (c[-1] >= sma200) if sma200 else None,
        "near_ema50_d": (abs(c[-1] - ema50) / ema50 <= 0.04) if ema50 else False,
        "drop_90d_pct": round(drop_90d_pct, 2),
        "daily_clv": round(daily_clv, 2),
    }


def analyze_5m_touch_and_outcome(d5, d1, event_meta, daily_info):
    """Find first 5m candle touching line_val and measure both 5m signals and clean forward rebound."""
    if not d5 or not d5.get("t"):
        return None
    line_val = event_meta["line_val"]
    start_ts = event_meta["bar_start_ts"]
    end_ts = event_meta["bar_end_ts"] + 86399  # Full end day

    times5 = d5["t"]
    touch_i = None
    for i, t in enumerate(times5):
        if start_ts <= t <= end_ts:
            if d5["low"][i] <= line_val * 1.003:
                touch_i = i
                break

    if touch_i is None or touch_i < 25:
        return None

    touch_ts = times5[touch_i]
    touch_dt = datetime.fromtimestamp(touch_ts)
    # Require >= 3 trading days post touch, unless >=10% rebound already verified (like PWRWELL)
    recalc_daily = extract_daily_features(d1, touch_ts)
    if not recalc_daily:
        return None

    # 5-Minute Signals at touch_i (first touch) and next 3 bars (15m reaction)
    win_start = max(0, touch_i - 60)
    h5 = d5["high"][win_start : touch_i + 1]
    l5 = d5["low"][win_start : touch_i + 1]
    c5 = d5["close"][win_start : touch_i + 1]
    v5 = d5["volume"][win_start : touch_i + 1]

    m5_rsi14 = calc_rsi(c5, 14)
    m5_mfi14 = calc_mfi(h5, l5, c5, v5, 14)
    avg_v5_20 = sum(v5[-21:-1]) / 20.0 if len(v5) >= 21 else 1.0
    m5_vol_spike_touch = v5[-1] / avg_v5_20 if avg_v5_20 > 0 else 0.0

    # 15m (3 bars) immediate reaction from touch_i
    e3 = min(len(times5), touch_i + 4)
    e6 = min(len(times5), touch_i + 7)
    max_v5_15m = max(d5["volume"][touch_i:e3])
    m5_vol_spike_15m = max_v5_15m / avg_v5_20 if avg_v5_20 > 0 else 0.0

    rng_t = d5["high"][touch_i] - d5["low"][touch_i]
    m5_touch_clv = (d5["close"][touch_i] - d5["low"][touch_i]) / rng_t if rng_t > 0 else 0.5

    green_v, tot_v = 0.0, 0.0
    for j in range(touch_i, e6):
        tot_v += d5["volume"][j]
        if d5["close"][j] >= d5["open"][j]:
            green_v += d5["volume"][j]
    m5_green_vol_30m = (green_v / tot_v * 100.0) if tot_v > 0 else 0.0

    pre_h = max(d5["high"][max(0, touch_i - 6) : touch_i])
    m5_flush_30m = (line_val - pre_h) / pre_h * 100.0 if pre_h > 0 else 0.0

    # Measure Forward Outcome over 5 trading days & 10 trading days using Daily+5m
    entry_price = min(line_val, d5["open"][touch_i]) if d5["open"][touch_i] <= line_val * 1.005 else line_val
    max_ts_10d = touch_ts + 15 * 86400  # ~10 trading days calendar span
    max_ts_5d = touch_ts + 7 * 86400    # ~5 trading days calendar span

    # Track 5m bars cleanly from touch_i
    peak_5d, dd_5d = entry_price, 0.0
    peak_10d, dd_10d = entry_price, 0.0
    clean_peak_before_sl = entry_price
    sl_hit = False
    peak_ts = touch_ts

    for j in range(touch_i, len(times5)):
        tj = times5[j]
        if tj > max_ts_10d:
            break
        hj = d5["high"][j]
        lj = d5["low"][j]

        dd_now = (lj - entry_price) / entry_price * 100.0
        if not sl_hit and dd_now <= -8.0:
            sl_hit = True
        if not sl_hit and hj > clean_peak_before_sl:
            clean_peak_before_sl = hj
            peak_ts = tj

        if tj <= max_ts_5d:
            peak_5d = max(peak_5d, hj)
            dd_5d = min(dd_5d, dd_now)
        peak_10d = max(peak_10d, hj)
        dd_10d = min(dd_10d, dd_now)

    clean_reb_pct = (clean_peak_before_sl - entry_price) / entry_price * 100.0
    raw_reb_5d = (peak_5d - entry_price) / entry_price * 100.0
    raw_reb_10d = (peak_10d - entry_price) / entry_price * 100.0

    if recalc_daily["avail_future_days"] < 3 and clean_reb_pct < 10.0:
        return None  # Too recent and outcome still unfolding

    hours_to_peak = (peak_ts - touch_ts) / 3600.0
    if clean_reb_pct >= 10.0:
        outcome_group = "WIN_10PLUS"
    elif clean_reb_pct >= 4.0:
        outcome_group = "NEAR_4_TO_9"
    else:
        outcome_group = "FAIL_UNDER_4"

    return {
        **event_meta,
        **recalc_daily,
        "touch_time": touch_dt.strftime("%Y-%m-%d %H:%M"),
        "touch_hour": touch_dt.hour,
        "entry_price": round(entry_price, 4),
        "m5_rsi14": round(m5_rsi14, 1) if m5_rsi14 is not None else None,
        "m5_mfi14": round(m5_mfi14, 1) if m5_mfi14 is not None else None,
        "m5_vol_spike_touch": round(m5_vol_spike_touch, 2),
        "m5_vol_spike_15m": round(m5_vol_spike_15m, 2),
        "m5_touch_clv": round(m5_touch_clv, 2),
        "m5_green_vol_30m": round(m5_green_vol_30m, 1),
        "m5_flush_30m_pct": round(m5_flush_30m, 2),
        "clean_rebound_pct": round(clean_reb_pct, 2),
        "raw_rebound_5d_pct": round(raw_reb_5d, 2),
        "raw_rebound_10d_pct": round(raw_reb_10d, 2),
        "max_dd_5d_pct": round(dd_5d, 2),
        "max_dd_10d_pct": round(dd_10d, 2),
        "hours_to_peak": round(hours_to_peak, 1),
        "outcome_group": outcome_group,
    }
