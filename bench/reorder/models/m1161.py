# Python model of tests/targeted/1161_reorder_float_bits.vu: the unordered sum's order (SPEC.md,
# "Unordered sums"), in IEEE doubles as Vu adds them
M = (1 << 64) - 1
def lcg(x): return (x * 6364136223846793005 + 1442695040888963407) & M
def key(x): return (x - (1 << 64) if x >> 63 else x) >> 20
def unord(s0, terms, neg):
    n = len(terms); nf = n // 8 * 8
    p = [s0] + [-0.0] * 7
    for t in range(nf):
        if terms[t] is None: continue   # (a pass that adds nothing)
        p[t % 8] = p[t % 8] - terms[t] if neg else p[t % 8] + terms[t]
    s = ((p[0] + p[4]) + (p[2] + p[6])) + ((p[1] + p[5]) + (p[3] + p[7]))
    for t in range(nf, n):
        if terms[t] is None: continue
        s = s - terms[t] if neg else s + terms[t]
    return s
n = 4200000
m = {}
x = 12345
for i in range(n):
    x = lcg(x)
    v = float(i % 1000) * 0.001 + float(i) * 1e-9
    if i % 7 == 3: v = -v * 3.0
    m[key(x)] = v
keys = []; y = 12345
for i in range(n):
    if i % 2 == 0: y = lcg(y); keys.append(key(y))
    else: x = lcg(x); keys.append(key(x))
hits = []; z = 12345
for i in range(n):
    z = lcg(z); hits.append(key(z))
a = unord(0.5, [m.get(k, 0.25) for k in keys], False)
b = unord(-0.0, [m.get(k, -0.0) for k in keys[3:len(keys) - 2]], True)
c = unord(0.0, [m[k] for k in hits], False)
d = unord(-0.0, [1.5 if k in m else None for k in keys], False)
e = unord(0.5, [m.get(k, 0.25) for k in keys[1000:101000]], False)
f = unord(0.5, [m.get(k, 0.25) for k in keys[0:9]], False)
g = unord(-0.0, [1.5 if k in m else None for k in keys[1:2]], False)
vu = '975495.49955 -450493.9974499999 902881.9207849081 3150000 23203.762474716 1.4979999979999998 -0'.split()
print(all(float(t) == v and str(float(t))[0] == str(v)[0] for t, v in zip(vu, [a, b, c, d, e, f, g])), [repr(v) for v in [a, b, c, d, e, f, g]])
