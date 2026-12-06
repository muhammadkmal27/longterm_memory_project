import json

with open("journey_candidates.json") as f:
    data = json.load(f)

print(f"Total journey candidates found: {len(data)}")

# Filter strong candidates: price >= 0.20, drop_pct <= -25%
filtered = [d for d in data if d["price"] >= 0.20 and d["drop_pct"] <= -25.0]

# Split into:
# 1. Kitaran A: Upper BB -> Mid BB (Monthly & Weekly)
# 2. Kitaran B: Mid BB -> Lower BB (Monthly & Weekly)

kitaran_a = [d for d in filtered if "Kitaran A" in d["kitaran"]]
kitaran_b = [d for d in filtered if "Kitaran B" in d["kitaran"]]

print("\n" + "=" * 110)
print("⭐ KITARAN A: DARI UPPER BB MENUJU MID BB (PULLBACK FRESH DARI PUNCAK KENAIKAN - GAYA SAMCHEM)")
print("=" * 110)
print(f"{'KOD':<6} {'TICKER':<10} {'HARGA':<8} {'DROP %':<8} {'SETUP':<26} {'MID BB':<10} {'JARAK':<16} {'SEKTOR'}")
print("-" * 110)
for s in kitaran_a[:15]:
    print(f"{s['code']:<6} {s['ticker']:<10} RM{s['price']:<6.3f} {s['drop_pct']:<7}% {s['setup_type']:<26} RM{s['target_line']:<8.3f} {s['status_jarak']:<12} (+{s['dist_pct']}%)  {s['sector']}")

print("\n" + "=" * 110)
print("⭐ KITARAN B: DARI MID BB MENUJU LOWER BB (TERJUN BEBAS FRESH MENUJU LANTAI - GAYA NATGATE)")
print("=" * 110)
print(f"{'KOD':<6} {'TICKER':<10} {'HARGA':<8} {'DROP %':<8} {'SETUP':<26} {'LOWER BB':<10} {'JARAK':<16} {'SEKTOR'}")
print("-" * 110)
for s in kitaran_b[:15]:
    print(f"{s['code']:<6} {s['ticker']:<10} RM{s['price']:<6.3f} {s['drop_pct']:<7}% {s['setup_type']:<26} RM{s['target_line']:<8.3f} {s['status_jarak']:<12} (+{s['dist_pct']}%)  {s['sector']}")
