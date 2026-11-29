import re, statistics, subprocess, sys, time, os
B = os.path.expanduser("~/.cache/vu-bench-lib/bin/")
here = os.path.dirname(os.path.abspath(__file__))
progs = {"vu-hash": here + "/im_hash", "vu-dense": here + "/im_dense", "rust-fx": B + "intmap_fx", "rust-sip": B + "intmap_rs"}
res = {k: ([], []) for k in progs}
outs = {}
for r in range(7):
    for k, p in progs.items():
        t = time.perf_counter()
        q = subprocess.run(["/usr/bin/time", "-l", p, "2000000"], capture_output=True)
        w = time.perf_counter() - t
        ins = int(re.search(rb"(\d+)\s+instructions retired", q.stderr).group(1))
        mem = int(re.search(rb"(\d+)\s+maximum resident set size", q.stderr).group(1))
        res[k][0].append(w); res[k][1].append(ins); outs[k] = (q.stdout, mem)
for k in progs:
    print(f"{k:9} {statistics.median(res[k][1])/1e9:.3f}G ins  {statistics.median(res[k][0])*1000:.1f} ms  maxrss {outs[k][1]/1e6:.0f}MB  {outs[k][0].decode().strip()}")
