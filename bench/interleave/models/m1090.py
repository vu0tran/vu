# Python model of tests/targeted/1090_tree_plain_loops.vu (its expected output)
class N:
    def __init__(s, k): s.key, s.l, s.r = k, None, None
root = [None]
def insert(k):
    if root[0] is None: root[0] = N(k); return
    t = root[0]
    while True:
        if k < t.key:
            if t.l is None: t.l = N(k); return
            t = t.l
        elif k > t.key:
            if t.r is None: t.r = N(k); return
            t = t.r
        else: return
def has(t, k):
    while t:
        if k == t.key: return True
        t = t.l if k < t.key else t.r
    return False
def depth_at(t, k):
    if t is None: return -1
    if k < t.key: return 1 + depth_at(t.l, k)
    if k > t.key: return 1 + depth_at(t.r, k)
    return 0
def calls(t, k):
    while t:
        if k < t.key: t = t.l
        elif k > t.key: t = t.r
        else: return t.key * 2
    return -1
def shifted(t, k):
    while t:
        if k < t.key: t = t.l; k -= 1
        elif k > t.key: t = t.r
        else: return 1
    return 0
keys = []; x = 7
for i in range(60):
    x = (x * 37 + 11) % 101; keys.append(x)
found = 0
for k in keys:
    if has(root[0], k): found += 1
    insert(k)
t = root[0]
hits = sum(1 for k in keys if has(t, k))
order = [depth_at(t, k) for k in [keys[0], 500, keys[1], keys[2], keys[3]]]
c = sum(int(calls(t, k) / 2) for k in keys)
sh = sum(shifted(t, k) for k in [keys[0], keys[1], keys[2]])
q = lambda v: int(v / 44)
print(f"{found + hits * 4} | {order[0]} {order[1]} {order[2]} {order[3]} {order[4]} | {q(c)} | {q(c)} | {q(c)} | {sh} | {q(c)}")
