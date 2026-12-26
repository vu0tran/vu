#!/usr/bin/env python3
"""summary.py RESULTS [OUTDIR]: merge the per-application files into before.json and after.json (the
runner's own format) and print the tables: per-application medians and equal-weight geometric means."""
import json, math, statistics, sys
from pathlib import Path
res = Path(sys.argv[1]); out = Path(sys.argv[2]) if len(sys.argv) > 2 else None
CASES = "arena billiards buildplan classify dispatch edgecache editor inventory motion pack picker segments sheet track transit".split()
merged = {}
for w, name in (("base", "before"), ("next", "after")):
    m = None
    for c in CASES:
        d = json.load(open(res / f"{c}.{w}.json"))
        if m is None: m = {k: v for k, v in d.items() if k != "cases"}; m["cases"] = {}
        assert d["revision"] == m["revision"] and d["trials"] == m["trials"], (c, w)
        m["cases"].update(d["cases"])
    merged[name] = m
    if out: json.dump(m, open(out / f"{name}.json", "w"), indent=1)
b, a = merged["before"]["cases"], merged["after"]["cases"]
def gm(xs): return math.exp(sum(math.log(x) for x in xs) / len(xs))
UNITS = {"instructions": (1e6, "millions"), "wall_ns": (1e6, "ms"), "rss_bytes": (2 ** 20, "MiB")}
print("revisions:", merged["before"]["revision"], "->", merged["after"]["revision"], "trials", merged["after"]["trials"], merged["after"]["platform"], merged["after"]["rustc"])
for key, title in (("wall_ns", "Wall time"), ("instructions", "Retired instructions"), ("rss_bytes", "Peak RSS")):
    div, unit = UNITS[key]
    print(f"\n### {title} in {unit}\n")
    print("| Application | Vu before | Vu after | Change | Rust before | Rust after | Rust change | Vu after / Rust after |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    rv, rr, ratio = [], [], []
    for c in CASES:
        vb, va = b[c]["median"]["vu"][key], a[c]["median"]["vu"][key]
        rb, ra = b[c]["median"]["rust"][key], a[c]["median"]["rust"][key]
        rv.append(va / vb); rr.append(ra / rb); ratio.append(va / ra)
        print(f"| {c} | {vb / div:.2f} | {va / div:.2f} | {(va / vb - 1) * 100:+.1f}% | {rb / div:.2f} | {ra / div:.2f} | {(ra / rb - 1) * 100:+.1f}% | {va / ra:.3f} |")
    print(f"| **Geometric mean** | | | **{(gm(rv) - 1) * 100:+.1f}%** | | | **{(gm(rr) - 1) * 100:+.1f}%** | **{gm(ratio):.3f}** |")
    rb_ratio = gm([b[c]["median"]["vu"][key] / b[c]["median"]["rust"][key] for c in CASES])
    print(f"\n(Vu before / Rust before, geometric mean: {rb_ratio:.3f})")
# spread: how far apart the trials of one build were
print("\n### Spread of Vu's wall time within one build (max/min of the trials)\n")
for c in CASES:
    for name, d in (("before", b), ("after", a)):
        ws = [s["wall_ns"] for s in d[c]["samples"]["vu"]]
        print(f"{c} {name}: min {min(ws) / 1e6:.2f} med {statistics.median(ws) / 1e6:.2f} max {max(ws) / 1e6:.2f}", end="   ")
    print()
