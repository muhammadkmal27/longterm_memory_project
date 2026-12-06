from calc_bb_exact import get_aggregated_bb

targets = [
    ('0217', 'PWRWELL', 'Mid BB Monthly', 'M', 'mid_bb'),
    ('0339', 'CBHB', 'Mid BB Monthly', 'M', 'mid_bb'),
    ('0339', 'CBHB', 'Lower BB Weekly', 'W', 'lower_bb'),
    ('0292', 'JTGROUP', 'Mid BB Monthly', 'M', 'mid_bb'),
    ('0292', 'JTGROUP', 'Lower BB Weekly', 'W', 'lower_bb'),
    ('0270', 'NATGATE', 'Mid BB Monthly', 'M', 'mid_bb'),
    ('0270', 'NATGATE', 'Lower BB Weekly', 'W', 'lower_bb'),
    ('0245', 'MNHLDG', 'Mid BB Monthly', 'M', 'mid_bb'),
    ('5325', 'WELLCHIP', 'Lower BB Monthly', 'M', 'lower_bb'),
    ('0338', 'KOPI', 'Lower BB Monthly', 'M', 'lower_bb'),
]

print(f"{'KOD':<6} {'SIMBOL':<10} {'HARGA':<8} {'ARAS SASARAN':<18} {'GARISAN SEBENAR':<17} {'STATUS SENTUHAN'}")
print("-" * 80)
for code, sym, desc, tf, key in targets:
    res = get_aggregated_bb(code)
    tf_data = res['weekly'] if tf == 'W' else res['monthly']
    line_val = tf_data[key]
    price = tf_data['last_close']
    low = tf_data['last_low']
    diff = round(price - line_val, 3)
    diff_pct = round((diff / line_val) * 100, 1)
    
    # Touch logic: did Low touch the line or is price at line within 0.5%?
    if key == 'lower_bb':
        touched = (low <= line_val) or (abs(price - line_val) <= 0.005)
    else: # mid_bb
        touched = (low <= line_val <= tf_data['last_high']) or (abs(price - line_val) <= 0.005)
        
    status_str = "🔥 DAH SENTUH!" if touched else f"Belum (Kurang RM{diff:+.3f} / {diff_pct:+.1f}%)"
    print(f"{code:<6} {sym:<10} RM{price:<6.3f} {desc:<18} RM{line_val:<15.3f} {status_str}")
