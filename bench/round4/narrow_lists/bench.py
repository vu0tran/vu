"""Runs each variant of one program RUNS times (round-robin, so machine load hits them alike) and prints
the median time of its timed part (each program times it, to stderr), the median wall time, and the
median instructions retired and maximum resident memory (macOS /usr/bin/time -l), and checks that
every variant printed the same thing.
Usage: python3 bench.py RUNS PROG [NAME=VALUE ...]   (PROG: sum, hist, gather, sort, graph; NAME=VALUE:
the environment, such as N=100000 REPS=100), from this directory after build.sh. VARIANTS=main,vu
limits the variants (default main,vu,rs,go)."""
import os, re, statistics, subprocess, sys, time
runs, prog = int(sys.argv[1]), sys.argv[2]
env = dict(a.split('=', 1) for a in sys.argv[3:])
variants = os.environ.get('VARIANTS', 'main,vu,rs,go').split(',')
names = [prog + '_' + v for v in variants if os.path.exists('out/' + prog + '_' + v)]
res = {n: {'part': [], 'wall': [], 'ins': [], 'rss': [], 'out': set()} for n in names}
for r in range(runs):
    for n in names:
        t0 = time.time()
        p = subprocess.run(['/usr/bin/time', '-l', 'out/' + n], capture_output=True, text=True, env={**os.environ, **env})
        wall = time.time() - t0
        assert p.returncode == 0, (n, p.stderr)
        res[n]['out'].add(p.stdout.strip())
        res[n]['part'].append(float(re.search(r'([0-9.]+) s\n', p.stderr).group(1)))
        res[n]['wall'].append(wall)
        res[n]['ins'].append(int(re.search(r'(\d+)\s+instructions retired', p.stderr).group(1)))
        res[n]['rss'].append(int(re.search(r'(\d+)\s+maximum resident set size', p.stderr).group(1)))
outs = set().union(*(res[n]['out'] for n in names))
base = statistics.median(res[names[0]]['part'])
print(f"{prog} {' '.join(sys.argv[3:])}   (load {os.getloadavg()[0]:.1f})")
print(f"{'variant':12} {'part med s':>10} {'x first':>7} {'wall med s':>10} {'instr (G)':>9} {'RSS MB':>7}  part runs")
for n in names:
    d = res[n]
    pm = statistics.median(d['part'])
    print(f"{n:12} {pm:10.3f} {base / max(pm, 1e-9):7.2f} {statistics.median(d['wall']):10.2f} {statistics.median(d['ins']) / 1e9:9.3f} {statistics.median(d['rss']) / 2**20:7.0f}  {' '.join(f'{x:.3f}' for x in d['part'])}")
print('outputs identical' if len(outs) == 1 else f'OUTPUTS DIFFER: {outs}', '|', next(iter(outs)) if len(outs) == 1 else '')
