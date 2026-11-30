"""Runs each variant of one program RUNS times (round-robin, so machine load hits them alike) and prints
the median loop time (each program times its loop, to stderr), median wall time and instructions retired
(macOS /usr/bin/time -l; blank elsewhere), and checks that the outputs are identical.
Usage: python3 bench.py RUNS PROG [NAME=VALUE ...]   (PROG: in_int, find_str, any_float; NAME=VALUE:
the environment, such as N=20 Q=20000000), from this directory after build.sh. VARIANTS=main,vu
limits the variants (default main,vu,rs,go)."""
import os, re, statistics, subprocess, sys, time
runs, prog = int(sys.argv[1]), sys.argv[2]
env = dict(a.split('=', 1) for a in sys.argv[3:])
mac = sys.platform == 'darwin'
variants = os.environ.get('VARIANTS', 'main,vu,rs,go').split(',')
names = [prog + '_' + v for v in variants if os.path.exists('out/' + prog + '_' + v)]
res = {n: {'loop': [], 'wall': [], 'ins': [], 'out': set()} for n in names}
for r in range(runs):
    for n in names:
        cmd = ['/usr/bin/time', '-l', 'out/' + n] if mac else ['out/' + n]
        t0 = time.time()
        p = subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, **env})
        wall = time.time() - t0
        assert p.returncode == 0, (n, p.stderr)
        res[n]['out'].add(p.stdout.strip())
        res[n]['loop'].append(float(re.search(r'lookup loop ([0-9.]+)', p.stderr).group(1)))
        res[n]['wall'].append(wall)
        m = re.search(r'(\d+)\s+instructions retired', p.stderr)
        if m: res[n]['ins'].append(int(m.group(1)))
outs = set().union(*(res[n]['out'] for n in names))
base = statistics.median(res[names[0]]['loop'])
print(f"{prog} {' '.join(sys.argv[3:])}   load {os.getloadavg()[0]:.1f}")
print(f"{'variant':14} {'loop med s':>10} {'x first':>7} {'wall med s':>10} {'instr (G)':>9}  loop runs")
for n in names:
    d = res[n]
    lm = statistics.median(d['loop'])
    ins = f"{statistics.median(d['ins']) / 1e9:.3f}" if d['ins'] else '-'
    print(f"{n:14} {lm:10.4f} {base / max(lm, 1e-9):7.2f} {statistics.median(d['wall']):10.3f} {ins:>9}  {' '.join(f'{x:.4f}' for x in d['loop'])}")
print('outputs identical' if len(outs) == 1 else f'OUTPUTS DIFFER: {outs}', '|', next(iter(outs)) if len(outs) == 1 else '')
