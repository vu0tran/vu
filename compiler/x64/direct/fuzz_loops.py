#!/usr/bin/env python3
"""Random loops for the rewrites of emit.vu's `simplify`: lists, texts and maps made in one loop and read in another,
pieces of texts, sums, sorts, calls that give the same again. Each program is run by stock vuc and by this backend.

    python3 fuzz_loops.py [COUNT] [SEED]
"""
import random
import sys

import fuzz_search

HEAD = """type Row:
  key, val: Int

type Box:
  id: Int
  name: Str
  xs: [Int]

fn work(n: Int) -> Int:
  var x = n % 97 + 2
  var s = 0
  while x != 1 and s < 60:
    if x % 2 == 0: x = x / 2
    else: x = 3 * x + 1
    s += 1
  return s

fn weigh(w: Str, k: Int) -> Int:
  var s = k
  for i in 0..w.len: s = (s * 7 + int(w[i])) % 10007
  return s

fn down(xs: [Int], from: Int, to: Int) -> Int:
  if from >= to: return from
  if xs[from] % 5 == 0: return from
  return down(xs, from + 1, to)

fn halves(a: Int, n: Int) -> Int:
  if n <= 0: return a
  return halves(a + n % 3, n / 2)

fn boxed(i: Int) -> Box: return Box(i, "b{i}", [i, i + 1])
fn took(own b: Box, var to: [Box]): to.push(b)
fn parts(i: Int) -> [Str]: return ["p{i}", "q", "r{i * 2}"]
"""


class Gen:
    def __init__(self, r):
        self.r, self.n = r, 0

    def name(self, p):
        self.n += 1
        return "%s%d" % (p, self.n)

    def num(self, v, deep=2):
        r = self.r
        if deep == 0 or r.random() < .3:
            return r.choice(v["i"] + [str(r.randint(-9, 40))])
        a, b = self.num(v, deep - 1), self.num(v, deep - 1)
        k = r.random()
        if k < .45: return "(%s %s %s)" % (a, r.choice(["+", "-", "+%", "*%"]), b)
        if k < .6: return "(%s %% %d)" % (a, r.choice([7, 10, 1000]))
        if k < .7: return "((%s) & %d)" % (a, r.choice([7, 255]))
        if k < .78 and v["l"]:
            l = r.choice(v["l"])
            return "(%s[((%s) %% %s.len + %s.len) %% %s.len] if %s.len > 0 else 3)" % (l, a, l, l, l, l)
        if k < .86: return "work((%s) & 63)" % a
        if k < .92 and v["s"]: return "weigh(%s, %s & 3)" % (r.choice(v["s"]), a)
        if v["l"]: return "%s.len" % r.choice(v["l"])
        return a

    def test(self, v):
        r = self.r
        if v["s"] and r.random() < .25:
            s = r.choice(v["s"])
            return r.choice(['%s.lower() == "w1"', '%s.len > 2', '%s == "w3"', '%s.split("1").len > 1', '%s.split("w")[0] == ""']) % s
        return "%s %s %s" % (self.num(v, 1), r.choice(["<", "<=", ">", "==", "!="]), r.choice([self.num(v, 1), str(r.randint(-5, 50))]))

    # a statement that changes one of the counters in `v["o"]`
    def step(self, v, ind, loop):
        r, p = self.r, "  " * ind
        o = r.choice(v["o"])
        k = r.random()
        if k < .4: return [p + "%s = (%s *%% 31 +%% %s) %% 1000003" % (o, o, self.num(v))]
        if k < .55: return [p + "%s = %s +%% %s" % (o, o, self.num(v))]
        if k < .75: return [p + "if %s:" % self.test(v)] + self.step(v, ind + 1, loop)
        if k < .8 and loop: return [p + "if %s: %s" % (self.test(v), r.choice(["continue", "break"]))]
        if k < .85: return [p + 'print("{%s}")' % o]
        if k < .95:
            d = self.name("d")
            w = dict(v, i=v["i"] + [d])
            return [p + "for %s in [%s]:" % (d, ", ".join(self.num(v, 1) for _ in range(r.randint(1, 5))))] + self.step(w, ind + 1, True)
        return [p + "%s += 1" % o]

    def loop(self, v, ind):
        r, p = self.r, "  " * ind
        x = self.name("i")
        w = dict(v, i=v["i"] + [x])
        if v["l"] and r.random() < .3: return p + "for %s in %s:" % (x, r.choice(v["l"])), w
        return p + "for %s in 0..%s:" % (x, r.choice(["n", "k", "3", "30"])), w

    def block(self, v, ind, deep):
        r, p, out = self.r, "  " * ind, []
        v = {k: list(x) for k, x in v.items()}
        for _ in range(r.randint(2, 5)):
            k = r.randint(0, 13)
            o = r.choice(v["o"])
            if k <= 2:      # a list made in a loop, and what's done with it
                l, row = self.name("l"), r.random() < .3
                out.append(p + "var %s: [%s] = []" % (l, "Row" if row else "Int"))
                h, w = self.loop(v, ind)
                out.append(h)
                if r.random() < .3: out += self.step(dict(w, o=v["o"]), ind + 1, True)
                e = self.num(w)
                if r.random() < .4: e = "(%s) %% 1000" % e
                push = "%s.push(%s)" % (l, "Row(%s, %s)" % (e, self.num(w, 1)) if row else e)
                out.append("  " * (ind + 1) + ("if %s: " % self.test(w) if r.random() < .3 else "") + push)
                if r.random() < .4: out += self.step(v, ind, False)
                if r.random() < .3:
                    out.append(p + ("%s.sort(key: fn(q) => q.key%s)" % (l, r.choice(["", ", reverse: true"])) if row else "%s.sort()" % l))
                    if r.random() < .4: out.append(p + "if %s.len > 5: %s.truncate(5)" % (l, l))
                x = self.name("x")
                if r.random() < .8:
                    out.append(p + "for %s in %s:" % (x, l))
                    w = dict(v, i=v["i"] + (["%s.key" % x, "%s.val" % x] if row else [x]))
                    if r.random() < .3 and not row: out.append(p + "  " + r.choice(["%s += %s %% 1000" % (o, x), "if %s < 9: %s += 1" % (x, o), "if %s >= 3: %s += 1" % (x, o)]))
                    else: out += self.step(w, ind + 1, True)
                if r.random() < .5: out.append(p + "%s = (%s + %s.len) %% 1000003" % (o, o, l))
                if not row and r.random() < .6: v["l"].append(l)
            elif k == 3:    # a text put together, and its pieces
                s = self.name("s")
                out.append(p + 'var %s = ""' % s)
                h, w = self.loop(v, ind)
                out += [h, "  " * (ind + 1) + '%s += "%s{%s}%s"' % (s, r.choice(["w", ""]), self.num(w, 1), r.choice([",", ";", ""]))]
                x = self.name("w")
                out.append(p + 'for %s in %s.split("%s"):' % (x, s, r.choice([",", ";", "w"])))
                out += self.step(dict(v, s=v["s"] + [x]), ind + 1, True)
                v["s"].append(s)
            elif k == 4:    # a map
                m, x, y = self.name("m"), self.name("k"), self.name("v")
                txt = r.random() < .3
                out.append(p + "var %s: {%s: Int} = {}" % (m, "Str" if txt else "Int"))
                h, w = self.loop(v, ind)
                key = r.choice([w["i"][-1], self.num(w, 1), "(%s) %% 13" % self.num(w, 1)])
                if txt: key = '"k{%s}"' % key
                out += [h, "  " * (ind + 1) + "%s[%s] = %s.get(%s, 0) +%% %s" % (m, key, m, key, self.num(w, 1))]
                if not txt and r.random() < .4: out.append(p + "if %s.remove(%d): %s += 1" % (m, r.randint(0, 4), o))
                out.append(p + "for %s, %s in %s:" % (x, y, m))
                out += self.step(dict(v, i=v["i"] + [y] + ([] if txt else [x])), ind + 1, True)
                out.append(p + "%s = (%s + %s.len) %% 1000003" % (o, o, m))
            elif k == 5:    # structs given away on some paths
                b, c, x = self.name("b"), self.name("c"), self.name("i")
                out += [p + "var %s: [Box] = []" % c, p + "for %s in 0..12:" % x, p + "  let %s = boxed(%s)" % (b, x),
                        p + "  if %s: %s.push(%s)" % (self.test(dict(v, i=v["i"] + [x])), c, b)]
                out.append(p + r.choice(["  elif %s %% 3 == 0: took(%s, &%s)" % (x, b, c), "  else: %s += %s.name.len" % (o, b)]))
                y = self.name("y")
                out += [p + "while %s.len > 2:" % c, p + "  let %s = %s.pop()" % (y, c), p + "  %s = (%s * 3 + %s.id + %s.xs[1]) %% 1000003" % (o, o, y, y)]
            elif k == 6:    # searches and calls that are the last thing
                if v["l"]:
                    l, x = r.choice(v["l"]), self.name("i")
                    out += [p + "for %s in 0..%s.len:" % (x, l), p + "  %s = (%s * 5 + down(%s, %s, %s.len)) %% 1000003" % (o, o, l, x, l)]
                out.append(p + "%s = (%s + halves(%s, %s & 4095)) %% 1000003" % (o, o, self.num(v, 1), self.num(v, 1)))
            elif k == 7:    # the same call at every turn
                x = self.name("i")
                e = "work((%s) & 63)" % self.num(v, 1)
                out += [p + "for %s in 0..%s:" % (x, r.choice(["0", "4", "k"])), p + "  %s = (%s + %s * %s) %% 1000003" % (o, o, x, e)]
            elif k == 8:    # part of what a call makes
                out.append(p + "%s += parts(%s & 63)[%d].len + parts(3).len" % (o, self.num(v, 1), r.randint(0, 2)))
            elif k == 9:    # in a par loop
                a, x = self.name("a"), self.name("i")
                m = r.choice(["n", "k", "40"])
                out += [p + "var %s = [0] * %s" % (a, m), p + "par for %s in 0..%s:" % (x, m), p + "  %s[%s] = work(%s + %d) + %s" % (a, x, x, r.randint(0, 9), x)]
                v["l"].append(a)
            elif k == 10 and deep:
                h, w = self.loop(v, ind)
                out.append(h)
                out += self.block(w, ind + 1, deep - 1)
            elif k == 11 and v["l"]:
                l, x = r.choice(v["l"]), self.name("i")
                out += [p + "for %s in 0..%s.len: %s[%s] = %s" % (x, l, l, x, "(%s) %% 100" % self.num(dict(v, i=v["i"] + [x]), 1))]
            else: out += self.step(v, ind, False)
        return out

    def program(self):
        r, fns, calls = self.r, [], []
        for i in range(4):
            v = {"i": ["n", "k"], "l": [], "s": [], "o": ["t", "u"]}
            fns.append("fn f%d(n: Int, k: Int) -> Int:\n  var t = 1\n  var u = 0\n" % i + "\n".join(self.block(v, 1, 2)) + "\n  return t *% 7 +% u\n")
            for n, k in ((0, 0), (1, 2), (37, 5), (90, 9)): calls.append('  print("%d %d {f%d(%d, %d)}")' % (i, n, i, n, k))
        v = {"i": ["n", "k"], "l": [], "s": [], "o": ["t", "u"]}
        main = "fn main():\n" + "\n".join(calls) + "\n  let n = arg(1, 50)\n  let k = arg(2, 6)\n  var t = 1\n  var u = 0\n" + "\n".join(self.block(v, 1, 2)) + '\n  print("{t} {u}")\n'
        return HEAD + "\n" + "\n".join(fns) + "\n" + main


def program(r): return Gen(r).program()


if __name__ == "__main__":
    fuzz_search.program = program
    fuzz_search.main()
