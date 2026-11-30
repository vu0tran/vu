"""Runs each variant of one program RUNS times (round-robin, so machine load hits them alike) and prints
the median loop time (each program times its loop, to stderr), median wall time and instructions retired
(macOS /usr/bin/time -l; blank elsewhere), and checks that the outputs are identical.
Usage: python3 bench.py RUNS PROG [NAME=VALUE ...]   (PROG: g1, g1h, g2, g2a, g3; NAME=VALUE: the
environment, such as N=100000 REPS=100), from this directory after build.sh. VARIANTS=main,vu limits
the variants (default main,vu,rs,go: origin/main's compiler, this one, the Rust and the Go twins)."""
import os, re, statistics, subprocess, sys, time
runs, prog = int(sys.argv[1]), sys.argv[2]
env = dict(a.split('=', 1) for a in sys.argv[3:])
mac = sys.platform == 'darwin'
rs = {'g1': ('g1_rs', {}), 'g1h': ('g1_rs', {'G1H': '1'}), 'g2': ('g2_rs', {}), 'g2a': ('g2_rs', {'G2A': '1'}), 'g3': ('g3_rs', {})}
go = {'g1': ('g1_go', {}), 'g1h': ('g1_go', {'G1H': '1'}), 'g2': ('g2_go', {}), 'g2a': ('g2_go', {'G2A': '1'}), 'g3': ('g3_go', {})}
variants = os.environ.get('VARIANTS', 'main,vu,rs,go').split(',')
names = []
for v in variants:
    if v == 'rs':
        if prog in rs: names.append((rs[prog][0], rs[prog][1]))
    elif v == 'go':
        if prog in go: names.append((go[prog][0], go[prog][1]))
    else: names.append((prog + '_' + v, {}))
names = [(n, e) for n, e in names if os.path.exists('out/' + n)]
res = {n: {'loop': [], 'wall': [], 'ins': [], 'rss': [], 'out': set()} for n, _ in names}
for r in range(runs):
    for n, extra in names:
        cmd = ['/usr/bin/time', '-l', 'out/' + n] if mac else ['out/' + n]
        t0 = time.time()
        p = subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, **env, **extra})
        wall = time.time() - t0
        assert p.returncode == 0, (n, p.stderr)
        res[n]['out'].add(p.stdout.strip())
        res[n]['loop'].append(float(re.search(r'lookup loop ([0-9.]+)', p.stderr).group(1)))
        res[n]['wall'].append(wall)
        m = re.search(r'(\d+)\s+instructions retired', p.stderr)
        if m: res[n]['ins'].append(int(m.group(1)))
        m = re.search(r'(\d+)\s+maximum resident set size', p.stderr)
        if m: res[n]['rss'].append(int(m.group(1)))
outs = set().union(*(res[n]['out'] for n, _ in names))
base = statistics.median(res[names[0][0]]['loop'])
print(f"{prog} {' '.join(sys.argv[3:])}")
print(f"{'variant':10} {'loop med s':>10} {'x first':>7} {'wall med s':>10} {'instr (G)':>9} {'RSS MB':>7}  loop runs")
for n, _ in names:
    d = res[n]
    lm = statistics.median(d['loop'])
    ins = f"{statistics.median(d['ins']) / 1e9:.3f}" if d['ins'] else '-'
    rss = f"{statistics.median(d['rss']) / 1048576:.0f}" if d['rss'] else '-'
    print(f"{n:10} {lm:10.3f} {base / max(lm, 1e-9):7.2f} {statistics.median(d['wall']):10.2f} {ins:>9} {rss:>7}  {' '.join(f'{x:.3f}' for x in d['loop'])}")
print('outputs identical' if len(outs) == 1 else f'OUTPUTS DIFFER: {outs}', '|', next(iter(outs)) if len(outs) == 1 else '')
