import json

with open("approaching_candidates.json") as f:
    data = json.load(f)

print(f"Total approaching candidates found: {len(data)}")

# Categorize into:
# 1. Lower BB Weekly
# 2. Mid BB Monthly
# 3. Lower BB Monthly

weekly_setups = [d for d in data if d["setup_name"] == "Lower BB Weekly"]
mid_monthly_setups = [d for d in data if d["setup_name"] == "Mid BB Monthly"]
lower_monthly_setups = [d for d in data if d["setup_name"] == "Lower BB Monthly"]

print("\n" + "=" * 105)
print(f"⭐ PILIHAN 1: LOWER BB WEEKLY (Sedang Menghampiri, Belum Sentuh - Jarak 0.5% ke 4.5%)")
print("=" * 105)
print(f"{'KOD':<6} {'TICKER':<10} {'HARGA':<8} {'DROP %':<9} {'LOWER BB (W)':<14} {'BAKI JARAK':<18} {'SEKTOR'}")
print("-" * 105)
for s in weekly_setups:
    if s["price"] >= 0.20 and -55.0 <= s["drop_pct"] <= -30.0 and s["dist_pct"] <= 4.5:
        print(f"{s['code']:<6} {s['ticker']:<10} RM{s['price']:<6.3f} {s['drop_pct']:<8}% RM{s['bb_line']:<12.3f} +{s['dist_pct']}% (+RM{s['rem_cents']:.3f})   {s['sector']}")

print("\n" + "=" * 105)
print(f"⭐ PILIHAN 2: MID BB MONTHLY (Sedang Menghampiri, Belum Sentuh Dari Trend Menaik)")
print("=" * 105)
print(f"{'KOD':<6} {'TICKER':<10} {'HARGA':<8} {'DROP %':<9} {'MID BB (M)':<14} {'BAKI JARAK':<18} {'SEKTOR'}")
print("-" * 105)
for s in mid_monthly_setups:
    if s["price"] >= 0.20 and s["dist_pct"] <= 5.0:
        print(f"{s['code']:<6} {s['ticker']:<10} RM{s['price']:<6.3f} {s['drop_pct']:<8}% RM{s['bb_line']:<12.3f} +{s['dist_pct']}% (+RM{s['rem_cents']:.3f})   {s['sector']}")

print("\n" + "=" * 105)
print(f"⭐ PILIHAN 3: LOWER BB MONTHLY (Menghampiri Lantai Utama Bulanan - Gaya WELLCHIP / KOPI)")
print("=" * 105)
print(f"{'KOD':<6} {'TICKER':<10} {'HARGA':<8} {'DROP %':<9} {'LOWER BB (M)':<14} {'BAKI JARAK':<18} {'SEKTOR'}")
print("-" * 105)
for s in lower_monthly_setups:
    if s["price"] >= 0.20 and -55.0 <= s["drop_pct"] <= -30.0 and s["dist_pct"] <= 5.0:
        print(f"{s['code']:<6} {s['ticker']:<10} RM{s['price']:<6.3f} {s['drop_pct']:<8}% RM{s['bb_line']:<12.3f} +{s['dist_pct']}% (+RM{s['rem_cents']:.3f})   {s['sector']}")
