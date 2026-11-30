# Python model of tests/targeted/1087_tree_interleave.vu (its expected output)
import sys
sys.setrecursionlimit(100000)
M = 1 << 64
def s64(v):
    v %= M
    return v - M if v >= 1 << 63 else v
def lcg(x): return s64(x * 6364136223846793005 + 1442695040888963407)
def lsr(x, n): return (x % M) >> n
class N:
    def __init__(s, key, val, l, r): s.key, s.val, s.l, s.r = key, val, l, r
def find(t, k):
    while t:
        if k < t.key: t = t.l
        elif k > t.key: t = t.r
        else: return t.val * 3 + k
    return -1
def has(t, k):
    while t:
        if k == t.key: return True
        t = t.l if k < t.key else t.r
    return False
def near(off, t, k, scale):
    while t:
        if k < t.key: t = t.l
        elif k > t.key: t = t.r
        else: return t.val * scale + off
    return off - 1
def vine(n):
    t = None
    for i in range(n - 1, -1, -1): t = N(i * 2, i, None, t)
    return t
seed = [41]
def build(ks, lo, hi):
    if lo >= hi: return None
    seed[0] = lcg(seed[0])
    m = lo + lsr(seed[0], 33) % (hi - lo)
    l = build(ks, lo, m)
    r = build(ks, m + 1, hi)
    return N(ks[m], ks[m] % 1000, l, r)
def mix(h, x):
    xm = x % 1000000007  # Vu's % truncates; x % p + p then % p is the same residue
    return (h * 31 + xm) % 1000000007
v = vine(500); e = None; one = N(10, 5, None, None)
ks = [i * 7 for i in range(3000)]
rt = build(ks, 0, len(ks))
off = 11; h = 0; count = 0; x = 3
for s in [0, 1, 15, 16, 17, 63, 64, 65, 200, 1000]:
    qs = []
    for i in range(s):
        x = lcg(x); r = lsr(x, 33) % 1000
        qs.append(2 * (r % 500) if i % 3 == 0 else (2 * r + 1 if i % 3 == 1 else 0))
    a = sum(find(v, k) for k in qs)
    b = sum(2 for k in qs if has(v, k))
    c = sum(find(e, k) for k in qs)
    d = sum(1 for k in qs if has(one, k))
    f = sum(find(rt, k * 7) for k in qs)
    g = sum(near(off, rt, k, 5) for k in qs)
    w = sum(near(off, v, k, 2) for k in qs)
    for val in (a, b, c, d, f, g, w): h = mix(h, val)
    count += 1
print(f"{count // 2} {h}")
