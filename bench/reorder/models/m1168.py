# Python model of tests/targeted/1168_reorder_float_special.vu (None: a pass that adds nothing)
import math
M = (1 << 64) - 1
def unord(s0, terms, neg=False):
    n = len(terms); nf = n // 8 * 8
    p = [s0] + [-0.0] * 7
    for t in range(nf): p[t % 8] = p[t % 8] - terms[t] if neg else p[t % 8] + terms[t]
    s = ((p[0] + p[4]) + (p[2] + p[6])) + ((p[1] + p[5]) + (p[3] + p[7]))
    for t in range(nf, n): s = s - terms[t] if neg else s + terms[t]
    return s
m = {}; keys = []; x = 2024; inf = 1e308 * 10.0
for i in range(300000):
    x = (x * 6364136223846793005 + 1442695040888963407) & M
    k = (x - (1 << 64) if x >> 63 else x) >> 20
    keys.append(k)
    v = float(i % 1000) * 0.1
    if i == 1000: v = inf
    if i == 2000: v = -inf
    if i == 3000: v = inf - inf
    if 4000 <= i < 4100: v = 1e308 if i % 2 == 0 else -1e308
    if 6000 <= i < 6100: v = 5e-324
    if 7000 <= i < 7100: v = -0.0
    m[k] = v
keys[8005] = -1
r = [0, 999, 500, 1500, 500, 2500, 2500, 3500, 4000, 4100, 6000, 6100, 7000, 7100, 7000, 7064]
s0 = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -0.0, 0.0]
out = [unord(s0[j], [m.get(k, 0.0) for k in keys[r[2 * j]:r[2 * j + 1]]]) for j in range(8)]
out.append(unord(0.0, [m.get(k, -0.0) for k in keys[7900:8100]], True))
out.append(unord(-1.25, [m.get(k, -0.0) for k in keys[7000:7100]], True))
vu = '49850.1 inf nan nan nan 4.94e-322 -0 0 -9989.5 -1.25'.split()
ok = all((math.isnan(v) and t == 'nan') or (float(t) == v and math.copysign(1, float(t)) == math.copysign(1, v)) for t, v in zip(vu, out))
print(ok, [repr(v) for v in out])
