# Python model of tests/targeted/1092_rehash_order.vu (its expected output); dicts keep insertion order
M = 1 << 64
def s64(v):
    v %= M
    return v - M if v >= 1 << 63 else v
def lcg(x): return s64(x * 6364136223846793005 + 1442695040888963407)
def tmod(a, b):  # Vu's %: truncated, like C
    r = abs(a) % abs(b)
    return -r if a < 0 else r
def tdiv(a, b):
    q = abs(a) // abs(b)
    return -q if (a < 0) != (b < 0) else q
def mix(h, x): return tmod(h * 1000003 + x, 4294967291)
m = {}; x = 9; order = []
for i in range(200000):
    x = lcg(x); k = x >> 30
    m[k] = i; order.append(k)
    if i % 4 == 3: m.pop(order[i - 2], None)
for i in range(100000):
    if i % 3 == 0:
        m.pop(order[i], None); m[order[i]] = -i
h = 0; n = 0
for k, v in m.items():
    h = mix(mix(h, tmod(k, 1000000007)), v + 300000); n += 1
found = sum(1 for i in range(200000) if order[i] in m)
s = {}
for i in range(150000):
    s[i * 7919 % 1000003] = f"v{i}"
    if i % 5 == 0: s.pop((i // 2) * 7919 % 1000003, None)
hs = 0; ns = 0
for k, v in s.items():
    hs = mix(mix(hs, k), len(v)); ns += 1
b = {}; bk = 0
for i in range(40):
    b[(i * 37) % 256] = i % 2 == 0
    if i % 6 == 5: b.pop(((i - 3) * 37) % 256, None)
for k, v in b.items(): bk = mix(bk, k * 2 + (1 if v else 0))
allm = {}
for i in range(256): allm[255 - i] = True
first = True; prev = 256
for k in allm:
    if k != prev - 1: first = False
    prev = k
print(f"{n} {tdiv(found, 2)} {h} | {ns} {hs} | {len(b)} {tmod(bk, 100)} | {len(allm)} {'true' if first else 'false'}")
