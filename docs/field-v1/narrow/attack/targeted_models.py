# The targeted tests of lists read in runs under loops worth threads (tests/targeted/7028..7046) with
# Python models of the same programs: `targeted_models.py OUT` writes OUT/N_name.vu, each with the
# expected line its model computed. Most lists hold over 2^20 elements, where any [Int] kept narrow
# is first looked at (VU_NL_MIN); 7042 to 7045 are of small lists, looked at where a loop that reads
# them in sums of products starts; 7047 to 7053 are of an 8-byte list's elements multiplied by a narrow
# list's (vu_vf_dotn).
import sys, os
from operator import mul

M63 = (1 << 63) - 1
def lcg(x): return (x * 1103515245 + 12345) % 2147483648

class Panic(Exception): pass
def at(xs, i):
    if i < 0 or i >= len(xs): raise Panic("index %d out of bounds for a list of length %d" % (i, len(xs)))
    return xs[i]
def add(a, b):
    c = a + b
    if c > M63 or c < -M63 - 1: raise Panic("integer overflow")
    return c
# s + (or -) the sum of xs[p + i] * ys[q + i] for i in 0..n, as the loop computes it: each index
# checked in the order read, each partial sum within an Int
def dot(s, xs, p, ys, q, n, sign=1, order=0):
    fits = n <= 0 or (p >= 0 and p + n <= len(xs) and q >= 0 and q + n <= len(ys))
    if fits and abs(s) < (1 << 62):
        t = sum(map(mul, xs[p:p + n], ys[q:q + n])) if n > 0 else 0
        # (the values are of 4 bytes at most and n under 2^20: no partial sum can leave an Int)
        return s + sign * t
    for i in range(n):
        if order == 0: a = at(xs, p + i); b = at(ys, q + i)
        else: b = at(ys, q + i); a = at(xs, p + i)
        s = add(s, sign * a * b)
    return s
def fill(n, x, span, off, shift=65536):
    out = []
    for _ in range(n):
        x = lcg(x); out.append(x // shift % span - off)
    return out, x
def mix(total, out):
    for o in out: total = (total * 31 + abs(o)) % 1000000007
    return total

HEAD = '''fn v(s: Str) -> Int:
  return int(s) else 0

'''
T = []
def test(num, name, attack, src, model): T.append((num, name, attack, src, model))

# ---- one list: h rows of d weights, then rows of d inputs
LAYER = HEAD + '''fn main():
  let d = v("@D@")
  let h = v("@H@")
  let r = v("@R@")
  let span = v("@K@")
  var a: [Int] = []
  var x = v("7")
  for k in 0..d * h + d * @ROWS@:
    x = (x * 1103515245 + 12345) % 2147483648
    a.push(x / 65536 % span - @K2@)
@PRE@  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = v("@S0@")
      for i in 0..d: @STEP@
      out[j] = sum
    for j in 0..h: total = (total * 31 + abs(out[j])) % 1000000007
  print("{total}")
'''
STEP = "sum += a[j * d + i] * a[d * h + row * d + i]"
def layer(d, h, r, k, k2, rows=None, s0=0, pre="", step=STEP, prem=None, sign=1, order=0):
    rows = r if rows is None else rows
    src = (LAYER.replace("@D@", str(d)).replace("@H@", str(h)).replace("@R@", str(r)).replace("@ROWS@", str(rows))
           .replace("@K@", str(k)).replace("@K2@", str(k2)).replace("@S0@", str(s0)).replace("@PRE@", pre).replace("@STEP@", step))
    def run():
        a, _ = fill(d * h + d * rows, 7, k, k2)
        if prem: prem(a)
        out = [0] * h; total = 0
        for row in range(r):
            for j in range(h):
                if order == 0: out[j] = dot(s0, a, j * d, a, d * h + row * d, d, sign)
                else: out[j] = dot(s0, a, d * h + row * d, a, j * d, d, sign)
            total = mix(total, out)
        return str(total)
    return src, run

s, m = layer(48, 22000, 3, 256, 128)
test(7028, "narrow_runs_bytes", "a layer of dot products over one list of a million byte values, read in runs by a loop whose passes go to threads: the list is kept at a byte an element, and the sums are the runtime's kernel's, 16 elements a step", s, m)
s, m = layer(37, 28400, 3, 65536, 32768)
test(7029, "narrow_runs_two_bytes", "the same over values that need two bytes, runs of 37: four of the kernel's 8-wide steps and five elements after them", s, m)
def wide(a): a.append(1 << 40)
s, m = layer(48, 22000, 3, 256, 128, pre='  a.push(v("1099511627776"))\n', prem=wide)
test(7030, "narrow_runs_one_wide_value", "one value of 2^40 after the data: the list is at 8 bytes an element, and the loop's copy for that width runs, as before lists read so were kept narrow", s, m)
s, m = layer(48, 22000, 4, 256, 128, rows=3)
test(7031, "narrow_runs_past_end", "a row more than the data holds: the test before each sum fails in that row, and the checked copy stops at the first index past the end", s, m)
s, m = layer(48, 22000, 3, 256, 128, s0=M63)
test(7032, "narrow_runs_sum_overflows", "a sum that starts at the largest Int: the loop's test can't show it stays in an Int, so the checked copy adds and stops", s, m)
s, m = layer(33, 32000, 3, 256, 128, step="sum -= a[d * h + row * d + i] * a[j * d + i]", sign=-1, order=1)
test(7033, "narrow_runs_minus_swapped", "-= with the two runs in the other order, runs of 33: two 16-wide steps and one element", s, m)
s, m = layer(16, 66000, 3, 256, 128, step="sum += a[i + j * d] * a[i + (d * h + row * d)]")
test(7034, "narrow_runs_counter_first", "the counter written first in each index, runs of 16: one step of the kernel and nothing after", s, m)

# ---- a run long enough for the kernel's blocks, every product the largest a byte gives
LONG = HEAD + '''fn main():
  let d = v("600017")
  var a: [Int] = []
  var x = v("7")
  for k in 0..2 * d:
    x = (x * 1103515245 + 12345) % 2147483648
    a.push(x / 2147483648 - 128)
  var out = [0] * 2
  for j in 0..2:
    var sum = 0
    for i in 0..d: sum += a[i] * a[d + i]
    out[j] = sum + j
  print("{out[0]} {out[1]}")
'''
test(7035, "narrow_runs_long", "runs of 600,017 bytes of -128: past the kernel's blocks of 2^18 elements twice, each lane's partial sums kept within 32 bits", LONG, lambda: "%d %d" % (600017 * 16384, 600017 * 16384 + 1))

# ---- the list changed between two loops that read it
TWICE = HEAD + '''fn main():
  let d = v("24")
  let h = v("44000")
  var a: [Int] = []
  let span = v("200")
  var x = v("7")
  for k in 0..d * h + d:
    x = (x * 1103515245 + 12345) % 2147483648
    a.push(x / 65536 % span - 100)
  var out = [0] * h
  var total = 0
  for j in 0..h:
    var sum = 0
    for i in 0..d: sum += a[j * d + i] * a[d * h + i]
    out[j] = sum
  for j in 0..h: total = (total * 31 + abs(out[j])) % 1000000007
  a[3] = v("70000")
  a.push(total * 65537)
  for j in 0..h:
    var sum = 0
    for i in 0..d: sum += a[j * d + i] * a[d * h + i]
    out[j] = sum
  for j in 0..h: total = (total * 31 + abs(out[j])) % 1000000007
  print("{total} {a[a.len - 1]}")
'''
def twice():
    d, h = 24, 44000
    a, _ = fill(d * h + d, 7, 200, 100)
    out = [0] * h; total = 0
    for _ in range(2):
        for j in range(h): out[j] = dot(0, a, j * d, a, d * h, d)
        total = mix(total, out)
        if _ == 0:
            a[3] = 70000
            a.append(total * 65537)
    return "%d %d" % (total, a[-1])
test(7036, "narrow_runs_widened_between", "two loops read the list in runs, and between them a store and a push widen it from 1 byte an element to 4 and then 8: each loop takes the copy for the width it finds", TWICE, twice)

# ---- two lists read in runs, of different widths, and two read once a pass
MANY = HEAD + '''fn main():
  let d = v("20")
  let h = v("53000")
  let r = v("2")
  var w: [Int] = []
  var xs: [Int] = []
  var b: [Int] = []
  var c: [Int] = []
  let span = v("256")
  var x = v("11")
  for k in 0..d * h:
    x = (x * 1103515245 + 12345) % 2147483648
    w.push(x / 65536 % span - 128)
    xs.push(x / 256 % (span * 234) - 30000)
  for k in 0..h:
    x = (x * 1103515245 + 12345) % 2147483648
    b.push(x % span * 3 - 7)
    c.push(x % span * 70000 - 5)
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = b[j] - c[j] + row
      for i in 0..d: sum += w[j * d + i] * xs[(h - 1 - j) * d + i]
      for i in 0..d: sum += xs[j * d + i] * xs[j * d + i]
      out[j] = sum
    for j in 0..h: total = (total * 31 + abs(out[j])) % 1000000007
  print("{total}")
'''
def many():
    d, h, r = 20, 53000, 2
    w = []; xs = []; b = []; c = []; x = 11
    for _ in range(d * h):
        x = lcg(x); w.append(x // 65536 % 256 - 128); xs.append(x // 256 % 59904 - 30000)
    for k in range(h):
        x = lcg(x); b.append(x % 256 * 3 - 7); c.append(x % 256 * 70000 - 5)
    out = [0] * h; total = 0
    for row in range(r):
        for j in range(h):
            s = b[j] - c[j] + row
            s = dot(s, w, j * d, xs, (h - 1 - j) * d, d)
            out[j] = dot(s, xs, j * d, xs, j * d, d)
        total = mix(total, out)
    return str(total)
test(7037, "narrow_runs_four_lists", "two lists read in runs, of 1 and 2 bytes an element, and two read once a pass: the first is brought to 2 bytes before the loop, which is copied for the one width of both, the others stay at 8 bytes an element, and its passes still go to threads", MANY, many)

# ---- lists whose values the compiler can bound: kept at a fixed width, whatever their size
FIXED = HEAD + '''fn main():
  let d = v("40")
  let h = v("5")
  let r = v("4")
  var w = [0] * (d * h)
  var xs = [0] * (d * r)
  var x = v("5")
  for k in 0..d * h:
    x = (x * 1103515245 + 12345) % 2147483648
    w[k] = x / 65536 % 100
  for k in 0..d * r:
    x = (x * 1103515245 + 12345) % 2147483648
    xs[k] = x / 65536 % 30000
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = 0
      for i in 0..d: sum += w[j * d + i] * xs[row * d + i]
      out[j] = sum
    for j in 0..h: total = (total * 31 + out[j]) % 1000000007
  print("{total}")
'''
def fixed():
    d, h, r = 40, 5, 4
    w = [0] * (d * h); xs = [0] * (d * r); x = 5
    for k in range(d * h):
        x = lcg(x); w[k] = x // 65536 % 100
    for k in range(d * r):
        x = lcg(x); xs[k] = x // 65536 % 30000
    out = [0] * h; total = 0
    for row in range(r):
        for j in range(h): out[j] = dot(0, w, j * d, xs, row * d, d)
        for j in range(h): total = (total * 31 + out[j]) % 1000000007
    return str(total)
test(7038, "narrow_runs_fixed_widths", "two small lists whose values are shown to fit 1 and 2 bytes, kept at those widths from the start: the sum of their products by the kernel, one operand a byte and the other two", FIXED, fixed)

# ---- enough work for the chunks to go to the pool
s, m = layer(64, 16500, 10, 256, 128)
test(7039, "narrow_runs_on_threads", "16,500 dot products of 64 bytes a row, ten rows: the chunks go to the pool, each reading the list at the one width the loop's copy is for", s, m)

# ---- the list changed in the loop around: left at 8 bytes an element
AROUND = LAYER.replace("  for row in 0..r:\n", "  for row in 0..r:\n    a[row] = row - 2\n")
def around():
    d, h, r = 48, 22000, 3
    a, _ = fill(d * h + d * r, 7, 256, 128)
    out = [0] * h; total = 0
    for row in range(r):
        a[row] = row - 2
        for j in range(h): out[j] = dot(0, a, j * d, a, d * h + row * d, d)
        total = mix(total, out)
    return str(total)
src = (AROUND.replace("@D@", "48").replace("@H@", "22000").replace("@R@", "3").replace("@ROWS@", "3").replace("@K@", "256").replace("@K2@", "128")
       .replace("@S0@", "0").replace("@PRE@", "").replace("@STEP@", STEP))
test(7040, "narrow_runs_changed_around", "the loop around the one whose passes go to threads stores into the list: it isn't kept narrow under that loop, and nothing about the loops changes", src, around)

# ---- three lists read in runs
THREE = HEAD + '''fn main():
  let d = v("21")
  let h = v("50000")
  let r = v("2")
  let span = v("256")
  var w: [Int] = []
  var xs: [Int] = []
  var ys: [Int] = []
  var x = v("13")
  for k in 0..d * h:
    x = (x * 1103515245 + 12345) % 2147483648
    w.push(x / 65536 % span - 128)
    xs.push(x / 256 % span - 100)
    ys.push(x / 4096 % (span * 100) - 9000)
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = row
      for i in 0..d: sum += w[j * d + i] * xs[(h - 1 - j) * d + i]
      for i in 0..d: sum += w[j * d + i] * xs[j * d + i]
      for i in 0..d: sum -= w[j * d + i] * ys[j * d + i]
      out[j] = sum
    for j in 0..h: total = (total * 31 + abs(out[j])) % 1000000007
  print("{total}")
'''
def three():
    d, h, r = 21, 50000, 2
    w = []; xs = []; ys = []; x = 13
    for _ in range(d * h):
        x = lcg(x); w.append(x // 65536 % 256 - 128); xs.append(x // 256 % 256 - 100); ys.append(x // 4096 % 25600 - 9000)
    out = [0] * h; total = 0
    for row in range(r):
        for j in range(h):
            s = dot(row, w, j * d, xs, (h - 1 - j) * d, d)
            s = dot(s, w, j * d, xs, j * d, d)
            out[j] = dot(s, w, j * d, ys, j * d, d, -1)
        total = mix(total, out)
    return str(total)
test(7041, "narrow_runs_three_lists", "three lists read in runs by one loop, of 1, 1 and 2 bytes an element: brought to 2 bytes each before the loop, which has three copies for all of them (1, 2 or 8 bytes), not four for each", THREE, three)

# ---- lists looked at where the loop starts, not as they are filled (width 5 in the runtime)
s, m = layer(48, 64, 40, 256, 128)
test(7042, "narrow_runs_small_list", "5,000 byte values, the weights read again for each of 40 rows: a list read in sums of products is looked at where the loop starts, whatever its size, and the kernel runs over it at a byte an element", s, m)

ONCE = HEAD + """fn main():
  let d = v("48")
  let h = v("3000")
  let span = v("256")
  var a: [Int] = []
  var b: [Int] = []
  var x = v("7")
  for k in 0..d * h:
    x = (x * 1103515245 + 12345) % 2147483648
    a.push(x / 65536 % span - 128)
    b.push(x / 256 % span - 128)
  var out = [0] * h
  for j in 0..h:
    var sum = 0
    for i in 0..d: sum += a[j * d + i] * b[j * d + i]
    out[j] = sum
  var total = 0
  for j in 0..h: total = (total * 31 + abs(out[j])) % 1000000007
  print("{total}")
"""
def once():
    d, h = 48, 3000
    a = []; b = []; x = 7
    for _ in range(d * h):
        x = lcg(x); a.append(x // 65536 % 256 - 128); b.append(x // 256 % 256 - 128)
    return str(mix(0, [dot(0, a, j * d, b, j * d, d) for j in range(h)]))
test(7043, "narrow_runs_read_once", "two lists of bytes whose every element the loop reads once: looking at them and narrowing them would cost more than one reading gains, so they stay at 8 bytes an element and the loop's copy for that width runs", ONCE, once)

EACH = HEAD + """fn solve(seed: Int, d: Int, h: Int, r: Int, span: Int, off: Int, extra: Int) -> Int:
  var a: [Int] = []
  var x = seed
  for k in 0..d * h + d * r:
    x = (x * 1103515245 + 12345) % 2147483648
    a.push(x / 65536 % span - off)
  if extra != 0: a[d * h / 2] = extra
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = 0
      for i in 0..d: sum += a[j * d + i] * a[d * h + row * d + i]
      out[j] = sum
    for j in 0..h: total = (total * 31 + abs(out[j])) % 1000000007
  return total

fn main():
  let d = v("19")
  let h = v("30")
  let r = v("7")
  var line = ""
@CALLS@  print(line)
"""
CASES = [(256, 128, 0), (30000, 15000, 0), (256, 128, 128), (256, 128, -129), (1, 0, -128), (1, 0, 127), (30000, 15000, 32768),
         (30000, 15000, -32769), (256, 128, 2147483647), (256, 128, -2147483648), (256, 128, 2147483648), (256, 128, 1 << 40), (256, 128, -(1 << 40))]
def each():
    d, h, r = 19, 30, 7
    res = []
    for n, (span, off, extra) in enumerate(CASES):
        a, _ = fill(d * h + d * r, 7 + n, span, off)
        if extra: a[d * h // 2] = extra
        out = [0] * h; total = 0
        for row in range(r):
            for j in range(h): out[j] = dot(0, a, j * d, a, d * h + row * d, d)
            total = mix(total, out)
        res.append(str(total))
    return " ".join(res)
calls = "".join('  line = line + "{solve(%d, d, h, r, v("%d"), v("%d"), v("%d"))}"%s\n' % (7 + n, sp, of, ex, ' + " "' if n + 1 < len(CASES) else "") for n, (sp, of, ex) in enumerate(CASES))
test(7044, "narrow_runs_each_width", "thirteen small lists, each made and read by one call: bytes, 2-byte values, and one value at each edge of 1, 2, 4 and 8 bytes set among bytes (128 and -129 need 2 bytes; 32768, -32769 and wider keep the list at 8, since the loop has no copy for 4)", EACH.replace("@CALLS@", calls), each)

EMPTY = HEAD + """fn main():
  let d = v("24")
  let h = v("50")
  let r = v("5")
  let d0 = v("0")
  let span = v("256")
  var a: [Int] = []
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = row
      for i in 0..d0: sum += a[j * d0 + i] * a[d0 * h + row * d0 + i]
      out[j] = sum
    for j in 0..h: total = (total * 31 + abs(out[j])) % 1000000007
  var x = v("7")
  for k in 0..d * h + d * r:
    x = (x * 1103515245 + 12345) % 2147483648
    a.push(x / 65536 % span - 128)
  for row in 0..r:
    for j in 0..h:
      var sum = row
      for i in 0..d: sum += a[j * d + i] * a[d * h + row * d + i]
      out[j] = sum
    for j in 0..h: total = (total * 31 + abs(out[j])) % 1000000007
  print("{total}")
"""
def empty():
    d, h, r = 24, 50, 5
    total = 0
    for row in range(r): total = mix(total, [row] * h)
    a, _ = fill(d * h + d * r, 7, 256, 128)
    out = [0] * h
    for row in range(r):
        for j in range(h): out[j] = dot(row, a, j * d, a, d * h + row * d, d)
        total = mix(total, out)
    return str(total)
test(7045, "narrow_runs_empty_then_filled", "the loop starts once while its list is empty, with runs of no elements, and again after the list is filled: an empty list isn't looked at, and is when the loop next starts", EMPTY, empty)

PLAIN = HEAD + """fn main():
  let d = v("48")
  let h = v("22000")
  let r = v("3")
  let span = v("256")
  var a: [Int] = []
  var x = v("7")
  for k in 0..d * h + d * r:
    x = (x * 1103515245 + 12345) % 2147483648
    a.push(x / 65536 % span - 128)
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = 0
      for i in 0..d: sum += a[j * d + i] - 3 * a[d * h + row * d + i]
      out[j] = sum
    for j in 0..h: total = (total * 31 + abs(out[j])) % 1000000007
  print("{total}")
"""
def plain():
    d, h, r = 48, 22000, 3
    a, _ = fill(d * h + d * r, 7, 256, 128)
    total = 0
    for row in range(r):
        t = 3 * sum(a[d * h + row * d:d * h + row * d + d])
        total = mix(total, [sum(a[j * d:j * d + d]) - t for j in range(h)])
    return str(total)
test(7046, "narrow_runs_plain_sums_big", "a million bytes read in runs for plain sums, not products: looked at where the loop starts because the list has 2^20 elements, and read at a byte each by the loop's copy for that width", PLAIN, plain)

# ---- two layers: sums of products of the list with itself, then of those sums (an 8-byte list)
# with the list's elements (kept at 1 or 2 bytes): the runtime's vu_vf_dotn
TWO = HEAD + """fn main():
  let d = v("@D@")
  let h = v("@H@")
  let c = v("@C@")
  let rows = v("@ROWS@")
  let span = v("@K@")
  var a: [Int] = []
  var x = v("7")
  for k in 0..@LEN@:
    x = (x * 1103515245 + 12345) % 2147483648
    a.push(x / 65536 % span - @K2@)
  let layer = @LAYER@
  let input = @INPUT@
  var hidden = [0] * h
  var total = 0
  for row in 0..rows:
    for j in 0..h:
      var sum = 0
      for i in 0..d: sum += a[j * d + i] * a[input + row * d + i]
      hidden[j] = @HID@
    for j in 0..c:
      var sum = @S0@
      for i in 0..h: sum @OP@ @PROD@
      total = (total * 31 + abs(sum) % 1000003) % 1000000007
  print("{total}")
"""
def prod(x, y):
    p = x * y
    if p > M63 or p < -M63 - 1: raise Panic("integer overflow")
    return p
def two(num, name, attack, d, h, c, rows, k, k2, hid_src, hid, sign=1, order=0, s0=0, layout=0, short=0):
    n = d * h + h * c + d * rows - short
    layer = d * h if layout == 0 else d * h + d * rows
    inp = d * h + h * c if layout == 0 else d * h
    src = TWO
    for key, val in (("D", d), ("H", h), ("C", c), ("ROWS", rows), ("K2", k2), ("K", k),
                     ("LEN", "d * h + h * c + d * rows" + (" - %d" % short if short else "")),
                     ("LAYER", "d * h" if layout == 0 else "d * h + d * rows"), ("INPUT", "d * h + h * c" if layout == 0 else "d * h"),
                     ("HID", hid_src), ("S0", "0" if s0 == 0 else 'v("%d")' % s0), ("OP", "+=" if sign > 0 else "-="),
                     ("PROD", "hidden[i] * a[layer + j * h + i]" if order == 0 else "a[layer + j * h + i] * hidden[i]")):
        src = src.replace("@" + key + "@", str(val))
    def model():
        a, _ = fill(n, 7, k, k2)
        hidden = [0] * h
        total = 0
        for row in range(rows):
            for j in range(h): hidden[j] = hid(dot(0, a, j * d, a, inp + row * d, d))
            for j in range(c):
                s = s0
                for i in range(h):
                    if order == 0: x = at(hidden, i); y = at(a, layer + j * h + i)
                    else: y = at(a, layer + j * h + i); x = at(hidden, i)
                    s = add(s, sign * prod(x, y))
                total = (total * 31 + abs(s) % 1000003) % 1000000007
        return str(total)
    test(num, name, attack, src, model)

two(7047, "narrow_wide_second_layer", "two layers over one list of bytes: the second multiplies the first's sums, an 8-byte list, by the list's elements, kept at a byte each: read 8 at a step by the runtime (vu_vf_dotn), each at its size",
    48, 64, 8, 300, 256, 128, "min(127, max(0, sum / 32))", lambda s: min(127, max(0, s // 32 if s >= 0 else 0)))
two(7048, "narrow_wide_two_bytes_reversed", "the narrow list at 2 bytes an element, first in the product, runs of 21 (two steps of 8 and 5 left), taken from a sum that doesn't start at 0, the other list's values of both signs up to millions",
    13, 21, 5, 400, 60000, 30000, "abs(sum) / 4096 - 5000", lambda s: abs(s) // 4096 - 5000, sign=-1, order=1, s0=5)
two(7049, "narrow_wide_past_32_bits", "the 8-byte list's values pass 32 bits: the copy that defers its checks finds that from the bound it kept and the loop runs again with them, to the same sums",
    48, 21, 6, 200, 256, 128, "sum * 100000", lambda s: s * 100000)
two(7050, "narrow_wide_overflows", "the 8-byte list's values are near 2^59 and the sums of their products with bytes leave an Int: the panic of the loop as written",
    48, 21, 6, 200, 256, 128, "sum * 1099511627776", lambda s: s * 1099511627776)
two(7051, "narrow_wide_past_end", "the second layer's last run passes the end of the narrow list: the panic of the read as written, at the first index out of range",
    16, 24, 7, 50, 256, 128, "min(127, max(0, sum / 32))", lambda s: min(127, max(0, s // 32 if s >= 0 else 0)), layout=1, short=5)
two(7052, "narrow_wide_short_runs", "runs of 7 and of 8: under 8 elements nothing is read 8 at a step, and exactly 8 is one step with none left",
    7, 8, 9, 3000, 60000, 30000, "abs(sum) / 65536 - 300", lambda s: abs(s) // 65536 - 300, order=1)
two(7053, "narrow_wide_run_of_7", "runs of 7 in the second layer, all read one at a time",
    9, 7, 11, 3000, 256, 128, "sum", lambda s: s)

if __name__ == "__main__":
    o = sys.argv[1]
    os.makedirs(o, exist_ok=True)
    for num, name, attack, src, model in T:
        try: exp = "output " + model()
        except Panic as p: exp = "panic " + str(p)
        open(os.path.join(o, "%d_%s.vu" % (num, name)), "w").write("# attack: %s\n# expect: %s\n%s" % (attack, exp, src))
        print(num, name, exp)
