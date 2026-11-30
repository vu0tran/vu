"""Random loop nests over lists of lists and flat lists, for tests/run_tile.sh: each program has
several nests of 2 or 3 range loops whose body is one assignment to a list element (the shapes
compiler/c4c_tile.vu reorders, tiles or runs unchecked), with random index forms (counters, offsets,
names, r * n + c), bounds that sometimes go past the lists' ends, rows cut short, reads of the list
being assigned at the same or other elements, and Float and Int arithmetic. After each nest the
program prints a hash of the list it assigned (each element's text, so any bit that differs shows).
  python3 tile_gen.py FIRST_SEED LAST_SEED DIR   (writes DIR/t<seed>.vu)"""
import random, sys

HEAD = '''fn lcg(x: Int) -> Int:
  return x *% 6364136223846793005 +% 1442695040888963407

fn mat(r: Int, c: Int, seed: Int) -> [[Float]]:
  var m: [[Float]] = []
  var x = seed
  for i in 0..r:
    var row: [Float] = []
    for j in 0..c:
      x = lcg(x)
      row.push(float((x >> 33) % 1000) / 7.0)
    m.push(row)
  return m

fn imat(r: Int, c: Int, seed: Int) -> [[Int]]:
  var m: [[Int]] = []
  var x = seed
  for i in 0..r:
    var row: [Int] = []
    for j in 0..c:
      x = lcg(x)
      row.push(x >> 20)
    m.push(row)
  return m

fn flat(n: Int, seed: Int) -> [Float]:
  var m: [Float] = []
  var x = seed
  for i in 0..n:
    x = lcg(x)
    m.push(float((x >> 33) % 1000) / 7.0)
  return m

fn hs(h: Int, s: Str) -> Int:
  var x = h
  for c in bytes(s): x = x *% 131 +% int(c)
  return x

fn hm(m: [[Float]]) -> Int:
  var h = 7
  for r in m:
    h = hs(h, "|")
    for v in r: h = hs(h, "{v} ")
  return h

fn hi(m: [[Int]]) -> Int:
  var h = 7
  for r in m:
    h = hs(h, "|")
    for v in r: h = h *% 1000003 +% v
  return h

fn hf(xs: [Float]) -> Int:
  var h = 7
  for v in xs: h = hs(h, "{v} ")
  return h
'''

def gen(seed):
    R = random.Random(seed)
    out = [HEAD]
    calls = []
    nk = R.randint(4, 8)
    for kk in range(nk):
        kind = R.choice(['f', 'f', 'f', 'flat', 'flat', 'int', 'acc', 'acc'])
        acc = kind == 'acc'
        if acc: kind = R.choice(['f', 'f', 'flat'])
        # most nests stay in range (lists with room to spare, bounds and names that keep every index
        # inside them), so the program goes on to the next nest; the others may stop it
        safe = R.random() < 0.85
        d = 3 if acc else R.choice([2, 2, 3])
        names = ['i', 'j', 'k'][:d]
        R.shuffle(names)
        n = R.choice([0, 1, 2, 5, 8, 31, 33, 40, 64, 70])
        if d == 3: n = min(n, 33)
        def bound():
            if safe: return R.choice(['2', '2', '3']), R.choice(['n', 'n', 'n', 'n - 1', 'n - 2', 'm'])
            lo = R.choice(['0', '0', '0', '1', '2'])
            hi = R.choice(['n', 'n', 'n', 'n - 1', 'n - 2', 'n + 1', 'm', 'a.len'])
            return lo, hi
        loops = [(v,) + bound() for v in names]
        def ix(allow_none=True):
            c = R.choice(names)
            return R.choice([c, c, c, c + ' + 1', c + ' - 1', c + ' + m', 'm', '0', c + ' - m'])
        def fix():
            r, c = R.choice(names), R.choice(names)
            return R.choice([f'{r} * n + {c}', f'{r} * n + {c}', f'n * {r} + {c}', f'({r} + 1) * n + {c}',
                             f'{r} * n + {c} - 1', f'{r} * n + {c} + 1', f'{r} * m + {c}', f'{r} * 3 + {c}', c, f'{c} + m'])
        if kind == 'flat':
            wt, wix = '[Float]', f'w[{fix()}]'
        elif kind == 'int':
            wt, wix = '[[Int]]', f'w[{ix()}][{ix()}]'
        else:
            wt, wix = '[[Float]]', f'w[{ix()}][{ix()}]'
        at = '[[Int]]' if kind == 'int' else '[[Float]]'
        def leaf():
            r = R.random()
            if r < 0.4: return f'a[{ix()}][{ix()}]'
            if r < 0.55: return wix
            if r < 0.65: return (f'w[{fix()}]' if kind == 'flat' else f'w[{ix()}][{ix()}]')
            if r < 0.8 and kind != 'int': return f'f[{fix()}]'
            return R.choice(['3', '5', '-2']) if kind == 'int' else R.choice(['0.5', '2.0', '-1.25', 'x'])
        def expr(depth):
            if depth == 0 or R.random() < 0.35: return leaf()
            if kind == 'int':
                op = R.choice(['+%', '-%', '*%', '^', '&', '|', '+'])
                return f'({expr(depth - 1)} {op} {expr(depth - 1)})'
            r = R.random()
            if r < 0.15: return f'min({expr(depth - 1)}, {expr(depth - 1)})'
            if r < 0.22: return f'max({expr(depth - 1)}, {expr(depth - 1)})'
            if r < 0.27: return f'abs({expr(depth - 1)})'
            if r < 0.3: return f'sqrt({expr(depth - 1)})'
            op = R.choice(['+', '-', '*', '/', '+', '*'])
            return f'({expr(depth - 1)} {op} {expr(depth - 1)})'
        if kind == 'int': op = R.choice(['=', '=', '+%=', '*%=', '-%=', '+='])
        else: op = R.choice(['=', '+=', '+=', '-=', '*=', '/='])
        body = f'{wix} {op} {expr(2)}'
        fn = f'k{kk}'
        lines = [f'fn {fn}(var w: {wt}, a: {at}, f: [Float], n: Int, m: Int, x: Float):']
        ind = '  '
        if acc:
            # the sum in a variable: for p: for q: (var s = init; for r: s += E; w[...] = s)
            (v0, lo0, hi0), (v1, lo1, hi1), (v2, lo2, hi2) = loops
            def aix(c):
                return R.choice([c, c, c, c + ' + 1', c + ' - 1', 'm', c + ' + m'])
            if kind == 'flat':
                wix = R.choice([f'w[{v0} * n + {v1}]', f'w[{v1} * n + {v0}]', f'w[{v0} * m + {v1}]', f'w[{v0} * n + {v1} + 1]'])
            else:
                wix = R.choice([f'w[{v0}][{v1}]', f'w[{v0}][{v1}]', f'w[{v1}][{v0}]', f'w[{aix(v0)}][{aix(v1)}]'])
            def aleaf():
                r = R.random()
                if r < 0.75:
                    rr, cc = R.choice([(v0, v2), (v2, v1), (v2, v1), (v1, v2), (v2, v0)])
                    return f'a[{aix(rr)}][{aix(cc)}]'
                if r < 0.85: return f'f[{v2} * n + {v1}]'
                if r < 0.9: return R.choice([f'w[{v0}][{v1}]', f'w[{v2}][{v1}]'] if kind != 'flat' else [f'w[{v2} * n + {v1}]'])
                return R.choice(['0.5', 'x', '-2.0'])
            def aexpr(depth):
                if depth == 0 or R.random() < 0.3: return aleaf()
                return f'({aexpr(depth - 1)} {R.choice(["+", "-", "*", "/", "*"])} {aexpr(depth - 1)})'
            e = aexpr(2)
            sform = R.choice([f's += {e}', f's += {e}', f's = s + {e}', f's -= {e}', f's = s - {e}'])
            init = R.choice(['0.0', '0.0', '-0.0', 'x', '1.5'])
            lines += [f'  for {v0} in {lo0}..{hi0}:', f'    for {v1} in {lo1}..{hi1}:', f'      var s = {init}',
                      f'      for {v2} in {lo2}..{hi2}:', f'        {sform}', f'      {wix} {R.choice(["=", "=", "+="])} s']
        else:
            for v, lo, hi in loops:
                lines.append(f'{ind}for {v} in {lo}..{hi}:')
                ind += '  '
            lines.append(ind + body)
        out.append('\n'.join(lines) + '\n')
        # the lists: sized around n, sometimes a row cut short
        rw = n + R.choice([0, 0, 1, 2, -1]); cw = n + R.choice([0, 0, 1, 2, -1])
        if safe: rw, cw = n + 3, n + 3
        rw, cw = max(rw, 0), max(cw, 0)
        ra = n + R.choice([0, 1, 2, -1]); ca = n + R.choice([0, 1, 2, -1])
        if safe: ra, ca = n + 3, n + 3
        ra, ca = max(ra, 0), max(ca, 0)
        fl = max(0, n * n + R.choice([0, n, 2 * n + 2, -1, 3 * n]))
        m = R.choice([0, 1, 1, 2, -1])
        if safe: fl, m = (n + 3) * (n + 3) + 3 * n + 8, R.choice([0, 1, 1, 2])
        c = []
        if kind == 'flat': c.append(f'  var w{kk} = flat({fl}, {kk + 1})')
        elif kind == 'int': c.append(f'  var w{kk} = imat({rw}, {cw}, {kk + 1})')
        else: c.append(f'  var w{kk} = mat({rw}, {cw}, {kk + 1})')
        cut_a = not safe and R.random() < 0.3 and ra > 1
        av = 'var' if cut_a else 'let'
        if kind == 'int': c.append(f'  {av} a{kk} = imat({ra}, {ca}, {kk + 50})')
        else: c.append(f'  {av} a{kk} = mat({ra}, {ca}, {kk + 50})')
        c.append(f'  let f{kk} = flat({fl}, {kk + 99})')
        if not safe and R.random() < 0.3 and kind != 'flat' and rw > 1:
            c.append(f'  w{kk}[{R.randrange(rw)}].truncate({max(0, cw - R.randint(1, 3))})')
        if cut_a:
            c.append(f'  a{kk}[{R.randrange(ra)}].truncate({max(0, ca - R.randint(1, 3))})')
        c.append(f'  {fn}(&w{kk}, a{kk}, f{kk}, {n}, {m}, 0.75)')
        h = {'flat': 'hf', 'int': 'hi'}.get(kind, 'hm')
        c.append(f'  print("{kk} {{{h}(w{kk})}}")')
        calls.append('\n'.join(c))
    out.append('fn main():\n' + '\n'.join(calls) + '\n')
    return '\n'.join(out)

if __name__ == '__main__':
    a, b, d = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    for s in range(a, b):
        open(f'{d}/t{s}.vu', 'w').write(gen(s))
