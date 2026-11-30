#!/usr/bin/env python3
# origin/main against this branch (idea-self-tune), with the Rust and Go twins, on the benchmarks of
# the memory-latency transformations: each at its default size (far past every cache) and at a middle
# size (between a small machine's scaled threshold and M1's, where the two compilers can differ).
# Medians of RUNS alternated runs of the whole program and of its timed loop (stderr), and the
# instructions retired by one run (/usr/bin/time -l on macOS, perf stat on Linux when it can count).
# Every binary's stdout must be identical.
#   python3 bench/tune/compare.py --main VUC_MAIN [--runs 5] [PROG...]   (from the repository's root)
import argparse, os, platform, re, shutil, statistics, subprocess, sys, json

ap = argparse.ArgumentParser()
ap.add_argument("--main", required=True, help="origin/main's compiler (built from its seed)")
ap.add_argument("--runs", type=int, default=5)
ap.add_argument("--out", default="bench/tune/out")
ap.add_argument("--json", default="")
ap.add_argument("progs", nargs="*")
a = ap.parse_args()
OUT = os.path.abspath(a.out)
os.makedirs(OUT, exist_ok=True)
MAC = platform.system() == "Darwin"
RF = ["-C", "opt-level=3", "-C", "target-cpu=native", "-C", "codegen-units=1", "--edition", "2021"]
# name: (vu source, Rust twin, Go twin, env)
CASES = [
    ("map 16M", "bench/interleave/mp.vu", "bench/interleave/mp_rs.rs", "bench/tune/go/mp.go", {}),
    ("insert 16M", "bench/interleave/ins.vu", "bench/interleave/ins_rs.rs", "bench/tune/go/ins.go", {}),
    ("insert 1M", "bench/interleave/ins.vu", "bench/interleave/ins_rs.rs", "bench/tune/go/ins.go", {"N": "1000000"}),
    ("gather 16M", "bench/gather/g1.vu", "bench/gather/g1_rs.rs", "bench/tune/go/g1.go", {}),
    ("gather 256K", "bench/gather/g1.vu", "bench/gather/g1_rs.rs", "bench/tune/go/g1.go", {"N": "262144", "REPS": "64"}),
    ("strmap 1M", "bench/strmap/dict.vu", "bench/strmap/dict_rs.rs", "bench/tune/go/dict.go", {}),
    ("strmap 100K", "bench/strmap/dict.vu", "bench/strmap/dict_rs.rs", "bench/tune/go/dict.go", {"N": "100000"}),
    ("tree 10M", "bench/interleave/bst.vu", "bench/interleave/bst_tree_rs.rs", "bench/tune/go/bst.go", {}),
    ("tree 200K", "bench/interleave/bst.vu", "bench/interleave/bst_tree_rs.rs", "bench/tune/go/bst.go", {"N": "200000", "Q": "4000000"}),
    ("count 1K", "bench/interleave/ins_small.vu", None, None, {}),
    ("count 100K", "bench/interleave/ins_small.vu", None, None, {"G": "100000"}),
    ("chain 16M", "bench/interleave/chain.vu", "bench/interleave/chain_rs.rs", None, {}),
    ("bfs 4M", "bench/gather/g3.vu", "bench/gather/g3_rs.rs", None, {}),
]
if a.progs: CASES = [c for c in CASES if any(p in c[0] for p in a.progs)]

def sh(cmd, **kw):
    p = subprocess.run(cmd, capture_output=True, **kw)
    if p.returncode != 0: sys.exit(f"{' '.join(cmd)}: {p.stderr.decode()[-1500:]}")
    return p

fnv = os.path.join(OUT, "libfnv.rlib")
if shutil.which("rustc") and not os.path.exists(fnv):
    sh(["rustc", "-C", "opt-level=3", "--crate-type=lib", "--crate-name", "fnv", "--edition", "2021", "bench/tune/fnv_stub.rs", "-o", fnv])
built = {}
def bins_for(src, rs, go):
    base = os.path.join(OUT, "c_" + os.path.splitext(os.path.basename(src))[0])
    if src not in built:
        sh(["./vu", "build", src, "-o", base + "_branch"])
        sh([a.main, "build", src, "-o", base + "_main"])
        if rs and shutil.which("rustc"): sh(["rustc"] + RF + ["--extern", "fnv=" + fnv, "-L", OUT, rs, "-o", base + "_rs"])
        if go and shutil.which("go"): sh(["go", "build", "-o", base + "_go", go], env=dict(os.environ, GOFLAGS="-buildvcs=false"))
        built[src] = True
    b = [("origin/main", base + "_main"), ("branch", base + "_branch")]
    if os.path.exists(base + "_rs"): b.append(("Rust", base + "_rs"))
    if os.path.exists(base + "_go"): b.append(("Go", base + "_go"))
    return b

LOOP = re.compile(rb"lookup loop ([0-9.]+) s")
def run(b, env):
    e = dict(os.environ); e.update(env)
    import time
    t = time.perf_counter()
    p = subprocess.run([b], env=e, capture_output=True)
    w = time.perf_counter() - t
    if p.returncode != 0: sys.exit(f"{b}: exit {p.returncode}: {p.stderr.decode()[-400:]}")
    m = LOOP.search(p.stderr)
    return w, float(m.group(1)) if m else None, p.stdout

def instructions(b, env):
    e = dict(os.environ); e.update(env)
    if MAC:
        p = subprocess.run(["/usr/bin/time", "-l", b], env=e, capture_output=True)
        m = re.search(rb"(\d+)\s+instructions retired", p.stderr)
    else:
        if not shutil.which("perf"): return None
        p = subprocess.run(["perf", "stat", "-x,", "-e", "instructions:u", b], env=e, capture_output=True)
        m = re.search(rb"^(\d+),", p.stderr, re.M)
    return int(m.group(1)) if m else None

res = []
print(f"{'case':12s} {'binary':12s} {'whole s':>8s} {'loop s':>8s} {'instr':>9s}", flush=True)
for name, src, rs, go, env in CASES:
    bins = bins_for(src, rs, go)
    outs = {l: run(b, env)[2] for l, b in bins}
    ref = outs["origin/main"]
    wt = {l: [] for l, _ in bins}; lt = {l: [] for l, _ in bins}
    for _ in range(a.runs):
        for l, b in bins:
            w, t, _ = run(b, env)
            wt[l].append(w); lt[l].append(t)
    for l, b in bins:
        ins = instructions(b, env)
        r = {"case": name, "bin": l, "whole": statistics.median(wt[l]), "loop": statistics.median(lt[l]), "instructions": ins, "same": outs[l] == ref}
        res.append(r)
        print(f"{name:12s} {l:12s} {r['whole']:8.3f} {r['loop']:8.3f} {(ins or 0) / 1e9:8.3f}G{'' if r['same'] else '  OUTPUT DIFFERS'}", flush=True)
same = all(r["same"] for r in res)
print("all outputs identical" if same else "OUTPUTS DIFFER")
if a.json: json.dump(res, open(a.json, "w"), indent=1)
sys.exit(0 if same else 1)
