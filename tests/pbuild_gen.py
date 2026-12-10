# tests/pbuild_gen.py SEED N: a program of N functions mixing what build's queue in parts merges
# (pbuild in compiler/c5_build.vu): lists kept narrow past the program's budget of copies, closures and
# named functions as values, generic functions and types, tuples, ==, copy(), to_json/from_json,
# structs, enums. run_pbuild.py builds it in parts and in order: the C must be the same.
import random, sys
seed = int(sys.argv[1]); n = int(sys.argv[2])
r = random.Random(seed)
out = []
out.append('''type Pt:
  x, y: Int

type Box[T]:
  v: T
  n: Int

type Sh:
  Dot(p: Pt)
  Seg(a: Pt, b: Pt)

fn mk[T](own v: T, n: Int) -> Box[T]:
  return Box(v, n)

fn pick[T](xs: [T], better: fn(T, T) -> Bool) -> T:
  var b = xs[0]
  for x in xs:
    if better(x, b): b = x
  return b

fn twice(f: fn(Int) -> Int, x: Int) -> Int:
  return f(f(x))

fn inc(x: Int) -> Int:
  return x + 1
''')
kinds = ['nl', 'clo', 'gen', 'tup', 'eq', 'json', 'enum', 'plain']
names = []
for i in range(n):
    k = r.choice(kinds)
    nm = f'f{i}_{k}'
    names.append(nm)
    a = r.randint(2, 9)
    if k == 'nl':
        out.append(f'''fn {nm}(m: Int) -> Int:
  var xs: [Int] = []
  for i in 0..m: xs.push(i % {a})
  var ys = [0] * m
  for i in 0..m: ys[i] = xs[i] * {a} + i % 7
  var zs: [Int] = []
  for i in 0..m: zs.push(ys[i] - xs[i])
  var s = 0
  for i in 0..m: s += xs[i] + ys[i] + zs[i]
  return s % 1000003
''')
    elif k == 'clo':
        out.append(f'''fn {nm}(m: Int) -> Int:
  let k = m % {a} + 1
  var s = twice(fn(x) => x * k + {a}, m % 100)
  s += twice(inc, m % 50)
  let g: fn(Int) -> Int = inc
  s += g(k)
  return s % 1000003
''')
    elif k == 'gen':
        out.append(f'''fn {nm}(m: Int) -> Int:
  let b = mk(m % {a}, {a})
  let c = mk("s{i}", m % 3)
  let d = mk([m, {a}], 2)
  let best = pick([m % 10, {a}, 3], fn(p, q) => p > q)
  return b.v + b.n + c.v.len + c.n + d.v[1] + best
''')
    elif k == 'tup':
        out.append(f'''fn {nm}(m: Int) -> Int:
  let t = (m % {a}, "t{i}", [1, 2, {a}])
  let (p, q, r) = t
  return p + q.len + r[2]
''')
    elif k == 'eq':
        out.append(f'''fn {nm}(m: Int) -> Int:
  let a = Pt(m % {a}, {a})
  let b = copy(a)
  var c = [Pt(1, 2), Pt(m % 5, {a})]
  let d = copy(c)
  var s = 0
  if a == b: s += 1
  if c == d: s += 2
  let e = {{"k": [m % 3]}}
  if e == copy(e): s += 4
  return s
''')
    elif k == 'json':
        out.append(f'''fn {nm}(m: Int) -> Int:
  let p = Pt(m % {a}, {a} * 2)
  let t = to_json(p)
  let q = from_json(t, Pt) else Pt(0, 0)
  let bs = from_json("[{a}, 1]", [Int]) else []
  return q.x + q.y + t.len + bs.len
''')
    elif k == 'enum':
        out.append(f'''fn {nm}(m: Int) -> Int:
  let s = Seg(Pt(m % {a}, 1), Pt({a}, 2)) if m % 2 == 0 else Dot(Pt(m % {a}, 0))
  match s:
    Dot(p): return p.x + 1
    Seg(a, b): return a.x + b.x + b.y
''')
    else:
        out.append(f'''fn {nm}(m: Int) -> Int:
  var s = 0
  for i in 0..m % 50 + {a}:
    s += i * {a} % 13
  return s
''')
out.append('fn main():\n  var t = 0')
for nm in names:
    out.append(f'  t = (t * 31 + {nm}({r.randint(10, 300)})) % 1000000007')
out.append('  print("{t}")\n')
print('\n'.join(out))
