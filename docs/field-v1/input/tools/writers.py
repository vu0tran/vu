#!/usr/bin/env python3
"""writers.py CASE SUFA SUFB: one application's work input sent through a pipe by writers of different
piece sizes and speeds; instructions retired, wall time and (with a VU_RNAP_STAT build) nothing else.
For each writer the two builds take turns, 3 trials each; medians."""
import os, re, statistics, subprocess, sys, time
S = os.environ["FIELD_WORK"]
case, sa, sb = sys.argv[1:4]
data = open(f"{S}/in/{case}.work", "rb").read()
def run(binary, piece, delay):
    t = time.perf_counter_ns()
    p = subprocess.Popen(["/usr/bin/time", "-l", binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    fd = p.stdin.fileno()
    for i in range(0, len(data), piece):
        v = memoryview(data)[i:i + piece]
        while len(v): v = v[os.write(fd, v):]
        if delay: time.sleep(delay)
    p.stdin.close()
    out = p.stdout.read(); err = p.stderr.read(); p.wait()
    w = (time.perf_counter_ns() - t) / 1e6
    assert p.returncode == 0
    return w, int(re.search(rb"(\d+)\s+instructions retired", err)[1]) / 1e6, out
gold = None
for piece, delay in ((1, 0), (64, 0), (512, 0), (2048, 0), (4096, 0), (8192, 0), (16384, 0), (65536, 0), (len(data), 0), (512, 0.00005), (4096, 0.0002), (16384, 0.001), (65536, 0.003)):
    r = {sa: [], sb: []}
    for i in range(3):
        for s in ((sa, sb) if i % 2 else (sb, sa)):
            w, ins, out = run(f"{S}/diag/{case}.{s}", piece, delay)
            gold = gold or out; assert out == gold
            r[s].append((w, ins))
    m = lambda s, k: statistics.median(x[k] for x in r[s])
    print(f"pieces of {piece:8d} bytes, {delay * 1e6:6.0f} us apart: instructions {m(sa, 1):8.2f} -> {m(sb, 1):8.2f} M ({(m(sb, 1) / m(sa, 1) - 1) * 100:+6.1f}%)   wall {m(sa, 0):8.1f} -> {m(sb, 0):8.1f} ms ({(m(sb, 0) / m(sa, 0) - 1) * 100:+6.1f}%)", flush=True)
