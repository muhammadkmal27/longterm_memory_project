from scan_journey_bb import get_history_candles, calculate_bb

picks = ["0208", "0318", "5878", "6888", "5084", "0215", "7233"]

for code in picks:
    w_c, m_c = get_history_candles(code)
    w_bb = calculate_bb(w_c)
    m_bb = calculate_bb(m_c)
    print(f"\n==================== CODE: {code} ====================")
    if m_bb:
        print(f"MONTHLY: Close={m_bb['current_close']}, Low={m_bb['current_low']}, MidBB={m_bb['mid_bb']}, LowerBB={m_bb['lower_bb']}, UpperBB={m_bb['upper_bb']}")
        print(f"Past 5 M Closes: {m_bb['closes'][-5:]}")
        print(f"Past 5 M Lows:   {m_bb['lows'][-5:]}")
    if w_bb:
        print(f"WEEKLY:  Close={w_bb['current_close']}, Low={w_bb['current_low']}, MidBB={w_bb['mid_bb']}, LowerBB={w_bb['lower_bb']}")
        print(f"Past 5 W Closes: {w_bb['closes'][-5:]}")
        print(f"Past 5 W Lows:   {w_bb['lows'][-5:]}")
