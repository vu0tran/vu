#!/usr/bin/env python3
"""fuzz_order.py [PROGRAMS] [SEED]: random calls, operators and literals where a later part changes a variable that an
earlier one reads: texts, numbers, lists, maps, optionals and structs, as variables, fields, elements and views; built-ins,
functions, methods, constructors, closures and prints. In both memory layouts, against what stock vuc builds.

A line that the checker refuses is left out, so what's compared is what the language allows. Where the two differ, the
line is printed. The rule is left to right everywhere (map keys before their values, the left side of `in` first); so
a line is compared with the same one spelled out step by step, as vuc builds that. One that can't be (LAZY) is compared
with itself, unless today's vuc is known not to keep to the rule there (ODD)."""
import os, random, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import dev

HEAD = '''type K:
  x: Int
  y: Int
type R:
  a: Int
  s: Str
  l: [Int]
  o: Str? = nil
type V:
  One(n: Int)
  Two(s: Str)
fn gs(var s: Str) -> Str:
  s += "a"
  return s + "b"
fn gn(var s: Str) -> Int:
  s += "xy"
  return s.len
fn rs(var s: Str) -> Str:
  s = "new{s.len}"
  return "r"
fn gi(var i: Int) -> Int:
  i += 1
  return i
fn gx(var xs: [Int]) -> Int:
  xs[0] += 3
  xs.push(xs.len)
  return xs.len
fn rx(var xs: [Int]) -> [Int]:
  xs = [xs.len, 8, 9]
  return [xs[0], 1]
fn gt(var ts: [Str]) -> Str:
  ts[0] += "t"
  ts.push("more{ts.len}")
  return ts[ts.len - 1] + ""
fn gm(var m: {Str: Int}) -> Int:
  for i in 0..9: m["k{m.len}"] = i
  m["ab"] = m.get("ab", 0) + 5
  return m.len
fn rm(var m: {Str: Int}) -> Int:
  m = {"ab": 40, "new": 41}
  return 1
fn rt(var ts: [Str]) -> Str:
  ts = ["T", "ab", "abc"]
  return "t"
fn rw(var w: {Int: Str}) -> Str:
  w = {0: "zero", 1: "one!", 7: "seven"}
  return "w"
fn go(var o: Str?) -> Str:
  o = nil if o != nil else "some"
  return "o"
fn gj(var j: Int?) -> Int:
  j = nil if j != nil else 6
  return 2
fn gr(var r: R) -> Str:
  r.a += 1
  r.s += "r"
  r.l.push(r.a)
  r.o = "in{r.a}"
  return "R{r.a}"
fn rr(var r: R) -> Int:
  r = R(r.a + 10, "whole", [4, 4])
  return r.a
fn gk(var k: K) -> Int:
  k.x += 1
  k = K(k.y, k.x)
  return k.x
fn say(s: Str) -> Str:
  write("<{s}>")
  return s + "."
fn sayi(i: Int) -> Int:
  write("<{i}>")
  return i
fn ss(a: Str, b: Str) -> Str: return a + "/" + b
fn si(a: Str, i: Int) -> Str: return "{a}{i}"
fn long(a: Str, b: Str, c: Str) -> Int:
  var n = 0
  for x in 0..3: n += a.len * 100 + b.len * 10 + c.len
  return n
fn ii(a: Int, b: Int) -> Int: return a * 10 + b
fn li(xs: [Int], i: Int) -> Int:
  var t = i
  for x in xs: t = (t * 3 + x) % 1009
  return t
fn ll(a: [Int], b: [Int]) -> [Int]: return [a.len, a[0], b.len, b[0]]
fn mi(m: {Str: Int}, i: Int) -> Int: return m.len * 100 + m.get("ab", 0) + i
fn ts2(ts: [Str], s: Str) -> Str: return "{ts.len}" + ts[0] + s
fn os2(o: Str?, s: Str) -> Str: return (o else "nil") + s
fn ji(j: Int?, i: Int) -> Int: return (j else 77) + i
fn rs2(r: R, s: Str) -> Str: return "{r.a}{r.s}{r.l.len}{r.o else "-"}" + s
fn ki(k: K, i: Int) -> Int: return k.x * 100 + k.y * 10 + i
fn own_s(own a: Str, b: Str) -> Str:
  a += "+"
  return a + b
fn both(a: V, b: Str) -> Str:
  match a:
    One(n): return "one{n}" + b
    Two(s): return "two{s}" + b
'''
VARS = '''  var s = "a"
  s += "b"
  var u = "ab"
  var i = 1
  var xs = [5, 6]
  xs.push(7)
  var ts = ["ab"]
  ts.push("k{i}")
  ts[0] += "c"
  var m = {"ab": 3, "aba": 4}
  var w = {0: "w0", 1: "w1", 2: "w2"}
  var o: Str? = "opt{i}"
  var j: Int? = 5
  var r = R(1, "rs", [2, 3])
  r.s += "!"
  var k = K(1, 2)
  var rl = [R(3, "el", [1]), R(4, "em", [2, 2])]
  rl[0].s += "?"
  let cs = fn(a: Str, b: Str) -> Str => a + "~" + b
  let ci = fn(a: Int, b: Str) -> Int => a * 7 + b.len + i0
'''
STATE = '"{s} {u} {i} {xs.len}{xs[0]} {ts.len}{ts[0]} {m.len} {w.len} {o else "-"} {j else 0} {r.a}{r.s}{r.l.len} {k.x}{k.y} {rl[0].a}{rl[0].s}"'
PLACES = {"S": ["s", "s", "s", "u", "r.s", "ts[0]", "rl[0].s", "ts[i0]"], "I": ["i", "i", "r.a", "xs[0]", "k.x", "rl[0].a", "r.l[0]"],
          "L": ["xs", "xs", "r.l", "rl[0].l"], "T": ["ts"], "M": ["m"], "W": ["w"], "O": ["o", "r.o"], "J": ["j"], "R": ["r", "rl[0]"], "K": ["k"]}
CHANGE = {"S": ["gs(&S)", "gs(&S)", "rs(&S)", "gt(&T)", "rt(&T)", "rw(&W)", "go(&O)", "gr(&R)"], "I": ["gi(&I)", "gi(&I)", "gn(&S)", "gx(&L)", "gm(&M)", "rm(&M)", "gj(&J)", "rr(&R)", "gk(&K)"], "L": ["rx(&L)"]}
MAKE = {
    "S": ['ss(S, S)', 'si(S, I)', 'own_s(S, S)', 'S + S', 'S + S + S', '"{S}{S}"', '"{I}-{S}-{I}"', '"{S:>6}{S:<5}"', 'S.replace(S, S)', 'S.center(I % 9 + 3)', 'S.ljust(I % 9 + 3, "é")', 'S.join([S, S])',
          '", ".join([S, S, S])', 'S.upper()', 'S.strip()', 'S.strip(S[0..1])', 'S[0..1]', 'S[1..]', 'W.get(I, S)', '(O else S)', 'os2(O, S)', '(S if B else S)', 'cs(S, S)', 'rs2(R, S)', 'S.ss(S)', 'S.si(I)',
          'ts2(T, S)', 'ts2([S, S], S)', 'rs2(R(I, S, L), S)', 'both(One(I), S)', 'both(Two(S), S)', 'say(S)', 'str(bytes(S))', 'S.normalize("NFC")', 'T[0]', 'ss(S, S).ss(S)', 'S.lower() + S'],
    "I": ['ii(I, I)', 'I + I', 'I - I * I', 'S.len', 'S.len + I', 'S.find(S)', 'S.find(S, I % 2)', 'S.count(S)', 'M.get(S, I)', 'li(L, I)', 'mi(M, I)', 'ki(K, I)', 'ki(K(I, I), I)', 'max(I, I)', 'min(I, I)', 'L.len', 'L.len + I',
          'ci(I, S)', 'ji(J, I)', '(J else I)', '(1 if B else 0)', 'long(S, S, S)', 'I.ii(I)', 'L.li(I)', 'sayi(I)', 'S.split(S).len', 'T.len + I', 'M.len * I', 'li([I, I, I], I)', 'abs(I - I)', 'S.char_count()', '{S: I, S: I}.len', '[S, S].len'],
    "L": ['[I, I]', '[I, I, I]', 'll(L, L)', 'copy(L)', 'L.ll(L)', 'sorted(L)', '[x + I for x in L]'],
    "B": ['S == S', 'S != S', 'S < S', 'S >= S', 'I == I', 'I < I', 'S in S', 'S.startswith(S)', 'S.endswith(S)', 'I in L', 'S in M', 'S in T', 'L == L', 'T == T', 'M == M', 'R == R', 'S in W.get(I, S)', '[S, S] == [S, S]', 'O != nil', 'B and B', 'B or B', 'not B', 'K == K', '(I, S) == (I, S)', 'S == S and I > I'],
}
STATEMENTS = ['let v = S', 'let v = S', 'let v = S', 'let v = I', 'let v = I', 'let v = "{L.len}"', 'let v = B', 'let v = "{S} {I} {S}"', 'print("{S}|{I}|{S}")', 'print(S)', 's += S', 's = S', 'i = I', 'i += I', 'xs[0] = I', 'xs = L', 'm[S] = I',
              'm[S] += I', 'w[I] = S', 'ts.push(S)', 'xs.push(I)', 'r = R(I, S, L)', 'r.s += S', 'r.s = S', 'ts[0] = S', 'o = S', 'k = K(I, I)', 'if B: s += S', 'for x in L: i = (i + x + I) % 1000', 'let (v, z) = (S, S)', 'let v = [S, S, S].len',
              'let q = [S, S]\n  let v = q[0] + q[1]', 'let q = R(I, S, L, S)\n  let v = q.rs2(S)', 'let q = {S: I, S: I}\n  let v = q.get("ab", 0)', 'w[I] = w.get(I, S) + S', 'ts = [S, S]', 'eprint(S)', 'while i < 3 and I > 0: i += 1']

LAZY = re.compile(r" if | else | and | or | for |while ")   # (not every part is computed, or not once)
COPY = {"S": '%s + ""', "I": "%s", "J": "%s", "B": "%s"}
HOLE = re.compile(r"(?<![A-Za-z0-9_\"])[SILTMWOJRKB](?![A-Za-z0-9_(])")   # (K(, R( are constructors)

def fill(r, text, depth, steps):
    """text with each type letter replaced by an expression of that type; and text over variables that hold those
    values, which steps computes one after the other in the order written: None in steps when that can't be said."""
    slow, at = "", 0
    fast = ""
    if LAZY.search(text): steps.append(None)
    for m in HOLE.finditer(text):
        t = m[0]
        part = text[at:m.start()]; at = m.end()
        if part.endswith("&"): x = y = r.choice(PLACES[t])
        else:
            c = r.random(); place = True
            if t in "TMWOJRK" or (c < (0.45 if depth < 2 else 0.6) and t != "B") or (depth > 2 and t != "B"): x = y = r.choice(PLACES[t])
            else:
                place = False
                how = "i0 == 0" if depth > 2 else r.choice(CHANGE[t]) if c < 0.8 and t in CHANGE else r.choice(MAKE[t])
                x, y = fill(r, how, depth + 1 if how not in CHANGE.get(t, []) else 9, steps)
                if re.search(r" (\+|-|\*|==|in) ", how): x, y = "(%s)" % x, "(%s)" % y
            name = "t%d_" % len(steps)
            steps.append("let %s = %s" % (name, COPY.get(t, "copy(%s)") % y if place else y)); y = name
        fast += part + x; slow += part + y
    return fast + text[at:], slow + text[at:]

def program(r, n=60):
    """Statements, each with the same one spelled out step by step, or None."""
    out = []
    while len(out) < n:
        how, steps = r.choice(STATEMENTS), []
        x, y = fill(r, how, 0, steps)
        if "(&" not in x and "say" not in x: continue
        plain = None not in steps and re.match(r"let |e?print|[a-z]+ = |r\.s = |(xs|ts)\[0\] = ", how)
        out.append((x, "\n  ".join(steps + [y]) if plain else None))
    return out

# What today's vuc doesn't do from left to right, or reads after it's gone: compared with its steps, or not at all.
ODD = re.compile(r"\{.*: .*&|\bin\b.*&|&.*\bin\b|\{.*\(&|\+.*\(&")

def text(lines, steps=False):
    """The program; steps: with the lines' steps, where they have any."""
    o = HEAD
    for n, (s, by) in lines:
        if steps and by: s = by
        o += "fn f%d(i0: Int):\n%s  %s\n" % (n, VARS, s)
        if re.search(r"(?m)^\s*let v = |let \(v, z\)", s): o += '  print("{v}")\n'
        o += "  print(%s)\n" % STATE
    return o + "fn main():\n" + "".join('  write("%d ")\n  f%d(0)\n' % (n, n) for n, _ in lines)

def allowed(lines, path, steps=False):
    """The lines the checker takes."""
    while lines:
        path.write_text(text(lines, steps))
        p = subprocess.run([dev.VUC, "check", path], capture_output=True, text=True, env=dev.ENV)
        at = [int(x) for x in re.findall(r"\.vu:(\d+): error", p.stdout + p.stderr)]
        if not at:
            if p.returncode: raise RuntimeError(p.stderr[:300])
            break
        src = path.read_text().split("\n")
        bad = set()
        for a in at:
            i = a - 1
            while not re.match(r"fn f\d+\(", src[i]):
                i -= 1
                if i < 0: raise RuntimeError("the head: " + (p.stdout + p.stderr)[:300])
            bad.add(int(re.match(r"fn f(\d+)", src[i])[1]))
        lines = [x for x in lines if x[0] not in bad]
    return lines

def runs(exe, limit=30):
    try: p = subprocess.run([exe], capture_output=True, stdin=subprocess.DEVNULL, timeout=limit)
    except subprocess.TimeoutExpired: return "timeout", {}
    rows = re.split(r"(?m)^(?=\d+ )", p.stdout.decode(errors="replace"))
    return p.returncode, {x.split(" ", 1)[0]: x for x in rows if x}

def one(seed):
    r = random.Random(seed); said = []; refused = 0
    with tempfile.TemporaryDirectory() as t:
        path = Path(t) / "p.vu"
        lines = [x for x in enumerate(program(r)) if x[1][1] or not ODD.search(x[1][0])]
        lines = allowed(allowed(lines, path), path, True)
        if not lines: return seed, 0, 0, said
        def stock():
            path.write_text(text(lines, True))
            subprocess.run([dev.VUC, "build", path, "-o", t + "/ref"], check=True, capture_output=True, env=dev.ENV)
            path.write_text(text(lines))
            return runs(t + "/ref")
        code, want = stock()
        for soa in "01":
            exe = Path(t) / ("x" + soa)
            env = dict(os.environ, VU_X64_SOA=soa)
            while lines:   # (a line that's refused is left out: it says what it can't do)
                r2 = subprocess.run(["sh", dev.D / "compile.sh", path, "-o", exe], capture_output=True, text=True, env=env)
                if not r2.returncode: break
                bad = {int(x) for x in re.findall(r"\bf(\d+):\d+ ", r2.stderr)}
                if not bad: return seed, 0, len(lines), ["not built: " + r2.stderr[:300]]
                refused += len(bad); lines = [x for x in lines if x[0] not in bad]
                code, want = stock()
            if not lines: break
            c, got = runs(exe)
            shown = [x for x in lines if str(x[0]) in got]
            for n, (s, _) in shown:
                if want.get(str(n)) != got[str(n)]: said.append("layout %s: %s\n    stock %r\n    here  %r" % (soa, s, want.get(str(n)), got[str(n)]))
            if c != code: said.append("layout %s: exit %s, stock %s, at %s" % (soa, c, code, shown[-1][1][0] if shown else "the start"))
    return seed, len(lines), refused, said

def main():
    many, seed = int(sys.argv[1]) if len(sys.argv) > 1 else 100, int(sys.argv[2]) if len(sys.argv) > 2 else 1
    dev.checker()
    with tempfile.TemporaryDirectory() as t:   # (what compile.sh builds the first time)
        subprocess.run(["sh", dev.D / "compile.sh", dev.D / "cases/args_in_order.vu", "-o", t + "/x"], check=True)
    ran = refused = differ = 0
    with ThreadPoolExecutor(int(os.environ.get("JOBS", 0)) or len(dev.CORES)) as pool:
        for s, n, no, said in pool.map(one, range(seed, seed + many)):
            ran += n; refused += no; differ += bool(said)
            for x in said: print("DIFF seed %d, %s" % (s, x), flush=True)
    print("%d programs, %d lines run in both layouts, %d refused, %d programs differ" % (many, ran, refused, differ))
    sys.exit(differ > 0)

if __name__ == "__main__": main()
