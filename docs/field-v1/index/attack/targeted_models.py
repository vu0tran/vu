# The targeted tests of the index values pass (tests/targeted/7015..7027) with Python models of the
# same programs: `targeted_models.py OUT` writes OUT/N_name.vu, each with the expected line its model
# computed (a panic's message is the one the checked index gives).
import sys, os

V = '''fn v(s: Str) -> Int:
  return int(s) else 0

'''
def lcg(x): return (x * 1103515245 + 12345) % 2147483648

class Panic(Exception): pass
def at(xs, i):
    if i < 0 or i >= len(xs): raise Panic("index %d out of bounds for a list of length %d" % (i, len(xs)))
    return i

def fill(tpl, a="", b=""): return tpl.replace("@A@", a).replace("@B@", b)

T = []
def test(num, name, attack, src, model):
    T.append((num, name, attack, src, model))

# ---- records read at the same positions on every pass
REC = '''fn main():
  let n = v("40")
  let m = v("300")
  var a: [Int] = [n, m]
  var x = v("7")
  for e in 0..m:
    x = (x * 1103515245 + 12345) % 2147483648
    a.push(x / 65536 % n)
    x = (x * 1103515245 + 12345) % 2147483648
    a.push(x / 65536 % n)
    x = (x * 1103515245 + 12345) % 2147483648
    a.push(x / 65536 % 9 + 1)
@A@  var dist = [0] * n
  var t = 0
  for round in 0..6:
    for e in 0..m:
      let p = 2 + e * 3
      let u = a[p]
      let w = a[p + 1]
      dist[w] = (dist[u] + a[p + 2] + round) % 1009
      t = (t * 31 + dist[w]) % 1000003
@B@  print("{t}")
'''
def rec_model(pre=None, post=None):
    def run():
        n, m = 40, 300
        a = [n, m]; x = 7
        for e in range(m):
            x = lcg(x); a.append(x // 65536 % n)
            x = lcg(x); a.append(x // 65536 % n)
            x = lcg(x); a.append(x // 65536 % 9 + 1)
        if pre: pre(a)
        dist = [0] * n; t = 0
        for rnd in range(6):
            for e in range(m):
                p = 2 + e * 3
                u = a[at(a, p)]; w = a[at(a, p + 1)]
                at(dist, u)
                d = (dist[u] + a[p + 2] + rnd) % 1009
                dist[at(dist, w)] = d
                t = (t * 31 + dist[w]) % 1000003
            if post: post(a, rnd)
        return str(t)
    return run
test(7015, "index_values_records", "indexes read from records at the same positions on every pass of the loop around (dist[a[2 + e * 3]]): tested once before it, the result is the checked loop's",
     fill(REC, "", ""), rec_model())
def bad_last(a): a[2 + 3 * 299] = 40
test(7016, "index_values_records_past_end", "one record's index is the list's length, in the last record: the test before the loop finds it, the checked copy runs and panics where the index is used",
     fill(REC, '  a[2 + 3 * 299] = v("40")\n', ""), rec_model(bad_last))
def bad_neg(a): a[2 + 3 * 150 + 1] = -1
test(7017, "index_values_records_negative", "one record's index is -1 (a sentinel in the middle of the input): never read as an unsigned in-range value",
     fill(REC, '  a[2 + 3 * 150 + 1] = v("-1")\n', ""), rec_model(bad_neg))
def bad_wide(a): a[2 + 3 * 11] = 1 << 40
test(7018, "index_values_records_wide", "one record's index is 2^40, which widens the list's elements to 8 bytes: the test reads the list at the width it has",
     fill(REC, '  a[2 + 3 * 11] = v("1099511627776")\n', ""), rec_model(bad_wide))
def store_later(a, rnd):
    if rnd == 2: a[2 + 3 * 7] = 40
test(7019, "index_values_list_stored_into", "the list the indexes are read from is stored into between passes (an index past the end, in the third pass): its elements aren't tested before the loop, and the fourth pass panics",
     fill(REC, "", '    if round == 2: a[2 + 3 * 7] = v("40")\n'), rec_model(None, store_later))

# ---- a list of lists of indexes
ROWS = '''fn main():
  let n = v("40")
  let m = v("300")
  var adj: [[Int]] = []
  for i in 0..n: adj.push([])
  var x = v("11")
  for e in 0..m:
    x = (x * 1103515245 + 12345) % 2147483648
    let u = x / 65536 % n
    x = (x * 1103515245 + 12345) % 2147483648
    adj[u].push(x / 65536 % n)
@A@  var val = [1] * n
  var t = 0
  for round in 0..5:
    var seen = [0] * n
    for u in 0..n:
      for w in adj[u]:
        seen[w] += val[u]
        val[w] = (val[w] + seen[w] + round) % 1009
    for u in 0..n: t = (t * 31 + val[u] + seen[u]) % 1000003
  print("{t}")
'''
def rows_model(pre=None):
    def run():
        n, m = 40, 300
        adj = [[] for _ in range(n)]; x = 11
        for e in range(m):
            x = lcg(x); u = x // 65536 % n
            x = lcg(x); adj[u].append(x // 65536 % n)
        if pre: pre(adj)
        val = [1] * n; t = 0
        for rnd in range(5):
            seen = [0] * n
            for u in range(n):
                for w in adj[u]:
                    at(seen, w)
                    seen[w] += val[u]
                    val[w] = (val[w] + seen[w] + rnd) % 1009
            for u in range(n): t = (t * 31 + val[u] + seen[u]) % 1000003
        return str(t)
    return run
test(7020, "index_values_rows", "indexes that are the elements of a list of lists (for w in adj[u]: seen[w]), into a list of the function and one made on every pass: every row tested once before the loop",
     fill(ROWS, ""), rows_model())
def rows_bad(adj): adj[39].append(40)
test(7021, "index_values_rows_past_end", "the last row's last element is the indexed lists' length: the test finds it and the checked copy panics at the use",
     fill(ROWS, '  adj[n - 1].push(v("40"))\n'), rows_model(rows_bad))

# ---- positions that step with the loop's own counter, lists made in the loop, an offset
TOP = '''fn main():
  let n = v("30")
  let m = v("200")
  let q = v("25")
  var a: [Int] = [n, m]
  var x = v("5")
  for e in 0..m:
    x = (x * 1103515245 + 12345) % 2147483648
    a.push(x / 65536 % 100)
    x = (x * 1103515245 + 12345) % 2147483648
    a.push(x / 65536 % n)
    x = (x * 1103515245 + 12345) % 2147483648
    a.push(x / 65536 % n)
    x = (x * 1103515245 + 12345) % 2147483648
    a.push(x / 65536 % 50 + 50)
  let end = 2 + m * 4
  for i in 0..q:
    x = (x * 1103515245 + 12345) % 2147483648
    a.push(x / 65536 % n)
    x = (x * 1103515245 + 12345) % 2147483648
    a.push(x / 65536 % n)
    a.push(i % 7)
@A@  var t = 0
  for k in 0..q:
    let p = end + 3 * k
    let src = a[p]
    let dst = a[p + 1]
    var eta = [-1] * n
    var legs = [-1] * (n + 2)
    eta[src] = a[p + 2]
    legs[src + 2] = 0
    for i in 0..a[1]:
      let j = 2 + 4 * i
      let dep = a[j]
      if eta[dst] >= 0 and dep >= eta[dst] + 40: break
      let u = a[j + 1]
      if eta[u] < 0 or eta[u] > dep: continue
      let w = a[j + 2]
      let arrival = a[j + 3]
      if eta[w] < 0 or arrival < eta[w]:
        eta[w] = arrival
        legs[w + 2] = legs[2 + u] + 1
    t = (t * 31 + eta[dst] + legs[dst + 2] + 2) % 1000003
  print("{t}")
'''
def top_model(pre=None):
    def run():
        n, m, q = 30, 200, 25
        a = [n, m]; x = 5
        for e in range(m):
            x = lcg(x); a.append(x // 65536 % 100)
            x = lcg(x); a.append(x // 65536 % n)
            x = lcg(x); a.append(x // 65536 % n)
            x = lcg(x); a.append(x // 65536 % 50 + 50)
        end = 2 + m * 4
        for i in range(q):
            x = lcg(x); a.append(x // 65536 % n)
            x = lcg(x); a.append(x // 65536 % n)
            a.append(i % 7)
        if pre: pre(a, end)
        t = 0
        for k in range(q):
            p = end + 3 * k
            src = a[p]; dst = a[p + 1]
            eta = [-1] * n; legs = [-1] * (n + 2)
            eta[at(eta, src)] = a[p + 2]
            legs[at(legs, src + 2)] = 0
            for i in range(a[1]):
                j = 2 + 4 * i
                dep = a[j]
                at(eta, dst)
                if eta[dst] >= 0 and dep >= eta[dst] + 40: break
                u = a[j + 1]
                at(eta, u)
                if eta[u] < 0 or eta[u] > dep: continue
                w = a[j + 2]; arrival = a[j + 3]
                at(eta, w)
                if eta[w] < 0 or arrival < eta[w]:
                    eta[w] = arrival
                    at(legs, w + 2); at(legs, 2 + u)
                    legs[w + 2] = legs[2 + u] + 1
            at(eta, dst); at(legs, dst + 2)
            t = (t * 31 + eta[dst] + legs[dst + 2] + 2) % 1000003
        return str(t)
    return run
test(7022, "index_values_outer_counter", "indexes read at positions that step with the loop's own counter (src = a[end + 3 * k]) and with a loop inside (u = a[2 + 4 * i + 1]), into lists made on every pass as [x] * n and [x] * (n + 2), the second at v + 2",
     fill(TOP, ""), top_model())
def top_bad(a, end): a[end + 3 * 24 + 1] = 30
test(7023, "index_values_outer_counter_past_end", "the last query's index is the made lists' length: the test over the queries finds it, and the last pass panics in the checked copy after 24 good ones",
     fill(TOP, '  a[end + 3 * 24 + 1] = v("30")\n'), top_model(top_bad))
def top_bad_off(a, end): a[2 + 4 * 199 + 2] = 29; a[2 + 4 * 199 + 1] = 28
test(7024, "index_values_offset_reach", "an index of n - 1 is in range for eta[w] and for legs[w + 2] (n + 2 long): the test's limit for an offset use is the length less the offset, and nothing panics",
     fill(TOP, '  a[2 + 4 * 199 + 2] = n - 1\n  a[2 + 4 * 199 + 1] = n - 2\n'), top_model(top_bad_off))

# ---- a whole list of indexes; a list read for more than indexes
WHOLE = '''fn main():
  let n = v("40")
  let m = v("300")
  var idx: [Int] = []
  var x = v("3")
  for e in 0..m:
    x = (x * 1103515245 + 12345) % 2147483648
    idx.push(x / 65536 % n)
@A@  var dist = [0] * n
  var t = 0
  for round in 0..6:
    for e in 0..m:
      let w = idx[(e * 7 + round) % m]
      dist[w] = (dist[w] + round + e) % 1009
    for w in idx: t = (t * 31 + dist[w]) % 1000003
@B@  print("{t}")
'''
def whole_model(pre=None, extra=False):
    def run():
        n, m = 40, 300
        idx = []; x = 3
        for e in range(m):
            x = lcg(x); idx.append(x // 65536 % n)
        if pre: pre(idx)
        dist = [0] * n; t = 0
        for rnd in range(6):
            for e in range(m):
                w = idx[(e * 7 + rnd) % m]
                at(dist, w)
                dist[w] = (dist[w] + rnd + e) % 1009
            for w in idx:
                at(dist, w)
                t = (t * 31 + dist[w]) % 1000003
            if extra: t = (t + idx[rnd] * 3) % 1000003
        return str(t)
    return run
test(7025, "index_values_whole_list", "a list the loop reads only for indexes, at any position and in a for-in: all of it tested once before the loop",
     fill(WHOLE, "", ""), whole_model())
def whole_bad(idx): idx[299] = 40
test(7026, "index_values_whole_list_past_end", "its last element is the indexed list's length: the checked copy panics where it is used",
     fill(WHOLE, '  idx[m - 1] = v("40")\n', ""), whole_model(whole_bad))
test(7027, "index_values_list_read_otherwise", "the list is also read for a value that isn't an index (t += idx[round] * 3): the result is the same whether or not all of it is tested",
     fill(WHOLE, "", '    t = (t + idx[round] * 3) % 1000003\n'), whole_model(None, True))

def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for num, name, attack, src, model in T:
        try: exp = "output " + model()
        except Panic as e: exp = "panic " + str(e)
        with open(os.path.join(out, "%d_%s.vu" % (num, name)), "w") as f:
            f.write("# attack: " + attack + "\n# expect: " + exp + "\n" + V + src)
        print(num, name, exp)

main()
