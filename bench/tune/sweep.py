#!/usr/bin/env python3
# Where fetching ahead starts to pay on this machine (branch idea-self-tune, NOTES.md): each
# memory-latency transformation's benchmark built four ways (VU_CDEFS): its size threshold forced to
# 1, "on" (the loop fetches ahead at every size); forced past any size, "off"; the default, "auto"
# (vu_tune in compiler/rt/runtime.c: this machine's thresholds); and "m1", M1's thresholds, which
# origin/main has everywhere. Each runs over sizes from cache-resident to far past the last-level
# cache, RUNS alternated runs, the median of the program's own timed loop (stderr's "lookup loop X s").
# The crossover is the smallest size where "on" beats "off"; "auto" should follow the faster of the
# two at every size. With --dist, then each transformation's distance, at its second-biggest size.
# Every variant's stdout must be identical (determinism: the thresholds change speed only).
#   python3 bench/tune/sweep.py [--runs 5] [--quick] [PROG...]     (from the repository's root)
import argparse, os, re, statistics, subprocess, sys, json, platform

ap = argparse.ArgumentParser()
ap.add_argument("--runs", type=int, default=5)
ap.add_argument("--quick", action="store_true", help="three sizes each, to check the script")
ap.add_argument("--json", default="")
ap.add_argument("--dist", action="store_true", help="also sweep the distances")
ap.add_argument("--variants", default="", help="more builds to compare, NAME=DEFS;NAME=DEFS (DEFS: VU_CDEFS, words split on commas)")
ap.add_argument("--sizes", default="", help="only these sizes (comma-separated), for every program run")
ap.add_argument("--out", default="bench/tune/out")
ap.add_argument("progs", nargs="*")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
HUGE = "(1ULL<<62)"
K = 1000
# name: (source, threshold macros, env for a size, sizes, bytes for a size (rough), distance macro, distances)
PROGS = {
    "map": ("bench/interleave/flat.vu", ["VU_PF_BYTES"], lambda n: {"SIZE": str(n)},
            [10*K, 20*K, 40*K, 80*K, 160*K, 320*K, 640*K, 1280*K, 2560*K, 5120*K, 10240*K], lambda n: 16 * (1 << (int(n / 0.875 - 1)).bit_length()),
            "VU_PF_AHEAD", [4, 8, 16, 32, 64]),
    "gather": ("bench/tune/gath.vu", ["VU_GPF_BYTES"], lambda n: {"N": str(n)},
               [16*1024, 32*1024, 64*1024, 128*1024, 256*1024, 512*1024, 1024*1024, 2048*1024, 8192*1024], lambda n: 8 * n,
               "VU_GPF_DFIX", [8, 16, 32, 64, 128]),
    "strmap": ("bench/strmap/dict.vu", ["VU_SPF_BYTES", "VU_PFS_BYTES"], lambda n: {"N": str(n), "Q": "4000000"},
               [5*K, 10*K, 20*K, 40*K, 80*K, 160*K, 320*K, 640*K, 1280*K], lambda n: 44 * n,
               "VU_SPF_D", [2, 4, 8, 12, 16]),
    "insert": ("bench/tune/fill.vu", ["VU_IPF_BYTES", "VU_PF_KEYS"], lambda n: {"N": str(n)},
               [16*K, 32*K, 64*K, 128*K, 256*K, 512*K, 1024*K, 2048*K, 4096*K], lambda n: 16 * (1 << (int(n / 0.875 - 1)).bit_length()),
               "VU_IPF_AHEAD", [4, 8, 16, 32, 64]),
    "tree": ("bench/interleave/bst.vu", ["VU_CHASE_HOPS"], lambda n: {"N": str(n), "Q": "2000000"},
             [4*K, 16*K, 64*K, 128*K, 256*K, 512*K, 1024*K, 4096*K], lambda n: 32 * n,
             None, []),
    "chain": ("bench/interleave/chain.vu", ["VU_CHASE_BYTES"], lambda n: {"N": str(n), "Q": "2000000"},
              [16*1024, 64*1024, 128*1024, 256*1024, 512*1024, 1024*1024, 2048*1024, 8192*1024], lambda n: 8 * n,
              None, []),
    "bfs": ("bench/gather/g3.vu", ["VU_GPF_BYTES", "VU_GPF_LBYTES"], lambda n: {"N": str(n), "REPS": str(max(1, 12000000 // n))},
            [4*1024, 16*1024, 64*1024, 256*1024, 1024*1024, 4096*1024], lambda n: 88 * n,
            None, []),
}
# origin/main's thresholds (M1's), every one
M1 = ["VU_PF_BYTES=8388608", "VU_IPF_BYTES=8388608", "VU_PF_KEYS=131072", "VU_SPF_BYTES=8388608", "VU_PFS_BYTES=8388608",
      "VU_GPF_BYTES=4194304", "VU_GPF_LBYTES=262144", "VU_CHASE_BYTES=8388608", "VU_CHASE_HOPS=23"]
TIME = re.compile(rb"lookup loop ([0-9.]+) s")

def build(src, out, defs):
    env = dict(os.environ)
    if defs: env["VU_CDEFS"] = " ".join(defs)
    p = subprocess.run(["./vu", "build", src, "-o", out], env=env, capture_output=True)
    if p.returncode != 0:
        sys.exit(f"build {src} {defs}: {p.stderr.decode()[-1500:]}")

def run(b, env):
    e = dict(os.environ); e.update(env)
    p = subprocess.run([b], env=e, capture_output=True)
    if p.returncode != 0: sys.exit(f"{b} {env}: exit {p.returncode}: {p.stderr.decode()[-500:]}")
    m = TIME.search(p.stderr)
    return float(m.group(1)), p.stdout

def cache_info():
    out = []
    if platform.system() == "Darwin":
        for k in ["machdep.cpu.brand_string", "hw.perflevel0.l2cachesize", "hw.l2cachesize", "hw.l3cachesize"]:
            p = subprocess.run(["sysctl", "-n", k], capture_output=True, text=True)
            out.append(f"{k}={p.stdout.strip()}")
    else:
        d = "/sys/devices/system/cpu/cpu0/cache"
        for i in range(8):
            try:
                rd = lambda f: open(f"{d}/index{i}/{f}").read().strip()
                out.append(f"L{rd('level')} {rd('type')} {rd('size')} shared {rd('shared_cpu_list')}")
            except OSError: break
        try:
            out.append([l for l in open("/proc/cpuinfo") if l.startswith(("model name", "CPU part"))][0].strip())
        except Exception: pass
    return out

results = {"machine": platform.machine(), "cache": cache_info(), "sweeps": {}, "distances": {}}
print("cache:", "; ".join(results["cache"]), flush=True)
same_all = True
for name in (a.progs or PROGS):
    src, macros, envf, sizes, bytesf, dmac, dists = PROGS[name]
    if a.quick: sizes = [sizes[0], sizes[len(sizes) // 2], sizes[-1]]
    if a.sizes: sizes = [int(x) for x in a.sizes.split(",")]
    bins = {"on": [f"{m}=1" for m in macros], "off": [f"{m}={'1000000' if m == 'VU_CHASE_HOPS' else HUGE}" for m in macros], "auto": [], "m1": M1}
    extra = [v.split("=", 1) for v in a.variants.split(";") if v]
    for vn, vd in extra: bins[vn] = vd.split(",")
    paths = {}
    for v, defs in bins.items():
        paths[v] = f"{a.out}/{name}_{v}"
        build(src, paths[v], defs)
    print(f"\n{name} ({src}): loop seconds, median of {a.runs}; on/off = threshold forced to 1 / never", flush=True)
    print(f"  {'size':>9} {'~bytes':>9} {'on':>7} {'off':>7} {'auto':>7} {'m1':>7} {'off/on':>6}  auto picks" + "".join(f" {vn:>9}" for vn, _ in extra), flush=True)
    rows = []
    for n in sizes:
        env = envf(n)
        t = {v: [] for v in bins}
        outs = {}
        for v in bins:
            _, outs[v] = run(paths[v], env)
        same = len(set(outs.values())) == 1
        same_all &= same
        for _ in range(a.runs):
            for v in bins:
                t[v].append(run(paths[v], env)[0])
        med = {v: statistics.median(t[v]) for v in t}
        best = "on" if med["on"] < med["off"] else "off"
        pick = "on" if abs(med["auto"] - med["on"]) < abs(med["auto"] - med["off"]) else "off"
        rows.append({"size": n, "bytes": bytesf(n), **med, "same": same})
        print(f"  {n:>9} {bytesf(n) / 1048576:>8.2f}M {med['on']:>7.3f} {med['off']:>7.3f} {med['auto']:>7.3f} {med['m1']:>7.3f} {med['off'] / med['on']:>6.2f}  {pick}{'' if pick == best else ' (not the faster)'}" + "".join(f" {med[vn]:>9.3f}" for vn, _ in extra) + f"{'' if same else '  OUTPUT DIFFERS'}", flush=True)
    results["sweeps"][name] = rows
    if dmac and a.dist and not a.quick:
        n = sizes[-2]
        env = envf(n)
        dp = {}
        for d in dists:
            dp[d] = f"{a.out}/{name}_d{d}"
            build(src, dp[d], [f"{dmac}={d}"] + [f"{m}=1" for m in macros])
        t = {d: [] for d in dists}
        outs = set()
        for d in dists: outs.add(run(dp[d], env)[1])
        for _ in range(a.runs):
            for d in dists: t[d].append(run(dp[d], env)[0])
        med = {d: statistics.median(t[d]) for d in dists}
        results["distances"][name] = {"size": n, "macro": dmac, "medians": med, "same": len(outs) == 1}
        same_all &= len(outs) == 1
        print(f"  {dmac} at size {n}: " + ", ".join(f"{d}: {med[d]:.3f}" for d in dists) + ("" if len(outs) == 1 else "  OUTPUT DIFFERS"), flush=True)
print("\nall outputs identical" if same_all else "\nOUTPUTS DIFFER", flush=True)
if a.json:
    json.dump(results, open(a.json, "w"), indent=1)
sys.exit(0 if same_all else 1)
