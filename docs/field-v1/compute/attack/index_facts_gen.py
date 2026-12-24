# index_facts_gen.py OUT: bench/field's picker with one change each, built to break "a name that indexed a list is a
# valid position" and "a loop over a fixed list yields one of its values". The base and the new
# compiler must agree on what each prints and how it ends, on the same input.
import os, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..")
SRC = open(os.path.join(ROOT, "bench/field/cases/picker/app.vu")).read()
os.chdir(sys.argv[1])   # (the folder the programs and the input are written to)
HELP = '''fn bump(var p: Int) -> Int:
  p = 9223372036854775803
  return 1

fn fill(var q: [Int]):
  q.push(9223372036854775803)

'''
A = "    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    queue.push(pos)\n"
assert A in SRC
HUGE = "9223372036854775803"
def body(new): return HELP + SRC.replace(A, new)
V = {
 "as_it_is": SRC,
 "reassigned": body(f"    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    let keep = pos\n    if rev == n + 4: pos = {HUGE}\n    queue.push(pos)\n    pos = keep\n"),
 "reassigned_straight": body(f"    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    let keep = pos\n    pos = {HUGE} if rev == n + 4 else keep\n    queue.push(pos)\n    pos = keep\n"),
 "reassigned_in_while": body(f"    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    let keep = pos\n    var j = 0\n    while j < 3:\n      j += 1\n      if j == 2 and rev == n + 4: pos = {HUGE}\n    queue.push(pos)\n    pos = keep\n"),
 "bumped_after": body("    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    let keep = pos\n    if rev == n + 4: total += bump(&pos)\n    queue.push(pos)\n    pos = keep\n"),
 "bumped_by_the_store": body("    let keep = pos\n    seen[pos] = rev\n    dist[pos] = bump(&pos) - 1\n    queue.truncate(0)\n    if rev != n + 4: pos = keep\n    queue.push(pos)\n    pos = keep\n"),
 "index_in_a_branch_not_taken": body(f"    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    let far = {HUGE} if rev == n + 4 else pos\n    if rev == 0 - 1: seen[far] = rev\n    queue.push(far)\n"),
 "index_in_a_loop_of_no_passes": body(f"    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    let far = {HUGE} if rev == n + 4 else pos\n    var j = 0\n    while j < 0:\n      seen[far] = rev\n      j += 1\n    queue.push(far)\n"),
 "pushed_before_the_index": body(f"    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    let far = {HUGE} if rev == n + 4 else pos\n    queue.push(far)\n    if rev == 0 - 1: seen[far] = rev\n"),
 "compound_store_not_run": body(f"    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    let far = {HUGE} if rev == n + 4 else pos\n    if rev == 0 - 1: seen[far] += rev\n    queue.push(far)\n"),
 "filled_by_a_function": body("    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    if rev == n + 4: fill(&queue)\n    queue.push(pos)\n"),
 "huge_literal_pushed": body(f"    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    if rev == n + 4: queue.push({HUGE})\n    queue.push(pos)\n"),
 "store_that_can_fail": body("    seen[pos] = (int(\"x\") else rev)\n    dist[pos] = 0\n    queue.truncate(0)\n    queue.push(pos)\n"),
 "position_out_of_range": body("    if rev == n + 4: pos = n + 7\n    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    queue.push(pos)\n"),
 "negative_position": body("    if rev == n + 4: pos = 0 - 3\n    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    queue.push(pos)\n"),
 # the steps: one far outside any box, the most negative w's negation, an element that is a var
 "huge_step": SRC.replace("  let steps = [-w, w, -1, 1]\n", "  let far = w * 768614336404564650\n  let steps = [-w, w, -1, far]\n"),
 "huge_negative_step": SRC.replace("  let steps = [-w, w, -1, 1]\n", "  let far = 0 - w * 768614336404564650\n  let steps = [far, w, -1, 1]\n"),
 "step_past_the_box": SRC.replace("  let steps = [-w, w, -1, 1]\n", "  let far = w * 6004799503160662\n  let steps = [-w, w, -1, far]\n"),
 "var_step": SRC.replace("  let steps = [-w, w, -1, 1]\n", "  var far = 1\n  let steps = [-w, w, -1, far]\n  far = w * 768614336404564650\n"),
 "var_steps": SRC.replace("  let steps = [-w, w, -1, 1]\n", "  var steps = [-w, w, -1, 1]\n  steps[3] = w * 768614336404564650\n"),
 # a map of the same shape of use: its keys are any Int
 "map_keys": HELP + SRC.replace("  var seen = [0] * n\n", "  var seen: {Int: Int} = {}\n  for i in 0..n: seen[i] = 0\n").replace(A, f"    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    let far = {HUGE} if rev == n + 4 else pos\n    seen[far] = rev\n    queue.push(far)\n"),
}
for name, src in V.items():
    assert name == "as_it_is" or src != SRC, name
    open(name + ".vu", "w").write(src)
# the input: a 12 by 12 grid with walls around it and a few inside, then 40 cells to reach
w = 12; cells = [0] * (w * w)
for i in range(w):
    for j in (i, w * (w - 1) + i, i * w, i * w + w - 1): cells[j] = 1
for j in (40, 41, 42, 66, 78, 90, 91): cells[j] = 1
free = [i for i, c in enumerate(cells) if c == 0]
goals = [free[(i * 37 + 5) % len(free)] for i in range(40)]
open("in.txt", "w").write(" ".join(map(str, [w, w] + cells + goals)) + "\n")
print(len(V), "programs")

V2 = {
 "added_to": body(f"    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    let keep = pos\n    if rev == n + 4: pos += {HUGE} - pos\n    queue.push(pos)\n    pos = keep\n"),
 "swapped_in": body(f"    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    let keep = pos\n    var far = {HUGE}\n    if rev == n + 4: swap(&pos, &far)\n    queue.push(pos)\n    pos = keep\n"),
 "element_stored": body(f"    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    queue.push(pos)\n    if rev == n + 4: queue[0] = {HUGE}\n"),
 "queue_replaced": body(f"    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    queue.push(pos)\n    if rev == n + 4: queue = [{HUGE}]\n"),
 "elements_changed_in_a_loop": body(f"    seen[pos] = rev\n    dist[pos] = 0\n    queue.truncate(0)\n    queue.push(pos)\n    if rev == n + 4:\n      for var q in queue: q = {HUGE}\n"),
}
for name, src in V2.items():
    assert src != SRC, name
    open(name + ".vu", "w").write(src)
print(len(V2), "more")
