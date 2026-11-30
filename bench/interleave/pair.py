"""A/B of two binaries: RUNS alternating runs each, median wall time, median instructions
(/usr/bin/time -l on macOS), median of a 'lookup loop N s' line on stderr if there is one, and
whether the outputs match. Usage: python3 pair.py RUNS A B [ARGS...]   (env passes through)"""
import re, statistics, subprocess, sys, time
runs, a, b, args = int(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4:]
r = {a: [[], [], [], set()], b: [[], [], [], set()]}
for _ in range(runs):
    for x in (a, b):
        t = time.time()
        p = subprocess.run(['/usr/bin/time', '-l', x] + args, capture_output=True, text=True)
        r[x][0].append(time.time() - t)
        m = re.search(r'(\d+)\s+instructions retired', p.stderr)
        if m: r[x][1].append(int(m.group(1)))
        m = re.search(r'lookup loop ([0-9.]+)', p.stderr)
        if m: r[x][2].append(float(m.group(1)))
        r[x][3].add(p.stdout)
med = lambda v: statistics.median(v) if v else float('nan')
for x in (a, b):
    print(f"{x:28} wall {med(r[x][0]):.3f} s  instr {med(r[x][1]) / 1e9:.3f} G  loop {med(r[x][2]):.3f} s")
print('same output' if r[a][3] == r[b][3] and len(r[a][3]) == 1 else 'OUTPUT DIFFERS')
