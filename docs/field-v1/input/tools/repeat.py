#!/usr/bin/env python3
"""repeat.py OUT.json TRIALS [CASE...]: the alternating repeat. For each development application the
baseline's Vu build, the candidate's Vu build and the Rust reference are built once (the field
runner's own build), checked on the example, smoke and work inputs, and then timed TRIALS times
on the work input with the runner's own execute(), the three programs taking turns within every
trial in an order that rotates. Raw samples are kept; medians and geometric means are printed.
FIELD_BASE and FIELD_NEXT name the two checkouts."""
import json, math, os, statistics, sys, tempfile
from pathlib import Path
base, cand = Path(os.environ["FIELD_BASE"]), Path(os.environ["FIELD_NEXT"])
sys.path.insert(0, str(cand / "bench" / "field"))
import run as field
out, trials = Path(sys.argv[1]), int(sys.argv[2])
split = field.lock()
field.verify(field.HERE / "cases", split["development"])
names = sorted(sys.argv[3:] or split["development"])
result = {"corpus": split["corpus"], "trials": trials, "before": field.subprocess.check_output(["git", "-C", str(base), "rev-parse", "HEAD"], text=True).strip(),
          "after": field.subprocess.check_output(["git", "-C", str(cand), "rev-parse", "HEAD"], text=True).strip(), "cases": {}}
if out.exists(): result["cases"] = json.loads(out.read_text())["cases"]
for name in names:
    case = field.HERE / "cases" / name
    with tempfile.TemporaryDirectory() as tmp:
        wb, wc = Path(tmp) / "b", Path(tmp) / "c"; wb.mkdir(); wc.mkdir()
        progs = {"vu_before": field.build(base / "bench" / "field" / "cases" / name, wb, base)["vu"]}
        pair = field.build(case, wc, cand)
        progs["vu_after"], progs["rust"] = pair["vu"], pair["rust"]
        for tag, data, expected in field.load_inputs(case):
            for b in progs.values(): field.execute(b, data, expected, False)
        samples = {k: [] for k in progs}
        order = list(progs)
        for i in range(trials):
            for k in order[i % 3:] + order[:i % 3]:
                samples[k].append(field.execute(progs[k], data, expected, True))
    med = {k: {m: statistics.median(r[m] for r in rows) for m in ("instructions", "rss_bytes", "wall_ns")} for k, rows in samples.items()}
    result["cases"][name] = {"samples": samples, "median": med}
    out.write_text(json.dumps(result, indent=1))
    b, a, r = med["vu_before"], med["vu_after"], med["rust"]
    print(f"{name:10s} wall {b['wall_ns'] / 1e6:7.2f} -> {a['wall_ns'] / 1e6:7.2f} ms ({(a['wall_ns'] / b['wall_ns'] - 1) * 100:+5.1f}%) rust {r['wall_ns'] / 1e6:7.2f} | "
          f"ins {b['instructions'] / 1e6:7.2f} -> {a['instructions'] / 1e6:7.2f} M ({(a['instructions'] / b['instructions'] - 1) * 100:+5.1f}%) | "
          f"rss {b['rss_bytes'] / 2**20:6.2f} -> {a['rss_bytes'] / 2**20:6.2f} MiB ({(a['rss_bytes'] / b['rss_bytes'] - 1) * 100:+5.1f}%)", flush=True)
gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
cs = result["cases"]
for m in ("wall_ns", "instructions", "rss_bytes"):
    print(f"geometric mean {m}: after/before {(gm([c['median']['vu_after'][m] / c['median']['vu_before'][m] for c in cs.values()]) - 1) * 100:+.1f}%, "
          f"after/rust {gm([c['median']['vu_after'][m] / c['median']['rust'][m] for c in cs.values()]):.3f}, before/rust {gm([c['median']['vu_before'][m] / c['median']['rust'][m] for c in cs.values()]):.3f} ({len(cs)} applications)")
