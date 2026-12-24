#!/usr/bin/env python3
# vs_rust.py RESULT.json...: for each of ci_repeat.py's results, Vu's time over Rust's per case (the
# medians of its trials: wall and CPU time, and instructions where the runner counts them), for the
# compiler before and after; then the cases where Vu is behind, and the geometric means.
import json, math, sys
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
for f in sys.argv[1:]:
    d = json.load(open(f)); cs = d["cases"]
    keys = [k for k in ("wall_ns", "cpu_ns", "instructions", "user_instructions", "rss_bytes") if all(k in c["median"]["vu_after"] and c["median"]["rust"].get(k, 0) > 0 for c in cs.values())]
    print(f"\n{d['platform']} {d['arch']}, {d['cpus']} CPUs, {d['trials']} trials, {d['before'][:9]} -> {d['after'][:9]}; cc: {d.get('cc', '')}")
    print("%-10s" % "case" + "".join("%22s" % (k + " b>a") for k in keys))
    r = {k: [[], []] for k in keys}; behind = []
    for n, c in sorted(cs.items()):
        m = c["median"]; row = "%-10s" % n
        for k in keys:
            b, a = m["vu_before"][k] / m["rust"][k], m["vu_after"][k] / m["rust"][k]
            r[k][0].append(b); r[k][1].append(a)
            row += "%14.2f >%5.2f" % (b, a)
        if m["vu_after"]["wall_ns"] > m["rust"]["wall_ns"] or m["vu_after"]["cpu_ns"] > m["rust"]["cpu_ns"]: behind.append(n)
        print(row)
    print("%-10s" % "geomean" + "".join("%14.3f >%5.3f" % (gm(r[k][0]), gm(r[k][1])) for k in keys))
    print("behind Rust in wall or CPU time:", ", ".join(behind) or "none")
