"""Runs each variant (Vu, Rust, Go twins) RUNS times (interleaved round-robin, so machine load hits them alike) and prints
the median lookup-loop time, median wall time, instructions retired (macOS /usr/bin/time -l; perf
stat -e instructions on Linux if present, else blank) and checks the outputs are identical.
Usage: python3 bench.py RUNS GROUP   (GROUP: mp, bst (hand C), tree (bst.vu), chain, ins or ins_str), from this directory after build.sh."""
import os, re, statistics, subprocess, sys, time
runs, group = int(sys.argv[1]), sys.argv[2]
mac = sys.platform == 'darwin'
if group == 'mp':
    names = ['mp_old', 'mp_main', 'mp_base', 'mp_pf4', 'mp_pf8', 'mp_pf16', 'mp_pf32', 'mp_grp4', 'mp_grp8', 'mp_grp16', 'mp_vu', 'mp_rs', 'mp_go']
    args, env = [], {'REPS': os.environ.get('REPS', '3')}
elif group == 'tree':
    names = ['bst_plain', 'bst_main', 'bst_vu', 'bst_tree_rs', 'bst_go']
    args, env = [], {}
elif group == 'chain':
    names = ['chain_plain', 'chain_main', 'chain_vu', 'chain_rs', 'chain_go']
    args, env = [], {}
elif group == 'ins':
    names = ['ins_main', 'ins_vu', 'ins_rs', 'ins_go']
    args, env = [], {}
elif group == 'ins_str':
    names = ['ins_str_main', 'ins_str_vu', 'ins_str_rs', 'ins_str_go']
    args, env = [], {}
else:
    names = ['bst_base', 'bst_amac4', 'bst_amac8', 'bst_amac16', 'bst_rs']
    args, env = [os.environ.get('N', '10000000'), os.environ.get('Q', '2000000')], {}
names = [n for n in names if os.path.exists('out/' + n)]
res = {n: {'loop': [], 'wall': [], 'ins': [], 'rss': [], 'out': set()} for n in names}
for r in range(runs):
    for n in names:
        cmd = ['/usr/bin/time', '-l', 'out/' + n] if mac else ['out/' + n]
        t0 = time.time()
        p = subprocess.run(cmd + args, capture_output=True, text=True, env={**os.environ, **env})
        wall = time.time() - t0
        assert p.returncode == 0, (n, p.stderr)
        res[n]['out'].add(p.stdout.strip())
        res[n]['loop'].append(float(re.search(r'lookup loop ([0-9.]+)', p.stderr).group(1)))
        res[n]['wall'].append(wall)
        m = re.search(r'(\d+)\s+instructions retired', p.stderr)
        if m: res[n]['ins'].append(int(m.group(1)))
        m = re.search(r'(\d+)\s+maximum resident set size', p.stderr)
        if m: res[n]['rss'].append(int(m.group(1)))
outs = set().union(*(res[n]['out'] for n in names))
base = statistics.median(res[names[0]]['loop'])
print(f"{'variant':12} {'loop med s':>10} {'x base':>7} {'wall med s':>10} {'instr (G)':>9} {'RSS MB':>7}  loop runs")
for n in names:
    d = res[n]
    lm = statistics.median(d['loop'])
    ins = f"{statistics.median(d['ins']) / 1e9:.2f}" if d['ins'] else '-'
    rss = f"{statistics.median(d['rss']) / 1048576:.0f}" if d['rss'] else '-'
    print(f"{n:12} {lm:10.3f} {base / lm:7.2f} {statistics.median(d['wall']):10.2f} {ins:>9} {rss:>7}  {' '.join(f'{x:.2f}' for x in d['loop'])}")
print('outputs identical' if len(outs) == 1 else f'OUTPUTS DIFFER: {outs}', '|', next(iter(outs)) if len(outs) == 1 else '')
