# Python model of tests/targeted/1072_prefetch_missing.vu (its first line of output)
M = 1 << 64
def s64(v):
    v %= M
    return v - M if v >= 1 << 63 else v
def lcg(x): return s64(x * 6364136223846793005 + 1442695040888963407)
m = {}; names = {}; x = 11; keys = []
for i in range(300000):
    x = lcg(x); m[x >> 24] = i % 7; names[x >> 24] = f"n{i % 100}"; keys.append(x >> 24)
probe = [keys[i] if i % 2 == 0 else -i for i in range(300000)]
c = sum(len(names[k]) for k in probe if k in names)
n = sum(m.get(k, -1) for k in probe)
m[-5] = n
print(c, n, m[-5])
