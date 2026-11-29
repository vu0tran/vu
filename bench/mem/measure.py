#!/usr/bin/env python3
# m.py N ARGS -- bin1 bin2 ... : alternated runs; median wall, min instructions, max rss
import sys, subprocess, re, statistics, hashlib
n = int(sys.argv[1]); i = sys.argv.index('--'); args = sys.argv[2:i]; bins = sys.argv[i+1:]
res = {b: [] for b in bins}
outs = {}
for r in range(n):
    for b in bins:
        p = subprocess.run(['/usr/bin/time', '-l', b] + args, capture_output=True)
        e = p.stderr.decode(errors='replace')
        wall = float(re.search(r'([\d.]+) real', e).group(1))
        ins = int(re.search(r'(\d+)\s+instructions retired', e).group(1))
        rss = int(re.search(r'(\d+)\s+maximum resident set size', e).group(1))
        res[b].append((wall, ins, rss))
        h = hashlib.md5(p.stdout).hexdigest()
        outs.setdefault(b, h)
        if outs[b] != h: print("OUTPUT CHANGED", b)
hs = set(outs.values())
print("outputs identical" if len(hs) == 1 else "OUTPUTS DIFFER: " + str(outs))
for b in bins:
    w = statistics.median(x[0] for x in res[b]); ins = min(x[1] for x in res[b]); rss = max(x[2] for x in res[b])
    print(f"{'/'.join(b.split('/')[-2:]):24s} wall {w:7.3f}s  ins {ins/1e9:8.3f}G  rss {rss/1048576:8.1f}MB")
