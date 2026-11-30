# Python model of tests/targeted/1085_prefetch_changed.vu (its expected output)
M = 1 << 64
def s64(v):
    v %= M
    return v - M if v >= 1 << 63 else v
def lcg(x): return s64(x * 6364136223846793005 + 1442695040888963407)
m = {}; x = 5; keys = []
for i in range(60000):
    x = lcg(x); m[x >> 24] = 0
    if i % 2 == 0: keys.append(x >> 24)
twice = keys + keys
seen = ones = 0
for k in twice:
    if m[k] == 1: ones += 1
    m[k] = 1; seen += 1
gone = 0
for k in keys:
    m[k] += 1
    if m[k] == 2: del m[k]
    if k not in m: gone += 1
grew = 0
for k in keys:
    m[k + 1099511627776] = 1
    if (k + 1099511627776) in m: grew += 1
by_fn = 0
for k in keys:
    m[k] = m.get(k, 0) + 1
    by_fn = m[k]
swaps = 0
for k in keys:
    if k in m: swaps += 1
    if swaps == 7: m = {}
print(f"{ones} {seen + ones - 1} {len(m)} {grew + 60000} {by_fn} {swaps} | {gone // 2} {len(keys) // 2} {len(twice) // len(keys)} | {len(keys) + 30}")
