"""Runs variants of one program RUNS times each, round-robin (so machine load hits them alike), and
prints the median wall time, median instructions retired and the largest max RSS (macOS /usr/bin/time
-l), and whether every output was identical. GOMAXPROCS=1 unless set.
Usage: python3 bench.py RUNS NAME [ARGS...]   (from this directory after build.sh: runs out/NAME_main,
out/NAME_br, out/NAME_rs and out/NAME_go with ARGS)
       python3 bench.py RUNS --cmd LABEL=CMD... (each CMD a shell-split command line, run in CWD=$CWD)"""
import os, re, shlex, statistics, subprocess, sys, time
runs = int(sys.argv[1])
env = dict(os.environ)
env.setdefault('GOMAXPROCS', '1')
if sys.argv[2] == '--cmd':
    variants = [(a.split('=', 1)[0], shlex.split(a.split('=', 1)[1])) for a in sys.argv[3:]]
    title = ' '.join(v[0] for v in variants)
else:
    name, args = sys.argv[2], sys.argv[3:]
    here = os.path.dirname(os.path.abspath(__file__))
    variants = [(v, [os.path.join(here, 'out', f'{name}_{v}')] + args) for v in ('main', 'br', 'rs', 'go')
                if os.path.exists(os.path.join(here, 'out', f'{name}_{v}'))]
    title = name + ' ' + ' '.join(args)
cwd = os.environ.get('CWD') or None
res = {v: {'wall': [], 'ins': [], 'rss': [], 'out': set()} for v, _ in variants}
for _ in range(runs):
    for v, cmd in variants:
        t0 = time.time()
        p = subprocess.run(['/usr/bin/time', '-l'] + cmd, capture_output=True, cwd=cwd, env=env)
        res[v]['wall'].append(time.time() - t0)
        res[v]['out'].add(p.stdout)
        err = p.stderr.decode(errors='replace')
        m = re.search(r'(\d+)\s+instructions retired', err)
        if m: res[v]['ins'].append(int(m.group(1)))
        m = re.search(r'(\d+)\s+maximum resident set size', err)
        if m: res[v]['rss'].append(int(m.group(1)))
outs = set().union(*(r['out'] for r in res.values()))
print(f"{title}   (load {os.getloadavg()[0]:.1f}; outputs {'identical' if len(outs) == 1 else 'DIFFER'})")
for v, _ in variants:
    d = res[v]
    ins = statistics.median(d['ins']) / 1e9 if d['ins'] else 0
    print(f"  {v:6} {statistics.median(d['wall']):8.3f} s  {ins:8.3f} G  {max(d['rss']) / 1048576 if d['rss'] else 0:7.1f} MB")
