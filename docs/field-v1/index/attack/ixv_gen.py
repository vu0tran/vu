# Programs whose loops index lists with values read from other lists (the index values pass, ixv_plan
# in compiler/c4_stmt.vu): each is built by the compiler under test and by a reference compiler, and
# both must print and end the same on every input. The inputs hold indexes at and past the lists'
# ends, below 0, and at the edges of an Int, in the first, a middle and the last record.
#   ixv_gen.py OUT        writes OUT/NAME.vu and OUT/inputs.txt
import sys, os, random

HEAD = '''type P:
  x, y: Int

fn bump(var xs: [Int], i: Int, v: Int):
  xs[i] = v

fn peek(xs: [Int], i: Int) -> Int:
  return xs[i]

fn maybe(i: Int, n: Int) -> Int?:
  if i % 3 == 0: return nil
  return n + i

fn two(i: Int, n: Int) -> (Int, Int):
  return (n + i, i)

fn relax(a: [Int], var dist: [Int], m: Int, r: Int) -> Int:
  var t = 0
  for round in 0..r:
    for e in 0..m:
      let p = 3 + e * 3
      let u = a[p]
      let v = a[p + 1]
      dist[v] = (dist[u] + a[p + 2] + round) % 1009
      t += 1
  return t

fn main(os: Os) throws:
  let text = os.read_stdin()?
  var a: [Int] = []
  for s in text.split(): a.push(int(s)?)
  let n = a[0]
  let m = a[1]
  let r = a[2]
  var dist = [0] * n
  var cnt = [0] * n
  var total = 0
'''
TAIL = '''  for i in 0..dist.len: total = (total * 31 + dist[i] % 1000 + 1000) % 1000003
  for i in 0..cnt.len: total = (total * 31 + cnt[i] % 1000 + 1000) % 1000003
  print("{total} {dist.len} {cnt.len} {a.len}")
'''

# name -> body (indented two spaces, after HEAD)
P = {}

def add(name, body):
    assert name not in P, name
    P[name] = body

PRE_IDX = '''  var idx: [Int] = []
  for e in 0..m: idx.push(a[4 + 3 * e])
'''
PRE_ADJ = '''  var adj: [[Int]] = []
  for i in 0..n: adj.push([])
  for e in 0..m: adj[a[3 + 3 * e] % n].push(a[4 + 3 * e])
'''
# ---- the positions are the same on every pass
for nm, pos in [("mul_right", "3 + e * 3"), ("mul_left", "3 * e + 3"), ("sub_base", "(e - 0) * 3 + 3"),
                ("nested_sum", "1 + (e * 3 + 2)"), ("name_off", "x0 + e * 3 - 3 * m")]:
    add("s_" + nm, f'''  let x0 = 3 + 3 * m
  for round in 0..r:
    for e in 0..m:
      let p = {pos}
      let u = a[p]
      let v = a[p + 1]
      dist[v] = (dist[u] + a[p + 2] + round) % 1009
      total += x0 % 7
''')
add("s_direct", '''  for round in 0..r:
    for e in 0..m:
      dist[a[4 + 3 * e]] = (dist[a[3 + 3 * e]] + a[5 + 3 * e] + round) % 1009
''')
add("s_inclusive", '''  for round in 0..r:
    for e in 0..=m - 1:
      let u = a[3 + 3 * e]
      let v = a[4 + 3 * e]
      dist[v] = (dist[u] + round) % 1009
''')
add("s_bound_elem", '''  for round in 0..a[2]:
    for e in 0..a[1]:
      let j = 3 + 3 * e
      let u = a[j]
      if dist[u] > 500: continue
      let v = a[j + 1]
      dist[v] = (dist[u] + a[j + 2] + 1) % 1009
''')
add("s_lo_one", '''  for round in 0..r:
    for e in 1..m:
      let u = a[3 + 3 * e]
      let v = a[1 + 3 * e]
      dist[u] = (dist[v] + round + e) % 1009
''')
add("s_partial", '''  let half = m / 2
  for round in 0..r:
    for e in 0..half:
      let u = a[3 + 3 * e]
      dist[u] = (dist[u] + round + e) % 1009
''')
add("s_break_before_bad", '''  for round in 0..r:
    for e in 0..m:
      if e == m - 1: break
      let u = a[3 + 3 * e]
      dist[u] = (dist[u] + round + e) % 1009
''')
add("s_guarded_use", '''  for round in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e]
      if u < 0 or u >= n: continue
      dist[u] = (dist[u] + round + e) % 1009
''')
add("s_two_lists", '''  var seen = [false] * n
  var names: [Str] = []
  for i in 0..n: names.push("n{i}")
  for round in 0..r:
    for e in 0..m:
      let p = 3 + e * 3
      let u = a[p]
      let v = a[p + 1]
      if seen[u] and names[v].len > 1: cnt[v] += 1
      seen[v] = true
      dist[u] = (dist[u] + cnt[v]) % 1009
''')
add("s_short_list", '''  var small = [0] * (n - 1)
  for round in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e]
      small[u] = (small[u] + dist[u] + 1) % 1009
      dist[u] = small[u]
  total += small.len
''')
add("s_struct_list", '''  var ps: [P] = []
  for i in 0..n: ps.push(P(i, 2 * i))
  for round in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e]
      let v = a[4 + 3 * e]
      ps[v].x = (ps[u].y + ps[v].x + round) % 1009
  for q in ps: total = (total * 31 + q.x) % 1000003
''')
add("s_float_list", '''  var fs = [0.5] * n
  for round in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e]
      let v = a[4 + 3 * e]
      fs[v] = fs[u] * 0.5 + 1.0
  for f in fs: total = (total * 31 + int(f * 1000.0)) % 1000003
''')
add("s_offset_use", '''  var wide = [0] * (n + 2)
  for round in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e]
      wide[u + 2] = (wide[2 + u] + dist[u] + 1) % 1009
      cnt[u] += wide[u + 2] % 3
''')
add("s_offset_short", '''  for round in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e]
      dist[u + 1] = (dist[1 + u] + round + 1) % 1009
''')
add("s_three_deep", '''  for round in 0..r:
    for k in 0..2:
      for e in 0..m:
        let u = a[3 + 3 * e + k]
        dist[u] = (dist[u] + k + round) % 1009
''')
add("s_while_inside", '''  for round in 0..r:
    var e = 0
    while e < m:
      let u = a[3 + 3 * e]
      dist[u] = (dist[u] + round + 1) % 1009
      e += 1
''')
add("s_same_counter_twice", '''  for round in 0..r:
    for i in 0..m:
      let u = a[3 + 3 * i]
      dist[u] = (dist[u] + 1) % 1009
    for i in 0..n: cnt[i] = (cnt[i] + dist[i]) % 1009
    for i in 0..m:
      let v = a[4 + 3 * i]
      cnt[v] = (cnt[v] + round) % 1009
''')
add("s_counter_shadow", '''  for round in 0..r:
    for i in 0..m:
      let p = 3 + 3 * i
      for k in 0..2:
        let u = a[p + k]
        dist[u] = (dist[u] + k + 1) % 1009
    for k in 0..m:
      for i in 0..2:
        let u = a[3 + 3 * k + i]
        cnt[u] = (cnt[u] + i + 1) % 1009
''')
add("s_in_function", '''  total += relax(a, &dist, m, r)
''')

# ---- lists made in the loop
add("m_fresh", '''  for q in 0..r:
    var eta = [-1] * n
    eta[q % n] = 0
    for e in 0..m:
      let j = 3 + 3 * e
      let u = a[j]
      if eta[u] < 0: continue
      let v = a[j + 1]
      if eta[v] < 0 or eta[u] + a[j + 2] < eta[v]: eta[v] = eta[u] + a[j + 2]
    for i in 0..n: dist[i] = (dist[i] + eta[i] + 2) % 1009
''')
add("m_shorter", '''  for q in 0..r:
    var eta = [-1] * (n - 1)
    for e in 0..m:
      let u = a[3 + 3 * e]
      eta[u] = (eta[u] + q + 2) % 1009
    for i in 0..n - 1: dist[i] = (dist[i] + eta[i] + 2) % 1009
''')
add("m_popped", '''  for q in 0..r:
    var eta = [-1] * n
    if q == 1: eta.pop()
    for e in 0..m:
      let u = a[3 + 3 * e]
      eta[u] = (eta[u] + q + 2) % 1009
    for i in 0..eta.len: dist[i] = (dist[i] + eta[i] + 2) % 1009
''')
add("m_two_scopes", '''  for q in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e]
      if e % 2 == 0:
        var eta = [7] * 2
        eta[u % 2] += 1
        cnt[u] = (cnt[u] + eta[0] + eta[1]) % 1009
      else:
        var eta = [-1] * n
        eta[u] = (eta[u] + q + 2) % 1009
        dist[u] = (dist[u] + eta[u] + 2) % 1009
''')
add("m_inner_short", '''  for q in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e]
      if e % 2 == 1:
        var eta = [-1] * n
        eta[u] = (eta[u] + q + 2) % 1009
        dist[u] = (dist[u] + eta[u] + 2) % 1009
      else:
        var eta = [7] * 2
        eta[u] += 1
        cnt[u % n] = (cnt[u % n] + eta[0] + eta[1]) % 1009
''')
add("m_len_changes", '''  var k = n
  for q in 0..r:
    var eta = [-1] * k
    for e in 0..m:
      let u = a[3 + 3 * e]
      eta[u] = (eta[u] + q + 2) % 1009
    for i in 0..eta.len: dist[i] = (dist[i] + eta[i] + 2) % 1009
    k -= 1
''')
add("m_reassigned", '''  for q in 0..r:
    var eta = [-1] * n
    if q == 1: eta = [5] * (n - 1)
    for e in 0..m:
      let u = a[3 + 3 * e]
      eta[u] = (eta[u] + q + 2) % 1009
    for i in 0..eta.len: dist[i] = (dist[i] + eta[i] + 2) % 1009
''')

# ---- nothing may be assumed: the list read changes, the list indexed changes, a name is another's
add("t_store_into_read", '''  for round in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e]
      dist[u] = (dist[u] + round + 1) % 1009
    if round == 0 and m > 0: a[3 + 3 * (m - 1)] = n
''')
add("t_store_valid", '''  for round in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e]
      dist[u] = (dist[u] + round + 1) % 1009
    if m > 0: a[3] = (a[3] + 1) % n
''')
add("t_bump_read", '''  for round in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e]
      dist[u] = (dist[u] + round + 1) % 1009
    if round == 1 and m > 1: bump(&a, 6, 0 - 1)
''')
add("t_push_read", '''  for round in 0..r:
    for e in 0..m + round:
      let u = a[3 + 3 * e]
      dist[u] = (dist[u] + round + 1) % 1009
    a.push(n)
    a.push(0)
    a.push(0)
''')
add("t_for_var_read", '''  for round in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e]
      dist[u] = (dist[u] + round + 1) % 1009
    if round == 0:
      for var x in a: x += 1
''')
add("t_swap_read", '''  var b = [0] * a.len
  for i in 0..a.len: b[i] = a[i] + 1
  for round in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e]
      dist[u] = (dist[u] + round + 1) % 1009
    swap(&a, &b)
''')
add("t_grow_indexed", '''  for round in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e]
      dist[u] = (dist[u] + round + 1) % 1009
    dist.push(round)
''')
add("t_shrink_indexed", '''  for round in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e]
      dist[u] = (dist[u] + round + 1) % 1009
    if dist.len > 1: dist.pop()
''')
add("t_replace_indexed", '''  for round in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e]
      dist[u] = (dist[u] + round + 1) % 1009
    if round == 0: dist = [1] * (n / 2)
''')
add("t_swap_indexed", '''  var other = [0] * (n / 2 + 1)
  for round in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e]
      dist[u] = (dist[u] + round + 1) % 1009
    swap(&dist, &other)
''')
add("t_var_not_let", '''  for round in 0..r:
    for e in 0..m:
      var u = a[3 + 3 * e]
      if e % 4 == 3: u += n
      dist[u] = (dist[u] + round + 1) % 1009
''')
add("t_shadow_inner", '''  for round in 0..r:
    for e in 0..m:
      if e % 2 == 1:
        let u = n + e
        if round > 1: dist[u] = (dist[u] + round + 1) % 1009
      else:
        let u = a[3 + 3 * e]
        cnt[u] += 1
''')
add("t_shadow_outer_let", '''  for round in 0..r:
    if round == r - 1:
      let u = n + round
      if m > 3: dist[u] = 1
    for e in 0..m:
      if e % 2 == 1:
        let u = a[3 + 3 * e]
        cnt[u] += 1
''')
add("t_bound_moves", '''  var mm = m - 1
  for round in 0..r:
    for e in 0..mm:
      let u = a[3 + 3 * e]
      dist[u] = (dist[u] + round + 1) % 1009
    mm += 1
''')
add("t_pos_moves", '''  for round in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e + round]
      dist[u] = (dist[u] + round + 1) % 1009
''')
add("t_steady_shadowed", '''  for round in 0..r:
    if round % 2 == 0:
      let x0 = 3
      for e in 0..m:
        let u = a[x0 + 3 * e]
        dist[u] = (dist[u] + round + 1) % 1009
    else:
      let x0 = 4 + round % 2
      for e in 0..m:
        let u = a[x0 + 3 * e]
        dist[u] = (dist[u] + round + 1) % 1009
''')
add("t_stride_var", '''  var st = 3
  for round in 0..r:
    for e in 0..m:
      let u = a[3 + st * e]
      dist[u] = (dist[u] + round + 1) % 1009
    if round == 0 and m < 3: st = 1
''')
add("t_list_in_loop", '''  for round in 0..r:
    var b = [0] * m
    for e in 0..m: b[e] = a[3 + 3 * e] + round
    for e in 0..m:
      let u = b[e]
      dist[u] = (dist[u] + round + 1) % 1009
''')
add("t_count_past_end", '''  for round in 0..r:
    for e in 0..m + 1:
      if e == m and round < 1: continue
      let u = a[3 + 3 * e]
      dist[u] = (dist[u] + round + 1) % 1009
''')
add("t_negative_first", '''  for round in 0..r:
    for e in 0 - 1..m:
      if e < 0 and round < 1: continue
      let u = a[3 + 3 * e]
      dist[u] = (dist[u] + round + 1) % 1009
''')
add("t_call_reads", '''  for round in 0..r:
    for e in 0..m:
      let u = peek(a, 3 + 3 * e)
      dist[u] = (dist[u] + round + 1) % 1009
''')

# ---- positions that step with the outer loop's own counter
add("o_top", '''  for q in 0..r:
    let p = 3 + 3 * q
    let src = a[p]
    let dst = a[p + 1]
    dist[src] = (dist[src] + 1) % 1009
    for e in 0..m:
      if dist[dst] > 900: break
      let u = a[3 + 3 * e]
      dist[dst] = (dist[dst] + dist[u] + cnt[src] + 1) % 1009
    cnt[dst] += 1
''')
add("o_top_made", '''  for q in 0..r:
    let p = 3 + 3 * q
    let src = a[p]
    let dst = a[p + 1]
    var eta = [-1] * n
    var legs = [-1] * (n - 1)
    eta[src] = a[p + 2]
    for e in 0..m:
      let j = 3 + 3 * e
      if eta[dst] >= 0 and e > q + 1: break
      let u = a[j]
      if eta[u] < 0: continue
      let v = a[j + 1]
      eta[v] = eta[u] + a[j + 2]
      if q > 1: legs[v] = legs[src] + 1
    total = (total * 31 + eta[dst] + 7) % 1000003
''')
add("o_top_inclusive", '''  for q in 0..=r - 1:
    let src = a[3 + 3 * q]
    for e in 0..m: cnt[e % n] += 1
    dist[src] = (dist[src] + 1) % 1009
    for e in 0..2: dist[src] += e
''')
add("o_top_by", '''  for q in 0..r by 2:
    let src = a[3 + 3 * q]
    for e in 0..2: dist[src] = (dist[src] + e + 1) % 1009
''')
add("o_top_leaves", '''  for q in 0..r:
    if q == 2: break
    let src = a[4 + 3 * q]
    for e in 0..2: dist[src] = (dist[src] + e + 1) % 1009
''')
add("o_top_from", '''  for q in 1..r:
    let src = a[3 * q + 1]
    for e in 0..2: dist[src] = (dist[src] + e + 1) % 1009
''')
add("o_top_and_inner", '''  for q in 0..r:
    for e in 0..m:
      let u = a[3 + 3 * e + q]
      if u >= 0 and u < n and e + q < 2: dist[u] += 1
      let w = a[3 + 3 * q]
      cnt[w] = (cnt[w] + 1) % 1009
''')

# ---- a list read for more than indexes isn't tested whole
add("x_whole_mixed", PRE_IDX + '''  for round in 0..r:
    for e in 0..m:
      let v = idx[(e * 7 + round) % m]
      dist[v] = (dist[v] + round + 1) % 1009
    if m > 0: total += idx[0]
''')
add("x_whole_and_strided", '''  for round in 0..r:
    let src = a[(round * 5) % 3]
    for e in 0..m:
      let u = a[3 + 3 * e]
      dist[u] = (dist[u] + round + 1) % 1009
      if e == 0 and round > 1: cnt[src] += 1
''')
add("x_rows_mixed", PRE_ADJ + '''  for round in 0..r:
    for u in 0..n:
      for k in 0..adj[u].len:
        let v = adj[u][k]
        dist[v] = (dist[v] + dist[u] + round + 1) % 1009
      if adj[u].len > 0: total += adj[u][0]
''')
add("x_rows_len_only", PRE_ADJ + '''  for round in 0..r:
    for u in 0..n:
      var k = 0
      while k < adj[u].len:
        let v = adj[u][k]
        dist[v] = (dist[v] + dist[u] + round + 1) % 1009
        k += 1
''')

# ---- a name bound again by a form whose scope the pass doesn't follow
add("b_if_binding", '''  for round in 0..r:
    for e in 0..m:
      if e % 2 == 1 and round > 0:
        if u = maybe(e, n): dist[u] = 1
      else:
        let u = a[3 + 3 * e]
        cnt[u] += 1
''')
add("b_if_binding_and", '''  for round in 0..r:
    for e in 0..m:
      if e % 2 == 1:
        if u = maybe(e, n) and round > 0: dist[u] = 1
        else: cnt[e % n] += 2
      else:
        let u = a[3 + 3 * e]
        cnt[u] += 1
''')
add("b_tuple_let", '''  for round in 0..r:
    for e in 0..m:
      if e % 2 == 1 and round > 0:
        let (u, w) = two(e, n)
        dist[u] = w
      else:
        let u = a[3 + 3 * e]
        cnt[u] += 1
''')
add("b_compr", '''  for round in 0..r:
    for e in 0..m:
      if e == m - 1 and round > 0:
        let got = [dist[u] for u in n - 1..n + 1]
        total += got.len
      else:
        let u = a[3 + 3 * e]
        cnt[u] += 1
''')
add("b_compr_list", '''  var idx: [Int] = []
  for e in 0..m: idx.push(a[4 + 3 * e] % n)
  var far = [n, n + 1]
  for round in 0..r:
    for v in idx: cnt[v] += 1
    if round > 0:
      let got = [dist[v] for v in far]
      total += got.len
''')
add("b_for_pair", '''  var idx: [Int] = []
  for e in 0..m: idx.push(a[4 + 3 * e])
  for round in 0..r:
    for k, v in idx:
      dist[v] = (dist[v] + k + round) % 1009
      if round > 1: dist[k] = 1
''')
add("b_for_pair_shadow", '''  var idx: [Int] = []
  for e in 0..m: idx.push(a[4 + 3 * e] % n)
  var far = [n, n + 1]
  for round in 0..r:
    for v in idx: cnt[v] += 1
    if round > 0:
      for v, w in far: dist[w] = v
''')
add("b_list_shadowed", '''  var idx: [Int] = []
  for e in 0..m: idx.push(a[4 + 3 * e] % n)
  var far = [[n, n + 1]]
  for round in 0..r:
    for e in 0..m:
      let v = idx[e]
      cnt[v % n] += 1
    if round > 0:
      for row in far:
        let w = row[1]
        dist[w] = 1
''')
add("b_indexed_shadowed", '''  var idx: [Int] = []
  for e in 0..m: idx.push(a[4 + 3 * e] % n)
  var small = [[0]]
  for round in 0..r:
    for e in 0..m:
      let v = idx[e]
      cnt[v] += 1
      if round > 0 and e == m - 1:
        for var row in small: row[v] = 1
''')
add("b_while_shadow", '''  for round in 0..r:
    var e = 0
    while e < m:
      if e == m - 1 and round > 0:
        let u = n + round
        dist[u] = 1
      else:
        let u = a[3 + 3 * e]
        cnt[u] += 1
      e += 1
''')

# ---- a whole list of indexes, and a list of lists of them
add("w_for_in", PRE_IDX + '''  for round in 0..r:
    for v in idx: dist[v] = (dist[v] + round + 1) % 1009
''')
add("w_index_any", PRE_IDX + '''  for round in 0..r:
    for e in 0..m:
      let v = idx[(e * 7 + round) % m]
      dist[v] = (dist[v] + round + 1) % 1009
''')
add("w_csr", '''  var start = [0] * (n + 1)
  var col: [Int] = []
  for u in 0..n:
    for e in 0..m:
      if a[3 + 3 * e] == u: col.push(a[4 + 3 * e])
    start[u + 1] = col.len
  for round in 0..r:
    for u in 0..n:
      var s = 0
      for k in start[u]..start[u + 1]: s += dist[col[k]] + 1
      cnt[u] = (cnt[u] + s) % 1009
    for u in 0..n: dist[u] = (cnt[u] + round) % 1009
''')
add("w_while", PRE_IDX + '''  for round in 0..r:
    var k = 0
    while k < idx.len:
      let v = idx[k]
      dist[v] = (dist[v] + round + 1) % 1009
      k += 2
''')
add("w_store_into", PRE_IDX + '''  for round in 0..r:
    for v in idx: dist[v] = (dist[v] + round + 1) % 1009
    if round == 0 and m > 0: idx[m - 1] = n
''')
add("w_pushed", PRE_IDX + '''  for round in 0..r:
    for v in idx: dist[v] = (dist[v] + round + 1) % 1009
    idx.push(n + round)
''')
add("w_for_var", PRE_IDX + '''  for round in 0..r:
    for var v in idx:
      dist[v] = (dist[v] + round + 1) % 1009
      if round == 0: v += 1
''')
add("w_bad_never_read", PRE_IDX + '''  for round in 0..r:
    for e in 0..m - 1:
      let v = idx[e]
      dist[v] = (dist[v] + round + 1) % 1009
''')
add("w_top_only", PRE_IDX + '''  for e in 0..m:
    let v = idx[e]
    dist[v] = (dist[v] + e + 1) % 1009
''')
add("w_offset", PRE_IDX + '''  var wide = [0] * (n + 3)
  for round in 0..r:
    for v in idx:
      wide[3 + v] = (wide[v + 3] + round + 1) % 1009
      dist[v + 1] = wide[v + 3]
''')
add("r_for_in", PRE_ADJ + '''  for round in 0..r:
    for u in 0..n:
      for v in adj[u]: dist[v] = (dist[v] + dist[u] + round + 1) % 1009
''')
add("r_offset", PRE_ADJ + '''  var wide = [0] * (n + 2)
  for round in 0..r:
    for u in 0..n:
      for v in adj[u]:
        wide[2 + v] = (wide[2 + v] + round + 1) % 1009
        dist[v] = (dist[v] + wide[v + 2]) % 1009
''')
add("r_index", PRE_ADJ + '''  for round in 0..r:
    for u in 0..n:
      for k in 0..adj[u].len:
        let v = adj[u][k]
        dist[v] = (dist[v] + dist[u] + round + 1) % 1009
''')
add("r_row_pushed", PRE_ADJ + '''  for round in 0..r:
    for u in 0..n:
      for v in adj[u]: dist[v] = (dist[v] + dist[u] + round + 1) % 1009
    adj[round % n].push(n + round)
''')
add("r_row_stored", PRE_ADJ + '''  for round in 0..r:
    for u in 0..n:
      for v in adj[u]: dist[v] = (dist[v] + dist[u] + round + 1) % 1009
    if round == 0 and adj[0].len > 0: adj[0][0] = n
''')
add("r_row_replaced", PRE_ADJ + '''  for round in 0..r:
    for u in 0..n:
      for v in adj[u]: dist[v] = (dist[v] + dist[u] + round + 1) % 1009
    if round == 0: adj[n - 1] = [n, n + 1]
''')
add("r_rows_replaced", PRE_ADJ + '''  for round in 0..r:
    for u in 0..adj.len:
      for v in adj[u]: dist[v] = (dist[v] + dist[u] + round + 1) % 1009
    if round == 0: adj = [[n]]
''')
add("r_for_var_row", PRE_ADJ + '''  for round in 0..r:
    for u in 0..n:
      for var v in adj[u]:
        dist[v] = (dist[v] + round + 1) % 1009
        if round == 0: v += 1
''')
add("r_work_queue", PRE_ADJ + '''  for round in 0..r:
    var seen = [0] * n
    var queue: [Int] = []
    queue.push(round % n)
    seen[round % n] = 1
    var read = 0
    while read < queue.len:
      let u = queue[read]
      read += 1
      for v in adj[u]:
        if seen[v] != 0: continue
        seen[v] = 1
        dist[v] = (dist[v] + dist[u] + 1) % 1009
        queue.push(v)
''')

def inputs():
    rng = random.Random(11)
    out = []
    def mk(n, m, r, recs, tail=()):
        out.append(" ".join(str(x) for x in [n, m, r] + recs + list(tail)))
    def recs(n, m):
        xs = []
        for _ in range(m): xs += [rng.randrange(n), rng.randrange(n), rng.randrange(1, 9)]
        return xs
    for n, m in [(7, 9), (5, 12), (2, 4), (1, 3), (9, 1), (6, 0), (3, 2)]:
        base = recs(n, m)
        for r in [0, 1, 2, 3, 5]:
            mk(n, m, r, base, [1, 2])
        if m == 0: continue
        for k in sorted(set([0, m // 2, m - 1])):
            for field in [0, 1]:
                for bad in [n, n - 1, n + 1, -1, 2 * n, 1 << 62, -(1 << 63), (1 << 63) - 1]:
                    xs = list(base)
                    xs[3 * k + field] = bad
                    mk(n, m, 3, xs, [0])
        mk(n, m, 3, base[:-2])
        mk(n, m + 1, 3, base, [0])
        mk(n, m, 3, base, [n, n, n, -1])
    return out

def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for name, body in P.items():
        with open(os.path.join(out, name + ".vu"), "w") as f: f.write(HEAD + body + TAIL)
    with open(os.path.join(out, "inputs.txt"), "w") as f: f.write("\n".join(inputs()) + "\n")
    print(len(P), "programs,", len(inputs()), "inputs")

main()
