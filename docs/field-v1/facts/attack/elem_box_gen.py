# Programs whose loops read and write the elements of lists the function declares itself (the range
# proofs' element boxes): each is built by the compiler under test and by a reference compiler, and
# both must print and end the same on every input, the inputs holding values at the boxes' edges.
#   elem_box_gen.py OUT        writes OUT/NAME.vu and OUT/inputs.txt
import sys, os, random
HEAD = '''type P:
  x, y: Int

type M:
  name: Str
  w: Float
  k: Int
  ok: Bool
  z: Int

type Q:
  k: Int32
  v: Int
  j: Int32

fn dbl(x: Int) -> Int:
  return x * 2

fn total(xs: [Int]) -> Int:
  var s = 0
  for x in xs: s += x / 4
  return s

fn bump(var xs: [Int], i: Int, v: Int):
  xs[i] = v

fn mk(x: Int, y: Int) -> P:
  return P(x, y)

fn kick(var b: P, v: Int):
  b.x = v

fn work(x: Int, i: Int, p: Int) -> Int:
  var h = x % 1000003 + i
  for k in 0..40: h = (h * 31 + p % 1000 + k) % 1000003
  return h

fn rec(d: Int, p: Int) -> Int:
  var xs = [1] * 4
  var t = 0
  for i in 0..4:
    xs[i] = xs[(i + 1) % 4] * 3 + p % 1000
    if d > 0 and i == 2: t += rec(d - 1, p + xs[i]) % 1000
    t += xs[i] * 2
  return t

fn main(os: Os) throws:
  let text = os.read_stdin()?
  var a: [Int] = []
  for s in text.split(): a.push(int(s)?)
  let n = a[0]
  let steps = a[1]
  let p = a[2]
  let q = a[3]
  let r = a[4]
  let u = a[5]
  let w = a[6]
  var t = 0
  var t2 = 0
'''
TAIL = '  print("{t} {t2}")\n'
B = {}
# ---- lists made as [literal] * n
B["fill_basic"] = '''  var xs = [0] * n
  for i in 0..steps:
    for j in 0..n:
      t = xs[j] * 3 + p
      xs[j] = q - j
  t2 = xs[0]
'''
B["fill_acc"] = '''  var xs = [0] * n
  for i in 0..steps:
    for j in 0..n:
      xs[j] += p
      t = xs[j] + xs[j]
  t2 = xs[n - 1]
'''
B["fill_mul_assign"] = '''  var xs = [3] * n
  for i in 0..steps:
    for j in 0..n:
      xs[j] *= p
      t = xs[j] + 1
  t2 = xs[0]
'''
B["fill_prewrite"] = '''  var xs = [0] * n
  xs[0] = p
  for i in 0..steps:
    for j in 0..n:
      t = xs[j] * 4 + xs[0]
      xs[j] = j + q % 100
  t2 = xs[0]
'''
B["fill_dispatch"] = '''  var free = [0] * n
  var xs = [50] * n
  var ys = [50] * n
  for i in 0..steps:
    var best = p + q + 1
    var id = -1
    for j in 0..n:
      let ready = max(p, free[j])
      if ready >= best: continue
      let travel = abs(xs[j] - r) + abs(ys[j] - u)
      if ready + travel < best:
        best = ready + travel
        id = j
    if id < 0: continue
    xs[id] = r
    ys[id] = w
    free[id] = best + abs(xs[id] - u) + abs(ys[id] - r)
    t += best
  t2 = free[0] + xs[0]
'''
B["fill_neg"] = '''  var xs = [-7] * n
  for i in 0..steps:
    for j in 0..n:
      t = -xs[j] - p
      xs[j] = -q
  t2 = xs[0]
'''
B["fill_push"] = '''  var xs = [0] * n
  for i in 0..steps:
    xs.push(p - i)
    t = xs[xs.len - 1] * 2 + xs[0]
  t2 = xs.len
'''
B["fill_pop"] = '''  var xs = [5] * n
  for i in 0..steps:
    let v = xs.pop()
    xs.push(v + p)
    t = xs[xs.len - 1] * 2
  t2 = xs[0]
'''
B["fill_truncate"] = '''  var xs = [5] * n
  for i in 0..steps:
    xs.truncate(1)
    xs.push(p)
    t = xs[1] * 2 + xs[0]
'''
B["fill_fn_var"] = '''  var xs = [0] * n
  for i in 0..steps:
    for j in 0..n:
      bump(&xs, j, p)
      t = xs[j] * 2
'''
B["fill_method_var"] = '''  var xs = [0] * n
  for i in 0..steps:
    for j in 0..n:
      xs.bump(j, p)
      t = xs[j] * 2
'''
B["fill_fn_read"] = '''  var xs = [0] * n
  for i in 0..steps:
    for j in 0..n:
      t = total(xs) + xs[j] * 2
      xs[j] = p
'''
B["fill_each_var"] = '''  var xs = [0] * n
  for i in 0..steps:
    for var x in xs: x = p
    t = xs[0] * 2
'''
B["fill_each_read"] = '''  var xs = [0] * n
  for i in 0..steps:
    for x in xs: t = x * 2 + t % 1000
    xs[i % n] = p
'''
B["fill_whole_before"] = '''  var xs = [0] * n
  xs = [p, q, r]
  for i in 0..steps:
    t = xs[i % 3] * 4
'''
B["fill_whole_in"] = '''  var xs = [0] * 3
  for i in 0..steps:
    if i == 1: xs = [p, q, r]
    t = xs[i % 3] * 4
'''
B["fill_two_loops"] = '''  var xs = [0] * n
  for j in 0..n: xs[j] = p - j
  for j in 0..n: t = xs[j] * 4 + t % 1000
'''
B["fill_while_outer"] = '''  var xs = [0] * n
  var k = 0
  while k < steps:
    for j in 0..n:
      t = xs[j] * 4
      xs[j] = p
    k += 1
'''
B["fill_each_outer"] = '''  var xs = [0] * n
  for v in [p, q, r]:
    for j in 0..n:
      t = xs[j] * 4
      xs[j] = v
'''
B["fill_in_if"] = '''  if q != 0:
    var xs = [0] * n
    for i in 0..steps:
      for j in 0..n:
        t = xs[j] * 4
        xs[j] = p
'''
B["fill_slice"] = '''  var xs = [0] * (n + 2)
  for i in 0..steps:
    if i >= 0:
      let part = xs[0..2]
      t = part[0] * 4 + part[1]
    xs[i % 2] = p
'''
B["fill_other_index"] = '''  var xs = [0] * n
  for i in 0..steps:
    for j in 0..n:
      xs[(j + 1) % n] = p
      t = xs[j] - q
'''
B["fill_cond_write"] = '''  var xs = [0] * n
  for i in 0..steps:
    for j in 0..n:
      if j == u % 7: xs[j] = p
      t = xs[j] * 5
'''
B["fill_call"] = '''  var xs = [1] * n
  for i in 0..steps:
    for j in 0..n:
      t = dbl(xs[j]) + dbl(xs[j] + 1)
      xs[j] = p
'''
B["fill_large"] = '''  var xs = [4611686018427387903] * n
  for i in 0..steps:
    for j in 0..n:
      t = xs[j] + xs[j] + q
      xs[j] = xs[j] - p % 3
'''
B["fill_too_large"] = '''  var xs = [4611686018427387904] * n
  for i in 0..steps:
    for j in 0..n:
      t = xs[j] + xs[j] + q
'''
B["fill_closure"] = '''  var xs = [0] * n
  for i in 0..steps:
    if i >= 0:
      let f = fn(v: Int) -> Int => v + xs[0] * 3
      t = f(i)
    xs[0] = p
'''
B["fill_sum"] = '''  var xs = [3] * n
  for i in 0..n:
    t += xs[i] * p
    xs[i] = q
  for i in 0..n: t2 += xs[i] * 2
'''
B["fill_continue"] = '''  var xs = [0] * n
  for i in 0..steps:
    for j in 0..n:
      if j == 1: continue
      t = xs[j] * 4 + xs[(j + 1) % n]
      if j == 2: break
      xs[j] = p
'''
B["fill_try"] = '''  var xs = [0] * n
  for i in 0..steps:
    xs[i % n] = int("{p}")? - 1
    t = xs[i % n] * 4
'''
B["fill_recursion"] = '''  t = rec(steps, p)
'''
B["fill_minmax_update"] = '''  var xs = [9] * n
  for i in 0..steps:
    var lo = p
    var hi = p
    for j in 0..n:
      if xs[j] + q < lo: lo = xs[j] + q
      if xs[j] + q >= hi: hi = xs[j] + q
    t = lo * 2 + hi
    xs[i % n] = lo
'''
B["fill_minupd_other"] = '''  var xs = [9] * n
  for i in 0..steps:
    var lo = p
    for j in 0..n:
      if xs[j] + 1 < lo: lo = xs[j] + q
    t = lo * 2
    xs[i % n] = lo
'''
B["fill_minupd_later"] = '''  var xs = [9] * n
  for i in 0..steps:
    var lo = p
    for j in 0..n:
      if xs[j] + q < lo:
        t2 += 1
        lo = xs[j] + q + r
    t = lo * 2
    xs[i % n] = lo
'''
B["fill_minupd_self"] = '''  var xs = [9] * n
  var lo = p
  for i in 0..steps:
    if lo - q < lo: lo = lo - q
    xs[i % n] = lo
    t = xs[i % n] * 2
'''
# ---- lists made as [] or a literal: one pass over them before the loop
B["scan_basic"] = '''  var xs: [Int] = []
  for i in 0..n: xs.push(a[2 + i])
  for i in 0..steps:
    for j in 0..n:
      t = xs[j] - xs[(j + 1) % n]
      t2 = abs(t) + t2 % 1000
'''
B["scan_contract"] = '''  var xs: [Int] = []
  for i in 0..n: xs.push(a[2 + i])
  for i in 0..steps:
    for j in 0..n:
      xs[j] = xs[j] / 2 + 1
      t = xs[j] * 2 + xs[(j + 1) % n]
'''
B["scan_grow"] = '''  var xs: [Int] = []
  for i in 0..n: xs.push(a[2 + i])
  for i in 0..steps:
    for j in 0..n:
      xs[j] = xs[j] * 2
      t = xs[j] + xs[(j + 1) % n]
'''
B["scan_literal"] = '''  var xs = [p, q, r]
  for i in 0..steps:
    for j in 0..3:
      t = xs[j] * 3 - xs[(j + 1) % 3]
'''
B["scan_push_in_loop"] = '''  var xs: [Int] = []
  xs.push(p)
  for i in 0..steps:
    xs.push(q - i)
    t = xs[i] * 2 - xs[xs.len - 1]
'''
B["scan_struct"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(a[2 + i], a[3 + i]))
  for i in 0..n:
    for j in 0..n:
      if j <= i: continue
      let dx = ps[i].x - ps[j].x
      let dy = ps[i].y - ps[j].y
      if abs(dx) >= 16 or abs(dy) >= 16: continue
      t += dx * (ps[i].y - ps[j].y) + dy
      t2 += 1
'''
B["scan_struct_step"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(a[2 + i], a[3 + i]))
  for s in 0..steps:
    for i in 0..n:
      var b = P(ps[i].x, ps[i].y)
      b.x += b.y
      if b.x < 8 or b.x > w - 8: b.y = -b.y
      b.x = min(w - 8, max(8, b.x))
      ps[i] = b
    for i in 0..n: t += ps[i].x * 2 - ps[(i + 1) % n].y
'''
B["scan_struct_noclamp"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(a[2 + i], a[3 + i]))
  for s in 0..steps:
    for i in 0..n:
      var b = P(ps[i].x, ps[i].y)
      b.x += b.y
      ps[i] = b
    for i in 0..n: t = ps[i].x * 2 - ps[(i + 1) % n].y
'''
B["scan_struct_swap"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(a[2 + i], a[3 + i]))
  for s in 0..steps:
    for i in 0..n:
      let j = (i + 1) % n
      let v = ps[j].y
      ps[j].y = ps[i].y
      ps[i].y = v
      t = ps[i].y - ps[j].y + ps[i].x * 2
'''
B["scan_struct_field_op"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(a[2 + i], a[3 + i]))
  for s in 0..steps:
    for i in 0..n:
      ps[i].x -= ps[i].y
      t = ps[i].x * 2
'''
B["scan_mixed"] = '''  var ms: [M] = []
  for i in 0..n: ms.push(M("m{i}", 1.5, a[2 + i], i % 2 == 0, a[3 + i]))
  for s in 0..steps:
    for i in 0..n:
      t = ms[i].k - ms[(i + 1) % n].z
      t2 = ms[i].k * 2 + ms[i].z
      ms[i].z = ms[(i + 1) % n].k
'''
B["scan_int32"] = '''  var qs: [Q] = []
  for i in 0..n: qs.push(Q(i, a[2 + i], 7))
  for s in 0..steps:
    for i in 0..n:
      t = qs[i].v - qs[(i + 1) % n].v + qs[i].k
      t2 = qs[i].v * 2 + qs[i].j
'''
B["scan_whole_other"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(a[2 + i], a[3 + i]))
  let big = P(p, q)
  for s in 0..steps:
    for i in 0..n:
      t = ps[i].x * 2 - ps[i].y
      if i == 1: ps[i] = big
'''
# ---- struct locals followed field by field
B["sflow_ref"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(1, 2))
  for s in 0..steps:
    for i in 0..n:
      var b = P(ps[i].x, ps[i].y)
      kick(&b, p)
      ps[i] = b
      t = ps[i].x * 4
'''
B["sflow_method"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(1, 2))
  for s in 0..steps:
    for i in 0..n:
      var b = P(ps[i].x, ps[i].y)
      b.kick(p)
      ps[i] = b
      t = ps[i].x * 4
'''
B["sflow_reassign"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(1, 2))
  for s in 0..steps:
    for i in 0..n:
      var b = P(1, 2)
      b = P(p, q)
      ps[i] = b
      t = ps[i].x * 4
'''
B["sflow_nested_loop"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(1, 2))
  for s in 0..steps:
    for i in 0..n:
      var b = P(0, 0)
      for k in 0..3: b.x += p
      ps[i] = b
      t = ps[i].x * 4
'''
B["sflow_if_else"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(1, 2))
  for s in 0..steps:
    for i in 0..n:
      var b = P(ps[i].x, 1)
      if p > q: b.x = r
      else: b.x = u
      if i == 1: b.y = w
      ps[i] = b
      t = ps[i].x * 3 + ps[i].y * 2
'''
B["sflow_two_scopes"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(1, 2))
  for s in 0..steps:
    if s % 2 == 0:
      var b = P(p, 1)
      ps[0] = b
    else:
      var b = P(q, 2)
      b.y = r
      ps[0] = b
    t = ps[0].x * 3 + ps[0].y * 2
'''
B["sflow_after_store"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(1, 2))
  for s in 0..steps:
    var b = P(1, 2)
    ps[0] = b
    b.x = p
    ps[n - 1] = b
    t = ps[0].x * 3 + ps[n - 1].x * 2
'''
B["sflow_push"] = '''  var ps: [P] = []
  ps.push(P(1, 2))
  for s in 0..steps:
    var b = P(ps[s].x, ps[s].y)
    b.x += p
    b.y = b.x - q
    ps.push(b)
    t = ps[s + 1].x * 3 + ps[s + 1].y * 2
'''
B["sflow_let_view"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(a[2 + i], 2))
  for s in 0..steps:
    for i in 0..n:
      let b = P(ps[i].x, ps[i].y)
      let c = P(b.x - p, b.y + q)
      ps[i] = c
      t = ps[i].x * 3 + ps[i].y * 2
'''
# ---- a loop inside compiled as its parallel form
B["form_elem"] = '''  var out = [0] * 30000
  for s in 0..steps:
    for i in 0..out.len: out[i] = work(out[i], i, p)
    t = out[0] + out[out.len - 1] * 2
  t2 = out[17]
'''
B["form_map"] = '''  var res: [Int] = []
  for s in 0..steps:
    for i in 0..30000: res.push(work(i, s, p))
    t = res[res.len - 1] * 2 + res[0]
  t2 = res.len
'''
B["form_sum"] = '''  var xs = [1] * 30000
  for s in 0..steps:
    var acc = 0
    for i in 0..xs.len: acc += work(xs[i], i, p) % 100
    xs[s] = acc + p % 1000
    t = xs[s] * 2 + acc
'''
B["form_elem_boxed"] = '''  var out = [0] * 30000
  for s in 0..steps:
    for i in 0..out.len: out[i] = work(out[i], i, p) % 1000
    t = out[0] + out[out.len - 1] * 2 + out[5] * q
  t2 = out[17]
'''
B["form_sum_boxed"] = '''  var xs = [1] * 30000
  for s in 0..steps:
    var acc = 0
    for i in 0..xs.len: acc += work(xs[i], i, p) % 100
    xs[s] = acc % 1000 + 5
    t = xs[s] * 2 + xs[0] * q
'''
B["scan_shallow"] = '''  var xs: [Int] = []
  for i in 0..n: xs.push(a[2 + i] / 4)
  for i in 0..n:
    t = xs[i] * 3 + t % 1000
    for j in 0..n: t2 += j
'''
B["scan_deep"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(a[2 + i], a[3 + i]))
  for s in 0..steps:
    let base = ps[0].x * 2
    for j in 0..n: t = ps[j].x - ps[j].y + base % 1000
'''
# ---- round 2: writes the proofs must not follow, and names that only look like the list
B["w_elem_method"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(1, 2))
  for s in 0..steps:
    for i in 0..n:
      ps[i].kick(p)
      t = ps[i].x * 4 + ps[i].y
'''
B["w_elem_ref"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(1, 2))
  for s in 0..steps:
    for i in 0..n:
      kick(&ps[i], p)
      t = ps[i].x * 4 + ps[i].y
'''
B["w_swap"] = '''  var xs = [0] * n
  for i in 0..steps:
    xs[0] = p
    xs.swap(0, n - 1)
    for j in 0..xs.len: t = xs[j] * 4 + t % 1000
'''
B["w_copy_within"] = '''  var xs = [1, 2]
  for i in 0..steps:
    xs[1] = p
    xs.copy_within(0, 1, 1)
    for j in 0..xs.len: t = xs[j] * 4 + t % 1000
'''
B["w_sort"] = '''  var xs = [0] * n
  for i in 0..steps:
    xs[i % n] = q % 1000
    xs.sort()
    for j in 0..n: t = xs[j] * 4 + t % 1000
'''
B["w_reserve_pop"] = '''  var xs = [0] * n
  for i in 0..steps:
    xs.reserve(100)
    xs[0] = xs.pop() + p
    xs.push(q)
    for j in 0..n: t = xs[j] * 4 + t % 1000
'''
B["w_cross_copy"] = '''  var ps: [P] = []
  var qs: [P] = []
  for i in 0..n:
    ps.push(P(1, 2))
    qs.push(P(a[2 + i], a[3 + i]))
  for s in 0..steps:
    for i in 0..n:
      t = ps[i].x * 4 + ps[i].y
      t2 = qs[i].x / 2
      ps[i] = P(qs[i].x, qs[i].y)
'''
B["w_cross_list"] = '''  var xs = [0] * n
  var ys: [Int] = []
  for i in 0..n: ys.push(a[2 + i])
  for s in 0..steps:
    for i in 0..n:
      t = xs[i] * 4 + t % 1000
      xs[i] = ys[i]
'''
B["w_self_copy"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(a[2 + i], 3))
  for s in 0..steps:
    for i in 0..n:
      ps[i] = P(ps[(i + 1) % n].x, ps[i].y + 1)
      t = ps[i].x * 2 + ps[i].y * 2
'''
B["w_each_struct"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(a[2 + i], a[3 + i]))
  for s in 0..steps:
    for b in ps:
      for k in 0..2: t = b.x * 2 + b.y * 2 + k
'''
B["w_each_var_struct"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(1, 2))
  for s in 0..steps:
    for var b in ps: b.x = p
    for i in 0..n: t = ps[i].x * 4 + ps[i].y
'''
B["w_len_change"] = '''  var xs = [1] * n
  for i in 0..steps:
    if i == 1: xs.push(p)
    for j in 0..xs.len: t = xs[j] * 4 + t % 1000
    if i == 2: xs.truncate(1)
'''
B["w_push_field_sum"] = '''  var ps: [P] = []
  for s in 0..steps:
    ps.push(P(p + s, q - s))
    for j in 0..ps.len: t = ps[j].x - ps[j].y + t % 1000
'''
B["w_while_inner"] = '''  var xs = [2] * n
  for i in 0..steps:
    var j = 0
    while j < n:
      xs[j] = xs[j] + p % 5
      t = xs[j] * 3
      j += 1
  t2 = xs[0]
'''
B["w_grow_each_pass"] = '''  var xs = [1] * n
  for i in 0..steps * 20:
    for j in 0..n:
      xs[j] = xs[j] * 2 + 1
      t = xs[j] + xs[j]
  t2 = xs[0]
'''
B["w_grow_struct"] = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(1, 1))
  for s in 0..steps * 16:
    for i in 0..n:
      var b = P(ps[i].x, ps[i].y)
      b.x += b.x
      b.y = b.y * 3 + p % 3
      ps[i] = b
      t = ps[i].x + ps[i].y
'''
B["w_acc_from_elems"] = '''  var xs = [1] * n
  for i in 0..steps * 30:
    var acc = 0
    for j in 0..n: acc += xs[j]
    xs[i % n] = acc
    t = acc * 2
'''
B["w_neg_overflow"] = '''  var xs = [0] * n
  xs[0] = p
  for i in 0..steps:
    for j in 0..n:
      t = 0 - xs[j]
      t2 = abs(xs[j]) / 2
'''
B["w_fill_len_var"] = '''  var xs = [7] * (n + q % 3)
  for i in 0..steps:
    for j in 0..n: t = xs[j] * 100 + t % 1000
    xs[0] = xs[0] * 1000
'''
B["w_two_decl_scopes"] = '''  if p > 0:
    var xs = [1] * n
    for i in 0..steps:
      for j in 0..n: t = xs[j] * 4 + t % 1000
      xs[0] = p
  else:
    var xs = [2] * n
    for i in 0..steps:
      for j in 0..n: t = xs[j] * 4 + t % 1000
      xs[0] = q
'''
B["w_mul_elems"] = '''  var xs = [3] * n
  for i in 0..steps:
    for j in 0..n:
      t = xs[j] * xs[(j + 1) % n]
      xs[j] = t % 100000 + p % 7
'''
B["w_div_elem"] = '''  var xs = [3] * n
  for i in 0..steps:
    for j in 0..n:
      t = p / xs[j] + p % xs[j]
      xs[j] = q % 5
'''
B["w_shift"] = '''  var xs = [3] * n
  for i in 0..steps:
    for j in 0..n:
      t = (xs[j] << 3) + (xs[j] >> 1)
      xs[j] = p
'''
B["w_index_by_elem"] = '''  var xs = [0] * n
  var ys = [5] * n
  for i in 0..steps:
    for j in 0..n:
      t = ys[xs[j]] * 3 + t % 1000
      xs[j] = p % (n + 1)
'''
B["w_struct_literal_list"] = '''  var ps = [P(p, q), P(r, u)]
  for s in 0..steps:
    for i in 0..2:
      t = ps[i].x * 2 - ps[i].y * 2
      ps[i].x = ps[i].y / 2
'''
# ---- round 3: one loop the boxes do prove (checked: fewer checked operations than without them),
# and one more statement in it, before the reads (a_) or after (z_): a write the proofs follow, or
# one they must give the list up for
SKEL_S = '''  var ps: [P] = []
  for i in 0..n: ps.push(P(a[2 + i] % 1000, a[3 + i] % 1000))
  for s in 0..steps:
    for i in 0..n:
      let j = (i + 1) % n
@A@      t = ps[i].x * 5 - ps[j].y * 7 + (ps[i].x - ps[j].y) * 2
      t2 = ps[j].x * 3 + ps[i].y * 3 + t2 % 1000
@Z@  t2 += ps[0].x % 1000
'''
SKEL_L = '''  var xs = [3] * n
  var ys = [4] * n
  for s in 0..steps:
    for i in 0..n:
      let j = (i + 1) % n
@A@      t = xs[i] * 5 - ys[j] * 7 + (xs[i] - ys[j]) * 2
      t2 = xs[j] * 3 + ys[i] * 3 + t2 % 1000
@Z@      ys[i] = r % 100
  t2 += xs[0] % 1000
'''
BS = {
 "none": "",
 "field": "ps[i].x = p",
 "field_other": "ps[j].y = ps[i].x + q",
 "ctor": "ps[i] = P(p, q)",
 "ctor_other": "ps[j] = P(ps[i].y, r)",
 "local": "var b = P(ps[i].x, ps[i].y)\nb.x += p\nps[i] = b",
 "local_clamp": "var b = P(ps[i].x, ps[i].y)\nb.x = min(w, max(0 - w, b.x + p))\nps[i] = b",
 "method": "ps[i].kick(p)",
 "ref": "kick(&ps[j], p)",
 "field_add": "ps[i].x += p",
 "field_mul": "ps[i].y *= 2",
 "field_grow": "ps[i].x = ps[i].x * 10000000 + 1",
 "field_cond": "if i == u % 5: ps[i].x = p",
 "swap": "ps.swap(i, j)",
 "each_var": "for var b in ps: b.x = p",
 "each_read": "for b in ps: t2 = b.x * 2 + b.y",
 "push": "if s == 1 and i == 0: ps.push(P(p, q))",
 "truncate": "if s == 1 and i == 0: ps.truncate(n)",
 "view": "if i >= 0:\n  let v = ps[i]\n  t2 = v.x * 2 + v.y",
 "local_reassign": "var c = P(1, 2)\nc = P(p, q)\nps[i] = c",
 "local_ref": "var c = P(1, 2)\nkick(&c, p)\nps[i] = c",
 "local_method": "var c = P(1, 2)\nc.kick(p)\nps[i] = c",
 "local_if": "var c = P(1, 2)\nif i == 1: c.x = p\nps[j] = c",
 "local_loop": "var c = P(1, 2)\nfor k in 0..3: c.x += p\nps[i] = c",
 "local_twice": "var c = P(ps[i].x, 0)\nc.y = c.x - q\nps[i] = c\nc.x = r\nps[j] = c",
 "call": "ps[i] = mk(p, q)",
 "try": "ps[i].x = int(\"{p}\")? - 1",
 "neg": "ps[i].x = 0 - ps[i].x",
 "abs": "ps[i].x = abs(ps[j].y) + 1",
 "while": "var k = 0\nwhile k < 2:\n  ps[i].x = ps[i].x + p\n  k += 1",
 "min": "ps[i].x = min(ps[i].x, p)",
 "max": "ps[i].x = max(ps[i].x, p)",
 "minupd": "if p < ps[i].x: ps[i].x = p",
 "sum": "ps[i].x = ps[i].x + ps[j].x",
}
BL = {
 "none": "",
 "store": "xs[i] = p",
 "store_other": "xs[j] = xs[i] + q",
 "add": "xs[i] += p",
 "mul": "xs[i] *= 2",
 "grow": "xs[i] = xs[i] * 10000000 + 1",
 "ref": "bump(&xs, i, p)",
 "method": "xs.bump(i, p)",
 "swap": "xs.swap(i, j)",
 "push": "xs.push(p)",
 "sort": "xs[i] = p\nxs.sort()",
 "each_var": "for var x in xs: x = p",
 "each_read": "for x in xs: t2 = x * 2 + t2 % 1000",
 "cross": "xs[i] = ys[j] * p",
 "call": "xs[i] = dbl(p)",
 "try": "xs[i] = int(\"{p}\")? - 1",
 "neg": "xs[i] = 0 - xs[i]",
 "abs": "xs[i] = abs(xs[j]) + 1",
 "pop": "xs[i] = xs.pop() + p\nxs.push(q)",
 "copy_within": "xs.copy_within(0, 1, 1)\nxs[1 % n] = p",
 "index_elem": "xs[abs(ys[i]) % n] = p",
 "cond": "if i == u % 5: xs[i] = p",
 "min": "xs[i] = min(p, 50)",
 "max": "xs[i] = max(xs[i], p)",
 "minupd": "if p < xs[i]: xs[i] = p",
 "sum": "xs[i] = xs[i] + xs[j]",
 "while": "var k = 0\nwhile k < 2:\n  xs[i] = xs[i] + p\n  k += 1",
 "read_fn": "t2 = total(xs) % 1000",
 "closure": "if i >= 0:\n  let f = fn(v: Int) -> Int => v + xs[0] * 3\n  t2 = f(i)",
}
def ind(b):
    return "".join("      " + l + "\n" for l in b.split("\n")) if b else ""
for nm, b in BS.items():
    B["a_s_" + nm] = SKEL_S.replace("@A@", ind(b)).replace("@Z@", "")
    if b: B["z_s_" + nm] = SKEL_S.replace("@Z@", ind(b)).replace("@A@", "")
for nm, b in BL.items():
    B["a_l_" + nm] = SKEL_L.replace("@A@", ind(b)).replace("@Z@", "")
    if b: B["z_l_" + nm] = SKEL_L.replace("@Z@", ind(b)).replace("@A@", "")
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
for name, b in B.items():
    open(os.path.join(out, name + ".vu"), "w").write(HEAD + b + TAIL)
E = [0, 1, -1, 7, 40, 1048575, 1048576, 1048577, -1048576, 2147483648, 8589934591, 8589934592, -8589934601,
     72057594037927935, 72057594037927936, 72057594037927937, -72057594037927937, 4611686018427387903,
     4611686018427387904, 9223372036854775807, -9223372036854775807, -9223372036854775808]
rnd = random.Random(20261224)
rows = ["4 3 5 9 2 6 100 3 8 1 4", "1 1 0 0 0 0 0 0 0 0 0", "6 4 1000 -1000 17 -17 640 12 15 9 30", "3 2 20 24 28 32 64 21 25 29 33"]
for k in range(56):
    n = rnd.choice([1, 2, 3, 4, 6])
    steps = rnd.choice([1, 2, 3, 4])
    vals = []
    for j in range(9):
        vals.append(rnd.choice(E) if rnd.random() < (0.25 + 0.01 * k) else rnd.randint(-60, 60))
    rows.append(" ".join(str(v) for v in [n, steps] + vals))
open(os.path.join(out, "inputs.txt"), "w").write("\n".join(rows) + "\n")
print(len(B), "programs,", len(rows), "inputs")
