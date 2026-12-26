#!/usr/bin/env python3
# report_tables.py PREFIX: the README's tables, as Markdown, from ci/PREFIX-{macos,aarch64,x86_64}.json
# (ci_repeat.py's results): each case's change against the baseline, Vu over Rust, and the same
# cases across this round's earlier runs (ci/N-*.json).
import glob, json, math, os, sys
here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ci")
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
pct = lambda r: "%+.1f%%" % ((r - 1) * 100)
names = {"macos": "macOS (hosted, 3 CPUs)", "aarch64": "Linux ARM64 (hosted, 4 CPUs)", "x86_64": "Linux x86-64 (hosted, 4 CPUs)"}
runs = {}
for a in ("macos", "aarch64", "x86_64"):
    p = os.path.join(here, f"{sys.argv[1]}-{a}.json")
    if os.path.exists(p): runs[a] = json.load(open(p))
cases = sorted(next(iter(runs.values()))["cases"])
med = lambda d, c, who, k: d["cases"][c]["median"][who].get(k, 0)
has = lambda d, k: all(med(d, c, "vu_after", k) > 0 and med(d, c, "vu_before", k) > 0 for c in cases)

print("### Change against the baseline\n")
cols = []
for a, d in runs.items():
    for k, label in (("instructions", "instructions"), ("cpu_ns", "CPU"), ("wall_ns", "wall")):
        if has(d, k): cols.append((a, k, label))
print("| case | " + " | ".join(f"{a} {l}" for a, k, l in cols) + " |")
print("|---|" + "---:|" * len(cols))
for c in cases:
    print(f"| {c} | " + " | ".join(pct(med(runs[a], c, "vu_after", k) / med(runs[a], c, "vu_before", k)) for a, k, l in cols) + " |")
print("| **geometric mean** | " + " | ".join("**" + pct(gm([med(runs[a], c, "vu_after", k) / med(runs[a], c, "vu_before", k) for c in cases])) + "**" for a, k, l in cols) + " |")
print("\nPeak RSS, geometric mean: " + ", ".join(f"{a} {pct(gm([med(d, c, 'vu_after', 'rss_bytes') / med(d, c, 'vu_before', 'rss_bytes') for c in cases]))}" for a, d in runs.items()) + ".")

print("\n### Vu's time over Rust's (below 1: Vu is faster)\n")
cols = [(a, k, l) for a in runs for k, l in (("wall_ns", "wall"), ("cpu_ns", "CPU"))]
print("| case | " + " | ".join(f"{a} {l}" for a, k, l in cols) + " | behind on |")
print("|---|" + "---:|" * len(cols) + "---|")
for c in cases:
    r = [med(runs[a], c, "vu_after", k) / med(runs[a], c, "rust", k) for a, k, l in cols]
    b = sorted({a for (a, k, l), x in zip(cols, r) if x > 1.0})
    print(f"| {c} | " + " | ".join("%.2f" % x for x in r) + " | " + (", ".join(b) or "") + " |")
print("| **geometric mean** | " + " | ".join("**%.3f**" % gm([med(runs[a], c, "vu_after", k) / med(runs[a], c, "rust", k) for c in cases]) for a, k, l in cols) + " | |")
print("| before this round | " + " | ".join("%.3f" % gm([med(runs[a], c, "vu_before", k) / med(runs[a], c, "rust", k) for c in cases]) for a, k, l in cols) + " | |")

print("\n### The round's runs, in order (change against the same baseline)\n")
print("| run | code | runner | instructions | CPU | wall | classify instructions | classify CPU | classify wall | classify CPU over Rust's |")
print("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
for p in sorted(glob.glob(os.path.join(here, "*.json"))):
    d = json.load(open(p)); n = os.path.basename(p)[:-5]
    ch = lambda k: pct(gm([med(d, c, "vu_after", k) / med(d, c, "vu_before", k) for c in cases])) if has(d, k) else ""
    one = lambda k: pct(med(d, "classify", "vu_after", k) / med(d, "classify", "vu_before", k)) if med(d, "classify", "vu_before", k) > 0 and med(d, "classify", "vu_after", k) > 0 else ""
    # (callgrind's count where the runner's perf gives none: the x86-64 runners with AVX2)
    ins = one("instructions") or one("user_instructions")
    print(f"| {n.rsplit('-', 1)[0]} | `{d['after'][:9]}` | {n.rsplit('-', 1)[1]} | {ch('instructions')} | {ch('cpu_ns')} | {ch('wall_ns')} | {ins} | {one('cpu_ns')} | {one('wall_ns')} | {med(d, 'classify', 'vu_after', 'cpu_ns') / med(d, 'classify', 'rust', 'cpu_ns'):.2f} |")
