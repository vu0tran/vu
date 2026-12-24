import json, math, sys
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
for f in sys.argv[1:]:
    d = json.load(open(f)); cs = d["cases"]
    names = [k for k in next(iter(cs.values()))["median"] if k not in ("vu_before", "rust")]
    print(f"\n{d['platform']} {d['arch']}, {d['trials']} trials")
    for key in ("instructions", "user_instructions", "cpu_ns", "wall_ns", "switches"):
        rows = [(n, c["median"]) for n, c in sorted(cs.items()) if all(key in c["median"][k] for k in names + ["vu_before"])]
        if not rows: continue
        print(f"-- {key}: change against before"); print("%-10s %9s" % ("", "before") + "".join("%9s" % k.replace("vu_", "").replace("var_", "") for k in names))
        ch = {k: [] for k in names}
        for n, m in rows:
            b = m["vu_before"][key]
            for k in names: ch[k].append(m[k][key] / b)
            print("%-10s %9.2f" % (n, b / 1e6) + "".join("%+8.1f%%" % ((m[k][key] / b - 1) * 100) for k in names))
        print("%-10s %9s" % ("geomean", "") + "".join("%+8.1f%%" % ((gm(ch[k]) - 1) * 100) for k in names))
