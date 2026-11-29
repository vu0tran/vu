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

rows = []
for n in names:
    args, stdin = BENCH[n]
    args = [x.format(IN=IN) for x in args]
    stdin = stdin.format(IN=IN) if stdin else None
    vb, rb = os.path.join(out, n + "_vu"), os.path.join(out, n + "_rs")
    subprocess.run([a.vu, "build", os.path.join(here, n + ".vu"), "-o", vb], check=True)
    subprocess.run(["rustc", "-C", "opt-level=3", "-C", "target-cpu=native", "-C", "codegen-units=1",
                    "--edition", "2021", os.path.join(here, n + ".rs"), "-o", rb], check=True)
    _, _, ov = run([vb] + args, stdin)
    _, _, orr = run([rb] + args, stdin)
    if ov != orr:
        open(os.path.join(out, n + ".vu.out"), "wb").write(ov)
        open(os.path.join(out, n + ".rs.out"), "wb").write(orr)
        sys.exit(f"{n}: outputs differ (saved in {out}/{n}.vu.out and .rs.out)")
    res = {"vu": ([], []), "rs": ([], [])}
    sides = [a.only] if a.only else ["vu", "rs"]
    for _ in range(a.n):
        for side in sides:
            w, ins, _ = run([vb if side == "vu" else rb] + args, stdin)
            res[side][0].append(w)
            if ins: res[side][1].append(ins)
    def fmt(side):
        ws, ins = res[side]
        if not ws: return "", ""
        return f"{statistics.median(ws):7.3f}s", (f"{statistics.median(ins) / 1e9:7.3f}G" if ins else "")
    vw, vi = fmt("vu"); rw, ri = fmt("rs")
    ratio = ""
    if res["vu"][1] and res["rs"][1]:
        ratio = f"{statistics.median(res['vu'][1]) / statistics.median(res['rs'][1]):5.2f}x"
    line = f"{n:<12} vu {vw} {vi}   rs {rw} {ri}   vu/rs instr {ratio}  (md5 {hashlib.md5(ov).hexdigest()[:8]})"
    print(line, flush=True)
