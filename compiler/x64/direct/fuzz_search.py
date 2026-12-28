#!/usr/bin/env python3
"""fuzz_search.py [PROGRAMS] [SEED]: random programs that search lists again and again, written every way the
checker recognizes and some it mustn't, through this backend and through stock vuc: the output must match."""
import random, subprocess, sys, tempfile
from pathlib import Path
import dev

KEYS = {"Int": "k", "Float": "(float(k) * 0.5 if k % 9 != 4 else 0.0 / 0.0 if k % 2 == 0 else -0.0)",
        "Str": '("a longer text, number {k}" if k % 3 == 0 else "s{k}")'}

def program(r):
    n, q = r.choice([0, 1, 11, 13, 47, 49, 60, 80, 200, 900]), r.choice([3, 40, 400, 2500, 2500, 2500])
    span = max(1, int((n + 1) * r.choice([0.1, 0.7, 1, 3])))
    c = r.choice([1, 7, 7919])
    out = ["type R:", "  a: Int", "  s: Str", "  b: Int", "type Q:", "  u: Int", "  v: Int"]
    for i, t in enumerate(KEYS):
        out += [f"fn at{i}(xs: [{t}], x: {t}) -> Int:"]
        out += r.choice([["  for j in 0..xs.len:", "    if xs[j] == x: return j"],
                         ["  for j in 0..xs.len:", "    let v = xs[j]", "    if x == v:", "      return j"]]) + ["  return -1"]
        out += [f"fn has{i}(xs: [{t}], x: {t}) -> Bool:", "  for v in xs:", "    if v == x: return true", "  return false"]
    for op in ("startswith", "endswith"):
        out += [f"fn {op}1(xs: [Str], x: Str) -> Int:", "  for j in 0..xs.len:", f"    if xs[j].{op}(x): return j", "  return -1"]
    out += [f"fn key{i}(k: Int) -> {t}: return {e}" for i, (t, e) in enumerate(KEYS.items())]
    out += ["fn work(rows: [R], qs: [Q], n: Int, stop: Int) -> Int:", "  var h = 7"]
    out += [f"  var l{i}: [{t}] = []" for i, t in enumerate(KEYS)]
    out += [f"  for i in 0..n:", f"    let k = (i * {c}) % {span}"] + [f"    l{i}.push(key{i}(k))" for i in range(3)]
    mix = lambda x: f"h = (h * 31 + {x}) % 1000000007"
    body = []
    for _ in range(r.randint(1, 5)):
        i = r.randrange(3); l, k = f"l{i}", f"key{i}(k)"
        s = r.randrange(17)
        if s == 0: body += [f"if {k} in {l}: {mix(3)}"]
        elif s == 1: body += [mix(f"at{i}({l}, {k}) + 5")]
        elif s == 2: body += [f"if not has{i}({l}, {k}): {mix(11)}"]
        elif s == 3: body += [f"let x{len(body)} = {k}", f"for j in 0..{l}.len:", f"  if {l}[j] == x{len(body)}:", f"    {mix('j')}", "    break"]
        elif s == 4: body += ["for w in rows:", f"  if w.{'a' if i else 'b'} == k:", f"    {mix('w.b + w.s.len')}"] + r.choice([[], ["    break"]])
        elif s == 5: body += [f"let t{len(body)} = key2(k)", "for w in rows:", f"  if t{len(body)} == w.s:", f"    {mix('w.a')}", "    break"]
        elif s == 6: body += ["for j in 0..qs.len:", f"  if qs[j].{r.choice('uv')} == k:", f"    {mix('j + qs[j].u')}"] + r.choice([[], ["    break"]])
        elif s == 7: body += ["for w in rows:", "  if w.a == k and w.b > 3:", f"    {mix('w.b')}", "    break"]
        elif s == 8: body += [f"if k % 50 == 7: {l}.push({k})", f"if {k} in {l}: {mix(17)}"]
        elif s == 9: body += [f"if k == stop and {k} in {l}: return h"]
        elif s > 13:   # (the first text that starts or ends with one)
            v, op = f"e{len(body)}", r.choice(["startswith", "endswith"])
            key = r.choice(['key2(k)', '"a longer text, number {k}"', '"a longer text"', '"{k}"', '"s{k % 9}"', '""', 'key2(k) + "x"', '"r {k}"'])
            body += [f"let {v} = {key}"]
            body += r.choice([["for w in l2:", f"  if w.{op}({v}):", f"    {mix('w.len')}", "    break"],
                              ["for j in 0..l2.len:", f"  if l2[j].{op}({v}):", f"    {mix('j')}", "    break"],
                              [mix(f"{op}1(l2, {v})")],
                              ["for w in rows:", f"  if w.s.{op}({v}):", f"    {mix('w.a')}", "    break"]])
        elif s > 10:   # (two fields at once)
            v = f"y{len(body)}"
            xs, f, g = r.choice([("rows", "a", "b"), ("rows", "b", "a"), ("qs", "u", "v"), ("qs", "v", "u")])
            one, two = [f"{x} == {y}" if r.random() < 0.6 else f"{y} == {x}" for x, y in ((f"w.{f}", "k"), (f"w.{g}", v))]
            body += [f"let {v} = {r.choice(['z % 23', 'z % 19', 'k', 'z', '0 - k'])}"]
            body += r.choice([[f"for w in {xs}:"], [f"for j in 0..{xs}.len:", f"  let w = {xs}[j]"]])
            body += [f"  if {one} and {two}:", f"    {mix(f'w.{f} + 2')}"] + r.choice([[], [], ["    break"]])
        else: body += ["for w in rows:", "  if w.b == k: continue", f"  {mix('w.a')}", "  if h % 5 == 0: break"]
    if r.random() < 0.3: out += ["  var z = 0", f"  while z < {q}:", f"    let k = (z * 13) % {span + 3}", "    z += 1"]
    else: out += [f"  for z in 0..{q}:", f"    let k = (z * 13) % {span + 3}"]
    out += ["    " + x for x in body] + ["  return h", "fn main():", "  var rows: [R] = []", "  var qs: [Q] = []"]
    out += [f"  for i in 0..{n}:", f"    rows.push(R((i * {c}) % {span}, key2(i % {span}), i % 23))", f"    qs.push(Q(i % 19, (i * {c}) % {span}))"]
    out += [f"  for round in 0..3: print(\"{{work(rows, qs, {n} - round * {n // 4}, {r.randrange(60)})}}\")"]
    return "\n".join(out) + "\n"

def main():
    count, seed = int((sys.argv + ["60"])[1]) if len(sys.argv) > 1 else 60, int(sys.argv[2]) if len(sys.argv) > 2 else 1
    emit = dev.emitter(True); dev.runtime()
    ran = refused = bad = stops = 0
    with tempfile.TemporaryDirectory() as t:
        for i in range(count):
            d = Path(t) / str(i); d.mkdir()
            src = d / "p.vu"; src.write_text(program(random.Random(seed * 100003 + i)))
            want = subprocess.run([dev.VUC, "run", src], env=dev.ENV, capture_output=True)
            if want.returncode not in (0, 101): print(i, "stock:", want.stderr.decode()[:200]); continue
            why = dev.build(emit, src, d / "p", tree=None)
            if why: refused += 1; print(i, "refused", str(why)[:120]); continue
            got = subprocess.run([d / "p"], capture_output=True, timeout=120)
            ran += 1
            stops += want.returncode == 101
            if (got.returncode, got.stdout) != (want.returncode, want.stdout):
                bad += 1; keep = Path(tempfile.gettempdir()) / f"search_{seed}_{i}.vu"; keep.write_text(src.read_text())
                print("DIFFERS", keep, got.returncode, got.stdout[:80], want.stdout[:80])
    print(f"{ran} run, {bad} differ, {refused} refused, {stops} stop as they should"); sys.exit(bad > 0)

if __name__ == "__main__": main()
