# Python model of tests/targeted/1100_chase_bodies.vu (its expected output)
def tmod(a, b):
    r = abs(a) % abs(b)
    return -r if a < 0 else r
def mix(h, x): return tmod(h * 31 + x, 1000000007)
nodes = {i * 7: (i, f"t{i % 10}", (i * 3, f"i{i % 4}")) for i in range(300)}
find = lambda k: nodes[k][0] if k in nodes else -1
tag_of = lambda k: nodes[k][1] if k in nodes else "none"
info_of = lambda k: nodes[k][2] if k in nodes else (-1, "-")
keys = []; x = 5
for i in range(2000):
    x = (x * 1103515245 + 12345) % 2147483648
    keys.append(x % 330)
out = [find(k * 7) for k in keys]
h = 0
for r in out: h = mix(h, r + 2)
neg = sum(1 for r in out if r < 0)
tags = []; long = 0; text = ""
for k in keys:
    t = tag_of(k * 7)
    if t == "none": long += 1
    tags.append(t)
    if len(tags) % 500 == 0: text += t + ","
sa = 0; names = 0
for k in keys:
    a, nm = info_of(k * 7)
    sa += a
    if nm == "i3": names += 1
off = 14
rs = [find(keys[i] * 7 + off) for i in range(len(keys))]
hr = 0
for r in rs: hr = mix(hr, r + 2)
print(f"{len(out) * 2} {out[0] - out[0] - 1} {len(text) // 2} | {tmod(h, 10000)} {neg % 100} | {long % 100} {len(tags) // 1000 + 1} {tmod(sa, 10)} | {names} {tmod(hr, 100)} | {len(rs) % 59} | {len(keys)} {off // 2}")
