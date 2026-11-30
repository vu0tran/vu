"""Runs PROG's variants RUNS times each, round-robin (so the machine's load hits them alike), and
prints the median timed loop, the median wall time, the median instructions retired (macOS
/usr/bin/time -l) and whether every variant printed the same thing.
Usage: python3 bench.py RUNS PROG [NAME=VALUE...] [--only a,b]   (PROG: dict, join or wc; the
NAME=VALUEs go to the environment: N, Q, P, D, W), from this directory after build.sh.
Variants: main (origin/main's vuc), vu (this branch), rs (Rust, std's SipHash), rsfnv (Rust, FNV-1a),
go (Go's map[string]int)."""
import os, re, statistics, subprocess, sys
runs, prog = int(sys.argv[1]), sys.argv[2]
env = dict(a.split('=', 1) for a in sys.argv[3:] if '=' in a)
only = None
if '--only' in sys.argv: only = sys.argv[sys.argv.index('--only') + 1].split(',')
variants = [('main', prog + '_main', {}), ('vu', prog + '_vu', {}), ('rs', prog + '_rs', {'FAST': '0'}),
            ('rsfnv', prog + '_rs', {'FAST': '1'}), ('go', prog + '_go', {})]
variants = [v for v in variants if os.path.exists('out/' + v[1]) and (only is None or v[0] in only)]
res = {v[0]: {'loop': [], 'wall': [], 'ins': [], 'rss': [], 'out': set()} for v in variants}
for r in range(runs):
    for name, binary, e in variants:
        p = subprocess.run(['/usr/bin/time', '-l', 'out/' + binary], capture_output=True, text=True,
                           env={**os.environ, **env, **e})
        assert p.returncode == 0, (name, p.stderr)
        d = res[name]
        d['out'].add(p.stdout.strip())
        d['loop'].append(float(re.search(r'lookup loop ([0-9.]+)', p.stderr).group(1)))
        d['wall'].append(float(re.search(r'([0-9.]+) real', p.stderr).group(1)))
        d['ins'].append(int(re.search(r'(\d+)\s+instructions retired', p.stderr).group(1)))
        d['rss'].append(int(re.search(r'(\d+)\s+maximum resident set size', p.stderr).group(1)))
outs = set().union(*(res[v[0]]['out'] for v in variants))
base = statistics.median(res[variants[0][0]]['loop'])
print(f"{prog} {' '.join(f'{k}={v}' for k, v in env.items())}")
print(f"{'variant':8} {'loop s':>7} {'x first':>7} {'wall s':>7} {'instr G':>8} {'RSS MB':>7}  loop runs")
for name, _, _ in variants:
    d = res[name]
    lm = statistics.median(d['loop'])
    print(f"{name:8} {lm:7.3f} {base / lm:7.2f} {statistics.median(d['wall']):7.2f} {statistics.median(d['ins']) / 1e9:8.3f} {statistics.median(d['rss']) / 1048576:7.0f}  {' '.join(f'{x:.3f}' for x in d['loop'])}")
print('outputs identical:' if len(outs) == 1 else f'OUTPUTS DIFFER: {outs}', next(iter(outs)) if len(outs) == 1 else '')
