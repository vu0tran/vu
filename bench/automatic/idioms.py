#!/usr/bin/env python3
"""idioms.py LABEL=VU... [NAME...]: everyday code written the obvious way (a) and tuned by hand (b).

Each pair adds the same into t. A pair whose a runs far more instructions than its b is work the
compiler could do by itself. For each compiler, one pass both ways (21 passes less one, on one thread):
instructions (0 where the machine counts none: a hosted runner) and CPU time. Outputs must be equal."""
import os, re, resource, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

# name: (the obvious way, by hand); lines, words: [Str], nums, small: [Int]
I = {
"find0":('for s in lines:\n  if s.find("GET ") == 0: t += s.len','for s in lines:\n  if s.startswith("GET "): t += s.len'),
"count_any":('for s in lines:\n  if s.count("item") > 0: t += s.len','for s in lines:\n  if "item" in s: t += s.len'),
"find_any":('for s in lines:\n  if s.find("item") >= 0: t += s.len','for s in lines:\n  if "item" in s: t += s.len'),
"chars_len":('for s in lines: t += s.chars().len','for s in lines: t += s.char_count()'),
"codes_len":('for s in lines: t += s.codes().len','for s in lines: t += s.char_count()'),
"split_last":('for s in lines:\n  let p = s.split(" ")\n  t += p[p.len - 1].len','for s in lines: t += s.len - s.rfind(" ") - 1'),
"split_first":('for s in lines:\n  let p = s.split(" ")\n  t += p[0].len','for s in lines:\n  let k = s.find(" ")\n  t += k if k >= 0 else s.len'),
"split_two":('for s in lines:\n  let p = s.split(" ")\n  if p.len < 3: continue\n  t += p[0].len + 3 * p[2].len','for s in lines:\n  let a = s.find(" ")\n  if a < 0: continue\n  let b = s.find(" ", a + 1)\n  if b < 0: continue\n  var c = s.find(" ", b + 1)\n  if c < 0: c = s.len\n  t += a + 3 * (c - b - 1)'),
"split_len":('for s in lines:\n  let p = s.split(" ")\n  t += p.len','for s in lines: t += s.count(" ") + 1'),
"filter_len":('let odd = [x for x in nums if x % 7 == 3]\nt += odd.len','for x in nums:\n  if x % 7 == 3: t += 1'),
"map_sum":('let sq = [x % 1000 * 3 for x in nums]\nfor y in sq: t += y','for x in nums: t += x % 1000 * 3'),
"map_max":('let sq = [x % 1000 * 3 for x in nums]\nt += max(sq)','var m = nums[0] % 1000 * 3\nfor x in nums: m = max(m, x % 1000 * 3)\nt += m'),
"sort_first":('let ys = sorted(nums)\nt += ys[0]','t += min(nums)'),
"sort_last":('let ys = sorted(nums)\nt += ys[ys.len - 1]','t += max(nums)'),
"sort_two":('var ys = copy(nums)\nys.sort(reverse: true)\nt += ys[0] - ys[1]','var a = -9223372036854775807\nvar b = a\nfor x in nums:\n  if x > a:\n    b = a\n    a = x\n  elif x > b: b = x\nt += a - b'),
"sort_dedup":('let ys = sorted(small)\nfor i in 0..ys.len:\n  if i == 0 or ys[i] != ys[i - 1]: t += 1','var seen: Set[Int] = {}\nfor x in small: seen.add(x)\nt += seen.len'),
"lower_eq":('for i in 1..lines.len:\n  if lines[i].lower() == lines[i - 1].lower(): t += 1','for i in 1..lines.len:\n  if lines[i].len == lines[i - 1].len and lines[i].lower() == lines[i - 1].lower(): t += 1'),
"lower_in":('for s in lines:\n  if s.lower().find("item") >= 0: t += 1','for s in lines:\n  if s.find("item") >= 0 or s.find("ITEM") >= 0: t += 1'),
"strip_empty":('for s in lines:\n  if s.strip() == "": t += 1','for s in lines:\n  if s.strip().len == 0: t += 1'),
"strip_starts":('for s in lines:\n  if s.strip().startswith("GET"): t += 1','for s in lines:\n  var k = 0\n  while k < s.len and s[k] == \' \': k += 1\n  if s[k..s.len].startswith("GET"): t += 1'),
"slice_eq":('for s in lines:\n  if s[0..min(3, s.len)] == "GET": t += 1','for s in lines:\n  if s.startswith("GET"): t += 1'),
"replace_len":('for s in lines: t += s.replace(" ", "").len','for s in lines: t += s.len - s.count(" ")'),
"replace_two":('for s in lines:\n  let r = s.replace("<", "&lt;").replace(">", "&gt;")\n  t += r.len','for s in lines: t += s.len + 3 * (s.count("<") + s.count(">"))'),
"join_split":('for s in lines:\n  let r = "-".join(s.split(" "))\n  t += r.len + (1 if r.endswith("7") else 0)','for s in lines:\n  let r = s.replace(" ", "-")\n  t += r.len + (1 if r.endswith("7") else 0)'),
"concat_eq":('for s in lines:\n  if s == "GET" + " /x": t += 1','for s in lines:\n  if s == "GET /x": t += 1'),
"map_twice":('var m: {Str: Int} = {}\nfor s in lines:\n  if s in m: m[s] = m[s] + 1\n  else: m[s] = 1\nt += m.len','var m: {Str: Int} = {}\nfor s in lines: m[s] = m.get(s, 0) + 1\nt += m.len'),
"map_only_count":('var m: {Int: Int} = {}\nfor x in nums: m[x % 5000] = m.get(x % 5000, 0) + 1\nvar best = 0\nfor k, v in m: best = max(best, v)\nt += best','var m = [0] * 5000\nfor x in nums: m[x % 5000] += 1\nt += max(m)'),
"map_max_keep":('var m: {Int: Int} = {}\nfor x in nums: m[x % 5000] = max(m.get(x % 5000, 0), x)\nfor k, v in m: t += v % 10','var m = [0] * 5000\nfor x in nums:\n  let k = x % 5000\n  if x > m[k]: m[k] = x\nfor v in m: t += v % 10'),
"str_digits":('for x in nums: t += "{x}".len','for x in nums:\n  var y = x\n  t += 1\n  while y > 9:\n    y = y / 10\n    t += 1'),
"int_str":('for x in nums: t += (int("{x}") else 0)','for x in nums: t += x'),
"any_flag":('for k in 0..200:\n  var found = false\n  for x in nums:\n    if x == nums[k]: found = true\n  if found: t += 1','for k in 0..200:\n  for x in nums:\n    if x == nums[k]:\n      t += 1\n      break'),
"rev_loop":('var r: [Int] = []\nfor i in 0..nums.len: r.push(nums[nums.len - 1 - i])\nfor i in 0..r.len: t += r[i] % 7 * (i % 3)','let m = nums.len\nfor i in 0..m: t += nums[m - 1 - i] % 7 * (i % 3)'),
"zip_push":('var a: [Int] = []\nvar b: [Int] = []\nfor x in nums:\n  a.push(x % 100)\n  b.push(x % 77)\nfor i in 0..a.len: t += a[i] * b[i]','for x in nums: t += (x % 100) * (x % 77)'),
"is_digits":('for s in words:\n  var ok = s.len > 0\n  for i in 0..s.len:\n    if not (s[i] >= \'0\' and s[i] <= \'9\'): ok = false\n  if ok: t += 1','for s in words:\n  if s.is_digit(): t += 1'),
"build_rev":('for s in words:\n  var r = ""\n  for c in s.chars(): r = c + r\n  if r == s: t += 1','for s in words:\n  var ok = true\n  for i in 0..s.len / 2:\n    if s[i] != s[s.len - 1 - i]:\n      ok = false\n      break\n  if ok: t += 1'),
"group_list":('var g: {Int: [Int]} = {}\nfor x in nums:\n  if not (x % 1000 in g): g[x % 1000] = []\n  g[x % 1000].push(x)\nfor k, v in g: t += v.len * k','var g: {Int: Int} = {}\nfor x in nums: g[x % 1000] = g.get(x % 1000, 0) + 1\nfor k, v in g: t += v * k'),
"substr_set":('for s in lines:\n  let k = s[4..min(10, s.len)] + ""\n  if k == "/items" or k == "/users": t += 1','for s in lines:\n  let k = s[4..min(10, s.len)]\n  if k == "/items" or k == "/users": t += 1'),
}

HEAD = '''fn main():
  let n = arg(1, 1)
  var lines: [Str] = []
  var words: [Str] = []
  var nums: [Int] = []
  var small: [Int] = []
  var z = 12345
  for i in 0..40000:
    z = (z * 1103515245 + 12345) % 2147483648
    let v = "GET" if z % 5 > 0 else "POST"
    let p = "items" if z % 3 == 0 else ("users" if z % 3 == 1 else "Carts")
    lines.push("{v} /{p}/{z % 1000} HTTP/1.1 {z / 1000 % 500} <b> from 10.0.{z % 256}.7")
    words.push("{z / 7 % 100000}" if z % 2 == 0 else "w{z / 7 % 9000}x")
    small.push(z / 3 % 3000)
  for i in 0..400000:
    z = (z * 1103515245 + 12345) % 2147483648
    nums.push(z)
  var t = 0
  for rep in 0..n:
    nums[rep % nums.len] += 1
    small[rep % small.len] += 1
    lines[rep % lines.len] = "GET /items/{rep} x"
    words[rep % words.len] = "{rep}77"
'''

vus = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
only = [a for a in sys.argv[1:] if "=" not in a]
names = [n for n in I if not only or n in only]
env = {**os.environ, "VU_THREADS": "1", "OMP_NUM_THREADS": "1"}

def counts():
    try: r = subprocess.run(["perf", "stat", "-x,", "-e", "instructions", "true"], capture_output=True, text=True)
    except OSError: return False
    return r.returncode == 0 and re.search(r"^\d+,", r.stderr, re.M) is not None
PERF = ["perf", "stat", "-x,", "-e", "instructions"] if counts() else []

def measure(exe, n):
    a = resource.getrusage(resource.RUSAGE_CHILDREN)
    p = subprocess.run([*PERF, exe, str(n)], capture_output=True, text=True, env=env)
    b = resource.getrusage(resource.RUSAGE_CHILDREN)
    if p.returncode: raise RuntimeError(f"{exe}: exit {p.returncode} {p.stderr[-300:]}")
    m = re.search(r"^(\d+),", p.stderr, re.M)
    return int(m[1]) if m else 0, (b.ru_utime + b.ru_stime - a.ru_utime - a.ru_stime) * 1e6, p.stdout.strip()

with tempfile.TemporaryDirectory() as tmp:
    def build(job):
        n, w, label = job
        src = f"{tmp}/{n}_{w}.vu"
        r = subprocess.run([vus[label], "build", src, "-o", f"{tmp}/{n}_{w}.{label}"], capture_output=True, text=True)
        return job, r.returncode and r.stderr[-400:]
    for n in names:
        for w, text in zip("ab", I[n]):
            open(f"{tmp}/{n}_{w}.vu", "w").write(HEAD + "".join("    " + l + "\n" for l in text.split("\n")) + '  print("{t}")\n')
    with ThreadPoolExecutor(os.cpu_count() // 2 or 1) as ex:
        for job, bad in ex.map(build, [(n, w, l) for n in names for w in "ab" for l in vus]):
            if bad: sys.exit(f"{job}: {bad}")
    print("M instructions / CPU us a pass; x: the obvious way over the hand-tuned one, in time")
    print(f"{'':16}" + "".join(f"{l + ' obvious':>22}{'by hand':>16}{'x':>7}" for l in vus))
    wrong = 0
    for n in names:
        line, outs = f"{n:16}", set()
        for l in vus:
            q = []
            for w in "ab":
                exe = f"{tmp}/{n}_{w}.{l}"
                one = measure(exe, 1); many = min((measure(exe, 21) for _ in range(5)), key=lambda v: v[1])
                q.append([(many[0] - one[0]) / 20e6, max((many[1] - one[1]) / 20, 1)]); outs.add(many[2])
            line += f"{q[0][0]:12.2f} /{q[0][1]:8.0f}{q[1][0]:7.2f} /{q[1][1]:7.0f}{q[0][1] / q[1][1]:7.1f}"
        if len(outs) > 1: line += f"  OUTPUTS DIFFER {outs}"; wrong = 1
        print(line, flush=True)
sys.exit(wrong)
