#!/usr/bin/env python3
"""bench.py RUNS name=ENV:binary ... : runs every variant RUNS times, round-robin, and prints the
medians of the program's own 'lookup loop' time (stderr), the whole run's wall time, instructions
retired and max RSS (/usr/bin/time -l, macOS), and whether every run printed the same thing.
ENV is K/V pairs separated by commas (N/1000000,Q/4000000), or empty. Example:
  python3 bench.py 5 main=:out/tl_main vu=:out/tl_vu rust=:out/tl_rs go=:out/tl_go"""
import sys, subprocess, os, re, statistics
runs = int(sys.argv[1])
vs = []
for a in sys.argv[2:]:
    name, rest = a.split('=', 1)
    env, binary = rest.rsplit(':', 1)
    e = dict(os.environ)
    for kv in env.split(','):
        if kv:
            k, v = kv.split('/', 1)
            e[k] = v
    vs.append((name, e, binary))
res = {n: [] for n, _, _ in vs}
outs = {}
for r in range(runs):
    for name, e, b in vs:
        p = subprocess.run(['/usr/bin/time', '-l', b], env=e, capture_output=True, text=True)
        m = re.search(r'lookup loop ([\d.]+) s', p.stderr)
        rl = re.search(r'relayout.*?([\d.]+) s', p.stderr)
        ins = re.search(r'(\d+)\s+instructions retired', p.stderr)
        rss = re.search(r'(\d+)\s+maximum resident', p.stderr)
        wall = re.search(r'([\d.]+) real', p.stderr)
        res[name].append((float(m.group(1)) if m else -1, float(rl.group(1)) if rl else 0, int(ins.group(1)) if ins else 0, int(rss.group(1)) if rss else 0, float(wall.group(1))))
        outs.setdefault(p.stdout, []).append(name)
for name, _, _ in vs:
    xs = res[name]
    med = lambda i: statistics.median(x[i] for x in xs)
    print(f"{name:20s} loop {med(0):.3f}  relayout {med(1):.3f}  wall {med(4):.2f}  ins {med(2)/1e9:.2f} G  rss {med(3)/1e6:.0f} MB   loops {[x[0] for x in xs]}")
print('outputs identical' if len(outs) == 1 else f'OUTPUTS DIFFER: {outs}')
