"""Random inputs for what emit.vu and support.vu do themselves instead of the C runtime: int, float,
strip, split, find of one byte, short copies, maps of every size, lists that grow and shrink in loops,
closures expanded where they're called.

    python3 fuzz_texts.py [--seed N] [--rounds N]

Each round is one program, compiled by stock vuc and by this backend; their outputs must be equal.
"""
import argparse, random, subprocess, sys, tempfile
from pathlib import Path

import dev

ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--rounds", type=int, default=20)
a = ap.parse_args()

def quoted(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t").replace("{", "{{").replace("}", "}}") + '"'

def text(r):
    kind = r.random()
    if kind < 0.35:
        n = r.choice([1, 2, 5, 9, 14, 15, 16, 17, 18, 19, 20, 25])
        s = "".join(r.choice("0123456789") for _ in range(r.randint(1, n)))
        if r.random() < 0.5: s = s[:r.randint(0, len(s))] + "." + s[r.randint(0, len(s)):]
        if r.random() < 0.3: s = r.choice("-+ ") + s
        if r.random() < 0.15: s += r.choice(["e5", "x", " ", ".", "-"])
        return s
    alphabet = r.choice(["ab ", " \t\n", "a,b;c ", "xyz$", "é$ a", "0123456789", "abcdefghijklmnop "])
    return "".join(r.choice(alphabet) for _ in range(r.choice([0, 1, 2, 3, 7, 8, 9, 15, 16, 17, 24, 31, 32, 33, 60, 200])))

def program(r):
    texts = [text(r) for _ in range(60)]
    sets = [r.choice([" ", "a", ",;", "$x", "0-", "é", "abc", ". "]) for _ in range(4)]
    byte = [r.choice(["$", " ", ",", "a", "0"]) for _ in range(3)]
    out = ["fn count_if[T](xs: [T], p: fn(T) -> Bool) -> Int:", "  var n = 0", "  for x in xs:", "    if p(x): n += 1", "  return n", ""]
    out += ["fn fold[T](xs: [T], init: Int, f: fn(Int, T) -> Int) -> Int:", "  var acc = init", "  for x in xs: acc = f(acc, x)", "  return acc", ""]
    out += ["fn last(var xs: [Int]) -> Bool:", "  return xs.pop() > %d" % r.randint(0, 20), ""]
    out += ["fn more(var xs: [Int], n: Int) -> Int:", "  xs.push(n)", "  return xs.len", ""]
    out += ["fn full(var xs: [Int], n: Int) -> Bool:", "  return more(&xs, n) > %d" % r.randint(1, 9), ""]
    out += ["fn take(var xs: [Int], n: Int) -> Int throws:", "  if xs.len < n: fail \"short\"", "  return xs.pop() + xs.len", ""]
    out += ["fn maybe(var xs: [Int], n: Int) -> Int?:", "  if n % 3 == 0: return nil", "  xs.push(n)", "  return n", ""]
    out += ["fn drain(var xs: [Int], var to: [Int], n: Int):", "  while xs.len > n: to.push(xs.pop())", ""]
    out += ["fn one(s: Str, var m: {Str: Int}):", "  var line = \"\""]
    out += ["  line += \"{int(s) else -7} {float(s) else -0.5} \""]
    for t in sets:
        side = r.choice(["strip", "lstrip", "rstrip"])
        out += ["  line += \"<{s.%s(%s)}>\"" % (side, quoted(t)), "  line += \"{int(s.%s(%s)) else -8}\"" % (side, quoted(t))]
    out += ["  line += \"[{s.strip()}|{s.lstrip().len}|{s.rstrip().len}]\"", "  line += \"{\"/\".join(s.split())}\""]
    for t in byte:
        k = r.randint(-5, 40)
        out += ["  line += \" {s.find(%s)} {s.find(%s, %d)}\"" % (quoted(t), quoted(t), k)]
    out += ["  for w in s.split():", "    m[w] = m.get(w, 0) + 1", "    if w.len > %d: m[w[1..]] = w.len" % r.randint(1, 20)]
    out += ["  for w in s.split(%s): line += w + \"~\" + w" % quoted(r.choice([",", "a", "$"]))]
    c = quoted(r.choice([",", "a", "$", " ", "0"]))   # (one piece, and how many, made without the list)
    out += [f"  let pc = s.split({c}).len", f"  line += \"<{{pc}}{{s.split().len}}{{s.split({quoted(r.choice(['aa', ', ', '  ']))}).len}}>\""]
    out += [f"  for q in 0..pc: line += s.split({c})[q] + \";\"", f"  if s.split({c})[pc - 1] == s.split({c})[0]: line += \"same\"",
            f"  let last = s.split({c})[pc - 1]", "  line += last"]
    out += ["  print(line)", "", "fn main():", "  let texts = [%s]" % ", ".join(quoted(t) for t in texts)]
    out += ["  var m: {Str: Int} = {}", "  for t in texts: one(t, &m)", "  for k, v in m: write(\"{k}={v} \")", "  print(\"{m.len}\")"]
    # lists
    a_, b_, c_ = (r.randint(2, 9) for _ in range(3))
    out += ["  var xs: [Int] = []", "  var ys: [Int] = [1]", "  var seed = %d" % r.randint(1, 10**6)]
    out += ["  for i in 0..400:", "    seed = (seed * 1103515245 + 12345) % 2147483648", "    let k = seed / 65536 % 16"]
    ops = ["xs.push(i * %d)" % a_, "xs.push(ys.len)", "ys.push(k)", "if xs.len > %d: ys.push(xs.pop())" % b_, "if ys.len > 1: xs.push(ys.pop() + xs.len)",
           "if xs.len > 0: xs[xs.len - 1] = i", "if k == %d: swap(&xs, &ys)" % c_, "if xs.len > 2: xs.swap(0, xs.len - 1)", "if k == 3: xs.sort()",
           "if xs.len > 40: xs.truncate(%d)" % a_, "while ys.len > 30: ys.pop()", "if ys.len > 0 and last(&ys): xs.push(k)", "if full(&xs, i) or k == 2: ys.push(i)",
           "if not full(&ys, k): xs.push(more(&xs, 1))", "while ys.len > 9 and last(&ys): xs.push(ys.len)", "if k == 7: drain(&xs, &ys, 4)", "ys.push(take(&xs, k) else -100)", "xs.push(maybe(&ys, k) else -5)", "if v = maybe(&xs, i): ys.push(v + xs.len)",
           "ys.push(more(&xs, k) + xs.len)", "xs.push(1 if full(&ys, 3) else 2)", "if k == 5: xs = [k, i]"]
    for i, op in enumerate(r.sample(ops, r.randint(5, 14))): out += ["    " + ("if k %% %d == %d:\n      " % (a_, i % a_) if r.random() < 0.6 else "") + op]
    out += ["    if i % 40 == 7: print(\"{xs.len} {ys.len} {fold(xs, k, fn(s, x) => (s * 31 + x) % 1000003)} {count_if(ys, fn(y) => y > k and y != i)}\")"]
    # maps
    out += ["  for size in [%s]:" % ", ".join(str(r.randint(0, n)) for n in (3, 8, 9, 12, 40, 300)), "    var im: {Int: Int} = {}", "    var sm: {Str: Int} = {}",
            "    for i in 0..size:", "      im[(i * %d) %% %d - 5] = i" % (r.randint(1, 10**6), r.randint(2, 500)), "      sm[\"%s{i * %d}\"] = i" % ("k" * r.randint(0, 16), a_),
            "    var hits = 0", "    for i in 0..size * 2:", "      if i - 5 in im: hits += im[i - 5]", "      hits = (hits * 3 + sm.get(\"%s{i}\", -1)) %% 1000003" % ("k" * r.randint(0, 16)),
            "    print(\"{im.len} {sm.len} {hits}\")"]
    return "\n".join(out) + "\n"

bad = rejected = stopped = lines = 0
for n in range(a.seed, a.seed + a.rounds):
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "p.vu").write_text(program(random.Random(n)))
        c = subprocess.run([dev.VUC, "build", "--debug", t / "p.vu", "-o", t / "ref"], env=dev.ENV, capture_output=True, text=True)
        if c.returncode:
            rejected += 1
            if rejected == 1: print("seed %d rejected by stock vuc: %s" % (n, c.stderr[:300]))
            continue
        why = dev.build(dev.emitter(True), t / "p.vu", t / "new")
        want, got = (subprocess.run([t / x], capture_output=True) for x in ("ref", "new"))
        stops = [x.returncode if x.returncode in (0, 1) else "stops" for x in (want, got)]
        stopped += stops[0] != 0
        lines += want.stdout.count(b"\n")
        if why or stops[0] != stops[1] or (stops[0] == 0 and want.stdout != got.stdout):
            bad += 1
            print("seed %d differs: %s %s" % (n, why, stops))
            if not why:
                for x, y in zip(want.stdout.split(b"\n"), got.stdout.split(b"\n")):
                    if x != y:
                        print("  want %r\n  got  %r" % (x[:300], y[:300]))
                        break
            keep = Path(tempfile.gettempdir()) / ("fuzz_texts_%d.vu" % n)
            keep.write_text((t / "p.vu").read_text())
print("%d rounds, %d rejected, %d stopped in both, %d lines, %d differ" % (a.rounds, rejected, stopped, lines, bad))
sys.exit(bool(bad))
