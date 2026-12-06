import json

with open("fresh_setups_v2.json") as f:
    data = json.load(f)

print(f"Total setups found: {len(data)}")

# Filter price >= 0.25, drop_pct <= -25.0
filtered = [d for d in data if d["price"] >= 0.25 and d["drop_pct"] <= -25.0]

kitaran_a_dekat = [d for d in filtered if "Kitaran A" in d["kitaran"] and "Dah Dekat" in d["status_jarak"]]
kitaran_a_jauh = [d for d in filtered if "Kitaran A" in d["kitaran"] and "Masih Jauh" in d["status_jarak"]]

kitaran_b_dekat = [d for d in filtered if "Kitaran B" in d["kitaran"] and "Dah Dekat" in d["status_jarak"]]
kitaran_b_jauh = [d for d in filtered if "Kitaran B" in d["kitaran"] and "Masih Jauh" in d["status_jarak"]]

print("\n" + "=" * 110)
print("⭐ KITARAN A: DARI UPPER BB MENUJU MID BB (DAH DEKAT < 8%)")
print("=" * 110)
print(f"{'KOD':<6} {'TICKER':<10} {'HARGA':<8} {'DROP %':<8} {'SETUP':<22} {'MID BB':<10} {'BAKI JARAK':<18} {'SEKTOR'}")
print("-" * 110)
for s in kitaran_a_dekat[:10]:
    print(f"{s['code']:<6} {s['ticker']:<10} RM{s['price']:<6.3f} {s['drop_pct']:<7}% {s['setup_type']:<22} RM{s['target_line']:<8.3f} +{s['dist_pct']}% (+RM{s['rem_cents']:.3f})   {s['sector']}")

print("\n" + "=" * 110)
print("⭐ KITARAN A: DARI UPPER BB MENUJU MID BB (MASIH JAUH 8% - 25% — RADAR PERSEDIAAN)")
print("=" * 110)
print(f"{'KOD':<6} {'TICKER':<10} {'HARGA':<8} {'DROP %':<8} {'SETUP':<22} {'MID BB':<10} {'BAKI JARAK':<18} {'SEKTOR'}")
print("-" * 110)
for s in kitaran_a_jauh[:10]:
    print(f"{s['code']:<6} {s['ticker']:<10} RM{s['price']:<6.3f} {s['drop_pct']:<7}% {s['setup_type']:<22} RM{s['target_line']:<8.3f} +{s['dist_pct']}% (+RM{s['rem_cents']:.3f})   {s['sector']}")

print("\n" + "=" * 110)
print("⭐ KITARAN B: DARI MID BB MENUJU LOWER BB (TERJUN BEBAS BERSIH TANPA SHADOW LAMPAU — DAH DEKAT)")
print("=" * 110)
print(f"{'KOD':<6} {'TICKER':<10} {'HARGA':<8} {'DROP %':<8} {'SETUP':<22} {'LOWER BB':<10} {'BAKI JARAK':<18} {'SEKTOR'}")
print("-" * 110)
for s in kitaran_b_dekat[:10]:
    print(f"{s['code']:<6} {s['ticker']:<10} RM{s['price']:<6.3f} {s['drop_pct']:<7}% {s['setup_type']:<22} RM{s['target_line']:<8.3f} +{s['dist_pct']}% (+RM{s['rem_cents']:.3f})   {s['sector']}")

print("\n" + "=" * 110)
print("⭐ KITARAN B: DARI MID BB MENUJU LOWER BB (TERJUN BEBAS BERSIH TANPA SHADOW LAMPAU — MASIH JAUH)")
print("=" * 110)
print(f"{'KOD':<6} {'TICKER':<10} {'HARGA':<8} {'DROP %':<8} {'SETUP':<22} {'LOWER BB':<10} {'BAKI JARAK':<18} {'SEKTOR'}")
print("-" * 110)
for s in kitaran_b_jauh[:10]:
    print(f"{s['code']:<6} {s['ticker']:<10} RM{s['price']:<6.3f} {s['drop_pct']:<7}% {s['setup_type']:<22} RM{s['target_line']:<8.3f} +{s['dist_pct']}% (+RM{s['rem_cents']:.3f})   {s['sector']}")
