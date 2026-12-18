"""Picks one shard's share of a suite's tests by their measured times, so the shards take about as long
as each other (dealing every Nth test left them 2-3x apart: run_differential's three in CI's gate took
1716, 926 and 600 s).

  python3 shard.py SUITE I N < names   prints the names (one per line, in their input order) of shard I/N

The times are tests/shard_times/SUITE.tsv (name TAB seconds; tools/shard_times.py writes them from a
CI gate's logs). A name without a time counts as the median. Longest first, each into the shard with
the least so far (ties: the lower shard, then the name), so every shard computes the same split. With
no times file it exits 3 and the suite deals its tests as before.
"""
import os, sys

def main():
    suite, si, sn = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shard_times", suite + ".tsv")
    if not os.path.exists(path) or sn < 1 or not 1 <= si <= sn:
        sys.exit(3)
    t = {}
    for line in open(path):
        if line.startswith("#") or "\t" not in line:
            continue
        name, sec = line.rstrip("\n").split("\t")[:2]
        t[name] = float(sec)
    names = [l.rstrip("\n") for l in sys.stdin if l.strip()]
    known = sorted(t[n] for n in names if n in t)
    med = known[len(known) // 2] if known else 1.0
    order = sorted(set(names), key=lambda n: (-t.get(n, med), n))
    load = [0.0] * sn
    mine = set()
    for n in order:
        b = min(range(sn), key=lambda i: (load[i], i))
        load[b] += t.get(n, med)
        if b == si - 1:
            mine.add(n)
    for n in names:
        if n in mine:
            print(n)
            mine.discard(n)

main()
