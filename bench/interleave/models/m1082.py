# Python model of tests/targeted/1082_prefetch_order.vu (its expected output)
M = 1 << 64
def s64(v):
    v %= M
    return v - M if v >= 1 << 63 else v
def lcg(x): return s64(x * 6364136223846793005 + 1442695040888963407)
def mix(h, x): return (h * 31 + x) % 1000000007
m = {}
x = 7
for i in range(300000):
    x = lcg(x); m[x >> 24] = i
keys = []; y = 7; z = 99
for i in range(60000):
    if i % 3 == 0: z = lcg(z); keys.append(z >> 24)
    else: y = lcg(y); keys.append(y >> 24)
out = [m[k] for k in keys if k in m]
h = 0
for v in out: h = mix(h, v)
cnt = 0; last = -1
for k in keys:
    if k not in m: continue
    cnt += 1
    if m[k] > 39995: last = m[k]; break
tails = 0
for n in [0, 1, 15, 16, 17, 33]:
    ks = [keys[i * 3 + 1] for i in range(n)]
    for k in ks: tails += m.get(k, 1000000) + m[k] * 0
for k in keys:
    if k in m: tails += m[k] + m.get(k, 0)
d = {i: i * 3 for i in range(600000)}
dk = []; w = 5
for i in range(100000):
    w = lcg(w); dk.append((w >> 20) & 1048575)
dn = 0; ds = 0
for k in dk:
    if k in d: dn += 1; ds += d[k] // 3
print(f"{len(out)} {h} {cnt} {last} {tails} | {dn} {len(dk)} {ds}")
