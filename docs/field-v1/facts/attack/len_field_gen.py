# Programs that read a struct's (or an enum variant's) Int field named len where a length could be:
# each is built twice, with the field named len and named ln, and both must print and end the same.
import sys, os
HEAD = '''type Seg:
  @F@: Int
  w: Int

type Box:
  seg: Seg
  items: [Int]

type Shape:
  Bar(@F@: Int)
  Dot

fn main(os: Os) throws:
  let text = os.read_stdin()?
  var a: [Int] = []
  for s in text.split(): a.push(int(s)?)
  let s = Seg(a[0], a[1])
  var segs: [Seg] = []
  segs.push(Seg(a[0], a[1]))
  segs.push(Seg(a[1], a[0]))
  let bx = Box(Seg(a[0], 7), [1, 2, 3, 4, 5, 6, 7, 8])
  var xs = [1, 2, 3, 4, 5, 6, 7, 8]
  var t = 0
'''
BODY = {
 "arith": "  for i in 0..a[2]:\n    t = s.@F@ - 5 - i\n",
 "arith_mul": "  for i in 0..a[2]:\n    t = s.@F@ * 1024 + i\n",
 "bound": "  for i in s.@F@ - 2..s.@F@:\n    t = i * 4\n",
 "bound_incl": "  for i in s.@F@ - 2..=s.@F@:\n    t = i * 4\n",
 "elem_field": "  for i in 0..a[2]:\n    t = segs[0].@F@ - 5 - i\n",
 "elem_field_counter": "  for i in 0..segs.len:\n    t += segs[i].@F@ * 3 - i\n",
 "nested_field": "  for i in 0..a[2]:\n    t = bx.seg.@F@ - 5 - i\n",
 "sum": "  for i in 0..a[2]:\n    t += s.@F@\n",
 "sum_elem": "  for i in 0..a[2]:\n    t += segs[i % 2].@F@\n",
 "index": "  for i in 0..a[2]:\n    t += xs[s.@F@]\n",
 "index_plus": "  for i in 0..a[2]:\n    t += xs[s.@F@ + i]\n",
 "from": "  for i in s.@F@..4:\n    t += xs[i]\n",
 "to": "  for i in 0..s.@F@:\n    t += xs[i]\n",
 "to_elem": "  for i in 0..segs[0].@F@:\n    t += xs[i] + i * 1024\n",
 "while": "  var i = 0\n  while i < s.@F@:\n    t += xs[i]\n    i += 1\n",
 "narrow": "  let x = a[2]\n  for i in 0..3:\n    if x < s.@F@: t = s.@F@ - x + i\n",
 "narrow_exit": "  for i in 0..a[2]:\n    if i >= s.@F@: continue\n    t = s.@F@ * 4 + i\n",
 "abs": "  for i in 0..a[2]:\n    t = abs(s.@F@) + i\n",
 "neg": "  for i in 0..a[2]:\n    t = -s.@F@ + i\n",
 "mod": "  for i in 0..a[2]:\n    t += xs[i % s.@F@]\n",
 "let_bound": "  let n = s.@F@\n  for i in 0..a[2]:\n    t = n - 5 - i\n",
 "enum_field": "  let sh = Bar(a[0])\n  for i in 0..a[2]:\n    match sh:\n      Bar(v): t = v - 5 - i\n      Dot: t = 0\n",
 "list_len_stays": "  for i in 0..a[2]:\n    t = xs.len - 5 - i + bx.items.len\n",
 "fn_arg": "  for i in 0..a[2]:\n    t = twice(s.@F@) - i\n",
 "min_max": "  for i in 0..a[2]:\n    t = min(s.@F@, 5) + max(s.@F@, i) * 2\n",
 "slice_len": "  for i in 0..a[2]:\n    let part = xs[0..s.@F@ % 9]\n    t += part.len + i\n",
 "par_field": "  var out = [0] * 8\n  for i in 0..8:\n    out[i] = s.@F@ - 5 - i\n  t = out[7]\n",
}
TAIL = '  print("{t}")\n'
FN = "fn twice(x: Int) -> Int:\n  return x * 2\n\n"
out = sys.argv[1]
for name, b in BODY.items():
    for f in ("len", "ln"):
        src = (FN if "twice" in b else "") + HEAD + b + TAIL
        open(os.path.join(out, name + "." + f + ".vu"), "w").write(src.replace("@F@", f))
print(len(BODY), "programs, twice")
