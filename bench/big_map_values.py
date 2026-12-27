#!/usr/bin/env python3
"""Maps with big values: the table in CHANGELOG.md, "Maps with big values".

    python3 bench/big_map_values.py [RUNS] [VU]

Writes one Vu program for each size of value (a struct of Ints and one empty list), builds it twice with the
same compiler, with the values outside the table (VU_MAP_IN=1) and in it (VU_MAP_IN=100000), and prints
outside / in for each case: cycles, instructions, page faults. Of RUNS runs (3) it takes the one with the
fewest cycles, which depend on what else the machine does. Where much memory comes from the system, the
instructions vary too (by up to 0.14 of the ratio between two runs), with the page faults.
macOS only: it reads /usr/bin/time -l.
"""
import os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = int(sys.argv[1]) if len(sys.argv) > 1 else 3
VU = sys.argv[2] if len(sys.argv) > 2 else f'{HERE}/../vu'
MOD = 1000003

PROGRAM = '''type V:
%s
  xs: [Int]
fn mk(k: Int) -> V:
  return V(%s[])
fn fill(var m: {Int: V}, n: Int, stp: Int):
  for i in 0..n:
    let k = i * stp %% 1000003
    m[k] = mk(k)
fn read(m: {Int: V}, n: Int, stp: Int) -> Int:
  var t = 0
  for i in 0..n:
    let k = i * stp %% 1000003
    t += m[k].f0 + m[k].xs.len
  return t
fn main():
  let n = arg(1, 0)
  let reps = arg(2, 0)
  let stp = arg(3, 0)
  var t = 0
  if arg(4, 0) == 0:
    for r in 0..reps:
      var m: {Int: V} = {}
      fill(&m, n, stp)
      t += m.len
  else:
    var m: {Int: V} = {}
    fill(&m, n, stp)
    for r in 0..reps: t += read(m, n, stp)
  print("{t}")
'''

# (bytes of a value, what, keys, times, the step from key to key, 0: add them, 1: look them up)
CASES = [
    (288, '20,000 keys added, spread out', 20000, 10, 7919, 0),
    (288, '20,000 keys looked up, 100 times', 20000, 100, 7919, 1),
    (512, '20,000 keys added, spread out', 20000, 10, 7919, 0),
    (512, '1,000 keys added, spread out', 1000, 300, 7919, 0),
    (512, '1,000 keys looked up, 3,000 times', 1000, 3000, 7919, 1),
    (960, '20,000 keys added, spread out', 20000, 10, 7919, 0),
    (512, '5 keys added', 5, 60000, 7919, 0),
    (512, '1,000 keys added in increasing order', 1000, 300, 1, 0),
    (288, '1,000 keys added in increasing order', 1000, 300, 1, 0),
]


def expected(n, reps, step, what):
    keys = [i * step % MOD for i in range(n)]
    return str(reps * (sum(keys) if what else len(set(keys))))


def run(exe, args):
    best = None
    for _ in range(RUNS):
        r = subprocess.run(['/usr/bin/time', '-l', exe, *map(str, args)], capture_output=True, text=True)
        got = lambda name: float(re.search(r'([\d.]+)\s+' + name, r.stderr)[1])
        now = (got('cycles elapsed'), got('instructions retired'), got('page reclaims'))
        if r.returncode or r.stdout.strip() != expected(*args): sys.exit(f'{exe} {args}: wrong output {r.stdout.strip()!r}')
        if best is None or now < best: best = now
    return best


if sys.platform != 'darwin': sys.exit('macOS only: this reads /usr/bin/time -l')
with tempfile.TemporaryDirectory() as d:
    for size in sorted({c[0] for c in CASES}):
        n = (size - 24) // 8   # a list's header is 24 bytes
        open(f'{d}/v{size}.vu', 'w').write(PROGRAM % ('\n'.join(f'  f{i}: Int' for i in range(n)), 'k, ' * n))
        for kind, limit in (('out', '1'), ('in', '100000')):
            subprocess.run([VU, 'build', f'{d}/v{size}.vu', '-o', f'{d}/v{size}.{kind}'], env=dict(os.environ, VU_MAP_IN=limit), check=True)
    print('| value | case | cycles | instructions | page faults |\n|---|---|---|---|---|')
    for size, name, *args in CASES:
        o, i = (run(f'{d}/v{size}.{kind}', args) for kind in ('out', 'in'))
        print(f'| {size} bytes | {name} | {o[0] / i[0]:.2f} | {o[1] / i[1]:.2f} | {o[2]:,.0f} / {i[2]:,.0f} |')
