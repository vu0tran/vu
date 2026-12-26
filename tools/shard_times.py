"""Writes tests/shard_times/SUITE.tsv and the rows of tests/gate_times.tsv from a CI gate run's artifacts
(shard-times-N: each test's seconds, recorded by the suites under VU_SHARD_LOG, and gate_units.tsv, each
suite's or shard's seconds and processor seconds, recorded by gate.sh), for tests/shard.py to deal
shards by time and tests/gate_plan.py to make parts that take as long as each other.

  python3 tools/shard_times.py RUN_ID     (gh must be logged in; needs a run of gate.yml)

A test seen in several shards' logs keeps its largest time. Times are wall seconds in a part beside its
other suites: what they share with each other is what matters, not their absolute size.
A suite's row in gate_times.tsv (see the file's header): its load is its processor seconds over the
runner's cores (its own seconds if the gate runs it alone), its floor the least it can take: its
processor seconds or its seconds, whichever is less (a suite that had to share the cores took longer
than it needs; one that used several took fewer seconds than processor seconds), or just its seconds
if its part left the cores idle (then nothing held it back, and a suite that waits, on a server or
a clock, takes its seconds however few processor seconds those are). A suite the run didn't have
keeps its row. Run it on a gate where the compiler changed (every binary rebuilt): that is the case
to plan for, and a run that found its binaries in the cache measures much less.
"""
import glob, os, subprocess, sys, tempfile

run = sys.argv[1]
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with tempfile.TemporaryDirectory() as d:
    subprocess.run(["gh", "run", "download", run, "--pattern", "shard-times-*", "--dir", d], check=True)
    times = {}
    units = []   # [unit, seconds, processor seconds, t or a, the side-by-side phase's seconds, cores]
    for f in glob.glob(os.path.join(d, "*", "*.tsv")):
        suite = os.path.basename(f)[:-4]
        if suite == "gate_units":
            units += [l.rstrip("\n").split("\t") + [f] for l in open(f, errors="replace") if l.count("\t") == 5]
            continue
        t = times.setdefault(suite, {})
        for line in open(f, errors="replace"):
            parts = line.rstrip("\n").split("\t")
            if len(parts) != 2:
                continue
            try:
                sec = float(parts[1])
            except ValueError:
                continue
            t[parts[0]] = max(t.get(parts[0], 0.0), sec)
out = os.path.join(root, "tests", "shard_times")
os.makedirs(out, exist_ok=True)
for suite, t in sorted(times.items()):
    with open(os.path.join(out, suite + ".tsv"), "w") as f:
        f.write(f"# {suite}: seconds per test in gate run {run} (tools/shard_times.py)\n")
        for name in sorted(t):
            f.write(f"{name}\t{t[name]:.2f}\n")
    print(f"{suite}: {len(t)} tests, {sum(t.values()):.0f} s")

# ---- tests/gate_times.tsv
rows = {}   # suite -> [load, floor, loads by shard]
for unit, wall, cpu, kind, phase, cores, part in units:
    wall, cpu, phase, cores = float(wall), float(cpu), float(phase), max(int(cores), 1)
    name, _, shard = unit.partition("@")
    r = rows.setdefault(name, [0.0, 0.0, {}])
    if kind == "a":
        load, floor = wall, 0.0
    else:
        beside = sum(float(u[2]) for u in units if u[3] == "t" and u[6] == part)
        idle = phase > 0 and beside < 0.6 * cores * phase
        load, floor = cpu / cores, (wall if idle else min(wall, cpu))
    r[0] += load; r[1] += floor
    r[2][int(shard.split("of")[0]) if shard else 1] = load
path = os.path.join(root, "tests", "gate_times.tsv")
old = open(path).read().splitlines()
head = [l for l in old if l.startswith("#")]
had = {l.split("\t")[0]: l.split("\t") for l in old if l and not l.startswith("#")}
pool = {"run_targeted.sh", "run_differential.sh"}   # (workers of their own: as many shards as wanted)
with open(path, "w") as f:
    f.write("\n".join(head) + "\n")
    for name in list(had) + [n for n in sorted(rows) if n not in had]:
        o = had.get(name, [name, "30", "1", "0", "0"])
        if name not in rows:
            f.write("\t".join(o) + "\n")
            continue
        load, floor, by = rows[name]
        fixed = 0.0
        if float(o[3]) > 0 and len(by) > 1 and 1 in by:   # what only shard 1 has: its load over the others' mean
            fixed = max(0.0, by[1] - (load - by[1]) / (len(by) - 1))
        elif float(o[3]) > 0:
            fixed = float(o[3])
        f.write(f"{name}\t{load:.0f}\t{o[2]}\t{fixed:.0f}\t{0 if name in pool else floor:.0f}\n")
print(f"gate_times.tsv: {len(rows)} suites measured, {sum(r[0] for r in rows.values()):.0f} s of load")
