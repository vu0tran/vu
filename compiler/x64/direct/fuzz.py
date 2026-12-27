"""Differential fuzzer for the direct x86-64 backend (language level).

    python3 fuzz.py [--seed N] [--batches N] [--cases N] [--known] [--keep DIR]

Each case is a few helper functions and a driver over structs, lists of structs, nested lists,
maps, strings, loops, var/own/default/throwing parameters and swap. Cases the checker rejects are
repaired (the offending statement is replaced) or dropped. A batch is one program that runs the
case its argument names, compiled once by each compiler, so a trap in one case hides nothing else.
A case passes when stdout and exit code agree, or when both stop on a failed check (the direct
backend aborts without vuc's message: README, Limits).

By default the generator writes around defects already reported (operand order with & calls, Str and
plain-struct copies); --known generates those too. Run from the checkout under test; it uses the
front, emit, support.vu and runtime.sh next to it. Needs front.sh to have been run.
"""
import argparse, os, random, re, subprocess, sys, tempfile
from pathlib import Path

import dev

D = Path(__file__).resolve().parent
ROOT = D.parents[2]
ENV = dict(os.environ, VU_STD=str(ROOT / "std"))
WRAP = "-Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=free"

TYPES = """type Row:
  id, n: Int
type In:
  k: Int
  s: Str
  ys: [Int]
  rs: [Row]
  nx: In? = nil
  tag: Str? = nil
type Ev:
  Zero
  Num(v: Int)
  Pair(a: Int, b: Int)
  At(r: Row, k: Int)
type Op:
  a: In?
  b: Row?
  c: Int?
  d: [Int]?
  e: Str?
  v: Ev
  vs: [Ev]
type S:
  n, m: Int
  on: Bool
  t: Str
  xs: [Int]
  rows: [Row]
  ins: [In]
  mp: {Int: Int}
  sm: {Str: Int}
  one: In
  op: Op
  oin: In?
  orow: Row?
  oxs: [Int]?
  ost: Str?
  ops: [In?]

fn ix(k: Int) -> Int:
  let z = k & 1
  return z
fn up(k: Int) -> Int:
  var z = k & 255
  z += 1
  return z
fn nx(var i: Int, k: Int) -> Int:
  i = (i + 1) & 1
  return k
fn sx(var i: Int, s: Str) -> Str:
  i = (i + 1) & 1
  return s + "{i}"
fn mkev(k: Int) -> Ev:
  if k & 3 == 0: return Zero if k & 4 == 0 else At(Row(k, 1), k)
  return Num(k) if k & 3 == 1 else Pair(k, k + 1)
fn mkop(k: Int) -> Op:
  return Op(mkin(k) if k & 1 == 0 else nil, Row(k, 2) if k & 2 == 0 else nil, k if k & 4 == 0 else nil, [k, 2, 5] if k & 3 != 1 else nil, "o{k}" if k & 5 != 0 else nil, mkev(k), [mkev(k + 1), Num(4), mkev(k)])
fn mkin(k: Int) -> In:
  var x = In(k, "s{k}", [k, k + 1, 3], [Row(k, 1), Row(2, k), Row(k + 3, 4)])
  if k > 2 and k % 3 == 0:
    x.nx = mkin(k / 3)
    x.tag = "g{k}"
  return x
fn opin(k: Int) -> In?: return nil if k % 4 == 1 else mkin(k)
fn oprow(k: Int) -> Row?: return nil if k % 4 == 2 else Row(k, 9)
fn opxs(k: Int) -> [Int]?: return nil if k % 4 == 3 else [k, 2, 7]
fn opst(k: Int) -> Str?: return nil if k % 4 == 0 else "o{k}"
fn takein(var o: In?) -> In?:
  var x: In? = nil
  swap(&o, &x)
  return x
fn mkmp(k: Int) -> {Int: Int}:
  var m: {Int: Int} = {}
  for i in 0..k & 7: m[i * k] = i
  return m
fn mksm(k: Int) -> {Str: Int}:
  var m: {Str: Int} = {}
  m["a"] = k
  m["b"] = 3
  return m
fn mk(k: Int) -> S:
  var ins: [In] = []
  for i in 0..3: ins.push(mkin(k + i))
  return S(k, k * 3 & 15, k & 1 == 0, "t{k}", [4, k, 9, 1], [Row(k, k + 1), Row(5, 6), Row(7, k)], ins, mkmp(k), mksm(k), mkin(k + 7), mkop(k), opin(k), oprow(k), opxs(k), opst(k), [opin(k), opin(k + 1), opin(k + 2)])
fn dlist(xs: [Int]) -> Str:
  var o = "["
  for x in xs: o += "{x} "
  return o + "]"
fn drows(xs: [Row]) -> Str:
  var o = "<"
  for x in xs: o += "{x.id}:{x.n} "
  return o + ">"
fn din(x: In) -> Str:
  var o = "({x.k} {x.s} " + dlist(x.ys) + drows(x.rs)
  if t = x.tag: o += t
  if n = x.nx: o += din(n)
  return o + ")"
fn dv(v: Ev) -> Str:
  match v:
    Zero: return "z"
    Num(x): return "n{x}"
    Pair(x, y): return "p{x},{y}"
    At(r, k): return "a{r.id}:{r.n},{k}"
fn dop(o: Op) -> Str:
  var s = "|"
  if x = o.a: s += din(x)
  if x = o.b: s += "{x.id}:{x.n}"
  if x = o.c: s += " c{x}"
  if x = o.d: s += dlist(x)
  if x = o.e: s += x
  s += dv(o.v)
  for x in o.vs: s += dv(x)
  return s + "|"
fn ds(s: S) -> Str:
  var o = "{s.n} {s.m} {s.on} {s.t} " + dlist(s.xs) + drows(s.rows)
  for x in s.ins: o += din(x)
  for k, v in s.mp: o += " {k}={v}"
  for k, v in s.sm: o += " {k}={v}"
  if x = s.oin: o += "?" + din(x)
  if x = s.orow: o += "?{x.id}:{x.n}"
  if x = s.oxs: o += "?" + dlist(x)
  if x = s.ost: o += "?" + x
  for y in s.ops:
    if x = y: o += "," + din(x)
  return o + din(s.one) + dop(s.op)
"""
EFFECTS = False
FIELDS = {"Row": {"id": "Int", "n": "Int"},
          "In": {"k": "Int", "s": "Str", "ys": "[Int]", "rs": "[Row]", "nx": "In?", "tag": "Str?"},
          "S": {"n": "Int", "m": "Int", "on": "Bool", "t": "Str", "xs": "[Int]", "rows": "[Row]",
                "ins": "[In]", "mp": "{Int: Int}", "sm": "{Str: Int}", "one": "In", "op": "Op",
                "oin": "In?", "orow": "Row?", "oxs": "[Int]?", "ost": "Str?", "ops": "[In?]"},
          "Op": {"a": "In?", "b": "Row?", "c": "Int?", "d": "[Int]?", "e": "Str?", "v": "Ev", "vs": "[Ev]"}}
OPT = {"In?": "opin", "Row?": "oprow", "[Int]?": "opxs", "Str?": "opst"}
DUMP = {"S": "ds", "In": "din", "[Int]": "dlist", "[Row]": "drows"}


class Fn:
    def __init__(self, name, params, ret, throws):
        self.name, self.params, self.ret, self.throws = name, params, ret, throws


class Gen:
    def __init__(self, rng, prefix, known):
        self.r, self.p, self.known = rng, prefix, known
        self.fns, self.n = [], 0

    def new(self, base):
        self.n += 1
        return f"{base}{self.n}"

    # places of a type reachable from the variables: (text, root, writable)
    def places(self, t, write=False, depth=3):
        out = []
        def walk(text, ty, w, d):
            if ty == t and (w or not write): out.append(text)
            if d == 0: return
            if ty in FIELDS:
                for f, ft in FIELDS[ty].items(): walk(f"{text}.{f}", ft, w, d - 1)
            elif ty.startswith("[") and ty.endswith("]"):
                walk(f"{text}[{self.index(text)}]", ty[1:-1], w, d - 1)
        for name, ty, w in self.vars: walk(name, ty, w, depth)
        return out

    def place(self, t, write=False):
        ps = self.places(t, write)
        return self.r.choice(ps) if ps else None

    # every list keeps two elements or more; names in self.idx hold 0 or 1, those in self.full
    # run over one list's whole length
    def index(self, lst):
        full = [n for n, l in self.full if l == lst]
        k = self.r.random()
        if full and k < .7: return self.r.choice(full)
        if self.idx and k < .75: return self.r.choice(self.idx)
        c = [n for n, t, w in self.vars if t == "Int"]
        if c and k < .82: return f"ix({self.r.choice(c)})"
        if k < .97: return str(self.r.choice([0, 0, 1]))
        if k < .98: return "2"
        c = [n for n, t, w in self.vars if t == "Int"]
        return f"({self.r.choice(c)} & 1)" if c else "0"

    def int(self, d=2):
        r = self.r
        k = r.random()
        if d == 0 or k < .5:
            if r.random() < .25: return str(r.choice([0, 1, 2, 3, 7, 100, -1, 4000000000]))
            return self.place("Int") or "1"
        if k < .62:
            l = self.place(r.choice(["[Int]", "[Row]", "[In]"]))
            return f"{l}.len" if l else "2"
        if k < .7: return f"(({self.int(d-1)}) & 63)"
        if k < .76: return f"({self.int(d-1)} if {self.bool(d-1)} else {self.int(d-1)})"
        if k < .8: return f"{r.choice(['min','max'])}({self.int(d-1)}, {self.int(d-1)})"
        if k < .84:
            m = self.place("{Int: Int}")
            if m: return f"{m}.get({self.int(d-1)}, {self.int(0)})"
        if k < .87:
            s = self.str(1)
            return f"({s}).len"
        if k < .92:
            c = self.call("Int", pure=True)
            if c: return c
        if k < .94: return f"(({self.int(d-1)}) {r.choice(['/', '%'])} {r.choice([2, 3, 7, -5])})"
        a, b = self.int(d-1), self.int(d-1)
        return f"((({a}) & 65535) {r.choice(['+','-','*','^','|'])} (({b}) & 65535))"

    def bool(self, d=2):
        r = self.r
        k = r.random()
        if d == 0 or k < .45: return f"{self.int(0)} {r.choice(['<','>','==','!=','<=','>='])} {self.int(max(0,d-1))}"
        if k < .7: return f"({self.bool(d-1)} {r.choice(['and','or'])} {self.bool(d-1)})"
        if k < .75: return f"not ({self.bool(d-1)})"
        if k < .8:
            b = self.place("Bool")
            if b: return b
        if k < .86:
            m = self.place("{Int: Int}")
            if m: return f"({self.int(0)} in {m})"
        if k < .92:
            l = self.place("[Int]")
            i = self.index("")
            if l: return f"({i} >= 0 and {i} < {l}.len and {l}[{i}] {r.choice(['<','>','=='])} {self.int(0)})"
        a = self.place("Str")
        if not a: return "true"
        if k < .96: return f"({a} {r.choice(['==','!=','<'])} {self.str(0)})"
        i = self.index("")
        return f"({i} >= 0 and {i} < {a}.len and ({a}[{i}] == 's' or {a}[{i}] == 't' or {a}[{i}] == '1'))"

    def str(self, d=1):
        r = self.r
        p = self.place("Str")
        k = r.random()
        if k < .3 or not p: return r.choice(['""', '"a"', '"b"', '"s1"', '"long literal text"'])
        if d == 0 or k < .6: return p
        if k < .8: return '"{' + self.int(0) + '}-{' + p + '}"'
        return f"({p} + {self.str(0)})"

    # (s += t + s reads s after appending t: a known defect)
    def addend(self, p):
        e = self.str(1)
        root = re.split(r"[.\[]", p)[0]
        return e if self.known or not re.search(rf"\b{root}\b", e) else '"y"'

    # a Str to store. Plain copies are a known defect: build a new one
    def ownstr(self):
        if self.known and self.r.random() < .6:
            p = self.place("Str")
            if p: return self.r.choice([p, p, f"{p}[0..min(2, {p}.len)]", p + ' + ""'])
        k = self.r.random()
        if k < .3: return self.r.choice(['""', '"a"', '"b"', '"s1"'])
        return '"' + "{" + self.int(0) + self.r.choice(["", "", "", ":>5", ":<4", ":04", ":^6"]) + "}" + self.r.choice(["", "x", "-{" + (self.place("Str") or "1") + "}"]) + '"'

    def row(self):
        if self.known and self.r.random() < .4:
            p = self.place("Row")
            if p: return p
        return f"Row({self.int(1)}, {self.int(1)})"

    def value(self, t):
        if t in OPT:
            k = self.r.random()
            if k < .25: return "nil"
            if k < .5: return self.value(t[:-1])
            if k < .7 and self.place(t): return f"copy({self.place(t)})"
            return f"{OPT[t]}(({self.int(1)}) & 31)"
        if t == "In" and self.r.random() < .2 and self.place("In"): return f"copy({self.place('In')})"
        if t == "[In?]": return f"[{self.value('In?')}, opin(({self.int(1)}) & 31)]"
        if t == "Int": return self.int()
        if t == "Bool": return self.bool()
        if t == "Str": return self.ownstr()
        if t == "Row": return self.row()
        if t == "In": return f"mkin(({self.int(1)}) & 31)"
        if t == "S": return f"mk(({self.int(1)}) & 31)"
        if t in ("[Int]", "[Row]") and self.r.random() < .15:
            return f"[{self.int(1) if t == '[Int]' else self.row()}] * {self.r.randint(2, 4)}"
        if t == "[Int]":
            c = self.call("[Int]", pure=True) if self.r.random() < .3 else None
            return c or "[" + ", ".join(self.int(1) for _ in range(self.r.randint(2, 5))) + "]"
        if t == "[Row]": return "[" + ", ".join(self.row() for _ in range(self.r.randint(2, 4))) + "]"
        if t == "[In]": return f"[mkin({self.r.randint(0,9)}), mkin(({self.int(0)}) & 31)]"
        if t == "{Int: Int}": return f"mkmp(({self.int(1)}) & 31)"
        if t == "Op": return f"mkop(({self.int(1)}) & 31)"
        if t == "Ev":
            p = self.place("Ev")
            return p if p and self.r.random() < .4 else self.r.choice(["Zero", f"Num({self.int(1)})", f"Pair({self.int(0)}, {self.int(0)})", f"mkev({self.int(0)})", f"At({self.row()}, {self.int(0)})"])
        if t == "[Ev]": return self.r.choice([f"[{self.value('Ev')}] * 3", f"[{self.value('Ev')}, {self.value('Ev')}]"])
        if t.endswith("?"):
            k = self.r.random()
            if k < .25: return "nil"
            return f"{self.value(t[:-1])} if {self.bool(1)} else {'nil' if k < .5 else self.value(t[:-1])}" if k < .6 else self.value(t[:-1])
        return f"mksm(({self.int(1)}) & 31)"

    # What two places could come to share, or one takes over from the other: optionals in fields, both arms of a
    # conditional, a struct or an enum used again after it was stored, lists of one thing repeated.
    def look(self, pad, o, t, change):
        x, out = self.new("x"), []
        read = {"In?": f"{x}.k + {x}.ys.len + {x}.rs[1].n", "Row?": f"{x}.id - {x}.n", "Int?": x, "[Int]?": f"{x}[0] + {x}.len", "Str?": f"{x}.len"}[t]
        write = {"In?": [f"{x}.k += 1", f"{x}.k = up({x}.k)", f"{x}.ys = [7] * 3", f"{x}.rs[0].n = 6", f"{x}.rs = [Row(2, 3)] * 2"], "Row?": [f"{x}.n += 1", f"{x} = Row(8, 9)"],
                 "Int?": [f"{x} += 1", f"{x} = up({x})", f"{x} += up({x})", f"{x} = {self.int(1)}"], "[Int]?": [f"{x}[1] += 2", f"{x}.push(3)", f"{x} = [6] * 2"], "Str?": [f'{x} += "q"']}[t]
        out.append(f"{pad}if {'var ' if change else ''}{x} = {o}:")
        if change: out.append(f"{pad}  {self.r.choice(write)}")
        return out + [f"{pad}  {self.mix(read)}"]

    # a value that changes what the index of its place reads
    def moving(self, ind):
        r, pad, j = self.r, "  " * ind, self.new("j")
        t, call = r.choice([("Int", "nx"), ("Int", "nx"), ("Str", "sx"), ("[Int]", "nx"), ("Row", "nx")])
        old, self.idx = self.idx, [j] * 3
        ps = [x for x in self.places(t, True) if f"[{j}]" in x]
        self.idx = old
        if not ps: return []
        p, v = r.choice(ps), f"{call}(&{j}, {self.value('Str' if call == 'sx' else 'Int')})"
        if call == "sx" and r.random() < .4: v = '"{nx(&' + f"{j}, {self.int(0)})" + r.choice(["", ":>4", ":<5", ":03"] if EFFECTS else [""]) + '}"'
        if t == "Row": do = f"{p} = Row({v}, {j})"
        elif t == "[Int]": do = f"{p}.push({v})"
        else: do = f"{p} {r.choice(['=', '+='])} {v}" + (" & 1023" if t == "Int" and r.random() < .5 else "")
        return [f"{pad}var {j} = {r.choice([0, 1])}", pad + do, f"{pad}{self.mix(j)}"]

    def shared(self, ind):
        r, pad, k = self.r, "  " * ind, self.r.random()
        if r.random() < .15: return self.moving(ind)
        t = r.choice(["In?", "In?", "Row?", "Row?", "Int?", "[Int]?", "Str?"])
        p = self.place(t, True)
        if k < .2 and p: return [f"{pad}{p} = {self.value(t)}"] + self.look(pad, p, t, r.random() < .3)
        if k < .4:
            if r.random() < .3:
                e, x = self.place("Ev", True), self.new("x")
                if not e: return []
                w = r.random() < .5
                return [f"{pad}match {'var ' if w else ''}{e}:", f"{pad}  Num({x}):" + (f" {x} += 1" if w else " " + self.mix(x)),
                        f"{pad}  Pair({x}, _):" + (f" {x} = 9" if w else " " + self.mix(x + " + 1")), f"{pad}  At({x}, _): " + (self.r.choice([f"{x}.n += 1", f"{x} = {self.row()}"]) if w else self.mix(x + ".n")), f"{pad}  Zero: {self.mix('3')}"]
            change = r.random() < .5
            q = self.place(t, change)
            return self.look(pad, q, t, change) if q else []
        if k < .55 and p:       # out of its field, which gets something else
            o = self.new("o")
            out = [f"{pad}var {o}: {t} = {self.value(t)}", f"{pad}swap(&{o}, &{p})"]
            if r.random() < .6: out.append(f"{pad}{p} = {self.value(t)}")
            self.vars.append((o, t, True))
            return out + self.look(pad, o, t, r.random() < .6) + self.look(pad, p, t, False)
        if k < .62:
            q, v = self.place(r.choice(["Int?", "Str?"])), self.new("w")
            return [f"{pad}let {v} = {q} else {self.value('Str' if q.endswith('.e') else 'Int')}", f"{pad}{self.mix(v + ('.len' if q.endswith('.e') else ''))}"] if q else []
        if k < .67:             # a closure's own copy
            v, f, d, n = self.new("w"), self.new("f"), self.new("d"), self.place("Int")
            out = [f"{pad}var {v} = {self.row()}", f"{pad}let {f} = own fn({d}: Int) => {v}.n * 10 + {v}.id + {d}"]
            self.vars.append((v, "Row", True))
            out.append(f"{pad}{v}.n += 1" if r.random() < .5 else f"{pad}{v} = {self.row()}")
            return out + [f"{pad}{self.mix(f'{f}({n or 1}) + {v}.n')}"]
        if k < .8:              # one arm or the other, changed afterwards
            t = r.choice(["Row", "Row", "Row", "Ev", "Str", "[Int]", "In"])
            v = self.new("w")
            a, b = self.value(t), self.value(t)
            out = [f"{pad}var {v} = {a} if {self.bool(1)} else {b}"]
            self.vars.append((v, t, True))
            q = self.place("Row") if t == "Row" else None
            out.append(pad + {"Row": f"{v}.n += 3", "Ev": f"{v} = Num(3)", "Str": f'{v} += "r"', "[Int]": f"{v}[0] += 1", "In": f"{v}.ys[1] = 5"}[t])
            return out + ([f"{pad}{self.mix(q + '.n')}"] if q else [])
        v = self.new("w")       # one struct in several places, each changed on its own
        out = [f"{pad}var {v} = {self.row()}"]
        l, b, q = self.place("[Row]", True), self.place("Row?", True), self.place("Row", True)
        if l: out.append(f"{pad}if {l}.len < 40: {l}.push({v})")
        if b and r.random() < .7: out.append(f"{pad}{b} = {v}")
        if q and r.random() < .5: out.append(f"{pad}{q} = {v}")
        z = self.new("w")
        out.append(f"{pad}var {z} = " + r.choice([f"[{v}] * 3", f"[{v}, {v}]", f"[{v}, {self.row()}, {v}]"]))
        self.vars += [(v, "Row", True), (z, "[Row]", True)]
        out += [f"{pad}{v}.n += 1", f"{pad}{z}[0].id += 2"]
        if l: out.append(f"{pad}{l}[{l}.len - 1].n += 5")
        if b: out += self.look(pad, b, "Row?", True)
        return out + [f"{pad}{self.mix(f'{v}.n + {z}[1].id * 3 + {z}[0].id')}"]

    def call(self, ret, pure):
        fs = [f for f in self.fns if f.ret == ret and (not pure or all(m != "var" for _, _, m, _ in f.params))]
        if not fs: return None
        return self.callof(self.r.choice(fs))

    def callof(self, f):
        args, named = [], False
        for i, (n, t, m, dflt) in enumerate(f.params):
            if dflt is not None and self.r.random() < .5:
                named = True
                continue
            if m == "var":
                a = self.place(t, True)
                if not a or a in self.idx: return None
                a = "&" + a
            elif m == "own": a = self.value(t)
            else: a = (self.place(t) if t not in ("Int", "Bool") else None) or self.value(t)
            args.append(f"{n}: {a}" if named else a)
        c = f"{f.name}({', '.join(args)})"
        if f.throws: c = f"({c} else {self.value(f.ret) if f.ret else 'pass'})"
        return c

    def mix(self, e): return f"acc = (acc * 31 + (({e}) & 65535)) & 1048575"

    def stmt(self, ind, d):
        r, pad, out = self.r, "  " * ind, []
        k = r.random()
        def add(s): out.append(pad + s)
        if r.random() < .14: return self.shared(ind)
        if r.random() < .22:
            self.optional(add, out, ind, d)
            return out
        if k < .13: add(self.mix(self.int()))
        elif k < .25:
            t = r.choice(["Int", "Int", "Int", "Bool", "Str", "Row", "[Int]", "In", "[Row]", "Ev", "Op", "[Ev]"])
            p = self.place(t, True)
            if p in self.idx:
                add(r.choice([f"{p} = 1 - {p}", f"{p} = ({self.int(1)}) & 1"]))
            elif p:
                if t == "Int" and r.random() < .5:
                    add(f"{p} {r.choice(['+=','-='])} ({self.int(1)}) & 255")
                elif t == "Str" and r.random() < .6: add(f"if {p}.len < 60: {p} += {self.addend(p)}")
                else: add(f"{p} = {self.value(t)}")
        elif k < .34:
            t = r.choice(["[Int]", "[Row]", "[Row]", "[In]"])
            p = self.place(t, True)
            if p:
                o = r.random()
                if o < .5: add(f"if {p}.len < 40: {p}.push({self.value(t[1:-1])})")
                elif o < .65: add(f"if {p}.len > 2: {p}.truncate({p}.len - 1)")
                elif o < .8:
                    add(f"if {p}.len > 2:")
                    v = self.new("o")
                    add(f"  let {v} = {p}.pop()")
                    add("  " + self.mix(v if t == "[Int]" else v + (".k" if t == "[In]" else ".n")))
                elif o < .93 or t != "[Int]": add(f"{p}.swap(0, {p}.len - 1)")
                else: add(f"{p}.sort()")
        elif k < .39:
            p = self.place("{Int: Int}", True)
            q = self.place("{Str: Int}", True)
            if p and r.random() < .6:
                add(r.choice([f"{p}[({self.int(1)}) & 31] = {self.int(1)}", f"{p}.remove({self.int(0)})"]))
            elif q:
                add(f"{q}[{self.ownstr()}] = {self.int(1)}")
        elif k < .42:
            t = r.choice(["[Int]", "[Row]", "In", "Str", "S", "[In]", "In?", "Row?", "Str?", "Op", "Ev"])
            a, b = self.place(t, True), self.place(t, True)
            if a and b and a.split(".")[0].split("[")[0] != b.split(".")[0].split("[")[0]: add(f"swap(&{a}, &{b})")
        elif k < .61:
            fs = [f for f in self.fns if not f.throws or f.ret]
            c = f = None
            if fs:
                f = r.choice(fs)
                c = self.callof(f)
            if c:
                if f.ret == "Int":
                    if r.random() < .3: add(f"if {c} > {r.randint(0, 50)}: {self.mix('7')}")
                    else:
                        v = self.new("v")
                        add(f"let {v} = {c}")
                        self.vars.append((v, "Int", False))
                elif f.ret: add(f"let {self.new('u')} = {c}")
                else: add(c)
        elif k < .64:
            v, w = self.new("x"), r.random() < .5
            add(f"{'var' if w else 'let'} {v} = ({self.int(1)}) & 1")
            self.vars.append((v, "Int", w))
            self.idx.append(v)
        elif k < .70:
            t = r.choice(["Int", "Int", "Int", "Str", "[Int]", "[Row]", "In", "Row"])
            v, w = self.new("w"), r.random() < .5
            if not w and t != "Int" and r.random() < .7:
                e = self.place(t)
                if e and t.startswith("[") and r.random() < .4: e = f"{e}[1..{e}.len]"
            else: e = self.value(t)
            if e:
                add(f"{'var' if w else 'let'} {v} = {e}")
                self.vars.append((v, t, w))
        elif d > 0 and k < .82:
            add(f"if {self.bool()}:")
            out += self.block(ind + 1, d - 1)
            if r.random() < .3:
                add(f"elif {self.bool(1)}:")
                out += self.block(ind + 1, d - 1)
            if r.random() < .5:
                add("else:")
                out += self.block(ind + 1, d - 1)
        elif d > 0 and k < .95:
            i, save = self.new("i"), (list(self.idx), list(self.vars), list(self.full))
            o = r.random()
            l = self.place(r.choice(["[Int]", "[Row]", "[In]"]))
            if o < .4 and l:
                add(f"for {i} in 0..{l}.len:")
                self.vars.append((i, "Int", False))
                self.full.append((i, l))
            elif o < .5:
                add(f"for {i} in 0..{r.randint(1,2)}:")
                self.idx.append(i)
            elif o < .7 and l:
                t = self.r.choice(["[Int]", "[Row]", "[In]"])
                l = self.place(t)
                e = l if r.random() < .6 else f"{l}[1..{l}.len]"
                add(f"for {i} in {e}:")
                self.vars.append((i, t[1:-1], False))
            elif o < .78 and self.place("{Int: Int}"):
                j = self.new("j")
                add(f"for {i}, {j} in {self.place('{Int: Int}')}:")
                self.vars += [(i, "Int", False), (j, "Int", False)]
            else:
                add(f"var {i} = 0")
                add(f"while {i} < {r.randint(2,4)} and {self.bool(1)}:")
                add(f"  {i} += 1")
                self.vars.append((i, "Int", False))
            self.loop += 1
            out += self.block(ind + 1, d - 1)
            self.loop -= 1
            self.idx, self.vars, self.full = save
        elif self.loop and k < .97: add(f"if {self.bool(1)}: {r.choice(['break','continue'])}")
        elif self.cur and k < .99:
            if self.cur.throws and r.random() < .5: add(f"if {self.bool(1)}: fail \"e\"")
            else: add(f"if {self.bool(1)}: return {self.value(self.cur.ret) if self.cur.ret else ''}".rstrip())
        return out

    # what an optional holds: replaced, emptied, looked at, changed in place, swapped, copied
    def optional(self, add, out, ind, d):
        r = self.r
        t = r.choice(["In?", "In?", "In?", "Row?", "[Int]?", "Str?"])
        k = r.random()
        if k < .3:
            p = self.place(t, True)
            if p: add(f"{p} = {self.value(t)}")
        elif k < .65 and d > 0:
            w = r.random() < .5 and t != "Str?"
            p = self.place(t, w)
            if not p: return
            v, save = self.new("e"), list(self.vars)
            add(f"if {'var ' if w else ''}{v} = {p}:")
            self.vars.append((v, t[:-1], w))
            out += self.block(ind + 1, d - 1)
            self.vars = save
        elif k < .73:
            a, b = self.place(t, True), self.place(t, True)
            if a and b and re.split(r"[.\[]", a)[0] != re.split(r"[.\[]", b)[0]: add(f"swap(&{a}, &{b})")
        elif k < .82:
            v, p = self.new("y"), self.place("In?", True)
            if p and r.random() < .5: add(f"var {v} = takein(&{p})")
            else: add(f"var {v}: {t} = {self.value(t)}")
            self.vars.append((v, "In?" if "takein" in out[-1] else t, True))
        elif k < .94:
            p = self.place("[In?]", True)
            if not p: return
            o = r.random()
            if o < .4: add(f"if {p}.len < 20: {p}.push({self.value('In?')})")
            elif o < .55: add(f"if {p}.len > 2: {p}.truncate({p}.len - 1)")
            elif o < .7: add(f"{p}.swap(0, {p}.len - 1)")
            elif o < .8: add(f"{p} = {self.value('[In?]')}")
            else:
                v, w = self.new("o"), self.new("e")
                add(f"if {p}.len > 2:")
                add(f"  let {v} = {p}.pop()")
                add(f"  if {w} = {v}: {self.mix(w + '.k')}")
        else:
            # taken out of a variable of its own
            v, w = self.new("y"), self.new("w")
            add(f"let {v} = {self.value('In?')}")
            add(f"var {w} = {v} else mkin({r.randint(0, 9)})")
            self.vars.append((w, "In", True))

    # often reads the same places right before and after a statement: what was loaded before must
    # not be used again if the statement changed it
    def around(self, ind, d):
        if self.r.random() < .4: return self.stmt(ind, d)
        seen = []
        for _ in range(self.r.randint(1, 3)):
            t = self.r.choice(["Int", "Int", "Int", "[Int]", "[Row]", "[In]"])
            p = self.place(t)
            if p: seen.append(p if t == "Int" else p + ".len")
        if not seen: return self.stmt(ind, d)
        e = " ^ ".join(f"({x})" for x in seen)
        line = "  " * ind + self.mix(e)
        return [line] + self.stmt(ind, d) + [line]

    def block(self, ind, d):
        save = list(self.vars), list(self.idx)
        out = []
        for _ in range(self.r.randint(1, 4)): out += self.around(ind, d)
        self.vars, self.idx = save
        return out or ["  " * ind + self.mix("1")]

    # Helpers of a line or two, small enough (emit.vu, inlinable) to be expanded in the caller
    TINY = [
        ("p0: Int", "Int", False, ["if p0 > 5: return p0 - 1", "return p0 + 1"]),
        ("var p0: Int, p1: Int", "Int", False, ["p0 = (p0 + p1) & 255", "return p0"]),
        ("var p0: Int, p1: Int = 3", None, False, ["if p1 > 9: return", "p0 = p1 & 63"]),
        ("var p0: S, p1: Int", None, False, ["p0.n = p1 & 255", "p0.one.k += 1"]),
        ("var p0: S", "Int", False, ["swap(&p0.xs, &p0.one.ys)", "return p0.xs[0]"]),
        ("var p0: In, p1: Int = 1", "Int", False, ["p0.ys[0] = p1", "p0.rs[1].n = p0.ys[0] + 1", "return p0.rs[1].n"]),
        ("var p0: [Int], p1: Int", None, False, ["if p0.len < 40: p0.push(p1)"]),
        ("var p0: [Row], p1: Int", "Int", False, ["if p0.len > 2: return p0.pop().n", "p0.push(Row(p1, 1))", "return p0.len"]),
        ("var p0: [In]", None, False, ["p0.swap(0, 1)", "p0[0].k = p0[1].k + 1"]),
        ("p0: [Int], p1: Int", "Int", False, ["for x in p0:", "  if x == p1: return 1", "return 0"]),
        ("p0: [Row], p1: Int", "Int", False, ["for i in 0..p0.len:", "  if p0[i].id == p1: return i", "return -1"]),
        ("var p0: S, p1: Int", None, False, ["p0.oin = opin(p1 & 15)", "if var x = p0.oin: x.nx = mkin(3)"]),
        ("var p0: S", "Int", False, ["swap(&p0.oin, &p0.one.nx)", "if x = p0.oin: return x.k", "return 0"]),
        ("var p0: In", "Int", False, ["let x = takein(&p0.nx)", "if y = x: return y.ys[0]", "return 5"]),
        ("own p0: In, var p1: S", None, False, ["p1.ops.push(p0)", "p1.oin = nil"]),
        ("p0: Int, p1: Row", "Int", True, ["if p0 > p1.n: fail \"e\"", "return p1.id"]),
        ("var p0: [Int], p1: Int", "Int", True, ["p0[0] = p1", "if p1 > 6: fail \"e\"", "return p0[1]"]),
        ("own p0: In, p1: Int", "Int", False, ["p0.k += p1", "return p0.k"]),
        ("own p0: [Int]", "[Int]", False, ["p0.push(1)", "return p0"]),
        ("var p0: Str, p1: Int", "Int", False, ["if p0.len < 40: p0 += \"{p1 & 7}\"", "return p0.len"]),
        ("var p0: In?, p1: Int", "Int", False, ["if var x = p0:", "  x.k += p1 & 7", "  return x.k", "p0 = mkin(p1 & 7)", "return 0"]),
        ("own p0: In?", "In?", False, ["return p0"]),
        ("own p0: Row?, p1: Int", "Row?", False, ["return Row(p1, 1) if p1 > 6 else p0"]),
        ("p0: Row, p1: Int", "Row", False, ["var q = p0", "q.n += p1 & 7", "return q"]),
        ("p0: Row, p1: Row, p2: Int", "Row", False, ["return p0 if p2 > 3 else p1"]),
        ("p0: Row?", "Int", False, ["if x = p0: return x.n", "return -1"]),
        ("var p0: Op", "Int", False, ["var o: In? = nil", "swap(&o, &p0.a)", "if x = o: return x.k", "return -1"]),
        ("var p0: Op, p1: Int", None, False, ["p0.b = Row(p1 & 31, 1)", "p0.d = [p1 & 15] * 2", "p0.vs = [p0.v] * 2"]),
        ("p0: Ev, p1: Int", "Ev", False, ["return p0 if p1 > 4 else Num(p1 & 31)"]),
        ("p0: Row, p1: Int", "[Row]", False, ["return [p0] * (2 + (p1 & 1))"]),
        ("var p0: {Int: Int}, p1: Int", "Int", False, ["p0[p1 & 15] = p1", "return p0.len"]),
    ]

    def tiny(self):
        sig, ret, throws, body = self.r.choice(self.TINY)
        ps = []
        for x in sig.split(", "):
            x, _, dflt = x.partition(" = ")
            n, t = x.split(": ", 1)
            m, _, n = n.rpartition(" ")
            ps.append((n, t, m, dflt or None))
        f = Fn(self.p + f"h{len(self.fns)}", ps, ret, throws)
        out = [f"fn {f.name}({sig})" + (f" -> {ret}" if ret else "") + (" throws" if throws else "") + ":"]
        same = [g for g in self.fns if [p[1:3] for p in g.params] == [p[1:3] for p in ps] and not g.throws]
        if same and self.r.random() < .5:       # one expansion inside another
            out.append("  " + (f"let z = " if same[-1].ret else "") + same[-1].name + "(" + ", ".join(("&" if m == "var" else "") + n for n, _, m, _ in ps if m != "own") + ")")
            if any(m == "own" for _, _, m, _ in ps): out.pop()
        self.fns.append(f)
        return out + ["  " + x for x in body]

    def function(self):
        r, ps = self.r, []
        n = r.randint(1, 4)
        for i in range(n):
            t = r.choice(["Int", "Int", "S", "S", "In", "[Int]", "[Row]", "Row", "Str", "[In]"])
            m = r.choices(["", "var", "own"], [5, 4, 1])[0]
            if m == "own" and t in ("Int", "Row"): m = ""
            ps.append((f"p{i}", t, m, None))
        if r.random() < .3: ps.append(("dn", "Int", "", str(r.randint(0, 5))))
        if r.random() < .2: ps.append(("ds", "Str", "", '"dd"'))
        ret = r.choice(["Int", "Int", "Int", "[Int]", None])
        f = Fn(self.p + f"h{len(self.fns)}", ps, ret, ret is not None and r.random() < .25)
        self.vars = [(n, t, m != "") for n, t, m, _ in ps]
        self.idx, self.full, self.loop, self.cur = [], [], 0, f
        sig = ", ".join((m + " " if m else "") + f"{n}: {t}" + (f" = {d}" if d is not None else "") for n, t, m, d in ps)
        out = [f"fn {f.name}({sig})" + (f" -> {ret}" if ret else "") + (" throws" if f.throws else "") + ":"]
        out.append("  var acc = 1")
        # half are small enough to be expanded in place
        for _ in range(r.randint(1, 2) if r.random() < .55 else r.randint(3, 8)):
            out += self.around(1, 1 if r.random() < .5 else 2)
        if ret == "Int": out.append("  return " + r.choice(["acc", "acc", "(acc + (" + self.int(1) + ")) & 4095"]))
        elif ret: out.append("  return " + self.value(ret))
        self.fns.append(f)
        return out

    def case(self):
        out = []
        for _ in range(self.r.randint(3, 7)): out += self.tiny() if self.r.random() < .6 else self.function()
        self.vars = [("a", "S", True), ("b", "S", True), ("i", "Int", True), ("xs", "[Int]", True),
                     ("rs", "[Row]", True), ("ins", "[In]", True), ("q", "Int", True), ("st", "Str", True)]
        self.idx, self.full, self.loop, self.cur = ["i"], [], 0, None
        k = self.r.randint(0, 30)
        out += [f"fn {self.p}run():", "  var acc = 1", f"  var a = mk({k})", f"  var b = mk({k + 5})",
                f"  var i = {self.r.randint(0, 1)}", "  var q = 1", '  var st = "st"', "  var xs = [3, 1, 2, 0]",
                "  var rs = [Row(1, 2), Row(3, 4), Row(5, 6)]", "  var ins = [mkin(1), mkin(2)]"]
        for _ in range(self.r.randint(6, 14)): out += self.around(1, 3)
        out += ['  print("{acc} {i} {q} {st}")', "  print(ds(a))", "  print(ds(b))",
                "  print(dlist(xs) + drows(rs))", "  for x in ins: print(din(x))"]
        return out


def front(path):
    return subprocess.run([D / "front", path], env=ENV, capture_output=True, timeout=1800)

def repair(lines, tmp, prefix):
    """Replaces statements the checker rejects, one at a time. None when that doesn't work."""
    base = TYPES.count("\n")
    for _ in range(60):
        f = tmp / "case.vu"
        f.write_text(TYPES + "\n".join(lines) + f"\nfn main(): {prefix}run()\n")
        r = front(f)
        if r.returncode == 0: return lines
        m = re.search(rb"case\.vu:(\d+): error", r.stderr + r.stdout)
        if not m: return None
        at = int(m[1]) - base - 1
        if not 0 <= at < len(lines): return None
        t = lines[at]
        pad = t[:len(t) - len(t.lstrip())]
        if t.lstrip().startswith("fn ") or "acc = 1" in t: return None
        if t.rstrip().endswith(":"):
            if t.lstrip().startswith("el"): return None
            lines[at] = pad + "if acc > 5:"
        elif t.lstrip().startswith("return"): return None
        else: lines[at] = pad + "acc = (acc * 7) & 65535"
    return None

ARM = dev.ARM   # --arm64 sets it on another machine, where qemu runs the programs

def native(tree, out):
    e = dev.build(os.environ.get("EMIT") or dev.emitter(True), None, out, ARM, tree)
    return e

def run(binary, arg, emulate=False):
    try: r = subprocess.run(["qemu-aarch64", "-L", "/usr/aarch64-linux-gnu"] * emulate + [binary, str(arg)], capture_output=True, timeout=10)
    except subprocess.TimeoutExpired: return "timeout", b"", b""
    return r.returncode, r.stdout, r.stderr

def unordered(out):
    """The order of effects within a statement is nobody's promise: lines with ! are compared sorted, up to the next other line."""
    lines, bang = [], []
    for l in out.split(b"\n"):
        if l.startswith(b"!"): bang.append(l)
        else:
            lines += sorted(bang) + [l]
            bang = []
    return lines + sorted(bang)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--batches", type=int, default=5)
    ap.add_argument("--cases", type=int, default=30)
    ap.add_argument("--known", action="store_true")
    ap.add_argument("--effects", action="store_true", help="also what vuc itself computes twice or puts in two places: indexes that print, padded values that change the index (off until it doesn't)")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--keep", default="/tmp/vu-fuzz")
    ap.add_argument("--arm64", action="store_true")
    a = ap.parse_args()
    global ARM, TYPES, EFFECTS
    EFFECTS = a.effects
    if a.effects: TYPES = TYPES.replace("  let z = k & 1\n", "  let z = k & 1\n  print(\"!{k}\")\n")
    ARM = ARM or a.arm64
    keep = Path(a.keep)
    keep.mkdir(parents=True, exist_ok=True)
    total = bad = traps = 0
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        for batch in range(a.batches):
            cases = {}
            for c in range(a.cases):
                seed = (a.seed + batch) * 1000 + c
                g = Gen(random.Random(seed), f"c{c}", a.known)
                src = repair(g.case(), tmp, f"c{c}")
                if src: cases[c] = src
            refused = 0
            while True:
                body = "\n".join("\n".join(x) for x in cases.values())
                disp = "\n".join(f"  if n == {c}: c{c}run()" for c in cases)
                prog = tmp / "batch.vu"
                prog.write_text(f"{TYPES}{body}\nfn main():\n  let av = args()\n  let n = int(av[1]) else 0\n{disp}\n")
                tree = tmp / "tree"
                r = front(prog)
                if r.returncode: sys.exit("batch rejected: " + r.stderr.decode()[:500])
                tree.write_bytes(r.stdout)
                err = native(tree, tmp / "native")
                # the cases with something the backend refuses are left out, not the whole batch
                no = {int(c) for c in re.findall(r"^c(\d+)(?:run|h\d+):", err or "", re.M)} & set(cases)
                if not no: break
                refused += len(no)
                for c in no: del cases[c]
                if not cases: break
            if not cases: continue
            if err:
                print(f"batch {a.seed + batch}: not emitted: {err[:400]}")
                continue
            r = subprocess.run([ROOT / "compiler/vuc", "build", "--debug", prog, "-o", tmp / "ref"], env=ENV,
                               capture_output=True, timeout=1800)
            if r.returncode: sys.exit("reference build failed: " + (r.stdout + r.stderr).decode()[:500])
            for c, src in cases.items():
                x, y = run(tmp / "native", c, ARM and not dev.ARM), run(tmp / "ref", c)
                if a.effects: x, y = (x[0], unordered(x[1]), x[2]), (y[0], unordered(y[1]), y[2])
                total += 1
                if y[0] == 101 and x[0] in (-6, 134, 101):
                    traps += 1
                    if a.verbose: print(c, y[2][:150])
                elif x[:2] != y[:2]:
                    bad += 1
                    f = keep / f"s{(a.seed + batch) * 1000 + c}.vu"
                    f.write_text(TYPES + "\n".join(src) + f"\nfn main(): c{c}run()\n")
                    print(f"MISMATCH {f}: native {x[0]}, reference {y[0]} {y[2][:120]}")
            print(f"batch {a.seed + batch}: {len(cases)}/{a.cases} accepted; {total} run, {bad} differ, {traps} trapped in both" + f", {refused} refused" * (refused > 0), flush=True)
    sys.exit(bad > 0)

if __name__ == "__main__":
    main()
