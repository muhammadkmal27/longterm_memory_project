from find_fresh_setups_v2 import get_history_candles, calculate_bb

codes = ["2607", "0375", "0233", "5211", "7095", "6599"]

for c in codes:
    w_c, m_c = get_history_candles(c)
    w_bb = calculate_bb(w_c) if w_c else None
    m_bb = calculate_bb(m_c) if m_c else None
    print(f"\n====================== CODE: {c} ======================")
    if m_bb:
        print(f"Monthly: Close={m_bb['current_close']}, Low={m_bb['current_low']}, MidBB={m_bb['mid_bb']}, LowerBB={m_bb['lower_bb']}, UpperBB={m_bb['upper_bb']}")
        print(f"Past 6 Month Lows:  {m_bb['lows'][-6:]}")
        print(f"Past 6 Month Highs: {m_bb['highs'][-6:]}")
    if w_bb:
        print(f"Weekly:  Close={w_bb['current_close']}, Low={w_bb['current_low']}, MidBB={w_bb['mid_bb']}, LowerBB={w_bb['lower_bb']}")
        print(f"Past 6 Week Lows:   {w_bb['lows'][-6:]}")
