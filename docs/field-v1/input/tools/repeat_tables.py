#!/usr/bin/env python3
"""repeat_tables.py REPEAT.json: the tables of the report from repeat.py's raw samples."""
import json, math, sys
d = json.load(open(sys.argv[1])); cs = d["cases"]
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
print(f"{d['before'][:12]} -> {d['after'][:12]}, {d['trials']} trials")
for key, title, div in (("instructions", "Retired instructions in millions", 1e6), ("wall_ns", "Wall time in ms", 1e6), ("rss_bytes", "Peak RSS in MiB", 2 ** 20)):
    print(f"\n### {title}\n")
    print("| Application | Vu before | Vu after | Change | Rust | Vu before / Rust | Vu after / Rust |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    ch, rb, ra = [], [], []
    for c in sorted(cs):
        m = cs[c]["median"]; b, a, r = m["vu_before"][key], m["vu_after"][key], m["rust"][key]
        ch.append(a / b); rb.append(b / r); ra.append(a / r)
        print(f"| {c} | {b / div:.2f} | {a / div:.2f} | {(a / b - 1) * 100:+.1f}% | {r / div:.2f} | {b / r:.3f} | {a / r:.3f} |")
    print(f"| **Geometric mean** | | | **{(gm(ch) - 1) * 100:+.1f}%** | | **{gm(rb):.3f}** | **{gm(ra):.3f}** |")
