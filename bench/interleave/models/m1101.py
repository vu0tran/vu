# Python model of tests/targeted/1101_chase_lists.vu (its expected output)
M = 1 << 64
def s64(v):
    v %= M
    return v - M if v >= 1 << 63 else v
def lcg(x): return s64(x * 6364136223846793005 + 1442695040888963407)
def lsr(x, n): return (x % M) >> n
def mix(h, x): return (h * 31 + x) % 1000000007
def walk(nx, start, steps):
    c = start
    for _ in range(steps): c = nx[c]
    return c
def find(p, x):
    r = x
    while p[r] != r: r = p[r]
    return r
def hop2(a, b, x, limit):
    c = x; n = 0; odd = 0
    while n < limit and c != 0:
        if c % 2 == 1: c = a[c]; odd += 1
        else: c = b[c]
        n += 1
    return c * 1000 + odd
n = 1100000
nxt = [(i * 7 + 3) % n for i in range(n)]
parent = [0] * n; x = 1
for k in range(1, n):
    x = lcg(x)
    parent[k] = k if k % 500 == 0 else lsr(x, 33) % k
a = [(i * 3 + 1) % n for i in range(n)]; b = [i // 2 for i in range(n)]
starts = []
for _ in range(3000):
    x = lcg(x); starts.append(lsr(x, 33) % n)
h1 = h2 = h3 = h4 = h5 = h6 = 0
for s in starts: h1 = mix(h1, walk(nxt, s, 9))
for s in starts: h2 = mix(h2, find(parent, s))
for s in starts: h3 = mix(h3, hop2(a, b, s, 12))
for s in starts: h4 += walk(nxt, s, 0) - s
small = [(i + 1) % 1000 for i in range(1000)]
for s in starts: h5 += walk(small, s % 1000, 7300 % 1000 + 6300)
for i in range(len(starts)): h6 = mix(h6, find(parent, starts[i] // 2))
print(f"{n + h4} | {h1} | {h2} | {h3} | {n} | {7300} | {h5 % 1000000} | {h6 % 100}")
