import json

with open("pure_rolling_setups.json") as f:
    data = json.load(f)

print(f"Total pure rolling setups: {len(data)}")

# Filter price >= 0.25, drop_pct <= -25.0
filtered = [d for d in data if d["price"] >= 0.25 and d["drop_pct"] <= -25.0]

kitaran_a = [d for d in filtered if "Kitaran A" in d["kitaran"]]
kitaran_b = [d for d in filtered if "Kitaran B" in d["kitaran"]]

print("\n" + "=" * 115)
print("⭐ PURE KITARAN A (UPPER BB -> MID BB): ZERO TOUCHES SINCE PEAK")
print("=" * 115)
print(f"{'KOD':<6} {'TICKER':<10} {'HARGA':<8} {'DROP %':<8} {'SETUP':<22} {'MID BB':<10} {'BAKI JARAK':<18} {'SEKTOR'}")
print("-" * 115)
for s in kitaran_a[:12]:
    print(f"{s['code']:<6} {s['ticker']:<10} RM{s['price']:<6.3f} {s['drop_pct']:<7}% {s['setup_type']:<22} RM{s['target_line']:<8.3f} {s['status_jarak']:<12} (+{s['dist_pct']}%)  {s['sector']}")

print("\n" + "=" * 115)
print("⭐ PURE KITARAN B (MID BB -> LOWER BB): ZERO TOUCHES & ZERO SHADOWS IN PAST 12 BARS!")
print("=" * 115)
print(f"{'KOD':<6} {'TICKER':<10} {'HARGA':<8} {'DROP %':<8} {'SETUP':<22} {'LOWER BB':<10} {'BAKI JARAK':<18} {'SEKTOR'}")
print("-" * 115)
for s in kitaran_b[:12]:
    print(f"{s['code']:<6} {s['ticker']:<10} RM{s['price']:<6.3f} {s['drop_pct']:<7}% {s['setup_type']:<22} RM{s['target_line']:<8.3f} {s['status_jarak']:<12} (+{s['dist_pct']}%)  {s['sector']}")
