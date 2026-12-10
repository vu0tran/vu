"""Incremental `vu check --state` against the whole check, edit after edit (Round 24H).

Replays a sequence of edits (random and realistic: statements added to function bodies, errors typed and
fixed, lines deleted or doubled, literals and names changed, signatures changed, functions and imports
added, generic functions' bodies edited, edits saved, another file edited) on a copy of a program, the
edited text given as the language server gives it (--buffer). After each edit, the check with the state
of the last check that found nothing (--state, incremental when it can be) must print exactly what the
check without one prints: the error, and the index that hover, definition and completion read.

  python3 tests/lsp_replay.py [--seed N] [--steps N] [--vlint] [--modules] [--prog DIR MAIN FILE...] [--verbose]

Prints one line per program and a summary; exits 1 on any difference."""
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
VUC = os.environ.get('VUC', os.path.join(ROOT, 'compiler', 'vuc'))
FN = re.compile(r'^(export )?fn (\w+)(\[)?')


FSKIPS = 0  # ... and some of the focus's own (Round 25C)
SKIPS = 0  # checks that skipped unchanged files' bodies (Round 25A)
RELOADS = 0  # checks that skipped unchanged files' bodies, then loaded the program again whole (Round 25A)


def run(args):
    env = dict(os.environ, VU_INC_TRACE='1')
    r = subprocess.run([VUC] + args, capture_output=True, text=True, env=env, timeout=600)
    trace = [l for l in r.stderr.splitlines() if l.startswith('vu: check: ')]
    # ('vu: load: ...': loaded again, whole, after the bodies of unchanged files were skipped: Round 25A)
    err = '\n'.join(l for l in r.stderr.splitlines() if not l.startswith('vu: check: ') and not l.startswith('vu: load: '))
    global RELOADS
    global SKIPS
    RELOADS += sum(1 for l in r.stderr.splitlines() if l.startswith('vu: load: again'))
    SKIPS += sum(1 for l in r.stderr.splitlines() if l.startswith('vu: load: the bodies of'))
    global FSKIPS
    FSKIPS += sum(1 for l in r.stderr.splitlines() if l.startswith('vu: load: the bodies of') and not l.endswith(' 0 of the focus\'s'))
    return r.stdout, err, r.returncode, (trace[0][11:] if trace else '')


def functions(lines):
    """[(name, generic, header line, body lines)] of the top-level functions (0-based line numbers)."""
    out = []
    for i, l in enumerate(lines):
        m = FN.match(l)
        if not m or not l.rstrip().endswith(':'): continue
        body = []
        j = i + 1
        while j < len(lines) and (lines[j] == '' or lines[j][0] in ' \t'):
            if lines[j].strip() and not lines[j].strip().startswith('#'): body.append(j)
            j += 1
        if body: out.append((m.group(2), bool(m.group(3)), i, body))
    return out


def indent(l): return l[:len(l) - len(l.lstrip())]


class Replay:
    def __init__(self, src_dir, root, files, seed, verbose):
        self.work = tempfile.mkdtemp(prefix='vurep_')
        for f in os.listdir(src_dir):
            if f.endswith(('.vu', '.pkg', '.c', '.h')): shutil.copy(os.path.join(src_dir, f), self.work)
        self.root = os.path.join(self.work, root)
        self.files = [os.path.join(self.work, f) for f in files]
        self.state = os.path.join(self.work, '.state')
        self.buf = os.path.join(self.work, '.buffer')
        self.rng = random.Random(seed)
        self.verbose = verbose
        self.texts = {f: open(f).read() for f in self.files}   # the editor's buffers
        self.base = dict(self.texts)                              # what's on disk
        self.n = 0
        self.modes = {'incremental': 0, 'full': 0}
        self.diffs = []
        self.errors = 0

    def check(self, label, focus):
        open(self.buf, 'w').write(self.texts[focus])
        common = ['check', '--json', '--index', '--focus', focus, '--buffer', focus, self.buf]
        inc = run(common + ['--state', self.state, self.root])
        ref = run(common + [self.root])
        mode = inc[3].split(' ')[0]
        self.modes[mode if mode in self.modes else 'none'] = self.modes.get(mode if mode in self.modes else 'none', 0) + 1
        if inc[2] != 0: self.errors += 1
        # (the compiler panicking is never the answer, even when both checks do)
        same = inc[:3] == ref[:3] and 'panic:' not in inc[1] and 'panic:' not in ref[1]
        if not same and os.environ.get('VU_REPLAY_KEEP'):
            shutil.copy(self.buf, os.path.join(os.environ['VU_REPLAY_KEEP'], f'{len(self.diffs)}_{os.path.basename(focus)}'))
        if self.verbose or not same:
            first = (ref[1].splitlines() or [''])[0][:150]
            print(f'  {"ok  " if same else "DIFF"} {label} [{os.path.basename(focus)}] {inc[3][:70]} | {first}')
        if not same:
            self.diffs.append((label, focus, inc, ref))
        return inc[2] == 0

    def edit(self, focus):
        """One edit of the buffer of focus: returns its label."""
        lines = self.texts[focus].split('\n')
        fns = functions(lines)
        plain = [f for f in fns if not f[1]]
        generic = [f for f in fns if f[1]]
        self.n += 1
        n = self.n
        kinds = ['stmt'] * 4 + ['type_err'] * 3 + ['del'] * 2 + ['dup'] * 2 + ['lit'] * 2 + ['ident'] * 2 + \
                ['comment', 'sig', 'newfn', 'import', 'generic', 'ret', 'call']
        k = self.rng.choice(kinds)
        if k == 'generic' and not generic: k = 'stmt'
        if not plain: k = 'newfn'
        pick = self.rng.choice(generic if k == 'generic' else plain) if plain else None
        if pick:
            name, _, hdr, body = pick
            at = self.rng.choice(body)
            ind = indent(lines[at]) or '  '
        if k == 'stmt' or k == 'generic':
            lines.insert(at, f'{ind}let zq{n} = {n} + 1')
        elif k == 'type_err':
            lines.insert(at, f'{ind}let zq{n}: Int = "x{n}"')
        elif k == 'comment':
            lines.insert(at, f'{ind}# note {n}')
        elif k == 'del':
            del lines[at]
        elif k == 'dup':
            lines.insert(at, lines[at])
        elif k == 'lit':
            m = re.search(r'(?<![\w.])\d+(?![\w.])', lines[at])
            if m: lines[at] = lines[at][:m.start()] + f'"s{n}"' + lines[at][m.end():]
            else: lines.insert(at, f'{ind}let zq{n} = true and 1')
        elif k == 'ident':
            words = re.findall(r'\b[a-z_]\w*\b', self.texts[focus])
            ms = list(re.finditer(r'\b[a-z_]\w*\b', lines[at]))
            if ms and words:
                m = self.rng.choice(ms)
                lines[at] = lines[at][:m.start()] + self.rng.choice(words) + lines[at][m.end():]
        elif k == 'ret':
            lines.insert(at, f'{ind}return')
        elif k == 'call':
            # a call of another function of the file with no arguments (often the wrong number)
            other = self.rng.choice(plain)[0]
            lines.insert(at, f'{ind}let zq{n} = {other}()')
        elif k == 'sig':
            h = lines[hdr]
            p = h.find('(')
            if name != 'main' and p > 0:
                close = h[p:].startswith('()')
                lines[hdr] = h[:p + 1] + f'zq{n}: Int' + ('' if close else ', ') + h[p + 1:]
            else:
                lines.insert(at, f'{ind}let zq{n} = {n}')
        elif k == 'newfn':
            lines += [f'fn zq_new{n}(a: Int) -> Int:', f'  return a + {n}', '']
        elif k == 'import':
            others = [os.path.basename(f)[:-3] for f in self.files if f != focus and f != self.root]
            if others: lines.insert(0, f'import {self.rng.choice(others)}')
            else: lines.insert(0, f'import zq_missing{n}')
        self.texts[focus] = '\n'.join(lines)
        return k

    def replay(self, steps):
        # first: the whole check makes the state
        focus = self.files[0]
        self.check('start', focus)
        for s in range(steps):
            r = self.rng.random()
            if r < 0.08 and len(self.files) > 1:
                focus = self.rng.choice(self.files)
                self.check('switch', focus)
                continue
            if r < 0.14:
                # saved: the other checks read it from disk
                open(focus, 'w').write(self.texts[focus])
                self.base[focus] = self.texts[focus]
                self.check('save', focus)
                continue
            if r < 0.40:
                # fixed: back to the text on disk
                self.texts[focus] = self.base[focus]
                self.check('revert', focus)
                continue
            label = self.edit(focus)
            ok = self.check(label, focus)
            if not ok and self.rng.random() < 0.6:
                self.texts[focus] = self.base[focus]
                self.check('fix', focus)

    def done(self):
        shutil.rmtree(self.work, ignore_errors=True)


# Edits aimed at what could tie one function's check to another function's body (attack round 2): each
# scenario is files, then edits of one file's buffer in turn ('=' at the start of an edit: saved too).
LIB = 'type Box:\n  v: Int\n\nfn get(b: Box) -> Int:\n  return b.v\n\nfn first[T](xs: [T]) -> T:\n  return xs[0]\n\nfn add_all[T](xs: [T], z: T) -> T:\n  var s = z\n  for x in xs: s = s + x\n  return s\n'
MAIN = 'import lib\n\nfn use(b: lib.Box) -> Int:\n  return lib.get(b) + lib.first([1, 2])\n\nfn main():\n  let b = lib.Box(1)\n  print("{use(b)}")\n'
# (Round 25A) an unchanged file's bodies are skipped by the lexer and the parser: bodies with lines at column
# 0 inside brackets and long strings, brackets and '#' inside strings, raw strings and characters, a comment at
# column 0, a signature over two lines, one-line, generic and operator functions, an exported one in the main
# file, and a file that ends without a line break
LIB_SKIP = '# a module whose bodies the lexer passes over while it hasn\'t changed\ntype P:\n  a: Int\n\nfn tricky(x: Int) -> Int:\n  let xs = [\n1, 2,\n3]\n  let s = "# not a comment ( [ {{"\n  let r = r"(("\n  let c = \'(\'\n  let q = \'"\'\n  let t = "{xs.len} {"(" + ")"}"\n# a comment at column 0 inside the body\n  let u = """\nline at column 0 (\n  ]\n"""\n  return x + xs.len + s.len + r.len + t.len + u.len + int(c) + int(q)\n\nfn multi(a: Int,\n    b: {Str: Int} = {}) -> Int:\n  return a + b.len\n\nfn one(x: Int) -> Int: return x * 2\n\nfn pick[T](xs: [T], i: Int) -> T:\n  return xs[i]\n\nfn -(a: P, b: P) -> P:\n  return P(a.a - b.a)\n\nfn exported(x: Int) -> Int:\n  return x + 1\n\nfn last(x: Int) -> Int:\n  if x > 0:\n    return x\n  return 0'
MAIN_SKIP = 'import lib\nfrom lib import P\nfn main():\n  let a = lib.tricky(1) + lib.multi(2) + lib.one(3) + lib.pick([4], 0) + lib.exported(5) + lib.last(6)\n  let p = P(3) - P(1)\n  print("{a} {p.a}")\n\nexport fn twice(x: Int) -> Int:\n  let ys = [\nx,\nx]\n  return ys[0] + ys[1]\n'

# (Round 25C) the edited file's own unchanged bodies skipped, their variables given again in the index
MAIN_FOCUS = 'import lib\n\nfn twice(x: Int) -> Int:\n  let f = fn(y: Int) -> Int => y * 2\n  var acc = 0\n  for i in 0..x:\n    acc += f(i)\n  return acc\n\nfn pick[T](xs: [T], i: Int) -> T:\n  let n = xs.len\n  return xs[i % n]\n\nfn table() -> [Int]:\n  let t = [\n1, 2,\n3]\n  var out: [Int] = []\n  for v in t: out.push(v * lib.k())\n  return out\n\nfn label(n: Int) -> Str:\n  let s = "n={n} # not a comment"\n  if n > 2:\n    let big = s + "!"\n    return big\n  return s\n\nfn main():\n  let a = twice(3)\n  let b = pick([4, 5], 1)\n  let t = table()\n  print("{a} {b} {t.len} " + label(a))\n'
LIB_FOCUS = 'fn k() -> Int:\n  return 3\n'

SCENARIOS = [
    # (Round 25C) edits in a file whose other bodies are skipped: functions moved by lines added above them,
    # a body edited and fixed, comments, a closure, a generic function, a body with a line at column 0 in
    # brackets, the last function (its body reaches the end of the file: never skipped)
    ('the focus: its own unchanged bodies', {'lib.vu': LIB_FOCUS, 'main.vu': MAIN_FOCUS}, 'main.vu', [
        ('main.vu', MAIN_FOCUS.replace('  var acc = 0\n', '  var acc = 0\n  let w = x + 1\n  acc += w\n')),
        ('main.vu', MAIN_FOCUS.replace('  var acc = 0\n', '  var acc = 0\n  let w = x + 1\n  acc += w\n').replace('    let big = s + "!"', '    let big = s + 1')),
        ('main.vu', MAIN_FOCUS.replace('  var acc = 0\n', '  var acc = 0\n  let w = x + 1\n  acc += w\n').replace('    let big = s + "!"', '    let big = s + "?"')),
        ('main.vu', MAIN_FOCUS.replace('  var acc = 0\n', '  var acc = 0\n  let w = x + 1\n  acc += w\n').replace('1, 2,\n3]', '1, 2,\n3, 4]')),
        ('main.vu', MAIN_FOCUS.replace('  var acc = 0\n', '  var acc = 0\n  let w = x + 1\n  acc += w\n').replace('  print("{a} {b} {t.len} " + label(a))', '  let c = twice(b)\n  print("{a} {b} {c} {t.len} " + label(a))')),
        ('main.vu', MAIN_FOCUS),
        ('main.vu', MAIN_FOCUS.replace('    let big = s + "!"', '    let big = s + "!" + "!"')),
        ('lib.vu', LIB_FOCUS.replace('  return 3', '  return 4')),
        ('main.vu', MAIN_FOCUS.replace('  let f = fn(y: Int) -> Int => y * 2', '  let f = fn(y: Int) -> Int => y * 3')),
        ('main.vu', MAIN_FOCUS.replace('  let f = fn(y: Int) -> Int => y * 2', '  let f = fn(y: Int) -> Int => y * "3"')),
        ('main.vu', MAIN_FOCUS.replace('  return acc', '  return acc + lib.k()'))]),
    # (Round 25A) edits beside a file whose bodies are skipped
    ('bodies skipped in an unchanged file', {'lib.vu': LIB_SKIP, 'main.vu': MAIN_SKIP}, 'main.vu', [
        ('main.vu', MAIN_SKIP.replace('  print("{a} {p.a}")', '  let z = lib.multi(1, b: {"k": 1})\n  print("{a} {p.a} {z}")')),
        ('main.vu', MAIN_SKIP.replace('lib.one(3)', 'lib.one("x")')),
        ('main.vu', MAIN_SKIP.replace('lib.pick([4], 0)', '(lib.pick(["a"], 0) + 1)')),
        ('main.vu', MAIN_SKIP.replace('P(3) - P(1)', 'P(3) - 1')),
        ('main.vu', MAIN_SKIP.replace('  return ys[0] + ys[1]', '  return ys[0] + ys[1] + lib.tricky(x)')),
        ('lib.vu', LIB_SKIP.replace('  return a + b.len', '  return a + b.len + one(a)')),
        ('main.vu', MAIN_SKIP.replace('lib.last(6)', 'lib.last(6) + lib.multi(7)')),
        ('lib.vu', LIB_SKIP.replace('3]\n', '3, "x"]\n')),
        ('main.vu', MAIN_SKIP),
        ('lib.vu', LIB_SKIP + '\n'),
        ('main.vu', MAIN_SKIP.replace('lib.last(6)', 'lib.last("6")'))]),
    # a generic instance first made by the edited body: its error is in the other file's generic body
    ('new instance erroring in another file', {'lib.vu': LIB, 'main.vu': MAIN}, 'main.vu', [
        ('main.vu', MAIN.replace('print("{use(b)}")', 'print("{use(b)} {lib.add_all([true], false)}")')),
        ('main.vu', MAIN.replace('print("{use(b)}")', 'print("{use(b)} {lib.add_all([1.5], 0.0)}")')),
        ('main.vu', MAIN.replace('print("{use(b)}")', 'print("{use(b)} {lib.add_all([b], b)}")')),
        ('main.vu', MAIN)]),
    # instances used by both files; the edited one stops and starts using them
    ('instances shared and dropped', {'lib.vu': LIB, 'main.vu': MAIN}, 'main.vu', [
        ('lib.vu', LIB.replace('  return b.v\n', '  return b.v + first([3]) + add_all([1], 0)\n')),
        ('main.vu', MAIN.replace('lib.first([1, 2])', '0')),
        ('lib.vu', LIB.replace('  return b.v\n', '  return first(["x"])\n')),
        ('lib.vu', LIB)]),
    # a local in a body named like a type of the other file (the error names that file's line)
    ('a local named like a type', {'lib.vu': LIB, 'main.vu': MAIN}, 'main.vu', [
        ('main.vu', MAIN.replace('  let b = lib.Box(1)\n', '  let b = lib.Box(1)\n  let Box = 3\n')),
        ('lib.vu', LIB.replace('  return b.v\n', '  let use = 2\n  return b.v + use\n')),
        ('lib.vu', LIB.replace('  return b.v\n', '  let main = 2\n  return b.v + main\n')),
        ('lib.vu', '\n\n' + LIB),   # every line moves: declarations at new lines
        ('main.vu', MAIN.replace('  let b = lib.Box(1)\n', '  let b = lib.Box(1)\n  let Box = 3\n'))]),
    # operators defined in one file, used in the other; their bodies edited
    ('operators', {'geo.vu': 'type V:\n  x, y: Float\n\nfn +(a: V, b: V) -> V: return V(a.x + b.x, a.y + b.y)\nfn *(a: V, s: Float) -> V:\n  return V(a.x * s, a.y * s)\n',
                   'main.vu': 'import geo\nfrom geo import V\nfn main():\n  let a = V(1.0, 2.0)\n  let b = (a + a) * 2.0\n  print("{b.x}")\n'}, 'main.vu', [
        ('geo.vu', 'type V:\n  x, y: Float\n\nfn +(a: V, b: V) -> V: return V(a.x + b.x, a.y + b.y)\nfn *(a: V, s: Float) -> V:\n  let k = s + 1.0\n  return V(a.x * k, a.y * s)\n'),
        ('geo.vu', 'type V:\n  x, y: Float\n\nfn +(a: V, b: V) -> V: return V(a.x + b.x, a.y + b.y)\nfn *(a: V, s: Float) -> V:\n  return V(a.x * s, a.y + "s")\n'),
        ('main.vu', 'import geo\nfrom geo import V\nfn main():\n  let a = V(1.0, 2.0)\n  let b = (a + a) * 2\n  print("{b.x}")\n'),
        ('main.vu', 'import geo\nfrom geo import V\nfn main():\n  let a = V(1.0, 2.0)\n  let b = a + a + a\n  print("{b.x}")\n')]),
    # an interface implemented in one file (impl block: always whole), called in the other
    ('interfaces', {'a.vu': 'interface Named:\n  fn nm(x: Self) -> Str\n', 'b.vu': 'import a\ntype Dog:\n  n: Str\nimpl a.Named for Dog:\n  fn nm(d: Dog) -> Str:\n    return "dog " + d.n\nfn mk(n: Str) -> Dog:\n  return Dog(n)\n',
                    'main.vu': 'from a import Named, nm\nimport b\nfn show(x: Named) -> Str:\n  return nm(x)\nfn main():\n  print(show(b.mk("rex")))\n'}, 'main.vu', [
        ('b.vu', 'import a\ntype Dog:\n  n: Str\nimpl a.Named for Dog:\n  fn nm(d: Dog) -> Str:\n    return "dog " + d.n + "!"\nfn mk(n: Str) -> Dog:\n  return Dog(n)\n'),
        ('b.vu', 'import a\ntype Dog:\n  n: Str\nimpl a.Named for Dog:\n  fn nm(d: Dog) -> Str:\n    return 3\nfn mk(n: Str) -> Dog:\n  return Dog(n)\n'),
        ('b.vu', 'import a\ntype Dog:\n  n: Str\nimpl a.Named for Dog:\n  fn nm(d: Dog) -> Str:\n    return "dog " + d.n\nfn mk(n: Str) -> Dog:\n  return Dog(n + 1)\n'),
        ('main.vu', 'from a import Named, nm\nimport b\nfn show(x: Named) -> Str:\n  return nm(x) + nm(3)\nfn main():\n  print(show(b.mk("rex")))\n')]),
    # closures and functions passed as values across files, recursion, tasks, a named argument
    ('values, recursion, tasks', {'lib.vu': 'fn apply(f: fn(Int) -> Int, x: Int) -> Int:\n  return f(x)\nfn fact(n: Int) -> Int:\n  if n < 2: return 1\n  return n * fact(n - 1)\nfn scaled(x: Int, k: Int = 2) -> Int:\n  return x * k\nfn put(own c: Chan[Int], v: Int):\n  c.send(v)\n',
                                  'main.vu': 'import lib\nfn inc(x: Int) -> Int:\n  return x + 1\nfn main():\n  let a = lib.apply(inc, 2)\n  let s = lib.scaled(3)\n  print("{a} {lib.fact(5)} {s}")\n'}, 'main.vu', [
        ('main.vu', 'import lib\nfn inc(x: Int) -> Int:\n  return x + 1\nfn main():\n  let a = lib.apply(fn(y) => y * 3, 2)\n  let s = lib.scaled(3, k: 4)\n  print("{a} {lib.fact(5)} {s}")\n'),
        ('lib.vu', 'fn apply(f: fn(Int) -> Int, x: Int) -> Int:\n  return f(f(x))\nfn fact(n: Int) -> Int:\n  var r = 1\n  for i in 2..n + 1: r *= i\n  return r\nfn scaled(x: Int, k: Int = 2) -> Int:\n  return x * k\nfn put(own c: Chan[Int], v: Int):\n  c.send(v)\n'),
        ('lib.vu', 'fn apply(f: fn(Int) -> Int, x: Int) -> Int:\n  return f(x)\nfn fact(n: Int) -> Int:\n  if n < 2: return 1\n  return n * fact(n - 1)\nfn scaled(x: Int, k: Int = 2) -> Int:\n  let c: Chan[Int] = chan(1)\n  spawn put(c, x * k)\n  return c.recv() else 0\nfn put(own c: Chan[Int], v: Int):\n  c.send(v)\n'),
        ('lib.vu', 'fn apply(f: fn(Int) -> Int, x: Int) -> Int:\n  return f(x)\nfn fact(n: Int) -> Int:\n  if n < 2: return 1\n  return n * fact(n - 1)\nfn scaled(x: Int, k: Int = 2) -> Int:\n  spawn put(3, x)\n  return 0\nfn put(own c: Chan[Int], v: Int):\n  c.send(v)\n'),
        ('main.vu', 'import lib\nfn inc(x: Int) -> Int:\n  return x + 1\nfn main():\n  let a = lib.apply(inc, 2)\n  let s = lib.scaled(3, k: 4, z: 1)\n  print("{a} {lib.fact(5)} {s}")\n')]),
    # structs and enums returned from a body (boxed results), matched in the other file
    ('enums and boxes', {'lib.vu': 'type Shape:\n  Circle(r: Float)\n  Sq(s: Float)\ntype Big:\n  a, b, c, d, e: Int\n  s: Str\nfn mk(k: Int) -> Shape:\n  if k == 0: return Circle(1.0)\n  return Sq(2.0)\nfn big(k: Int) -> Big:\n  return Big(k, k, k, k, k, "x")\n',
                         'main.vu': 'import lib\nfn area(s: lib.Shape) -> Float:\n  match s:\n    Circle(r): return 3.0 * r * r\n    Sq(x): return x * x\nfn main():\n  let b: lib.Big? = lib.big(1)\n  print("{area(lib.mk(0))} {(b else lib.big(2)).a}")\n'}, 'main.vu', [
        ('lib.vu', 'type Shape:\n  Circle(r: Float)\n  Sq(s: Float)\ntype Big:\n  a, b, c, d, e: Int\n  s: Str\nfn mk(k: Int) -> Shape:\n  return Circle(1.0 * k)\nfn big(k: Int) -> Big:\n  var x = Big(k, k, k, k, k, "x")\n  x.s += "y"\n  return x\n'),
        ('main.vu', 'import lib\nfn area(s: lib.Shape) -> Float:\n  match s:\n    Circle(r): return 3.0 * r * r\nfn main():\n  print("{area(lib.mk(0))}")\n'),
        ('lib.vu', 'type Shape:\n  Circle(r: Float)\n  Sq(s: Float)\ntype Big:\n  a, b, c, d, e: Int\n  s: Str\nfn mk(k: Int) -> Shape:\n  return Circle(k)\nfn big(k: Int) -> Big:\n  return Big(k, k, k, k, k, "x")\n')]),
    # declarations edited around unchanged bodies: comments, blank lines, a signature split over lines
    ('declarations', {'lib.vu': LIB, 'main.vu': MAIN}, 'main.vu', [
        ('lib.vu', LIB.replace('fn get(b: Box) -> Int:\n', '# gets it\nfn get(b: Box) -> Int:\n')),
        ('lib.vu', LIB.replace('fn get(b: Box) -> Int:\n', 'fn get(b: Box,\n        ) -> Int:\n')),
        ('lib.vu', LIB.replace('fn get(b: Box) -> Int:\n', 'fn get(b: Box,\n        k: Int = 1) -> Int:\n')),
        ('lib.vu', LIB.replace('fn get(b: Box) -> Int:\n  return b.v\n', 'fn get(b: Box) -> Int: return b.v\n')),
        ('lib.vu', LIB.replace('fn get(b: Box) -> Int:\n  return b.v\n', 'fn get(b: Box) -> Int: return b.w\n')),
        ('lib.vu', LIB.replace('  return b.v\n', '  return b.v\n# a comment at column 0 in the body\n  # and one indented\n')),
        ('lib.vu', LIB.replace('  return b.v\n', '  let s = """\nfn get2() -> Int:\n"""\n  return b.v + s.len\n')),
        ('lib.vu', LIB.replace('type Box:\n  v: Int\n', 'type Box:\n  v: Int\n  w: Int = 0\n')),
        ('lib.vu', LIB)]),
]


def scenarios(verbose):
    diffs = 0
    checks = 0
    incs = 0
    for name, files, root, edits in SCENARIOS:
        work = tempfile.mkdtemp(prefix='vurep_')
        try:
            for f, t in files.items(): open(os.path.join(work, f), 'w').write(t)
            st, buf = os.path.join(work, '.state'), os.path.join(work, '.buffer')
            rootp = os.path.join(work, root)
            texts = dict(files)
            bad = []
            skips0 = SKIPS
            fskips0 = FSKIPS
            for i, (f, text) in enumerate([(root, files[root])] + edits):
                texts[f] = text
                open(buf, 'w').write(text)
                fp = os.path.join(work, f)
                common = ['check', '--json', '--index', '--focus', fp, '--buffer', fp, buf]
                inc = run(common + ['--state', st, rootp])
                ref = run(common + [rootp])
                checks += 1
                incs += inc[3].startswith('incremental')
                if verbose: print(f'    {name} #{i} {f}: {inc[3][:40]} | {(ref[1].splitlines() or [""])[0][:140]}')
                if inc[:3] != ref[:3] or 'panic:' in inc[1] or 'panic:' in ref[1]: bad.append((i, f, inc, ref))
            # (the scenario aimed at skipped bodies must skip some)
            if 'bodies skipped' in name and SKIPS - skips0 < 4: bad.append((0, root, ('', 'no bodies skipped', 0, ''), ('', '', 0, '')))
            if 'own unchanged bodies' in name and FSKIPS - fskips0 < 4: bad.append((0, root, ('', 'no bodies of the focus skipped', 0, ''), ('', '', 0, '')))
            diffs += len(bad)
            print(f'{"ok  " if not bad else "FAIL"} scenario {name}: {len(edits) + 1} checks, {len(bad)} differences')
            for i, f, inc, ref in bad[:2]:
                print(f'      #{i} {f}: {inc[3]}\n        got  {inc[1][:300]!r}\n        want {ref[1][:300]!r}')
        finally:
            shutil.rmtree(work, ignore_errors=True)
    return checks, incs, diffs


def module_programs():
    out = []
    md = os.path.join(HERE, 'modules')
    for d in sorted(os.listdir(md)):
        p = os.path.join(md, d)
        if not os.path.isfile(os.path.join(p, 'main.vu')): continue
        fs = sorted(f for f in os.listdir(p) if f.endswith('.vu'))
        out.append((p, 'main.vu', ['main.vu'] + [f for f in fs if f != 'main.vu']))
    return out


def main():
    args = sys.argv[1:]
    seed = int(args[args.index('--seed') + 1]) if '--seed' in args else 1
    steps = int(args[args.index('--steps') + 1]) if '--steps' in args else 30
    verbose = '--verbose' in args
    progs = []
    if '--scenarios' in args:
        c, n, d = scenarios(verbose)
        print(f'scenarios: {c} checks ({n} incremental), {d} differences')
        if '--vlint' not in args and '--modules' not in args and '--prog' not in args: sys.exit(1 if d else 0)
        if d: sys.exit(1)
    if '--modules' in args or ('--vlint' not in args and '--prog' not in args): progs += [(p, r, f, 8) for p, r, f in module_programs()]
    if '--prog' in args:
        # --prog DIR ROOT FILE...: another program (its folder, main file, the files edited)
        i = args.index('--prog')
        rest = [a for a in args[i + 1:]]
        j = next((k for k, a in enumerate(rest) if a.startswith('--')), len(rest))
        progs.append((os.path.abspath(rest[0]), rest[1], rest[2:j], steps))
    if '--vlint' in args:
        progs.append((os.path.join(ROOT, 'ts'), 'vlint.vu', ['chk.vu', 'rules.vu', 'scan.vu', 'vlint.vu', 'ast.vu'], steps))
    total = {'incremental': 0, 'full': 0, 'diffs': 0, 'checks': 0, 'errors': 0}
    for i, (d, root, files, n) in enumerate(progs):
        rep = Replay(d, root, files, seed * 1000 + i, verbose)
        try:
            rep.replay(n)
        finally:
            rep.done()
        c = rep.modes['incremental'] + rep.modes['full']
        print(f'{"ok  " if not rep.diffs else "FAIL"} {os.path.basename(d)}: {c} checks, {rep.modes["incremental"]} incremental, '
              f'{rep.errors} with an error, {len(rep.diffs)} differences')
        for label, focus, inc, ref in rep.diffs[:3]:
            print(f'      {label} in {os.path.basename(focus)}: incremental {inc[3]}')
            print(f'        got  {inc[1][:300]!r} {inc[2]} stdout {len(inc[0])}')
            print(f'        want {ref[1][:300]!r} {ref[2]} stdout {len(ref[0])}')
        total['incremental'] += rep.modes['incremental']
        total['full'] += rep.modes['full']
        total['diffs'] += len(rep.diffs)
        total['checks'] += c
        total['errors'] += rep.errors
    print(f'replay: {total["checks"]} checks ({total["incremental"]} incremental, {total["errors"]} with an error), '
          f'{total["diffs"]} differences, {SKIPS} with bodies skipped ({FSKIPS} some of the edited file\'s), {RELOADS} loaded again')
    sys.exit(1 if total['diffs'] else 0)


if __name__ == '__main__':
    main()
