# Python model of tests/targeted/1104_chase_plain_bodies.vu (its expected output)
def walk(nx, start, steps):
    c = start
    for _ in range(steps): c = nx[c]
    return c
n = 1100000
nxt = [(i + 1) % n for i in range(n)]
starts = list(range(8))
off = 0; a = 0
for s in starts:
    a += walk(nxt, s + off, 1); off += 1
b = 0
for s in starts:
    b += walk(nxt, s, 1) - s; nxt[s + 1] = s + 4
c = 0
for s in [0, 0, 0]: c += walk(nxt, 100, 1) + walk(nxt, 200, 1) - 300
d = sum(walk(nxt, s + 1000, 2) - s - 1000 for s in starts if s % 2 == 0)
e = sum(1 for s in starts if s > 5 and walk(nxt, s + 1000, 1) > 0)
f = 0
for s in starts:
    if s == 5: break
    f += walk(nxt, s + 1000, 1) - s - 1000
h = sum(walk(nxt, s + 1000, 1) - s - 1000 for s in starts if s % 3 != 0)
o = 0
for r in range(3):
    for s in starts: o += walk(nxt, s + 2000 + r, 3) - s - 2000 - r
pushed = []; back = 0
for s in starts:
    pushed.append(walk(nxt, s + 3000, 2)); back += pushed[-1] - s - 3000
tn = [(i + 1) % n for i in range(n)]
w = sum(walk(tn, s, 2) for s in [1, 2, 3])
print(f"{a + 100} | {b + 12} | {c + 7} | {d + 8} | {e + 2} | {f} | {h} | {o + 45 - o} | {w * 100} | {back + 2} | {len(starts) // 4}")
