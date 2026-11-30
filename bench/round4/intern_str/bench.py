"""Runs PROG's variants RUNS times each, alternating (so the machine's load hits them alike), with
out/INPUT on stdin, and prints the medians of the timed part (stderr "timed"), the wall time and the
instructions retired (macOS /usr/bin/time -l), and whether every variant printed the same thing.
Usage: python3 bench.py RUNS PROG INPUT [--only main,br]   (from this directory, after build.sh)"""
import os, re, statistics, subprocess, sys
runs, prog, inp = int(sys.argv[1]), sys.argv[2], sys.argv[3]
only = sys.argv[sys.argv.index('--only') + 1].split(',') if '--only' in sys.argv else None
variants = [v for v in ['main', 'br', 'rs', 'go'] if os.path.exists(f'out/{prog}_{v}') and (only is None or v in only)]
res = {v: {'timed': [], 'wall': [], 'ins': [], 'out': set()} for v in variants}
for _ in range(runs):
    for v in variants:
        with open('out/' + inp, 'rb') as f:
            p = subprocess.run(['/usr/bin/time', '-l', f'out/{prog}_{v}'], stdin=f, capture_output=True, text=True)
        assert p.returncode == 0, (v, p.stderr)
        d = res[v]
        d['out'].add(p.stdout.strip())
        d['timed'].append(float(re.search(r'timed ([0-9.]+)', p.stderr).group(1)))
        d['wall'].append(float(re.search(r'([0-9.]+) real', p.stderr).group(1)))
        d['ins'].append(int(re.search(r'(\d+)\s+instructions retired', p.stderr).group(1)))
outs = set().union(*(res[v]['out'] for v in variants))
print(f"{prog} < {inp}   (load {os.getloadavg()[0]:.1f})")
print(f"{'variant':8} {'timed s':>8} {'wall s':>7} {'instr M':>9}  timed runs")
for v in variants:
    d = res[v]
    print(f"{v:8} {statistics.median(d['timed']):8.4f} {statistics.median(d['wall']):7.3f} {statistics.median(d['ins']) / 1e6:9.1f}  {' '.join(f'{x:.4f}' for x in d['timed'])}")
print('outputs identical:' if len(outs) == 1 else f'OUTPUTS DIFFER: {outs}', next(iter(outs)) if len(outs) == 1 else '')
