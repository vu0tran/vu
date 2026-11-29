#!/usr/bin/env python3
# Vu against Rust on library-heavy programs (maps, strings, sorting, bytes, JSON, lines, numbers).
# Each bench/lib/NAME.vu has a twin NAME.rs (std only). Both are built, their outputs must be the
# same bytes, then they're run alternately RUNS times; it prints the median wall time and, where the
# OS reports it, the median instructions retired (macOS /usr/bin/time -l; Linux perf stat if present).
# Instructions are the steadier number on a busy machine.
#   python3 bench/lib/bench.py [-n RUNS] [--in DIR] [--out DIR] [NAME...]
# Inputs (words.txt, rows.csv, dna.fa) are made once by gen.py in --in (default ~/.cache/vu-bench-lib).
import argparse, hashlib, os, platform, re, shutil, statistics, subprocess, sys, time

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
ap = argparse.ArgumentParser()
ap.add_argument("-n", type=int, default=5)
ap.add_argument("--in", dest="indir", default=os.path.expanduser("~/.cache/vu-bench-lib"))
ap.add_argument("--out", default=None)
ap.add_argument("--vu", default=os.path.join(root, "vu"))
ap.add_argument("--only", choices=["vu", "rs"], default=None, help="time one side only")
ap.add_argument("names", nargs="*")
a = ap.parse_args()
IN = a.indir
# name: (args, stdin file or None)
BENCH = {
    "wordfreq": (["{IN}/words.txt"], None),
    "knucleotide": (["{IN}/dna.fa"], None),
    "revcomp": (["{IN}/dna.fa"], None),
    "lines": ([], "{IN}/rows.csv"),
    "sort": (["1000000"], None),
    "strings": (["300000"], None),
    "numfmt": (["2000000"], None),
    "json": (["100000"], None),
    "fasta": (["5000000"], None),
    "intmap": (["2000000"], None),
    "idmap": (["2000000"], None),
    "textops": (["{IN}/rows.csv"], None),
}
names = a.names or list(BENCH)
subprocess.run([sys.executable, os.path.join(here, "gen.py"), IN], check=True)
out = a.out or os.path.join(IN, "bin")
os.makedirs(out, exist_ok=True)
mac = platform.system() == "Darwin"

def run(cmd, stdin):
    """(wall seconds, instructions or None, stdout bytes)"""
    fin = open(stdin, "rb") if stdin else subprocess.DEVNULL
    if mac:
        t = time.perf_counter()
        p = subprocess.run(["/usr/bin/time", "-l"] + cmd, stdin=fin, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        w = time.perf_counter() - t
        m = re.search(rb"(\d+)\s+instructions retired", p.stderr)
        ins = int(m.group(1)) if m else None
    else:
        t = time.perf_counter()
        p = subprocess.run(cmd, stdin=fin, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        w = time.perf_counter() - t
        ins = None
    if p.returncode != 0:
        sys.exit(f"{cmd[0]} failed ({p.returncode}): {p.stderr.decode(errors='replace')[-500:]}")
    return w, ins, p.stdout

rflags = ["-C", "opt-level=3", "-C", "target-cpu=native", "-C", "codegen-units=1", "--edition", "2021"]
for n in names:
    args, stdin = BENCH[n]
    args = [x.format(IN=IN) for x in args]
    stdin = stdin.format(IN=IN) if stdin else None
    bins = {"vu": os.path.join(out, n + "_vu"), "rs": os.path.join(out, n + "_rs")}
    subprocess.run([a.vu, "build", os.path.join(here, n + ".vu"), "-o", bins["vu"]], check=True)
    rsrc = open(os.path.join(here, n + ".rs")).read()
    subprocess.run(["rustc"] + rflags + [os.path.join(here, n + ".rs"), "-o", bins["rs"]], check=True)
    if "use std::collections::HashMap;" in rsrc:
        # the same program with FxHash instead of SipHash (fxhash.rs.in)
        fx = open(os.path.join(here, "fxhash.rs.in")).read() + rsrc.replace("use std::collections::HashMap;", "").replace("HashMap::new()", "HashMap::default()")
        fp = os.path.join(out, n + "_fx.rs")
        open(fp, "w").write(fx)
        bins["fx"] = os.path.join(out, n + "_fx")
        subprocess.run(["rustc"] + rflags + [fp, "-o", bins["fx"]], check=True)
    outs = {}
    for side, b in bins.items():
        _, _, outs[side] = run([b] + args, stdin)
    for side in bins:
        if outs[side] != outs["vu"]:
            open(os.path.join(out, n + ".vu.out"), "wb").write(outs["vu"])
            open(os.path.join(out, n + "." + side + ".out"), "wb").write(outs[side])
            sys.exit(f"{n}: outputs differ (saved in {out}/{n}.vu.out and .{side}.out)")
    sides = [a.only] if a.only else list(bins)
    res = {side: ([], []) for side in bins}
    for _ in range(a.n):
        for side in sides:
            w, ins, _ = run([bins[side]] + args, stdin)
            res[side][0].append(w)
            if ins: res[side][1].append(ins)
    med = lambda xs: statistics.median(xs) if xs else None
    line = f"{n:<12}"
    for side in bins:
        ws, ins = res[side]
        if not ws: continue
        line += f" {side} {med(ws):6.3f}s" + (f" {med(ins) / 1e9:6.2f}G" if ins else "")
    for side in ("rs", "fx"):
        if side in bins and res["vu"][1] and res[side][1]:
            line += f"  vu/{side} {med(res['vu'][1]) / med(res[side][1]):4.2f}x"
    if res["vu"][0] and res["rs"][0]:
        line += f" (wall vu/rs {med(res['vu'][0]) / med(res['rs'][0]):4.2f}x)"
    print(line + f"  md5 {hashlib.md5(outs['vu']).hexdigest()[:8]}", flush=True)
