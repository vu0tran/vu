"""Runs each variant of one program RUNS times (round-robin, so machine load hits them alike) and prints
the median loop time (each program times its loop, to stderr), median wall time and instructions retired
(macOS /usr/bin/time -l; blank elsewhere), and checks that the outputs are identical.
Usage: python3 bench.py RUNS PROG [NAME=VALUE ...]   (PROG: mm, tr, addt, stc, str, fw; NAME=VALUE: the
environment, such as N=100 REPS=1000), from this directory after build.sh. VARIANTS=main,vu limits the
variants (default main,vu,rs,go)."""
import os, re, statistics, subprocess, sys
runs, prog = int(sys.argv[1]), sys.argv[2]
env = dict(a.split('=', 1) for a in sys.argv[3:])
mac = sys.platform == 'darwin'
names = [prog + '_' + v for v in os.environ.get('VARIANTS', 'main,vu,rs,go').split(',')]
names = [n for n in names if os.path.exists('out/' + n)]
res = {n: {'loop': [], 'ins': [], 'out': set()} for n in names}
for r in range(runs):
    for n in names:
        cmd = ['/usr/bin/time', '-l', 'out/' + n] if mac else ['out/' + n]
        p = subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, **env})
        assert p.returncode == 0, (n, p.stderr)
        res[n]['out'].add(p.stdout.strip())
        res[n]['loop'].append(float(re.search(r'loop ([0-9.]+)', p.stderr).group(1)))
        m = re.search(r'(\d+)\s+instructions retired', p.stderr)
        if m: res[n]['ins'].append(int(m.group(1)))
base = statistics.median(res[names[0]]['loop'])
print(f"{prog} {' '.join(sys.argv[3:])}  (load {os.getloadavg()[0]:.1f})")
print(f"{'variant':10} {'loop med s':>10} {'x first':>7} {'instr (G)':>9}  output / loop runs")
for n in names:
    d = res[n]
    lm = statistics.median(d['loop'])
    ins = f"{statistics.median(d['ins']) / 1e9:.3f}" if d['ins'] else '-'
    print(f"{n:10} {lm:10.3f} {base / max(lm, 1e-9):7.2f} {ins:>9}  {' | '.join(sorted(d['out']))}  {' '.join(f'{x:.3f}' for x in d['loop'])}")
vu_outs = set().union(*(res[n]['out'] for n in names if n.endswith('_main') or n.endswith('_vu')))
print('main and branch identical' if len(vu_outs) == 1 else f'MAIN AND BRANCH DIFFER: {vu_outs}')
