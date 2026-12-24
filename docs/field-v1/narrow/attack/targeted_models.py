# The targeted tests of lists read in runs under loops worth threads (tests/targeted/7028..7041) with
# Python models of the same programs: `targeted_models.py OUT` writes OUT/N_name.vu, each with the
# expected line its model computed.
import sys, os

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

HEAD = '''fn v(s: Str) -> Int:
  return int(s) else 0

'''
T = []
def test(num, name, attack, src, model): T.append((num, name, attack, src, model))

# ---- one list: h rows of d weights, then r rows of d inputs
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
def layer(d, h, r, k, k2, rows=None, s0=0, pre="", step=STEP, prem=None, sign=1, swap=False):
    rows = r if rows is None else rows
    src = (LAYER.replace("@D@", str(d)).replace("@H@", str(h)).replace("@R@", str(r)).replace("@ROWS@", str(rows))
           .replace("@K@", str(k)).replace("@K2@", str(k2)).replace("@S0@", str(s0)).replace("@PRE@", pre).replace("@STEP@", step))
    def run():
        a = []; x = 7
        for _ in range(d * h + d * rows):
            x = lcg(x); a.append(x // 65536 % k - k2)
        if prem: prem(a)
        out = [0] * h; total = 0
        for row in range(r):
            for j in range(h):
                s = s0
                for i in range(d):
                    p = at(a, j * d + i) * at(a, d * h + row * d + i)
                    s = add(s, sign * p)
                out[j] = s
            for j in range(h): total = (total * 31 + abs(out[j])) % 1000000007
        return str(total)
    return src, run

s, m = layer(48, 6, 5, 256, 128)
test(7028, "narrow_runs_bytes", "a layer of dot products over one list of byte values, read in runs by a loop whose passes go to threads: the list is kept at a byte an element, and the sums are the runtime's kernel's, 16 elements a step", s, m)
s, m = layer(37, 5, 4, 65536, 32768)
test(7029, "narrow_runs_two_bytes", "the same over values that need two bytes, runs of 37: four of the kernel's 8-wide steps and five elements after them", s, m)
def wide(a): a.append(1 << 40)
s, m = layer(48, 6, 5, 256, 128, pre='  a.push(v("1099511627776"))\n', prem=wide)
test(7030, "narrow_runs_one_wide_value", "one value of 2^40 after the data: the list is at 8 bytes an element, and the loop's copy for that width runs, as before lists read so were kept narrow", s, m)
s, m = layer(48, 6, 6, 256, 128, rows=5)
test(7031, "narrow_runs_past_end", "a row more than the data holds: the test before the loop fails, the checked copy stops at the first index past the end", s, m)
s, m = layer(48, 6, 5, 256, 128, s0=M63)
test(7032, "narrow_runs_sum_overflows", "a sum that starts at the largest Int: the loop's test can't show it stays in an Int, so the checked copy adds and stops", s, m)
s, m = layer(33, 4, 3, 256, 128, step="sum -= a[d * h + row * d + i] * a[j * d + i]", sign=-1)
test(7033, "narrow_runs_minus_swapped", "-= with the two runs in the other order, runs of 33: two 16-wide steps and one element", s, m)
s, m = layer(16, 4, 3, 256, 128, step="sum += a[i + j * d] * a[i + (d * h + row * d)]")
test(7034, "narrow_runs_counter_first", "the counter written first in each index, runs of 16: one step of the kernel and nothing after", s, m)

# ---- a run long enough for the kernel's blocks, every product the largest a byte gives
LONG = HEAD + '''fn main():
  let d = v("300017")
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
test(7035, "narrow_runs_long", "runs of 300,017 bytes of -128: past the kernel's blocks of 2^18 elements, each lane's partial sums kept within 32 bits", LONG, lambda: "%d %d" % (300017 * 16384, 300017 * 16384 + 1))

# ---- the list changed between two loops that read it
TWICE = HEAD + '''fn main():
  let d = v("24")
  let h = v("5")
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
    d, h = 24, 5
    a = []; x = 7
    for _ in range(d * h + d):
        x = lcg(x); a.append(x // 65536 % 200 - 100)
    out = [0] * h; total = 0
    def pas():
        nonlocal total
        for j in range(h):
            s = 0
            for i in range(d): s = add(s, at(a, j * d + i) * at(a, d * h + i))
            out[j] = s
        for j in range(h): total = (total * 31 + abs(out[j])) % 1000000007
    pas()
    a[3] = 70000
    a.append(total * 65537)
    pas()
    return "%d %d" % (total, a[-1])
test(7036, "narrow_runs_widened_between", "two loops read the list in runs, and between them a store and a push widen it from 1 byte an element to 8: each loop takes the copy for the width it finds", TWICE, twice)

# ---- more lists kept narrow than one loop gets copies for
MANY = HEAD + '''fn main():
  let d = v("20")
  let h = v("6")
  let r = v("4")
  var w: [Int] = []
  var xs: [Int] = []
  var b: [Int] = []
  var c: [Int] = []
  let span = v("256")
  var x = v("11")
  for k in 0..d * h:
    x = (x * 1103515245 + 12345) % 2147483648
    w.push(x / 65536 % span - 128)
  for k in 0..d * r:
    x = (x * 1103515245 + 12345) % 2147483648
    xs.push(x / 65536 % (span * 234) - 30000)
  for k in 0..h:
    x = (x * 1103515245 + 12345) % 2147483648
    b.push(x % span * 3 - 7)
    c.push(x % span * 70000 - 5)
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = b[j] - c[j]
      for i in 0..d: sum += w[j * d + i] * xs[row * d + i]
      for i in 0..d: sum += xs[row * d + i] * xs[row * d + i]
      out[j] = sum
    for j in 0..h: total = (total * 31 + abs(out[j])) % 1000000007
  print("{total}")
'''
def many():
    d, h, r = 20, 6, 4
    w = []; xs = []; b = []; c = []; x = 11
    for _ in range(d * h):
        x = lcg(x); w.append(x // 65536 % 256 - 128)
    for _ in range(d * r):
        x = lcg(x); xs.append(x // 65536 % 59904 - 30000)
    for k in range(h):
        x = lcg(x); b.append(x % 256 * 3 - 7); c.append(x % 256 * 70000 - 5)
    out = [0] * h; total = 0
    for row in range(r):
        for j in range(h):
            s = b[j] - c[j]
            for i in range(d): s = add(s, at(w, j * d + i) * at(xs, row * d + i))
            for i in range(d): s = add(s, at(xs, row * d + i) * at(xs, row * d + i))
            out[j] = s
        for j in range(h): total = (total * 31 + abs(out[j])) % 1000000007
    return str(total)
test(7037, "narrow_runs_four_lists", "two lists read in runs, of 1 and 2 bytes an element, and two read once a pass: the first two are brought to one width and the loop copied for it, the others stay at 8 bytes an element, and its passes still go to threads", MANY, many)

# ---- more lists read in runs than one loop gets copies for
THREE = HEAD + '''fn main():
  let d = v("21")
  let h = v("5")
  let r = v("4")
  let span = v("256")
  var w: [Int] = []
  var xs: [Int] = []
  var ys: [Int] = []
  var x = v("13")
  for k in 0..d * h:
    x = (x * 1103515245 + 12345) % 2147483648
    w.push(x / 65536 % span - 128)
  for k in 0..d * r:
    x = (x * 1103515245 + 12345) % 2147483648
    xs.push(x / 65536 % span - 100)
    ys.push(x / 4096 % (span * 100) - 9000)
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = 0
      for i in 0..d: sum += w[j * d + i] * xs[row * d + i]
      for i in 0..d: sum += w[j * d + i] * xs[row * d + i]
      for i in 0..d: sum -= w[j * d + i] * ys[row * d + i]
      out[j] = sum
    for j in 0..h: total = (total * 31 + abs(out[j])) % 1000000007
  print("{total}")
'''
def three():
    d, h, r = 21, 5, 4
    w = []; xs = []; ys = []; x = 13
    for _ in range(d * h):
        x = lcg(x); w.append(x // 65536 % 256 - 128)
    for _ in range(d * r):
        x = lcg(x); xs.append(x // 65536 % 256 - 100); ys.append(x // 4096 % 25600 - 9000)
    out = [0] * h; total = 0
    for row in range(r):
        for j in range(h):
            s = 0
            for i in range(d): s = add(s, at(w, j * d + i) * at(xs, row * d + i))
            for i in range(d): s = add(s, at(w, j * d + i) * at(xs, row * d + i))
            for i in range(d): s = add(s, -at(w, j * d + i) * at(ys, row * d + i))
            out[j] = s
        for j in range(h): total = (total * 31 + abs(out[j])) % 1000000007
    return str(total)
test(7041, "narrow_runs_three_lists", "three lists read in runs by one loop, of 1, 1 and 2 bytes an element: brought to 2 bytes each before the loop, which has three copies for all of them (1, 2 or 8 bytes), not four for each", THREE, three)

# ---- lists whose values the compiler can bound: kept at a fixed width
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
        for j in range(h):
            s = 0
            for i in range(d): s += w[j * d + i] * xs[row * d + i]
            out[j] = s
        for j in range(h): total = (total * 31 + out[j]) % 1000000007
    return str(total)
test(7038, "narrow_runs_fixed_widths", "two lists whose values are shown to fit 1 and 2 bytes, kept at those widths for good: the sum of their products by the kernel, one operand a byte and the other two", FIXED, fixed)

# ---- enough work for the chunks to go to the pool
s, m = layer(64, 384, 12, 256, 128)
test(7039, "narrow_runs_on_threads", "384 dot products of 64 bytes a row: the chunks go to the pool, each reading the list at the one width the loop's copy is for", s, m)

# ---- the list changed in the loop around: left at 8 bytes an element
AROUND = LAYER.replace("  for row in 0..r:\n", "  for row in 0..r:\n    a[row] = row - 2\n")
def around():
    d, h, r = 30, 4, 5
    a = []; x = 7
    for _ in range(d * h + d * r):
        x = lcg(x); a.append(x // 65536 % 256 - 128)
    out = [0] * h; total = 0
    for row in range(r):
        a[row] = row - 2
        for j in range(h):
            s = 0
            for i in range(d): s = add(s, at(a, j * d + i) * at(a, d * h + row * d + i))
            out[j] = s
        for j in range(h): total = (total * 31 + abs(out[j])) % 1000000007
    return str(total)
src = (AROUND.replace("@D@", "30").replace("@H@", "4").replace("@R@", "5").replace("@ROWS@", "5").replace("@K@", "256").replace("@K2@", "128")
       .replace("@S0@", "0").replace("@PRE@", "").replace("@STEP@", STEP))
test(7040, "narrow_runs_changed_around", "the loop around the one whose passes go to threads stores into the list: it isn't kept narrow, and nothing about the loops changes", src, around)

if __name__ == "__main__":
    o = sys.argv[1]
    os.makedirs(o, exist_ok=True)
    for num, name, attack, src, model in T:
        try: exp = "output " + model()
        except Panic as p: exp = "panic " + str(p)
        open(os.path.join(o, "%d_%s.vu" % (num, name)), "w").write("# attack: %s\n# expect: %s\n%s" % (attack, exp, src))
        print(num, name, exp)
