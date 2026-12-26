# Programs whose loops read an [Int] in runs, one element after the next, under loops worth threads
# (nl_run_form in compiler/c4_stmt.vu), and sums of products of such runs (ndot_code, the runtime's
# vu_ndot): each is built by the compiler under test and by a reference compiler, and both must print
# and end the same on every input, on one thread and on four. The m_ programs multiply an 8-byte
# list's elements by the narrow list's (dot_code's call of vu_vf_dotn). The inputs hold values at the edges of
# 1, 2, 4 and 8 bytes, run lengths around the kernel's 16- and 8-wide steps and past its blocks,
# sums that leave an Int, and counts that send the reads past the list's end.
#   nrun_gen.py OUT        writes OUT/NAME.vu and OUT/inputs.txt
import sys, os, random

PARSE = '''  let text = os.read_stdin()?
  var a: [Int] = []
  for s in text.split(): a.push(int(s)?)
  let d = a[0]
  let h = a[1]
  let r = a[2]
  let s0 = a[3]
  let w0 = 4
  let x0 = 4 + d * h
'''
MIX = '''    for j in 0..h: total = (total * 31 + out[j] % 1000003) % 1000000007
'''
def prog(body, pre=""):
    return pre + "fn main(os: Os) throws:\n" + PARSE + body

P = {}
# the plain shape: a layer of dot products
P["a_layer"] = prog('''  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for i in 0..d: sum += a[w0 + j * d + i] * a[x0 + row * d + i]
      out[j] = sum
''' + MIX + '''  print("{total}")
''')
P["a_minus"] = P["a_layer"].replace("sum += a[w0", "sum -= a[w0")
P["a_swapped"] = P["a_layer"].replace("a[w0 + j * d + i] * a[x0 + row * d + i]", "a[x0 + row * d + i] * a[w0 + j * d + i]")
P["a_ctr_left"] = P["a_layer"].replace("a[w0 + j * d + i] * a[x0 + row * d + i]", "a[i + (w0 + j * d)] * a[i + (x0 + row * d)]")
P["a_square"] = P["a_layer"].replace("a[w0 + j * d + i] * a[x0 + row * d + i]", "a[x0 + row * d + i] * a[x0 + row * d + i]")
P["a_inclusive"] = P["a_layer"].replace("for i in 0..d: sum", "for i in 0..=d - 1: sum")
P["a_from_one"] = P["a_layer"].replace("for i in 0..d: sum += a[w0 + j * d + i] * a[x0 + row * d + i]", "for i in 1..d: sum += a[w0 + j * d + i] * a[x0 + row * d + i - 1]")
P["a_bare_ctr"] = prog('''  var total = s0
  for row in 0..r:
    var sum = 0
    for i in 0..d: sum += a[i] * a[i]
    total = (total + sum % 1000003 + row) % 1000000007
  print("{total}")
''')
# a sum, a search, and a form no loop is around
P["b_sum"] = prog('''  var total = s0
  for row in 0..r:
    for j in 0..h:
      var sum = 0
      for i in 0..d: sum += a[w0 + j * d + i] * a[x0 + row * d + i]
      total += sum % 1000003
  print("{total}")
''')
P["b_find"] = prog('''  var found = -1
  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for i in 0..d: sum += a[w0 + j * d + i] * a[x0 + row * d + i]
      if sum > 1000 and found < 0:
        found = row * h + j
  print("{found}")
''')
P["b_top"] = prog('''  var out = [0] * h
  var total = 0
  for j in 0..h:
    var sum = s0
    for i in 0..d: sum += a[w0 + j * d + i] * a[x0 + i]
    out[j] = sum
''' + MIX.replace("    for", "  for") + '''  print("{total} {r}")
''')
P["b_top_twice"] = prog('''  var out = [0] * h
  var total = 0
  for j in 0..h:
    var sum = s0
    for i in 0..d: sum += a[w0 + j * d + i] * a[x0 + i]
    out[j] = sum
''' + MIX.replace("    for", "  for") + '''  a[0] = total * 65537
  a.push(total * 4294967311)
  for j in 0..h:
    var sum = s0
    for i in 0..d: sum += a[w0 + j * d + i] * a[x0 + i]
    out[j] = sum
''' + MIX.replace("    for", "  for") + '''  print("{total} {r} {a[0]} {a[a.len - 1]}")
''')
# other lists beside it: copied runs, a bias, more lists than a loop gets copies for
P["c_two_lists"] = prog('''  var w: [Int] = []
  for k in 0..d * h: w.push(a[w0 + k])
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for i in 0..d: sum += w[j * d + i] * a[x0 + row * d + i]
      out[j] = sum
''' + MIX + '''  print("{total}")
''')
P["c_four_lists"] = prog('''  var w: [Int] = []
  for k in 0..d * h: w.push(a[w0 + k])
  var x: [Int] = []
  for k in 0..d * r: x.push(a[x0 + k])
  var b: [Int] = []
  for k in 0..h: b.push(a[w0 + k] * 3)
  var c: [Int] = []
  for k in 0..h: c.push(k * 70000 - 5)
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = s0 + b[j] - c[j]
      for i in 0..d: sum += w[j * d + i] * x[row * d + i]
      for i in 0..d: sum += a[w0 + j * d + i] * x[row * d + i]
      out[j] = sum
''' + MIX + '''  print("{total}")
''')
P["c_rep_lists"] = prog('''  var w = [0] * (d * h)
  for k in 0..d * h: w[k] = a[w0 + k]
  var x = [0] * (d * r)
  for k in 0..d * r: x[k] = a[x0 + k]
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for i in 0..d: sum += w[j * d + i] * x[row * d + i]
      out[j] = sum
''' + MIX + '''  print("{total}")
''')
P["c_second_layer"] = prog('''  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for i in 0..d: sum += a[w0 + j * d + i] * a[x0 + row * d + i]
      out[j] = min(127, max(0, sum / 32))
    var best = -1000000000
    for j in 0..r:
      var sum = 0
      for i in 0..h: sum += out[i] * a[x0 + j * d + i % (d + 1)]
      if sum > best: best = sum
    total = (total * 31 + best % 1000003) % 1000000007
  print("{total}")
''')
# values the compiler can bound: lists kept at a fixed width
P["d_fixed_signed"] = prog('''  var w = [0] * (d * h)
  for k in 0..d * h: w[k] = a[w0 + k] % 100
  var x = [0] * (d * r)
  for k in 0..d * r: x[k] = a[x0 + k] % 30000
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for i in 0..d: sum += w[j * d + i] * x[row * d + i]
      out[j] = sum
''' + MIX + '''  print("{total}")
''')
P["d_fixed_unsigned"] = P["d_fixed_signed"].replace("a[w0 + k] % 100", "a[w0 + k] % 100 + 100").replace("a[x0 + k] % 30000", "a[x0 + k] % 30000 + 30000")
# what the rule must leave alone, or handle another way
P["e_written_around"] = prog('''  var out = [0] * h
  var total = 0
  for row in 0..r:
    a[3] = row
    for j in 0..h:
      var sum = s0
      for i in 0..d: sum += a[w0 + j * d + i] * a[x0 + row * d + i]
      out[j] = sum
''' + MIX + '''  print("{total} {a[3]}")
''')
P["e_passed"] = prog('''  var out = [0] * h
  var total = first(a)
  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for i in 0..d: sum += a[w0 + j * d + i] * a[x0 + row * d + i]
      out[j] = sum
''' + MIX + '''  print("{total}")
''', pre='''fn first(xs: [Int]) -> Int:
  var t = 0
  for i in 0..min(xs.len, 4): t += xs[i] % 1000
  return t

''')
P["e_strided"] = P["a_layer"].replace("a[w0 + j * d + i] * a[x0 + row * d + i]", "a[w0 + j * d + i] * a[x0 + (row * d + i * 2) % (d + 1)]")
P["e_two_statements"] = P["a_layer"].replace('''      for i in 0..d: sum += a[w0 + j * d + i] * a[x0 + row * d + i]
''', '''      var n = 0
      for i in 0..d:
        sum += a[w0 + j * d + i] * a[x0 + row * d + i]
        n += 1
      sum += n
''')
P["e_scalar"] = P["a_layer"].replace("a[w0 + j * d + i] * a[x0 + row * d + i]", "a[w0 + j * d + i] * (row + 2)")
P["e_elem_acc"] = P["a_layer"].replace('''      var sum = s0
      for i in 0..d: sum += a[w0 + j * d + i] * a[x0 + row * d + i]
      out[j] = sum
''', '''      out[j] = s0
      for i in 0..d: out[j] += a[w0 + j * d + i] * a[x0 + row * d + i]
''')
P["e_while"] = P["a_layer"].replace('''      for i in 0..d: sum += a[w0 + j * d + i] * a[x0 + row * d + i]
''', '''      var i = 0
      while i < d:
        sum += a[w0 + j * d + i] * a[x0 + row * d + i]
        i += 1
''')
P["e_each"] = prog('''  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for v in a: sum += v % 7
      for i in 0..d: sum += a[w0 + j * d + i] * a[x0 + row * d + i]
      out[j] = sum
''' + MIX + '''  print("{total}")
''')
P["e_in_fn"] = '''fn score(text: Str) -> Int:
  var a: [Int] = []
  for s in text.split(): a.push(int(s) else 0)
  let d = a[0]
  let h = a[1]
  let r = a[2]
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = a[3]
      for i in 0..d: sum += a[4 + j * d + i] * a[4 + d * h + row * d + i]
      out[j] = sum
    for j in 0..h: total = (total * 31 + out[j] % 1000003) % 1000000007
  return total

fn main(os: Os) throws:
  let text = os.read_stdin()?
  print("{score(text)}")
'''
P["e_len_bound"] = prog('''  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for i in 0..a.len - (x0 + row * d): sum += a[w0 + i] * a[x0 + row * d + i]
      out[j] = sum + j
''' + MIX + '''  print("{total}")
''')

# the lists read in runs are brought to one width before the loop (nl_versions): three of them,
# another kept narrow that the loop reads outside its parallel form, and the lists used after
P["f_three_runs"] = prog('''  var w: [Int] = []
  for k in 0..d * h: w.push(a[w0 + k])
  var x: [Int] = []
  var y: [Int] = []
  for k in 0..d * r:
    x.push(a[x0 + k])
    y.push(a[x0 + k] / 3 + a[w0 + k % (d * h + 1)] * 2)
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for i in 0..d: sum += w[j * d + i] * x[row * d + i]
      for i in 0..d: sum -= w[j * d + i] * y[row * d + i]
      for i in 0..d: sum += y[row * d + i] * x[row * d + i]
      out[j] = sum
''' + MIX + '''  print("{total}")
''')
P["f_run_and_plain"] = prog('''  var w: [Int] = []
  for k in 0..d * h: w.push(a[w0 + k])
  var tags: [Int] = []
  for k in 0..r: tags.push(a[x0 + k * d] * 5)
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for i in 0..d: sum += w[j * d + i] * a[x0 + row * d + i]
      out[j] = sum
    total = (total + tags[row] % 1000) % 1000000007
''' + MIX + '''  print("{total}")
''')
P["f_used_after"] = prog('''  var w: [Int] = []
  for k in 0..d * h: w.push(a[w0 + k])
  var x: [Int] = []
  for k in 0..d * r: x.push(a[x0 + k])
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for i in 0..d: sum += w[j * d + i] * x[row * d + i]
      out[j] = sum
''' + MIX + '''  w.push(total)
  x.push(-total)
  w[0] = w[0] / 2
  var check = 0
  for k in 0..w.len: check = (check * 7 + w[k] % 1000) % 1000000007
  for k in 0..x.len: check = (check * 7 + x[k] % 1000) % 1000000007
  for j in 0..min(h, 2):
    var sum = 0
    for i in 0..d: sum += w[j * d + i] * x[i]
    check = (check + sum % 1000) % 1000000007
  print("{total} {check} {w[w.len - 1]} {x[x.len - 1]}")
''')
P["f_two_forms"] = prog('''  var w: [Int] = []
  for k in 0..d * h: w.push(a[w0 + k])
  var out = [0] * h
  var back = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for i in 0..d: sum += w[j * d + i] * a[x0 + row * d + i]
      out[j] = sum
    for j in 0..h:
      var sum = 0
      for i in 0..d: sum += w[j * d + i] * w[(h - 1 - j) * d + i]
      back[j] = sum
''' + MIX + '''    for j in 0..h: total = (total * 31 + back[j] % 1000003) % 1000000007
  print("{total}")
''')

# ---- the list changed between two starts of the loop: it is looked at where the loop starts (width 5
# in the runtime), so each start may find it at another width, or not yet looked at
LAYER2 = """  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for i in 0..d: sum += a[w0 + j * d + i] * a[x0 + row * d + i]
      out[j] = sum
""" + MIX
def twice(between): return prog("  var out = [0] * h\n  var total = 0\n" + LAYER2 + between + LAYER2 + '  print("{total} {a.len}")\n')
P["g_push_after"] = twice("""  let n0 = a.len
  for k in 0..n0: a.push(a[n0 - 1 - k] * 3)
""")
P["g_store_wide"] = twice("""  if a.len > x0: a[x0] = a[x0] * 1000003 + 77777
  if a.len > w0 + 1: a[w0 + 1] = -a[w0 + 1] * 300
""")
P["g_pop_sort"] = twice("""  var gone = 0
  if a.len > x0 + d * r:
    gone = a.pop()
  total = (total + gone % 1000) % 1000000007
  a.sort()
""")
P["g_refilled"] = twice("""  let keep = a.len
  var b: [Int] = []
  for k in 0..keep: b.push(a[k])
  a = []
  for k in 0..keep: a.push(b[keep - 1 - k] / 2)
""")
P["g_while"] = prog("""  var out = [0] * h
  var total = 0
  var t = 0
  while t < 3:
""" + LAYER2.replace("\n  ", "\n    ").replace("  for row", "    for row", 1) + """    t += 1
  print("{total}")
""")
P["g_built_in_fn"] = prog("""  var line = ""
  for m in [1, 300, 70000, 5000000000, 1]: line = line + "{solve(a, m)} "
  print(line)
""", pre="""fn solve(src: [Int], m: Int) -> Int:
  let d = src[0]
  let h = src[1]
  let r = src[2]
  let s0 = src[3]
  var a: [Int] = []
  for k in 4..src.len: a.push(src[k] * m)
  let w0 = 0
  let x0 = d * h
  var out = [0] * h
  var total = 0
""" + LAYER2 + """  return total

""")
P["g_rep_filled"] = prog("""  var b = [0] * a.len
  for k in 0..a.len: b[k] = a[a.len - 1 - k]
  var c = [0] * (d * h + d * r)
  for k in 0..d * h + d * r: c[k] = a[w0 + k]
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for i in 0..d: sum += c[j * d + i] * b[row * d + i]
      out[j] = sum
""" + MIX + """  print("{total}")
""")
P["g_swapped_lists"] = prog("""  var c: [Int] = []
  var e: [Int] = []
  for k in 0..d * h: c.push(a[w0 + k])
  for k in 0..d * r: e.push(a[x0 + k])
  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for i in 0..d: sum += c[j * d + i] * e[row * d + i]
      out[j] = sum
""" + MIX + """  swap(&c, &e)
  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for i in 0..d: sum += e[j * d + i] * c[row * d + i]
      out[j] = sum
""" + MIX + """  print("{total}")
""")

# ---- an 8-byte list's elements (the sums a first layer made, or values copied out of the input)
# multiplied by the narrow list's: dot_code's call of the runtime's vu_vf_dotn
def second(step, clamp="sum", pre=""):
    return prog(pre + """  var out = [0] * h
  var total = 0
  for row in 0..r:
    for j in 0..h:
      var sum = s0
      for i in 0..d: sum += a[w0 + j * d + i] * a[x0 + row * d + i]
      out[j] = """ + clamp + """
""" + step + """    total = (total * 31 + t % 1000003) % 1000000007
  print("{total}")
""")
P["m_second"] = second("""    var t = s0
    for i in 0..h: t += out[i] * a[w0 + i]
""")
P["m_second_rev"] = second("""    var t = s0
    for i in 0..h: t += a[w0 + i] * out[i]
""")
P["m_second_minus"] = second("""    var t = s0
    for i in 0..h: t -= out[i] * a[w0 + i]
""")
P["m_second_clamped"] = second("""    var t = 0
    for i in 0..h: t += out[i] * a[w0 + i]
""", clamp="min(127, max(-127, sum))")
P["m_second_offsets"] = second("""    var t = s0
    for i in 0..h - 1: t += out[i + 1] * a[x0 + row + i]
""")
P["m_second_nest"] = second("""    var t = 0
    for q in 0..d:
      var u = 0
      for i in 0..h: u += out[i] * a[w0 + q * h + i]
      t = (t * 7 + u % 1000003) % 1000000007
""", clamp="min(32767, max(-32768, sum))")
P["m_second_while"] = second("""    var t = s0
    var i = 0
    while i < h:
      t += out[i] * a[w0 + i]
      i += 1
""")
P["m_plain_copy"] = second("""    var t = s0
    for i in 0..d: t += w[i] * a[x0 + row * d + i]
""", pre="""  var w = [0] * d
  for i in 0..d: w[i] = a[w0 + i]
""")
P["m_wide_narrow_list"] = second("""    var t = s0
    for i in 0..d: t += c[i] * a[x0 + row * d + i]
""", pre="""  var c: [Int] = []
  for i in 0..d: c.push(a[w0 + i])
  c.push(1099511627776)
""")
P["m_stored_between"] = second("""    var t = s0
    for i in 0..h: t += out[i] * a[w0 + i]
    if row == 1: a[w0] = t
""")
P["m_pushed_between"] = second("""    var t = s0
    for i in 0..h: t += out[i] * a[w0 + i]
    if row == 0: a.push(t)
""")
P["m_both_layers_plain"] = second("""    var t = s0
    for i in 0..h: t += out[i] * a[w0 + i]
    for i in 0..h: t += out[i] * out[h - 1 - i]
""")

# (the step above, alone in the row loop, is compiled with its checks deferred, not as a call of the
# kernel: these have it in a loop of its own, as a second layer's is, and are the ones that reach
# vu_vf_dotn; `u` is each sum)
def second2(inner, clamp="sum", pre="", after=""):
    return second("""    var t = 0
    for q in 0..2:
      var u = s0
""" + inner + """      t = (t * 7 + u % 1000003) % 1000000007
""" + after, clamp=clamp, pre=pre)
P["n_second"] = second2("      for i in 0..h: u += out[i] * a[w0 + q + i]\n")
P["n_second_rev"] = second2("      for i in 0..h: u += a[w0 + q + i] * out[i]\n")
P["n_second_minus"] = second2("      for i in 0..h: u -= out[i] * a[w0 + q + i]\n")
P["n_second_clamped"] = second2("      for i in 0..h: u += out[i] * a[w0 + q * h + i]\n", clamp="min(127, max(-127, sum))")
P["n_second_offsets"] = second2("      for i in 0..h - 1: u += out[i + 1] * a[x0 + row + q + i]\n")
P["n_second_inclusive"] = second2("      for i in 0..=h - 1: u += out[i] * a[w0 + q + i]\n")
P["n_stored_between"] = second2("      for i in 0..h: u += out[i] * a[w0 + q + i]\n", after="    if row == 1: a[w0] = t\n")
P["n_pushed_between"] = second2("      for i in 0..h: u += out[i] * a[w0 + q + i]\n", after="    if row == 0: a.push(t)\n")
P["n_wide_stored_between"] = second2("      for i in 0..h: u += out[i] * a[w0 + q + i]\n", after="    if row == 1 and h > 0: out[0] = 4611686018427387904\n")
P["n_two_wide"] = second2("      for i in 0..h: u += out[i] * a[w0 + q + i]\n      for i in 0..h: u += out[i] * out[h - 1 - i]\n")
P["n_past_end"] = second2("      for i in 0..h + r - 2: u += out[i] * a[w0 + q + i]\n")
P["n_narrow_past_end"] = second2("      for i in 0..h: u += out[i] * a[a.len - h + q + row + i]\n")

def cls(name, rng):
    E = {
        "c8": lambda: rng.randrange(-128, 128),
        "c8e": lambda: rng.choice([-128, 127, 0, -1, 1, -128, 127]),
        "c9": lambda: rng.choice([-129, 128, 255, 256, 3, -4]),
        "c16e": lambda: rng.choice([-32768, 32767, -32768, 12, -7]),
        "c17": lambda: rng.choice([32768, -32769, 65535, 65536, 1]),
        "c32e": lambda: rng.choice([-2147483648, 2147483647, 5, -6]),
        "c33": lambda: rng.choice([2147483648, -2147483649, 4294967296, 2]),
        "c62": lambda: rng.choice([1 << 62, -(1 << 62), (1 << 62) - 1, 0, 0, 0]),
        "c63": lambda: rng.choice([(1 << 63) - 1, -(1 << 63) + 1, 1, 0]),
    }
    return E[name]

def line(d, h, r, s0, wc, xc, rng, tail=()):
    w, x = cls(wc, rng), cls(xc, rng)
    return " ".join(str(v) for v in [d, h, r, s0] + [w() for _ in range(max(d, 0) * max(h, 0))] + [x() for _ in range(max(d, 0) * max(r, 0))] + list(tail))

def inputs():
    rng = random.Random(20261224)
    out = []
    shapes = [(0, 2, 2), (1, 3, 2), (7, 2, 3), (8, 2, 2), (15, 2, 2), (16, 2, 2), (17, 3, 2), (31, 2, 2), (32, 2, 2), (33, 2, 2), (48, 4, 3), (100, 3, 2)]
    same = ["c8", "c8e", "c9", "c16e", "c17", "c32e", "c33", "c62", "c63"]
    mixed = [("c8", "c16e"), ("c16e", "c8"), ("c8e", "c17"), ("c8", "c62")]
    for d, h, r in shapes:
        for c in same: out.append(line(d, h, r, 0, c, c, rng))
        for wc, xc in mixed: out.append(line(d, h, r, 0, wc, xc, rng))
        # all in a byte, but for one value after the data, or the first sum's start
        out.append(line(d, h, r, 0, "c8", "c8", rng, tail=[1 << 40]))
        out.append(line(d, h, r, (1 << 63) - 1, "c8e", "c8e", rng))
        out.append(line(d, h, r, -(1 << 62), "c16e", "c16e", rng))
    # counts that send the reads past the end, or below 0; too few words
    out += ["", "5", "5 2", "5 2 2", "3 2 2 0 1 2 3", line(4, 2, 2, 0, "c8", "c8", rng).rsplit(" ", 3)[0],
            "-3 2 2 0 1 2 3 4 5 6", "4 -1 2 0 1 2 3 4 5 6 7 8 9", "4 2 9 0 " + " ".join(str(i % 5) for i in range(20)),
            "1099511627776 1099511627776 3 0 1 2 3", "4611686018427387904 4 2 0 1 2 3", "9223372036854775807 9223372036854775807 2 0 1 2"]
    # enough work for the chunks to go to the pool
    out.append(line(64, 512, 24, 0, "c8", "c8", rng))
    out.append(line(64, 512, 24, 0, "c16e", "c8", rng))
    # past the kernel's blocks of 2^15 and 2^18 elements, every product the largest a byte gives
    out.append(" ".join(["262200 1 1 0"] + ["-128"] * (2 * 262200)))
    out.append(" ".join(["70001 1 2 0"] + ["-32768"] * 70001 + ["32767"] * 140002))
    return out

if __name__ == "__main__":
    o = sys.argv[1]
    os.makedirs(o, exist_ok=True)
    for n, src in P.items(): open(os.path.join(o, n + ".vu"), "w").write(src)
    ins = inputs()
    open(os.path.join(o, "inputs.txt"), "w").write("\n".join(ins) + "\n")
    print(f"{len(P)} programs, {len(ins)} inputs")
