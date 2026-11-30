"""Runs each variant of one program RUNS times (round-robin, so machine load hits them alike) and prints
the median wall time and instructions retired (macOS /usr/bin/time -l; blank elsewhere), and checks
that the outputs are identical.
Usage: python3 bench.py RUNS PROG [NAME=VALUE ...]   (PROG: outlier, heavy, rows, worst; NAME=VALUE: the
environment, such as N=100), from this directory after build.sh."""
import os, re, statistics, subprocess, sys, time
runs, prog = int(sys.argv[1]), sys.argv[2]
env = dict(a.split('=', 1) for a in sys.argv[3:])
env.setdefault('GOMAXPROCS', '1')
mac = sys.platform == 'darwin'
names = [prog + '_' + v for v in os.environ.get('VARIANTS', 'main,vu,rs,go').split(',')]
names = [n for n in names if os.path.exists('out/' + n)]
res = {n: {'wall': [], 'ins': [], 'out': set()} for n in names}
for r in range(runs):
    for n in names:
        cmd = ['/usr/bin/time', '-l', 'out/' + n] if mac else ['out/' + n]
        t0 = time.time()
        p = subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, **env})
        wall = time.time() - t0
        assert p.returncode == 0, (n, p.stderr)
        res[n]['out'].add(p.stdout.strip())
        res[n]['wall'].append(wall)
        m = re.search(r'(\d+)\s+instructions retired', p.stderr)
        if m: res[n]['ins'].append(int(m.group(1)))
outs = set().union(*(res[n]['out'] for n in names))
print(f"{prog} {' '.join(sys.argv[3:])}  (load {os.getloadavg()[0]:.1f})")
print(f"{'variant':12} {'wall med s':>10} {'instr (M)':>11}  runs")
for n in names:
    d = res[n]
    ins = f"{statistics.median(d['ins']) / 1e6:.1f}" if d['ins'] else '-'
    print(f"{n:12} {statistics.median(d['wall']):10.4f} {ins:>11}  {' '.join(f'{x:.3f}' for x in d['wall'])}")
print('outputs identical' if len(outs) == 1 else f'OUTPUTS DIFFER: {outs}', '|', next(iter(outs)) if len(outs) == 1 else '')
