"""Writes bench/rtscan/docs.txt: 256 different orders (bench/http's shape), each pretty-printed with a
different indentation (2 or 4 spaces, tabs, or compact) and with strings of varied lengths, one
document per record, records separated by a 0x1E byte. Deterministic (seeded)."""
import json, random
r = random.Random(1)
words = ["alpha", "Bravo", "charlie-delta", "e", "foxtrot golf hotel", "india", "Juliett Kilo Lima Mike", "no", "oscar_papa"]
def s(n): return " ".join(r.choice(words) for _ in range(n))
out = []
for d in range(256):
    o = {"id": "ord-%d-%s" % (d, s(1)), "created": "2026-11-%02dT10:00:00Z" % (1 + d % 28),
         "customer": {"name": s(r.randint(1, 4)), "email": "c%d@example.com" % d, "tier": r.choice(["gold", "silver"]),
                      "address": {"street": s(r.randint(2, 6)), "city": s(1), "zip": "%05d" % r.randint(0, 99999)}},
         "coupon": r.choice([None, "SAVE%d" % r.randint(5, 30)]),
         "notes": s(r.randint(0, 30)),
         "items": [{"sku": "SKU-%06d" % r.randint(0, 999999), "name": s(r.randint(1, 5)), "qty": r.randint(1, 9),
                    "price_cents": r.randint(100, 99999), "gift": r.choice([True, False, None]),
                    "tags": [s(1) for _ in range(r.randint(0, 4))]} for _ in range(r.randint(3, 40))]}
    ind = r.choice([2, 4, "\t", None])
    out.append(json.dumps(o, indent=ind))
open("bench/rtscan/docs.txt", "w").write("\x1e".join(out))
