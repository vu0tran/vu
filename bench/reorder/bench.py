"""Runs variants RUNS times, round-robin (so the machine's load hits them alike), and prints the
median lookup-loop time (each program prints it to stderr), the median wall time, the median
instructions retired (macOS /usr/bin/time -l) and whether every Vu variant printed the same thing (Rust's output is shown beside: its Float sums
are in order, so their last digits differ).
Usage: python3 bench.py RUNS NAME=CMD[@ENV=V,ENV=V] ...   (CMD a binary; ENV applies to that variant)
Common settings for all variants come from the environment (N, Q, ...)."""
import os, re, statistics, subprocess, sys, time
runs = int(sys.argv[1])
vs = []
for a in sys.argv[2:]:
    name, rest = a.split('=', 1)
    cmd, _, envs = rest.partition('@')
    env = dict(e.split('=', 1) for e in envs.split(',') if e)
    vs.append((name, cmd.split(), env))
mac = sys.platform == 'darwin'
res = {n: {'loop': [], 'wall': [], 'ins': [], 'out': set()} for n, _, _ in vs}
for r in range(runs):
    for n, cmd, env in vs:
        full = (['/usr/bin/time', '-l'] if mac else []) + cmd
        t0 = time.time()
        p = subprocess.run(full, capture_output=True, text=True, env={**os.environ, **env})
        wall = time.time() - t0
        assert p.returncode == 0, (n, p.stderr[-2000:])
        res[n]['out'].add(p.stdout.strip())
        m = re.search(r'loop ([0-9.]+)', p.stderr)
        res[n]['loop'].append(float(m.group(1)) if m else wall)
        res[n]['wall'].append(wall)
        m = re.search(r'(\d+)\s+instructions retired', p.stderr)
        if m: res[n]['ins'].append(int(m.group(1)))
outs = set().union(*(res[n]['out'] for n, _, _ in vs if not n.startswith('rust')))
routs = set().union(set(), *(res[n]['out'] for n, _, _ in vs if n.startswith('rust')))
base = statistics.median(res[vs[0][0]]['loop'])
print(f"{'variant':14} {'loop med s':>10} {'x first':>7} {'wall med s':>10} {'instr (G)':>9}  loop runs")
for n, _, _ in vs:
    d = res[n]
    lm = statistics.median(d['loop'])
    ins = f"{statistics.median(d['ins']) / 1e9:.2f}" if d['ins'] else '-'
    print(f"{n:14} {lm:10.3f} {base / lm:7.2f} {statistics.median(d['wall']):10.2f} {ins:>9}  {' '.join(f'{x:.3f}' for x in d['loop'])}")
print('Vu outputs identical' if len(outs) == 1 else f'OUTPUTS DIFFER: {outs}', '|', next(iter(outs)) if len(outs) == 1 else '', '| rust:', ' '.join(routs) or '-')
