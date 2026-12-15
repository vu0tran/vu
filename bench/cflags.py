#!/usr/bin/env python3
# C compiler flag variants on Vu's emitted C, for choosing vu build's flags (with perf, where the
# machine allows it, instructions too; run by .github/workflows/bench-cflags.yml on Linux runners).
#   python3 bench/cflags.py [ROUNDS]     (VARIANTS=gcc,clang picks some; NOPGO=1, NORUST=1 skip parts)
# The compiler is also built profile-guided (vu build --pgo) with gcc and clang. The Rust twins
# are bench/*.rs and, for the two from $PLB, bench/cflags/*.rs (md5.rs stands in for the md5 crate).
# Emits the C of the six examples and of the compiler, compiles each with every variant, runs them
# alternated ROUNDS times; prints median wall and (when perf works) median instructions.
import os, subprocess, sys, time, statistics, hashlib, shutil, re
R = int(sys.argv[1]) if len(sys.argv) > 1 else 5
root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
work = os.environ.get("RUNNER_TEMP", "/tmp") + "/flags"
os.makedirs(work, exist_ok=True)
vuc = root + "/compiler/vuc"
env = dict(os.environ, VU_STD=root + "/std")
def sh(cmd, **kw):
    r = subprocess.run(cmd, shell=True, env=env, **kw)
    if r.returncode != 0: print("FAILED:", cmd, flush=True); sys.exit(1)
benches = [("binarytrees", "19"), ("nbody", "20000000"), ("spectralnorm", "4000"), ("nsieve", "12"),
           ("fannkuch", "10"), ("mandelbrot", "4000")]
# (PROGS=nbody,spectralnorm: only those, and not the compiler (nor its profile-guided builds): a run of
# minutes, for trying a change to one program's C)
quick = os.environ.get("PROGS", "")
if quick:
    benches = [b for b in benches if b[0] in quick.split(",")]
    os.environ["NOPGO"] = "1"
# (MORE="soa2=bench/design/soa2.vu=1000000;...": more programs, NAME=PATH=ARG, PATH from the repository's
# root; no Rust twin)
srcpath = {}
for m in [m for m in os.environ.get("MORE", "").split(";") if m.strip()]:
    n, pth, a = m.split("=")
    benches.append((n, a)); srcpath[n] = pth
for b, _ in benches:
    sh(f"{vuc} build {root}/{srcpath.get(b, 'examples/' + b + '.vu')} -o {work}/{b}.vu --emit-c {work}/{b}.c")
sh(f"cp {root}/compiler/vuc_seed_tail.h {work}/ && cp {root}/compiler/vuc_seed.c {work}/vuc.c")
base = "-std=gnu11 -fwrapv -fno-math-errno -fno-trapping-math -ffp-contract=off -w -O3 -march=native"
gccb = base + " --param=max-completely-peeled-insns=100"
clangb = base + " -fbracket-depth=1000000"
# (as vu build gives clang on x86-64: its loops that sum Floats vectorized with the sum kept in order)
if os.uname().machine == "x86_64": clangb += " -mllvm -force-ordered-reductions"
hard = "-fno-stack-protector -fcf-protection=none -fno-stack-clash-protection"
x86 = os.uname().machine == "x86_64"
if not x86: hard = "-fno-stack-protector -fno-stack-clash-protection"
nosp = "-fno-stack-protector"
nocet = "-fcf-protection=none" if x86 else ""
variants = [
    ("gcc", "gcc", gccb),
    ("gcc-hard", "gcc", gccb + " " + hard),
    ("gcc-nosp", "gcc", gccb + " " + nosp),
    ("gcc-nocet", "gcc", gccb + " " + nocet),
    ("gcc-nosp-nocet", "gcc", gccb + " " + nosp + " " + nocet),
    ("gcc-noclash", "gcc", gccb + " -fno-stack-clash-protection"),
    ("gcc-nofortify", "gcc", gccb + " -U_FORTIFY_SOURCE"),
    ("gcc-noplt", "gcc", gccb + " -fno-plt"),
    ("gcc-nopie", "gcc", gccb + " -fno-pie -no-pie"),
    ("gcc-all", "gcc", gccb + " " + hard + " -fno-plt -fno-pie -no-pie"),
    ("gcc-nowrapv", "gcc", gccb.replace("-fwrapv ", "")),
    ("clang", "clang", clangb),
    ("clang-all", "clang", clangb + " " + hard + " -fno-plt -fno-pie -no-pie"),
]
# (x86: where a hot loop starts matters; -falign-loops=32 puts every loop on a 32-byte boundary)
variants += [("gcc-align", "gcc", gccb + " -falign-loops=32"), ("gcc-nosp-align", "gcc", gccb + " " + nosp + " -falign-loops=32")]
if not x86:
    variants = [v for v in variants if v[0] != "gcc-nocet"]
    # (on ARM, gcc's -march=native picks the instructions but not the tuning; -mcpu=native both)
    variants += [("gcc-mcpu", "gcc", gccb.replace("-march=native", "-mcpu=native")),
                 ("gcc-mcpu-nosp", "gcc", gccb.replace("-march=native", "-mcpu=native") + " " + nosp),
                 ("clang-mcpu", "clang", clangb.replace("-march=native", "-mcpu=native"))]
# (EXTRA="-fno-tree-slp-vectorize;-O2": gcc-x1 and clang-x1 with the first flags added, gcc-x2 and
# clang-x2 with the second, and so on; picked with the others by VARIANTS)
for k, ex in enumerate([e for e in os.environ.get("EXTRA", "").split(";") if e.strip()]):
    variants += [(f"gcc-x{k + 1}", "gcc", gccb + " " + ex), (f"clang-x{k + 1}", "clang", clangb + " " + ex)]
    print(f"x{k + 1}: {ex}", flush=True)
only = os.environ.get("VARIANTS") or "gcc,gcc-nosp,gcc-noclash,gcc-align,gcc-nosp-align,gcc-mcpu,gcc-mcpu-nosp,clang-mcpu"
if only != "all": variants = [v for v in variants if v[0] in only.split(",")]
progs = [b for b, _ in benches] + ([] if quick else ["vuc"])
print("gcc:", subprocess.run("gcc --version | head -1", shell=True, capture_output=True, text=True).stdout.strip())
print("clang:", subprocess.run("clang --version | head -1", shell=True, capture_output=True, text=True).stdout.strip())
print("cpu:", subprocess.run("grep -m1 'model name' /proc/cpuinfo || lscpu | grep -m1 Model", shell=True, capture_output=True, text=True).stdout.strip(), os.cpu_count(), "cpus", flush=True)
def uses_pool(p):
    c = open(f"{work}/{p}.c").read()
    i = c.find("\n/* vu-parts */\n")
    return i >= 0 and ("vu_par_" in c[i:] or "vu_rsite" in c[i:])
ctime = {}
for name, cc, fl in variants:
    for p in progs:
        # (a program whose C runs loops on Vu's thread pool (spectralnorm, mandelbrot, and binarytrees since
        # its sum became a parallel loop) is built as vu build builds it: -pthread -DVU_PAR. Vu's par loops
        # are OpenMP regions only with VU_PAR_OMP=1, and the C calls the pool otherwise)
        omp = " -pthread -DVU_PAR" if uses_pool(p) else ""
        t = time.time()
        sh(f"{cc} {fl}{omp} {work}/{p}.c -o {work}/{p}.{name} -lm")
        ctime[(name, p)] = time.time() - t
    if quick: print(f"compiled {name}", flush=True)
    else: print(f"compiled {name}: vuc {ctime[(name, 'vuc')]:.1f} s, size vuc {os.path.getsize(work + '/vuc.' + name)}", flush=True)
    # (ASM=fn_advance__len: that function's instructions in each program built with this variant)
    for fn in [f for f in os.environ.get("ASM", "").split(",") if f]:
        for p in progs:
            out = subprocess.run(f"objdump -d --no-show-raw-insn --disassemble={fn} {work}/{p}.{name}", shell=True, capture_output=True, text=True).stdout
            body = [l for l in out.splitlines() if l.startswith(" ") and ":" in l]
            if body: print(f"== {name} {p} {fn}: {len(body)} instructions\n" + "\n".join(body), flush=True)
# the compiler profile-guided (vu build --pgo), with each C compiler
pgo = []
if not os.environ.get("NOPGO"):
    for cc in ("gcc", "clang"):
        t = time.time()
        sh(f"cd {root}/compiler && CC={cc} ./vuc build vuc.vu -o {work}/vuc.{cc}-pgo --pgo 'check {root}/ts/vlint.vu' --pgo 'check {root}/knip/vknip.vu'")
        print(f"compiled {cc}-pgo: vuc {time.time() - t:.1f} s, size {os.path.getsize(work + '/vuc.' + cc + '-pgo')}", flush=True)
        pgo.append((cc + "-pgo", cc, ""))
# the shipped tools (TOOLS=1): vlint and vjq, plain and profile-guided, with each C compiler, trained
# as packaging/tools/build.sh trains them
tools = []
if os.environ.get("TOOLS") == "1":
    # (TOOLMARCH=x86-64-v2: also each built for that CPU, as packaging/tools/build.sh builds them: "-m" after the name)
    tm = os.environ.get("TOOLMARCH", "")
    for cc in ("gcc", "clang"):
        for pg in ("", "-pgo") + (("-m", "-pgo-m") if tm else ()):
            t = time.time()
            menv = f"VU_MARCH={tm} " if pg.endswith("-m") else ""
            pgf = pg.replace("-m", "") if pg != "-m" else ""
            vl = f"--pgo vtests" if pgf else ""
            vj = f"--pgo '-L tests/modules --run-tests tests/jq.test'" if pgf else ""
            sh(f"cd {root}/ts && {menv}CC={cc} VU_SPLIT=off ../compiler/vuc build --release vlint.vu -o {work}/vlint.{cc}{pg} {vl}")
            sh(f"cd {root}/jq && {menv}CC={cc} VU_SPLIT=off ../compiler/vuc build --release vjq.vu -o {work}/vjq.{cc}{pg} {vj}")
            print(f"compiled tools {cc}{pg}: {time.time() - t:.1f} s, vlint {os.path.getsize(work + '/vlint.' + cc + pg)}", flush=True)
            tools.append((cc + pg, cc, ""))
# (perf counts only where it prints a number: on some hosts it's there and counts nothing)
def perf_works():
    if shutil.which("perf") is None: return False
    r = subprocess.run("perf stat -x, -e instructions:u true", shell=True, capture_output=True, text=True)
    return r.returncode == 0 and any(l.split(",")[0].isdigit() for l in r.stderr.splitlines())
perf = perf_works()
print("perf:", perf, flush=True)
def run(cmd):
    if perf: cmd = ["perf", "stat", "-x,", "-e", "instructions:u"] + cmd
    t = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, env=env, cwd=root)
    w = time.perf_counter() - t
    if p.returncode not in (0, 1):
        print("FAILED:", " ".join(cmd), "exit", p.returncode, p.stderr.decode(errors="replace")[-300:], flush=True)
        sys.exit(1)
    ins = 0
    if perf:
        for l in p.stderr.decode(errors="replace").splitlines():
            f = l.split(",")
            if len(f) > 2 and "instructions" in f[2]:
                try: ins = int(f[0])
                except ValueError: pass
    return w, ins, hashlib.md5(p.stdout).hexdigest()
cases = [(b, [b], [a]) for b, a in benches] + ([] if quick else [("vuc-self", ["vuc"], ["check", "compiler/vuc.vu"]), ("vuc-vlint", ["vuc"], ["check", "ts/vlint.vu"])])
if tools:
    cases += [("vlint-probes", ["vlint"], ["--threads", "1", root + "/ts/probes"]),
              ("vjq-man", ["vjq"], ["-L", root + "/jq/tests/modules", "--run-tests", root + "/jq/tests/man.test"])]
for label, (p,), args in cases:
    vs = variants + (pgo if p == "vuc" else []) if p not in ("vlint", "vjq") else tools
    res = {n: ([], []) for n, _, _ in vs}
    outs = {}
    for _ in range(R):
        for n, _, _ in vs:
            w, i, h = run([f"{work}/{p}.{n}"] + args)
            res[n][0].append(w); res[n][1].append(i); outs.setdefault(n, h)
    b0 = None
    line = f"{label:<13}"
    for n, _, _ in vs:
        w = statistics.median(res[n][0]); i = statistics.median(res[n][1])
        if b0 is None: b0 = (w, i)
        d = "" if outs[n] == outs[variants[0][0]] else " DIFFERS"
        line += f" | {n} {w:.3f}s ({100*(w/b0[0]-1):+.1f}%)"
        if perf: line += f" {i/1e9:.3f}G ({100*(i/max(b0[1],1)-1):+.1f}%)"
        line += d
    print(line, flush=True)
# Rust twins, for reference (bench/*.rs, and bench/cflags/*.rs for the ones from $PLB)
if shutil.which("rustc") and not os.environ.get("NORUST"):
    rf = "-C opt-level=3 -C target-cpu=native -C codegen-units=1 -C lto=fat"
    fd = root + "/bench/cflags"
    sh(f"rustc {rf} --crate-type rlib --crate-name md5 {fd}/md5.rs -o {work}/libmd5.rlib")
    srcs = {"binarytrees": fd + "/bt.rs", "nbody": fd + "/nbody.rs", "spectralnorm": root + "/bench/snt.rs",
            "nsieve": root + "/bench/ns.rs", "fannkuch": root + "/bench/fk.rs", "mandelbrot": root + "/bench/mbt.rs"}
    for b, a in benches:
        if b in srcpath: continue
        ext = f" --edition 2021 --extern md5={work}/libmd5.rlib" if b == "mandelbrot" else ""
        sh(f"rustc {rf}{ext} {srcs[b]} -o {work}/{b}.rs")
        if os.environ.get("ASM"):
            # (the Rust twin's divides and square roots, scalar or packed: whether it does several at once)
            out = subprocess.run(f"objdump -d --no-show-raw-insn {work}/{b}.rs | grep -oE '\\b(v?(div|sqrt)[sp][sd]|fdiv|fsqrt)\\b[^,]*' | sort | uniq -c", shell=True, capture_output=True, text=True).stdout
            print(f"== rust {b} divides and square roots:\n{out}", flush=True)
        ws, iss = [], []
        h0 = run([f"{work}/{b}.{variants[0][0]}", a])[2]
        for _ in range(R):
            w, i, h = run([f"{work}/{b}.rs", a]); ws.append(w); iss.append(i)
        d = "" if h == h0 else " DIFFERS"
        print(f"rust {b:<13} {statistics.median(ws):.3f}s" + (f" {statistics.median(iss)/1e9:.3f}G" if perf else "") + d, flush=True)
