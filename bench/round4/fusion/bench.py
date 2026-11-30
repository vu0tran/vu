"""Runs out/NAME_{main,vu,rs,go} RUNS times each, alternating, and prints the median wall time,
instructions retired and max RSS (macOS /usr/bin/time -l), checking the outputs are identical.
Usage: python3 bench.py RUNS NAME [ARGS...]   (from this directory, after build.sh)"""
import os, re, statistics, subprocess, sys, time
runs, prog, args = int(sys.argv[1]), sys.argv[2], sys.argv[3:]
names = [prog + '_' + v for v in ('main', 'vu', 'rs', 'go') if os.path.exists('out/' + prog + '_' + v)]
res = {n: {'wall': [], 'ins': [], 'rss': [], 'out': set()} for n in names}
for _ in range(runs):
    for n in names:
        t0 = time.time()
        p = subprocess.run(['/usr/bin/time', '-l', 'out/' + n] + args, capture_output=True, text=True)
        wall = time.time() - t0
        assert p.returncode == 0, (n, p.stderr)
        res[n]['out'].add(p.stdout.strip())
        res[n]['wall'].append(wall)
        res[n]['ins'].append(int(re.search(r'(\d+)\s+instructions retired', p.stderr).group(1)))
        res[n]['rss'].append(int(re.search(r'(\d+)\s+maximum resident set size', p.stderr).group(1)))
outs = set().union(*(res[n]['out'] for n in names))
print(f"{prog} {' '.join(args)}   load {os.getloadavg()[0]:.1f}")
print(f"{'variant':10} {'wall ms':>9} {'instr (M)':>10} {'max RSS MB':>10}")
for n in names:
    d = res[n]
    print(f"{n:10} {statistics.median(d['wall']) * 1000:9.1f} {statistics.median(d['ins']) / 1e6:10.1f} {statistics.median(d['rss']) / 1048576:10.1f}")
print('outputs identical' if len(outs) == 1 else f'OUTPUTS DIFFER: {outs}')
