import json, math, sys
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
for f in sys.argv[1:]:
    d = json.load(open(f)); cs = d["cases"]
    print(f"\n{d['platform']} {d['arch']} {d['cpus']} CPUs, {d['trials']} trials, {d['before'][:9]} -> {d['after'][:9]}")
    keys = [k for k in ("instructions", "user_instructions", "cpu_ns", "wall_ns", "sys_ns", "switches", "rss_bytes") if all(k in c["median"]["vu_after"] for c in cs.values())]
    print("%-10s" % "case" + "".join("%26s" % k for k in keys))
    ch = {k: [] for k in keys}
    for n, c in sorted(cs.items()):
        m = c["median"]; row = "%-10s" % n
        for k in keys:
            b, a = m["vu_before"][k], m["vu_after"][k]; div = 1 if k == "switches" else (2**20 if k == "rss_bytes" else 1e6)
            if b > 0 and a > 0: ch[k].append(a / b)
            row += "%9.2f>%8.2f %+6.1f%%" % (b / div, a / div, (a / b - 1) * 100 if b else 0)
        print(row)
    print("%-10s" % "geomean" + "".join("%25.1f%%" % ((gm(ch[k]) - 1) * 100) for k in keys))
    print("vs rust: " + ", ".join(f"{k} {gm([c['median']['vu_before'][k]/c['median']['rust'][k] for c in cs.values() if c['median']['rust'][k]>0 and c['median']['vu_before'][k]>0]):.3f}->{gm([c['median']['vu_after'][k]/c['median']['rust'][k] for c in cs.values() if c['median']['rust'][k]>0 and c['median']['vu_after'][k]>0]):.3f}" for k in keys))
