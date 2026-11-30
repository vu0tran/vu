# Python model of tests/targeted/1108_chase_edges.vu (its expected output)
n = 1100000
nxt = lambda i: (i + 3) % n
def walk(start, steps):
    c = start
    for _ in range(steps): c = nxt(c)
    return c
def decay(start, limit):
    c = start; w = 1.0; up = True
    while w > limit:
        c = nxt(c); w *= 0.5; up = not up
    return c if up else c + 1000000
ks = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90]
e1 = 0; e2 = 0
one = sum(walk(ks[i] - 30, 1) - 1 for i in range(3, 4))
tw = 0
for i in range(2, len(ks)):
    r = walk(ks[i], 3); tw += r - ks[i] - 9 + r - r + i - i
tw += 104
dc = sum(decay(k, 0.01) % 1000 for k in ks)
outer = 0
for r in range(3):
    inner = sum(walk(k + r, r * 2) - k - r for k in ks)
    outer += int(inner / 10) + walk(r, 1) - r
lengths = sum(walk(k, k // 10) - k for k in ks)
print(f"{e1} {e2} | {one + 2} | {tw} | {dc} | {outer} | {lengths * 10} | {81}")
