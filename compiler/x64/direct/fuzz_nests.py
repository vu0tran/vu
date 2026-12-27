#!/usr/bin/env python3
"""fuzz_nests.py [PROGRAMS] [SEED]: random nests of one to three loops around an assignment to an element (which the
emitter reorders, tiles and works out two numbers at a time), some with indexes out of range, through this backend
and through stock vuc: the output must match, or both must stop."""
import random, sys
import dev, fuzz_search

def program(r):
    fns, calls = [], []
    for k in range(5):
        flo = r.random() < 0.7
        T = "Float" if flo else "Int"
        depth = r.choice([1, 2, 2, 2, 3, 3])
        cs = ["i", "j", "k"][:depth]
        def off(c): return r.choice([c, c, c, f"{c} + 1", f"{c} - 1", f"{c} + d", f"d + {c}"]) if r.random() < 0.6 else c
        def acc(lists, c1=None, c2=None):
            l = r.choice(lists)
            a = c1 or off(r.choice(cs + ["d"])); b = c2 or off(r.choice(cs + ["2"]))
            if l in "xyz"[:3] and l in ("x", "y"): return f"{l}[{a} * w + {b}]" if r.random() < 0.7 else f"{l}[{b}]"
            return f"{l}[{a}][{b}]"
        reads = ["a", "b", "x"]
        write = r.choice(["c", "c", "y"])
        order = cs[:]; r.shuffle(order)
        two = order[:2] if depth > 1 else [r.choice(["d", "1"]), "i"]
        if r.random() < 0.15: two = [r.choice(cs), r.choice(cs)]
        target = f"{write}[{two[0]}][{two[1]}]" if write == "c" else f"y[{two[0]} * w + {two[1]}]"
        def expr(n):
            c = r.randrange(10)
            if n == 0 or c < 4: return acc(reads)
            if c == 4: return r.choice(["q", "0.5", "2.0"] if flo else ["m", "3", "m"])
            if c == 5 and flo: return r.choice([f"(-{acc(reads)})", f"sqrt(abs({acc(reads)}))", f"abs({acc(reads)})"])
            if c == 6 and r.random() < 0.3: return target
            op = r.choice(["+", "-", "*", "*", "/"] if flo else ["+%", "-%", "&", "|", "^"])
            return f"({expr(n - 1)} {op} {expr(n - 1)})"
        op = r.choice(["=", "+=", "-=", "*="] if flo else ["=", "+%=", "-%="])
        lo = {c: r.choice(["0", "0", "1", "d"]) for c in cs}
        hi = {c: r.choice(["n", "n", "n - 1", "w", "a.len", "w - d"]) for c in cs}
        if r.random() < 0.8:   # mostly in range
            for c in cs: lo[c] = r.choice(["1", "2"]); hi[c] = r.choice(["n - 1", "n - 2", "n - d - 1"])
        fn = [f"fn f{k}(a, b: [[{T}]], var c: [[{T}]], x: [{T}], var y: [{T}], n, w, d, m: Int, q: Float):"]
        fn[0] = fn[0].replace("a, b:", f"a: [[{T}]], b:").replace("n, w, d, m: Int", "n: Int, w: Int, d: Int, m: Int")
        if depth == 3 and flo and r.random() < 0.4:
            fn += [f"  for i in {lo['i']}..{hi['i']}:", f"    for j in {lo['j']}..{hi['j']}:", f"      var s = {r.choice(['0.0', '1.5'])}",
                   f"      for k in {lo['k']}..{hi['k']}: s {r.choice(['+=', '-='])} {expr(2).replace(target, 'a[i][k]')}", f"      {write}[{'i][j' if write == 'c' else 'i * w + j'}] = s"]
        else:
            for z, c in enumerate(cs): fn.append("  " * (z + 1) + f"for {c} in {lo[c]}..{hi[c]}:")
            fn.append("  " * (depth + 1) + f"{target} {op} {expr(r.randint(0, 2))}")
        fns += fn
        p = "F" if flo else "I"
        calls += [f"    f{k}(a{p}, b{p}, &c{p}, x{p}, &y{p}, n, w, n % 3, n * 7919 - 50, 0.75)", f"    h = (h * 31 + sum{p}(c{p}, y{p})) % 1000003"]
    n0, n1 = r.choice([(0, 6), (7, 12), (15, 20), (30, 36), (62, 66)])
    out = ["fn rowsF(n: Int, w: Int, s: Int) -> [[Float]]:", "  var m: [[Float]] = []", "  for i in 0..n:", "    var row: [Float] = []",
           "    for j in 0..w: row.push(float((i * 37 + j * 11 + s) % 101) * 0.125 - 3.0)", "    m.push(row)", "  return m",
           "fn rowsI(n: Int, w: Int, s: Int) -> [[Int]]:", "  var m: [[Int]] = []", "  for i in 0..n:", "    var row: [Int] = []",
           "    for j in 0..w: row.push((i * 37 + j * 11 + s) * 1000003 % 100019 - 50000)", "    m.push(row)", "  return m",
           "fn sumF(c: [[Float]], y: [Float]) -> Int:", "  var h = 7", "  for row in c:", "    for v in row: h = (h * 31 + (v.bits() >>> 7) % 1000003) % 1000003",
           "  for v in y: h = (h * 31 + (v.bits() >>> 7) % 1000003) % 1000003", "  return h",
           "fn sumI(c: [[Int]], y: [Int]) -> Int:", "  var h = 7", "  for row in c:", "    for v in row: h = (h * 31 + (v >>> 3) % 1000003) % 1000003",
           "  for v in y: h = (h * 31 + (v >>> 3) % 1000003) % 1000003", "  return h"] + fns
    rag = r.choice(["n", "n", "n", "n + 2"])
    out += ["fn main():", "  var h = 7", f"  for n in {n0}..{n1}:", f"    let w = {rag}"]
    for p in "FI":
        out += [f"    let a{p} = rows{p}(n, w, 1)", f"    let b{p} = rows{p}(n, w, 5)", f"    var c{p} = rows{p}(n, w, 9)"]
        out += [f"    var x{p} = rows{p}(1, n * w, 3)[0].copy()" if False else f"    var x{p}: [{'Float' if p == 'F' else 'Int'}] = []", f"    var y{p}: [{'Float' if p == 'F' else 'Int'}] = []",
                f"    for row in a{p}:", f"      for v in row:", f"        x{p}.push(v)", f"        y{p}.push(v {'+' if p == 'F' else '+%'} {'1.0' if p == 'F' else '1'})"]
    return "\n".join(out + calls + ['    print("{n} {h}")']) + "\n"

if __name__ == "__main__":
    fuzz_search.program = program
    fuzz_search.main()
