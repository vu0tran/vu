"""Writes tests/shard_times/SUITE.tsv from a CI gate run's artifacts (shard-times-N: each test's seconds,
recorded by the suites under VU_SHARD_LOG), for tests/shard.py to deal shards by time.

  python3 tools/shard_times.py RUN_ID     (gh must be logged in; needs a run of gate.yml)

A test seen in several shards' logs keeps its largest time. Times are wall seconds in a part beside its
other suites: what they share with each other is what matters, not their absolute size.
"""
import glob, os, subprocess, sys, tempfile

run = sys.argv[1]
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with tempfile.TemporaryDirectory() as d:
    subprocess.run(["gh", "run", "download", run, "--pattern", "shard-times-*", "--dir", d], check=True)
    times = {}
    for f in glob.glob(os.path.join(d, "*", "*.tsv")):
        suite = os.path.basename(f)[:-4]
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
