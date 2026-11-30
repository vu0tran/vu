# Python model of tests/targeted/1160_reorder_int_sums.vu (prints its expected line)
M = (1 << 64) - 1
def lcg(x): return (x * 6364136223846793005 + 1442695040888963407) & M
def key(x): return (x - (1 << 64) if x >> 63 else x) >> 20
n = 4200000
m = {}
x = 12345
for i in range(n):
    x = lcg(x); m[key(x)] = i * 3 - 5000000
keys = []; y = 12345
for i in range(n):
    if i % 2 == 0: y = lcg(y); keys.append(key(y))
    else: x = lcg(x); keys.append(key(x))
hits = []; z = 12345
for i in range(n):
    z = lcg(z); hits.append(key(z))
def sg(lo, hi): return 7 + sum(m.get(keys[i], -3) for i in range(lo, hi))
a = sg(0, len(keys)); b = sg(5, len(keys) - 3); c = -sum(m[k] for k in hits); d = 2 * sum(1 for k in keys if k in m)
print(a, b, c, d, sg(1000, 101000), sg(0, 63), sg(10, 10), 7, "true true true true")
