from scan_approaching_ai import get_history_candles, calculate_bb

symbols = ["5789", "7088", "7216", "5024", "1619", "2674", "5084", "6888", "5147", "5315", "5132", "5878"]

for sym in symbols:
    w_c, m_c = get_history_candles(sym)
    w_bb = calculate_bb(w_c)
    m_bb = calculate_bb(m_c)
    print(f"\n--- SYMBOL: {sym} ---")
    if w_bb:
        print(f"Weekly: Close={w_bb['current_close']}, Low={w_bb['current_low']}, LowerBB={w_bb['lower_bb']}, MidBB={w_bb['mid_bb']}")
        print(f"Weekly Touched LowerBB? {'YES (INVALID)' if w_bb['current_low'] <= w_bb['lower_bb'] else 'NO (VALID APPROACHING)'}")
    if m_bb:
        print(f"Monthly: Close={m_bb['current_close']}, Low={m_bb['current_low']}, LowerBB={m_bb['lower_bb']}, MidBB={m_bb['mid_bb']}")
        print(f"Monthly Touched LowerBB? {'YES' if m_bb['current_low'] <= m_bb['lower_bb'] else 'NO (VALID APPROACHING)'}")
        print(f"Monthly Touched MidBB? {'YES' if m_bb['current_low'] <= m_bb['mid_bb'] else 'NO (VALID APPROACHING)'}")
