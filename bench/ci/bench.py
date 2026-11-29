#!/usr/bin/env python3
# Vu against its Rust (and C) twins on Linux, for CI (.github/workflows/bench.yml): every suite the
# checked-out tree has, built with the agreed flags, each program's output checked against Vu's,
# then measured two ways:
#   - instructions retired: `perf stat -e instructions:u` when the runner's kernel lets us count
#     them, else `valgrind --tool=cachegrind --cache-sim=no` (I refs; slower, so it runs once on the
#     same arguments); the counter used is printed with every number;
#   - wall time: the median of RUNS alternated runs (shared runners: noisy, read with care).
# Suites (each only if the tree has it): bench/ (compare.sh's six against the Rust in bench/ and
# bench/ci/twins), bench/mem (bench/mem/run.sh's table), bench/design (NAME.vu with NAME.rs and NAME_*.rs, run
# with no arguments), bench/lib (bench/lib/bench.py's table and inputs), and the C layout prototypes
# in bench/ci/proto (the same program two ways), and bench/design's thread twins (mbt, snt, soa_par) at
# 1, 2 and 4 threads (OMP_NUM_THREADS).
#   python3 bench/ci/bench.py --src TREE [--runs 5] [--counter auto|perf|cachegrind|none] [SUITE...]
import argparse, ast, glob, hashlib, json, os, re, shutil, statistics, subprocess, sys, time

ap = argparse.ArgumentParser()
ap.add_argument("--src", required=True, help="the checked-out Vu tree to measure")
ap.add_argument("--runs", type=int, default=5)
ap.add_argument("--counter", default="auto")
ap.add_argument("--out", default="bench-out")
ap.add_argument("--json", default="bench.json")
ap.add_argument("--clang", action="store_true", help="also build every Vu program with CC=clang (label 'vu clang')")
ap.add_argument("suites", nargs="*")
a = ap.parse_args()
SRC = os.path.abspath(a.src)
OUT = os.path.abspath(a.out)
os.makedirs(OUT, exist_ok=True)
VU = os.path.join(SRC, "vu")
HERE = os.path.dirname(os.path.abspath(__file__))
RFLAGS = ["-C", "opt-level=3", "-C", "target-cpu=native", "-C", "codegen-units=1", "--edition", "2021"]
CFLAGS = ["-O3", "-march=native"] if os.uname().machine == "x86_64" else ["-O3", "-mcpu=native"]

def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, **kw)

# ---- which counter works here
def perf_ok():
    if not shutil.which("perf"): return False
    p = sh(["perf", "stat", "-x,", "-e", "instructions:u", "true"])
    return p.returncode == 0 and re.search(rb"^\d+,", p.stderr, re.M) is not None

COUNTER = a.counter
if COUNTER == "auto":
    COUNTER = "perf" if perf_ok() else ("cachegrind" if shutil.which("valgrind") else "none")
CNAME = COUNTER + (" (on x86-64-v3 builds)" if COUNTER == "cachegrind" and os.uname().machine == "x86_64" else "")
print(f"counter: {CNAME}", flush=True)

ENV = None   # the environment the programs run in (suite_threads sets OMP_NUM_THREADS)
def count(cmd, stdin):
    """instructions retired by cmd (user space, every thread), or None"""
    fin = open(stdin, "rb") if stdin else subprocess.DEVNULL
    if COUNTER == "perf":
        p = subprocess.run(["perf", "stat", "-x,", "-e", "instructions:u"] + cmd, stdin=fin, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env=ENV)
        m = re.search(rb"^(\d+),", p.stderr, re.M)
        return int(m.group(1)) if m else None
    if COUNTER == "cachegrind":
        cg = os.path.join(OUT, "cg.out")
        p = subprocess.run(["valgrind", "--tool=cachegrind", "--cache-sim=no", "--cachegrind-out-file=" + cg] + cmd, stdin=fin, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env=ENV)
        m = re.search(rb"I\s+refs:\s+([\d,]+)", p.stderr)
        n = int(m.group(1).replace(b",", b"")) if m else None
        if p.returncode != 0 or not n or n < 10000000:
            print(f"  (cachegrind on {os.path.basename(cmd[0])}: exit {p.returncode}, I refs {n}: {p.stderr[-600:].decode(errors='replace')})", flush=True)
        return n
    return None

def wall(cmd, stdin):
    fin = open(stdin, "rb") if stdin else subprocess.DEVNULL
    t = time.perf_counter()
    p = subprocess.run(cmd, stdin=fin, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=ENV)
    return time.perf_counter() - t, p

results = []
CLANG_SRC = {}   # Vu binary path -> its source, for --clang
def measure(suite, name, bins, args, stdin=None):
    """bins: [(label, path, extra args)]; the first is the reference output"""
    if a.clang and bins and bins[0][0] == "vu" and bins[0][1] in CLANG_SRC and not any(l == "vu clang" for l, _, _ in bins):
        cb = bins[0][1] + "_clang"
        if sh([VU, "build", CLANG_SRC[bins[0][1]], "-o", cb], env=dict(os.environ, CC="clang")).returncode == 0:
            bins = bins[:1] + [("vu clang", cb, [])] + bins[1:]
    outs = {}
    for label, b, extra in bins:
        _, p = wall([b] + args + extra, stdin)
        if p.returncode != 0:
            print(f"  {name} {label}: exit {p.returncode}: {p.stderr[-300:].decode(errors='replace')}", flush=True)
            return
        outs[label] = hashlib.md5(p.stdout).hexdigest()
    ref = bins[0][0]
    same = {l: outs[l] == outs[ref] for l in outs}
    times = {l: [] for l, _, _ in bins}
    for _ in range(a.runs):
        for label, b, extra in bins:
            w, _ = wall([b] + args + extra, stdin)
            times[label].append(w)
    for label, b, extra in bins:
        cb = b + "_cg" if os.path.exists(b + "_cg") else b
        ins = count([cb] + args + extra, stdin)
        r = {"suite": suite, "name": name, "bin": label, "args": " ".join(args + extra), "same_output": same[label],
             "wall_median": statistics.median(times[label]), "instructions": ins, "counter": CNAME, "cpu": CPU}
        results.append(r)
        i = f"{ins/1e9:8.3f}G" if ins else "       ?"
        print(f"  {suite:6s} {name:14s} {label:10s} {r['wall_median']:7.3f}s  {i} ({CNAME})  {'ok' if same[label] else 'OUTPUT DIFFERS'}", flush=True)

# Valgrind can't run every instruction -march=native picks (AVX-512 on CI's x86 runners: SIGILL), so
# with cachegrind each program is built a second time for x86-64-v3 (AVX2), and that copy is counted.
PORT = "x86-64-v3" if os.uname().machine == "x86_64" else ""
def both(build, src, out):
    if not build(src, out, False): return False
    if COUNTER == "cachegrind" and PORT: build(src, out + "_cg", True)
    return True

def _vu(src, out, port):
    if not port: CLANG_SRC[out] = src
    env = dict(os.environ)
    if port: env["VU_MARCH"] = PORT
    p = sh([VU, "build", src, "-o", out], env=env)
    if p.returncode != 0: print(p.stderr.decode(errors="replace")[-800:]); return False
    return True

def _rs(src, out, port, extra=()):
    fl = RFLAGS if not port else [x if x != "target-cpu=native" else "target-cpu=" + PORT for x in RFLAGS]
    p = sh(["rustc"] + fl + list(extra) + ["-L", OUT, src, "-o", out])
    if p.returncode != 0: print(p.stderr.decode(errors="replace")[-800:]); return False
    return True

def _c(src, out, port):
    fl = CFLAGS if not port else ["-O3", "-march=" + PORT]
    p = sh(["gcc"] + fl + [src, "-o", out, "-lm"])
    if p.returncode != 0: print(p.stderr.decode(errors="replace")[-800:]); return False
    return True

def vu_build(src, out): return both(_vu, src, out)
def rs_build(src, out): return both(_rs, src, out)
def c_build(src, out): return both(_c, src, out)

def suite_bench():
    # compare.sh's six (the two Rust twins it took from $PLB, and md5.rs standing in for the md5 crate
    # mandelbrot's Rust uses, are bench/ci/twins, copied from bench/cflags on speed-build). spectral-norm
    # and mandelbrot run on every core in both (Vu's par loops, Rust's available_parallelism).
    tw = os.path.join(HERE, "twins")
    md5 = os.path.join(OUT, "libmd5.rlib")
    sh(["rustc"] + RFLAGS + ["--crate-type", "rlib", "--crate-name", "md5", os.path.join(tw, "md5.rs"), "-o", md5])
    for name, vu, rs, c, args in [("nsieve", "examples/nsieve.vu", "bench/ns.rs", "bench/ns.c", ["13"]),
                                  ("fannkuch", "examples/fannkuch.vu", "bench/fk.rs", "bench/fk.c", ["11"]),
                                  ("binarytrees", "examples/binarytrees.vu", tw + "/bt.rs", "bench/bt.c", ["20"]),
                                  ("nbody", "examples/nbody.vu", tw + "/nbody.rs", None, ["20000000"]),
                                  ("spectralnorm", "examples/spectralnorm.vu", "bench/snt.rs", None, ["4000"]),
                                  ("mandelbrot", "examples/mandelbrot.vu", "bench/mbt.rs", None, ["4000"])]:
        bins = []
        o = os.path.join(OUT, "b_" + name)
        if not vu_build(os.path.join(SRC, vu), o + "_vu"): continue
        bins.append(("vu", o + "_vu", []))
        if name == "mandelbrot":
            ok = _rs(os.path.join(SRC, rs), o + "_rs", False, ["--extern", "md5=" + md5])
            if ok and COUNTER == "cachegrind" and PORT: _rs(os.path.join(SRC, rs), o + "_rs_cg", True, ["--extern", "md5=" + md5])
            if ok: bins.append(("rust", o + "_rs", []))
        elif rs and rs_build(os.path.join(SRC, rs) if not rs.startswith("/") else rs, o + "_rs"): bins.append(("rust", o + "_rs", []))
        if name == "binarytrees":
            for rsn in ["bt", "bt_arena"]:
                f = os.path.join(SRC, "bench/mem", rsn + ".rs")
                if os.path.exists(f) and rs_build(f, o + "_" + rsn): bins.append(("rust:" + rsn, o + "_" + rsn, []))
        if c and c_build(os.path.join(SRC, c), o + "_c"): bins.append(("c", o + "_c", []))
        measure("bench", name, bins, args)

def suite_mem():
    d = os.path.join(SRC, "bench/mem")
    run = os.path.join(d, "run.sh")
    if not os.path.exists(run): return
    table = re.findall(r'^\s+(\w+)\) args="([^"]*)" ;;', open(run).read(), re.M)
    for name, args in table:
        o = os.path.join(OUT, "m_" + name)
        if not vu_build(os.path.join(d, name + ".vu"), o + "_vu"): continue
        bins = [("vu", o + "_vu", [])]
        if rs_build(os.path.join(d, name + ".rs"), o + "_rs"): bins.append(("rust", o + "_rs", []))
        measure("mem", name, bins, args.split())

def suite_design():
    d = os.path.join(SRC, "bench/design")
    if not os.path.isdir(d): return
    for v in sorted(glob.glob(os.path.join(d, "*.vu"))):
        name = os.path.basename(v)[:-3]
        o = os.path.join(OUT, "d_" + name)
        if not vu_build(v, o + "_vu"): continue
        bins = [("vu", o + "_vu", [])]
        for rs in [os.path.join(d, name + ".rs")] + sorted(glob.glob(os.path.join(d, name + "_*.rs"))):
            if not os.path.exists(rs): continue
            rn = os.path.basename(rs)[:-3]
            # (NAME_x_y.rs belongs to the longest NAME_x... that has a .vu: soa_hc_hand.rs to soa_hc)
            owner = rn
            while owner and not os.path.exists(os.path.join(d, owner + ".vu")): owner = owner.rsplit("_", 1)[0] if "_" in owner else ""
            if owner != name: continue
            if rs_build(rs, os.path.join(OUT, "d_" + rn + "_rs")): bins.append(("rust:" + rn, os.path.join(OUT, "d_" + rn + "_rs"), []))
        measure("design", name, bins, [])

def suite_lib():
    d = os.path.join(SRC, "bench/lib")
    bp = os.path.join(d, "bench.py")
    if not os.path.exists(bp): return
    src = open(bp).read()
    m = re.search(r"^BENCH = (\{.*?^\})", src, re.M | re.S)
    if not m: return
    table = ast.literal_eval(m.group(1))
    IN = os.path.join(OUT, "lib-in")
    subprocess.run([sys.executable, os.path.join(d, "gen.py"), IN], check=True)
    for name, (args, stdin) in table.items():
        args = [x.format(IN=IN) for x in args]
        stdin = stdin.format(IN=IN) if stdin else None
        o = os.path.join(OUT, "l_" + name)
        if not vu_build(os.path.join(d, name + ".vu"), o + "_vu"): continue
        bins = [("vu", o + "_vu", [])]
        if rs_build(os.path.join(d, name + ".rs"), o + "_rs"): bins.append(("rust", o + "_rs", []))
        # (as bench.py does: a twin using a HashMap also built with FxHash instead of SipHash)
        rsrc = open(os.path.join(d, name + ".rs")).read()
        fxin = os.path.join(d, "fxhash.rs.in")
        if "use std::collections::HashMap;" in rsrc and os.path.exists(fxin):
            fp = os.path.join(OUT, "l_" + name + "_fx.rs")
            open(fp, "w").write(open(fxin).read() + rsrc.replace("use std::collections::HashMap;", "").replace("HashMap::new()", "HashMap::default()"))
            if rs_build(fp, o + "_fx"): bins.append(("rust:fxhash", o + "_fx", []))
        measure("lib", name, bins, args, stdin)

def suite_proto():
    # the layout prototypes: the same C program two ways (its output must match itself)
    for src, args, alt, label in [("nsb.c", ["13"], ["bits"], "bits per [Bool]"),
                                  ("rows_soa.c", [], ["soa"], "columns per field"),
                                  ("bt_idx.c", ["20"], ["idx"], "32-bit index nodes")]:
        o = os.path.join(OUT, "p_" + src[:-2])
        if not c_build(os.path.join(HERE, "proto", src), o): continue
        measure("proto", src[:-2], [("as Vu lays it out", o, []), (label, o, alt)], args)

def suite_threads():
    # bench/design/threads.sh's programs at 1, 2 and 4 threads (OMP_NUM_THREADS, which Vu's par loops
    # and these Rust twins both read; the runners have 4 cpus)
    global ENV
    d = os.path.join(SRC, "bench/design")
    for name, args in [("mbt", ["4000"]), ("snt", ["3000"]), ("soa_par", [])]:
        if not os.path.exists(os.path.join(d, name + ".vu")): continue
        o = os.path.join(OUT, "t_" + name)
        if not vu_build(os.path.join(d, name + ".vu"), o + "_vu"): continue
        bins = [("vu", o + "_vu", [])]
        # (and with CC=clang: its OpenMP spun on these runners where gcc's didn't)
        if shutil.which("clang") and sh([VU, "build", os.path.join(d, name + ".vu"), "-o", o + "_vuclang"], env=dict(os.environ, CC="clang")).returncode == 0:
            bins.append(("vu clang", o + "_vuclang", []))
        if os.path.exists(os.path.join(d, name + ".rs")) and rs_build(os.path.join(d, name + ".rs"), o + "_rs"): bins.append(("rust", o + "_rs", []))
        for t in ["1", "2", "4"]:
            ENV = dict(os.environ, OMP_NUM_THREADS=t)
            measure("threads", f"{name} x{t}", bins, args)
        ENV = None

def suite_profile():
    # where the time goes in the bench/mem programs named in PROFILE (default rows recs grid), Vu and
    # Rust: perf record's hottest symbols and the hottest instructions of the top one (perf only),
    # and the same program built with --malloc (plain malloc and free for every buffer and node)
    if COUNTER != "perf":
        print("  (profile needs perf)")
        return
    d = os.path.join(SRC, "bench/mem")
    table = dict(re.findall(r'^\s+(\w+)\) args="([^"]*)" ;;', open(os.path.join(d, "run.sh")).read(), re.M))
    for name in os.environ.get("PROFILE", "recs grid expr memo clos points bt").split():
        if name not in table: continue
        args = table[name].split()
        o = os.path.join(OUT, "pr_" + name)
        _vu(os.path.join(d, name + ".vu"), o + "_vu", False)
        sh([VU, "build", "--malloc", os.path.join(d, name + ".vu"), "-o", o + "_vum"])
        # (the runtime's options, by VU_CDEFS: main on a thread as before; no list-buffer pools)
        sh([VU, "build", os.path.join(d, name + ".vu"), "-o", o + "_vut"], env=dict(os.environ, VU_CDEFS="VU_NO_MAIN_STACK"))
        sh([VU, "build", os.path.join(d, name + ".vu"), "-o", o + "_vul"], env=dict(os.environ, VU_CDEFS="VU_LMAX=0"))
        sh([VU, "build", os.path.join(d, name + ".vu"), "-o", o + "_vur"], env=dict(os.environ, VU_CDEFS="VU_LGROW_REALLOC"))
        _rs(os.path.join(d, name + ".rs"), o + "_rs", False)
        measure("profile", name, [("vu", o + "_vu", []), ("vu --malloc", o + "_vum", []), ("vu main thread", o + "_vut", []),
                                  ("vu no list pool", o + "_vul", []), ("vu grow by realloc", o + "_vur", []), ("rust", o + "_rs", [])], args)
        for label, b in [("vu", o + "_vu"), ("rust", o + "_rs")]:
            data = b + ".perf"
            sh(["perf", "record", "-q", "-o", data, "--", b] + args)
            rep = sh(["perf", "report", "-i", data, "--stdio", "--sort", "symbol", "--percent-limit", "2"]).stdout.decode(errors="replace")
            lines = [l for l in rep.splitlines() if l.strip() and not l.startswith("#")][:12]
            print(f"  -- {name} {label}: hottest symbols\n    " + "\n    ".join(lines), flush=True)
            top = re.search(r"\[\.\]\s+(\S+)", "\n".join(lines))
            if top:
                ann = sh(["perf", "annotate", "-i", data, "--stdio", "-s", top.group(1)]).stdout.decode(errors="replace").splitlines()
                hot = sorted([l for l in ann if re.match(r"\s*\d+\.\d+\s*:", l)], key=lambda l: -float(l.split(":")[0]))[:25]
                print(f"  -- {name} {label}: hottest instructions in {top.group(1)}\n    " + "\n    ".join(hot), flush=True)

SUITES = {"bench": suite_bench, "mem": suite_mem, "design": suite_design, "lib": suite_lib, "proto": suite_proto, "threads": suite_threads, "profile": suite_profile}
p = sh([VU, "version"])
CPU = (re.search(r"model name\s*:\s*(.*)", open("/proc/cpuinfo").read()) or re.search(r"(.*)", "")).group(1) if os.path.exists("/proc/cpuinfo") else os.uname().machine
if not CPU and shutil.which("lscpu"): CPU = (re.search(r"Model name:\s*(.*)", sh(["lscpu"]).stdout.decode()) or re.search(r"(.*)", "")).group(1)
HEAD = sh(["git", "log", "-1", "--format=%h %s"], cwd=SRC).stdout.decode().strip()[:80]
print("vu:", p.stdout.decode().strip(), "commit:", HEAD, "tree:", SRC, "cpu:", CPU, os.cpu_count(), "cpus", flush=True)
for s in a.suites or [k for k in SUITES if k != "profile"]:
    print(f"== {s}", flush=True)
    SUITES[s]()
json.dump(results, open(a.json, "w"), indent=1)
# a markdown summary (GitHub's step summary when set)
lines = [f"cpu: {CPU}, {os.cpu_count()} cpus (compare numbers only within one job: jobs land on different CPUs)", "", f"counter: **{CNAME}** (instructions retired, user space); wall: median of {a.runs} alternated runs on a shared runner", "",
         "| suite | benchmark | binary | wall (s) | instructions | output |", "|---|---|---|---|---|---|"]
for r in results:
    i = f"{r['instructions']/1e9:.3f}G" if r["instructions"] else "?"
    lines.append(f"| {r['suite']} | {r['name']} | {r['bin']} | {r['wall_median']:.3f} | {i} | {'same' if r['same_output'] else 'DIFFERS'} |")
summ = os.environ.get("GITHUB_STEP_SUMMARY")
if summ:
    with open(summ, "a") as f: f.write("\n".join(lines) + "\n")
print("\n".join(lines))
bad = [r for r in results if not r["same_output"]]
sys.exit(1 if bad else 0)
