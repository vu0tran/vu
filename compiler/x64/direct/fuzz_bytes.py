#!/usr/bin/env python3
"""fuzz_bytes.py [PROGRAMS] [SEED]: random programs that do everything a [Byte] can be asked, on lists in variables,
fields, lists and maps, handed to functions and moved, through this backend and through stock vuc: the output must match."""
import random, sys
import dev, fuzz_search

FNS = """type R:
  k: Int
  b: [Byte]
  bs: [[Byte]]
  o: [Byte]? = nil
type E:
  Nothing
  Has(b: [Byte], n: Int)

fn show(b: [Byte]) -> Str:
  var h = 7
  for x in b: h = (h * 31 + int(x)) % 1000003
  let head = b[0..min(6, b.len)]
  var o = "{b.len}/{h}:"
  for i, x in head: o += "{int(x) + i}."
  return o
fn made(n: Int, k: Int) -> [Byte]:
  var b: [Byte] = []
  for i in 0..n: b.push(byte((i * k + n) & 255))
  return b
fn at(b: [Byte], i: Int) -> Int:
  if b.len == 0: return -1
  return int(b[((i % b.len) + b.len) % b.len])
fn grow(var b: [Byte], n: Int):
  for i in 0..n: b.push(byte((n * 3 + i) & 255))
fn back(own b: [Byte], n: Int) -> [Byte]:
  b.push(byte(n & 255))
  return b
fn maybe(k: Int) -> [Byte]?:
  if k % 3 == 0: return nil
  return made(k % 40, k)
fn risky(k: Int) -> [Byte] throws:
  if k % 4 == 0: fail "no {k}"
  return made(k % 30, 5)
fn ev(k: Int) -> E: return Nothing if k % 3 == 0 else Has(made(k % 25, k), k)
fn rec(k: Int) -> R: return R(k, made(k % 50, 3), [made(k % 9, 2), made(k % 17, k)], maybe(k))
fn alike(a, b: [Byte]) -> Int: return 1 if a == b else 0
"""

def program(r):
    out, n = [], [0]
    places = ["a", "b", "c.b", "c.bs[0]", "c.bs[1]", 'm["x"]', "d[1]"]
    def new(): n[0] += 1; return f"v{n[0]}"
    def num(): return r.choice(["k", "t & 1023", str(r.randrange(0, 70)), str(r.randrange(0, 9)), "k * 3 + 1"])
    def byte(): return r.choice([f"byte(({num()}) & 255)", f"byte({r.randrange(256)})", "'q'", f"byte(at({r.choice(places)}, {num()}) & 255)"])
    def stmt(d, deep):
        s, p, q = "  " * d, r.choice(places), r.choice(places)
        o = r.randrange(38 if deep < 2 else 34)
        add = lambda x: out.append(s + x)
        note = lambda x: add(f"t = (t * 31 + {x}) % 1000003")
        if o == 0: add(f"{p}.push({byte()})")
        elif o == 1: add(f"if {p}.len > 0: {p}[at({p}, {num()}) % {p}.len] = {byte()}")
        elif o == 2: note(f"at({p}, {num()})")
        elif o == 3: add(f"if {p}.len > 1: {p}.swap(0, {p}.len - 1)")
        elif o == 4:
            v = new(); add(f"if {p}.len > 0:"); add(f"  let {v} = {p}.pop()"); add(f"  t += int({v})")
        elif o == 5: add(f"{p}.write({r.choice(['made(' + num() + ' & 127, 7)', chr(34) + 'text{k}' + chr(34), 'copy(' + q + ')'])})")
        elif o == 6: add(f"{p}.{r.choice(['write_le', 'write_be'])}({num()} * {r.choice(['1', '99991', '-7'])}, {r.randrange(1, 9)})")
        elif o == 7:
            w = r.randrange(1, 9); add(f"if {p}.len >= {w}: t = (t ^ {p}.{r.choice(['read_le', 'read_be'])}({p}.len - {w}, {w})) & 1048575")
        elif o == 8:
            v = new(); add(f"var {v} = {p}[{p}.len / 3..{p}.len / 2]"); add(f"{v}.push({byte()})"); add(f"print(show({v}))")
        elif o == 9:
            v = new(); add(f"if {p}.len > 1:"); add(f"  let {v} = {p}[{p}.len / 2..{p}.len]"); add(f"  t = (t * 31 + at({v}, {num()}) + {v}.len) % 1000003")
        elif o == 10: add(f"{p}.sort({r.choice(['', 'reverse: true', 'key: fn(x) => int(x) % 7', 'key: fn(x) => -int(x)'])})")
        elif o == 11: note(f"(1 if {byte()} in {p} else 0)")
        elif o == 12 and p != q: note(f"alike({p}, {q})")
        elif o == 13: add(f"{p} = [{byte()}] * ({num()} & 63)")
        elif o == 14: add(f"{p} = made({num()} & 255, {num()})")
        elif o == 15: add(f"{p} = [{', '.join(byte() for _ in range(r.randrange(1, 12)))}]")
        elif o == 16: add(f"{p}.truncate({p}.len / {r.randrange(1, 4)})")
        elif o == 17: add(f"{p}.reserve({num()})")
        elif o == 18: add(f"if {p}.len > 0: t += int({r.choice(['min', 'max'])}({p}))")
        elif o == 19: v = new(); add(f"let {v} = sorted({p})"); note(f"at({v}, {num()})")
        elif o == 20: add(f"grow(&{p}, {num()} & 63)")
        elif o == 21: add(f"{p} = copy({q})" if p != q else "t += 1")
        elif o == 22: v = new(); add(f"let {v} = {r.choice(['str(' + p + ')', p + '.take_str()'])}"); add(f'print("{{{v}.len}} {{{v}.hex()}}"[0..min(40, {v}.len * 2)])')
        elif o == 23: note(f"to_json({p}).len")
        elif o == 24: add(f"if {p}.len > 8: {p}.copy_within({r.randrange(5)}, {r.randrange(5)}, {r.randrange(5)})")
        elif o == 25: v = new(); add(f"if {v} = maybe({num()}): t += {v}.len + at({v}, 2)")
        elif o == 26: v = new(); add(f"let {v} = risky({num()}) else [byte(3)]"); note(f"at({v}, k)")
        elif o == 27: v = new(); add(f"match ev({num()}):"); add("  Nothing: t += 1"); add(f"  Has({v}, w): t += at({v}, w)")
        elif o == 28: add(f"c = rec({num()} & 255)")
        elif o == 29: v = new(); add(f"var {v} = copy(c)"); add(f"{v}.b.push({byte()})"); add(f"print(show({v}.b))")
        elif o == 30: v = new(); add(f"let {v} = copy({p})"); add(f"{q} = back({v}, {num()})")
        elif o == 31: v = new(); add(f"for {v} in {p}: t = (t * 3 + int({v})) % 1000003")
        elif o == 32: add(f"if {p}.len > 0 and {p}[0] < {r.randrange(1, 250)}: {p}[0] += {r.randrange(1, 6)}")
        elif o == 33: add(f"print(show({p}))")
        elif o == 34:
            v = new(); add(f"for {v} in 0..{r.randrange(1, 6)}:"); [stmt(d + 1, deep + 1) for _ in range(r.randrange(1, 4))]
        elif o == 35:
            add(f"if {p}.len > {r.randrange(30)}:"); [stmt(d + 1, deep + 1) for _ in range(r.randrange(1, 4))]
        elif o == 36:
            v = new(); add(f"for {v} in 0..{p}.len: t = (t + int({p}[{v}]) * {v}) % 1000003")
        else:
            v = new(); add(f"for {v} in {p}:"); add(f"  if {v} > {r.randrange(256)}: break"); add(f"  t += 1")
    out += ["fn main():", "  var t = 1", "  for k in 0..12:", "    var a = made(k * 5, 11)", "    var b = [byte(k)] * k", "    var c = rec(k + 1)",
            "    var d = [made(3, k), made(k * 9, 2)]", '    var m = {"x": made(k, 4), "y": made(2, 2)}']
    for _ in range(r.randrange(12, 30)): stmt(2, 0)
    for p in places + ['m["y"]', "d[0]"]: out.append(f"    print(show({p}))")
    out += ["    if o = c.o: print(show(o))", '    print("{t}")']
    return FNS + "\n".join(out) + "\n"

if __name__ == "__main__":
    fuzz_search.program = program
    fuzz_search.main()
