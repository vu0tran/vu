#!/usr/bin/env python3
"""fuzz_pure.py [PROGRAMS] [SEED]: random loops that call pure functions with arguments that stay the same, change
each pass, or change in the middle of one, through this backend and through stock vuc: the output must match."""
import random, sys
import dev, fuzz_search

FNS = """type P:
  k: Int
  w: Int
fn f(a: Int, b: Int) -> Int:
  var t = a
  for i in 0..9: t = (t * 7 + b + i) % 10007
  return t
fn g(xs: [Int], a: Int) -> Int:
  var t = a
  for x in xs: t = (t * 3 + x) % 10007
  return t
fn h(s: Str, p: P) -> Float:
  var t = float(p.k)
  for i in 0..s.len: t = t * 0.5 + float(int(s[i]) + p.w)
  return t
fn b(a: Int, xs: [Int]) -> Bool:
  var t = 0
  for x in xs: t += x * a
  return t % 3 == 0
"""

def program(r):
    ints = ["n", "p.k", "q.w", "v", "3", "ys[1]"]
    def arg(names): return r.choice(names) if r.random() < 0.7 else f"{r.choice(names)} + {r.choice(names)}"
    def call(names):
        c = r.randrange(5)
        if c == 0: return f"f({arg(names)}, {arg(names)})"
        if c == 1: return f"g({r.choice(['xs', 'ys'])}, {arg(names)})"
        if c == 2: return f"int(h({r.choice(['s', 't'])}, {r.choice('pq')}))"
        if c == 3: return f"(1 if b({arg(names)}, {r.choice(['xs', 'ys'])}) else 0)"
        return f"f(g(xs, {arg(names)}), {arg(names)})"
    kept = []
    def use(names):   # (the same call written again, often)
        if kept and r.random() < 0.5:
            c, had = r.choice(kept)
            if set(had) <= set(names): return c
        c = call(names); kept.append((c, names)); return c
    def block(names, depth, ind, loops):
        out = []
        for _ in range(r.randint(2, 5)):
            s = r.randrange(13)
            if s < 5: out.append(f"z = (z * 31 + {use(names)}) % 1000003")
            elif s == 5: out.append(f"if {use(names)} % {r.randint(2, 4)} == 0: z += {use(names)}")
            elif s == 6: out.append(r.choice(["v += 1", "p.k += 1", "q.w = z % 5", "ys[1] = z % 9", "ys.push(z % 7)", 't += "x"', "p = P(z % 4, 2)"])
                                    if r.random() < 0.6 else "z += 1")
            elif s == 7 and depth < 2:
                x = f"i{ind}{len(out)}"
                out += [f"for {x} in 0..{r.randint(0, 4)}:"] + ["  " + y for y in block(names + [x], depth + 1, ind + 1, True)]
            elif s == 8:
                x = f"l{ind}{len(out)}"
                out.append(f"let {x} = {use(names)}"); names = names + [x]
            elif s == 9: out += [f"if z % 2 == 0: z += {use(names)}", f"else: z += {use(names)}"]
            elif s == 10 and loops: out.append(f"if z % 11 == 0: {r.choice(['continue', 'break'])}")
            elif s == 11: out.append(f"for x in xs: z = (z + {use(names)} * x) % 1000003")
            else: out.append(f"while z % 5 != 0 and {use(names)} >= 0: z += 1")
        return out
    out = [FNS + "fn work(n: Int, xs: [Int], s: Str) -> Int:", "  var z = n", "  var v = 2", "  var p = P(1, 2)", "  var q = P(5, 6)",
           "  var ys = [4, 5, 6]", '  var t = "ab{n}"']
    for i in range(r.randint(1, 3)):
        out += [f"  for a{i} in 0..{r.choice([0, 1, 5, 30])}:"] + ["    " + x for x in block(ints + [f"a{i}"], 0, 0, True)]
    return "\n".join(out + ["  return z", "fn main():", '  for n in 0..4: print("{work(n, [n, 2, 7, 1], "text{n}")}")']) + "\n"

if __name__ == "__main__":
    fuzz_search.program = program
    fuzz_search.main()
