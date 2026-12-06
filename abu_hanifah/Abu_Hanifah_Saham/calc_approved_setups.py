from calc_bb_exact import get_aggregated_bb

approved = [
    ('0267', 'ECA', 'Lower BB Weekly', 'W', 'lower_bb'),
    ('0251', 'SFPTECH', 'Mid BB Monthly', 'M', 'mid_bb'),
    ('7544', 'QUALITY', 'Lower BB Weekly', 'W', 'lower_bb'),
    ('4243', 'WTK', 'Lower BB Weekly', 'W', 'lower_bb'),
    ('6742', 'YTLPOWR', 'Lower BB Weekly', 'W', 'lower_bb'),
    ('3794', 'MCEMENT', 'Lower BB Weekly', 'W', 'lower_bb'),
]

print(f"{'KOD':<6} {'SIMBOL':<10} {'HARGA':<8} {'LOW':<8} {'GARISAN':<12} {'ARAS TEKNIKAL'}")
print("-" * 60)
for code, sym, desc, tf, key in approved:
    res = get_aggregated_bb(code)
    d = res['weekly'] if tf == 'W' else res['monthly']
    line = d[key]
    price = d['last_close']
    low = d['last_low']
    print(f"{code:<6} {sym:<10} RM{price:<6.3f} RM{low:<6.3f} RM{line:<10.3f} {desc}")
