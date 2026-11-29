# Python model of tests/targeted/1074_prefetch_places.vu (its expected output)
M = 1 << 64
def s64(v):
    v %= M
    return v - M if v >= 1 << 63 else v
def lcg(x): return s64(x * 6364136223846793005 + 1442695040888963407)
def hits(m, ks): return sum(1 for k in ks if k in m)
def task_side(seed):
    m = {}; ks = []; x = seed
    for i in range(300000):
        x = lcg(x); m[x >> 24] = 1
        if i % 2 == 0: ks.append(x >> 24)
    return sum(m.get(k, 0) for k in ks)
a = {}; b = {}; x = 13; keys = []
for i in range(300000):
    x = lcg(x); a[x >> 24] = i
    if i % 2 == 0: b[x >> 24] = "v"
    keys.append(x >> 24)
n1 = hits(a, keys); n2 = hits(b, keys) + n1 // 2
both = sum(1 for k in keys if k in a and k in b)
only = sum(1 for k in keys if a.get(k, -1) >= 0)
outer = [keys[i * 7] for i in range(20)]
nested = 0
for k in outer:
    for j in keys:
        if j == k and j in a: nested += 1
    if k in a: nested += 1
shadow = hits(a, keys) // 4
via = hits(a, keys) * 3 // 4
lit = [keys[0], keys[1], -1, keys[2]]
print(f"{n1} {n2} | {both} {only} | {nested} | {shadow} | {via} | {task_side(29)} | {hits(a, lit)}")
