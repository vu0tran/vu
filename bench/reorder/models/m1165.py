# Python model of tests/targeted/1165_reorder_dense.vu
M = (1 << 64) - 1
def unord(s0, terms):
    n = len(terms); nf = n // 8 * 8
    p = [s0] + [-0.0] * 7
    for t in range(nf): p[t % 8] = p[t % 8] + terms[t]
    s = ((p[0] + p[4]) + (p[2] + p[6])) + ((p[1] + p[5]) + (p[3] + p[7]))
    for t in range(nf, n): s = s + terms[t]
    return s
def tdiv(a, b): return -((-a) // b) if (a < 0) != (b < 0) and a % b else a // b
def tmod(a, b): return a - b * tdiv(a, b)
n = 1 << 22
h = 1 << 21
vals = set(range(n))
dense = {}
for i in range(h):
    k = (i * 40503) % h
    dense[k] = k * 2
for i in range(1000): dense.pop(i * 17, None)
keys = []
x = 99
for i in range(3000000):
    x = (x * 6364136223846793005 + 1442695040888963407) & M
    r = (x >> 30) % (n + n // 4)
    keys.append(-r - 1 if i % 11 == 0 else r)
dk = []
for i in range(2000000):
    dk.append((i % 1000) * 17 if i % 13 == 0 else tmod(keys[i], h + h // 8))
a = sum(k if k in vals else 1 for k in keys)
b = sum(1 for k in keys if k in vals)
c = sum(dense.get(k, 1) for k in dk)
d = sum(1 for k in dk if k in dense)
fd = set(range(h))
e = unord(0.0, [float(k) * 1024.0 if k in fd else 0.5 for k in dk])
print(a, b, c, d, repr(e), e == float("1486938538150951.5"), "true true true true true")
