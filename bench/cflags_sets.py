#!/usr/bin/env python3
# gcc against clang on every program of some benchmark folders (each X.vu with its arguments), with
# vu build's release flags: which C compiler should optimized builds use on this machine?
#   python3 bench/cflags_sets.py ROUNDS DIR[=ARGSFILE]...
# A folder's programs run with the arguments its run.sh gives them when it names them (bench/mem's
# case list), else with none (their defaults). A program the compiler can't build, or whose outputs
# differ between the two, is reported and skipped. perf counts instructions where it works.
import os, re, subprocess, sys, time, statistics, hashlib, shutil
R = int(sys.argv[1])
dirs = sys.argv[2:]
root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
work = os.environ.get("RUNNER_TEMP", "/tmp") + "/sets"
os.makedirs(work, exist_ok=True)
env = dict(os.environ, VU_STD=root + "/std")
vuc = root + "/compiler/vuc"
base = "-std=gnu11 -fwrapv -fno-math-errno -fno-trapping-math -ffp-contract=off -w -O3 -march=native -fno-stack-protector"
# (as vu build calls each: clang on x86-64 with ordered reductions)
xo = " -mllvm -force-ordered-reductions" if os.uname().machine == "x86_64" else ""
ccs = [("gcc", "gcc " + base + " --param=max-completely-peeled-insns=100"), ("clang", "clang " + base + " -fbracket-depth=1000000" + xo)]
def perf_works():
    if shutil.which("perf") is None: return False
    r = subprocess.run("perf stat -x, -e instructions:u true", shell=True, capture_output=True, text=True)
    return r.returncode == 0 and any(l.split(",")[0].isdigit() for l in r.stderr.splitlines())
perf = perf_works()
print("perf:", perf, "gcc:", subprocess.run("gcc -dumpfullversion", shell=True, capture_output=True, text=True).stdout.strip(),
      "clang:", subprocess.run("clang --version | head -1", shell=True, capture_output=True, text=True).stdout.strip(), flush=True)
def run(cmd, cwd):
    if perf: cmd = ["perf", "stat", "-x,", "-e", "instructions:u"] + cmd
    t = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, env=env, cwd=cwd)
    w = time.perf_counter() - t
    ins = 0
    for l in p.stderr.decode(errors="replace").splitlines():
        f = l.split(",")
        if perf and len(f) > 2 and "instructions" in f[2] and f[0].isdigit(): ins = int(f[0])
    return w, ins, hashlib.md5(p.stdout).hexdigest(), p.returncode
def args_of(d):
    # bench/mem/run.sh: "    name) args="18" ;;"
    a = {}
    rs = os.path.join(d, "run.sh")
    if os.path.exists(rs):
        for m in re.finditer(r'^\s+(\w+)\) args="([^"]*)"', open(rs).read(), re.M): a[m.group(1)] = m.group(2).split()
    return a
six = {"binarytrees": ["20"], "nbody": ["20000000"], "spectralnorm": ["4000"], "nsieve": ["12"], "fannkuch": ["10"], "mandelbrot": ["4000"]}
tot = {n: [] for n, _ in ccs}
for d in dirs:
    d = os.path.abspath(d)
    amap = six if d.endswith("/examples") else args_of(d)
    names = sorted(f[:-3] for f in os.listdir(d) if f.endswith(".vu"))
    if d.endswith("/examples"): names = [n for n in names if n in six]
    for n in names:
        c = f"{work}/{os.path.basename(d)}_{n}.c"
        r = subprocess.run([vuc, "build", f"{d}/{n}.vu", "-o", "/dev/null", "--emit-c", c], capture_output=True, env=dict(env, CC="true"), cwd=d)
        if r.returncode != 0:
            print(f"skip {os.path.basename(d)}/{n}: doesn't build ({r.stderr.decode(errors='replace').strip()[:100]})", flush=True); continue
        src = open(c).read()
        # (par loops: as vu build compiles them, on Vu's thread pool; OpenMP only with VU_PAR_OMP=1)
        par = "VU_PAR_JOIN(" in src.split("/* vu-parts */")[-1] or "#pragma omp parallel" in src.split("/* vu-parts */")[-1]
        omp = (" -fopenmp -DVU_PAR" if os.environ.get("VU_PAR_OMP") == "1" else " -pthread -DVU_PAR") if par else ""
        ok = True
        for cn, cmd in ccs:
            r = subprocess.run(f"{cmd}{omp} -iquote {d} {c} -o {c}.{cn} -lm -lpthread", shell=True, capture_output=True)
            if r.returncode != 0:
                print(f"skip {os.path.basename(d)}/{n}: {cn} failed ({r.stderr.decode(errors='replace').strip()[:120]})", flush=True); ok = False
        if not ok: continue
        args = amap.get(n, [])
        # a program with par loops at each of THREADS (OMP_NUM_THREADS, which the pool reads), as
        # bench/design/threads.sh runs them; others once, with the machine's threads
        tlist = os.environ.get("THREADS", "").split() if par else []
        for t in (tlist or [""]):
            if t: env["OMP_NUM_THREADS"] = t
            else: env.pop("OMP_NUM_THREADS", None)
            res = {cn: ([], []) for cn, _ in ccs}; outs = {}
            for _ in range(R):
                for cn, _ in ccs:
                    w, i, h, rc = run([f"{c}.{cn}"] + args, d)
                    res[cn][0].append(w); res[cn][1].append(i); outs[cn] = (h, rc)
            if len(set(outs.values())) > 1:
                print(f"skip {os.path.basename(d)}/{n}: outputs differ {outs}", flush=True); break
            wg = statistics.median(res["gcc"][0]); wc = statistics.median(res["clang"][0])
            ig = statistics.median(res["gcc"][1]); ic = statistics.median(res["clang"][1])
            label = os.path.basename(d) + '/' + n + (f" x{t}" if t else "")
            line = f"{label:<24} {' '.join(args):<16} gcc {wg:.3f}s clang {wc:.3f}s ({100*(wc/wg-1):+.1f}%)"
            if perf: line += f" | {ig/1e9:.3f}G vs {ic/1e9:.3f}G ({100*(ic/max(ig,1)-1):+.1f}%)"
            print(line, flush=True)
            # (the mean counts each program once: at the machine's threads, or its last count)
            if wg > 0.05 and (not tlist or t == tlist[-1]): tot["gcc"].append(wg); tot["clang"].append(wc)
        env.pop("OMP_NUM_THREADS", None)
if tot["gcc"]:
    import math
    gm = math.exp(sum(math.log(c / g) for g, c in zip(tot["gcc"], tot["clang"])) / len(tot["gcc"]))
    print(f"geometric mean, clang/gcc wall, over {len(tot['gcc'])} programs taking > 0.05 s: {gm:.3f}", flush=True)
