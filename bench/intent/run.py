#!/usr/bin/env python3
# The intent-operation benchmarks. Builds every NAME.vu / NAME_*.vu, NAME.rs / NAME_*.rs and
# NAME_*.c, checks that their outputs are identical, runs them alternately ROUNDS times (default 5)
# and prints, for each, the median wall time and the instructions retired of the median run (from
# /usr/bin/time -l, macOS), and the same with the cost of generating the rows (gen.vu, gen.rs,
# gen_best.c run with the same arguments) taken off: the operation's own cost.
#   bench/intent/run.py NAME [ARGS...]        e.g. run.py groupsum 10000000 2
# Rust: -C opt-level=3 -C target-cpu=native -C codegen-units=1. C: cc -O3 -mcpu=native.
# NOBUILD=1 reuses the binaries in out/.
import glob, os, re, statistics, subprocess, sys, time

here = os.path.dirname(os.path.abspath(__file__))
os.chdir(here)
vu = os.environ.get("VU", "../../vu")
rounds = int(os.environ.get("ROUNDS", "5"))
name, args = sys.argv[1], sys.argv[2:]
os.makedirs("out", exist_ok=True)
nobuild = os.environ.get("NOBUILD")


def build(name, gen=False):
    bins = []
    vus = [f for f in [name + ".vu"] + sorted(glob.glob(name + "_*.vu")) if os.path.exists(f)]
    rss = [f for f in [name + ".rs"] + sorted(glob.glob(name + "_*.rs")) if os.path.exists(f)]
    cs = sorted(glob.glob(name + "_*.c"))
    for f in vus:
        b = f[:-3] + "_vu"
        if not nobuild: subprocess.run([vu, "build", f, "-o", "out/" + b], check=True)
        bins.append((b, "vu"))
    for f in rss:
        b = f[:-3] + "_rs"
        if not nobuild:
            subprocess.run(["rustc", "-C", "opt-level=3", "-C", "target-cpu=native", "-C", "codegen-units=1",
                            "--edition", "2021", f, "-o", "out/" + b], check=True)
        bins.append((b, "rs"))
    for f in cs:
        b = f[:-2] + "_c"
        if not nobuild: subprocess.run(["cc", "-O3", "-mcpu=native", f, "-o", "out/" + b], check=True)
        bins.append((b, "c"))
    return bins


def run(b):
    t0 = time.perf_counter()
    p = subprocess.run(["/usr/bin/time", "-l", "out/" + b] + args, capture_output=True, text=True)
    wall = time.perf_counter() - t0
    if p.returncode != 0: sys.exit(b + " failed: " + p.stderr[-500:])
    ins = int(re.search(r"(\d+)\s+instructions retired", p.stderr).group(1))
    rss = int(re.search(r"(\d+)\s+maximum resident", p.stderr).group(1))
    return wall, ins, rss, p.stdout


bins = build(name)
gens = {lang: b for b, lang in build("gen") if b in ("gen_vu", "gen_rs", "gen_best_c")}
want = run(bins[0][0])[3]
for b, _ in bins:
    got = run(b)[3]
    if got != want: sys.exit("%s: output differs: %r vs %r" % (b, got, want))
print("== %s %s (output: %s)" % (name, " ".join(args), want.strip()))
allb = [b for b, _ in bins] + sorted(set(gens.values()))
res = {b: [] for b in allb}
for r in range(rounds):
    for b in allb: res[b].append(run(b))


def med(b):
    xs = sorted(res[b], key=lambda x: x[0])
    m = xs[(len(xs) - 1) // 2]
    return statistics.median(x[0] for x in res[b]), m[1], m[2]


print("%-20s %9s %10s %8s   %s" % ("", "wall", "instr", "RSS", "minus gen: wall, instr"))
for b, lang in bins:
    w, i, m = med(b)
    gw, gi, _ = med(gens[lang])
    print("%-20s %7.3f s %8.3f G %6.0f MB   %7.3f s %8.3f G" % (b, w, i / 1e9, m / 2**20, w - gw, (i - gi) / 1e9))
for b in sorted(set(gens.values())):
    w, i, m = med(b)
    print("%-20s %7.3f s %8.3f G %6.0f MB" % (b, w, i / 1e9, m / 2**20))
