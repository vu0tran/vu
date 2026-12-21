"""Aggregate Vu CPU samples on the 15 field development workloads."""
import collections
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path.cwd()
sys.path.insert(0, str(root / "bench/field"))
import run


def main():
    split = run.lock()
    cases = run.HERE / "cases"
    run.verify(cases, split["development"])
    env = {k: v for k, v in os.environ.items() if not k.startswith("VU_")}
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        for name in sorted(cases.iterdir(), key=lambda x: (x.name != "picker", x.name)):
            if name.name not in split["development"]:
                continue
            exe = base / "app"
            subprocess.run(
                [root / "vu", "build", name / "app.vu", "--profile", "-o", exe],
                env=env,
                check=True,
            )
            tag, data, expected = list(run.load_inputs(name))[-1]
            run.require(tag == "work", name.name)
            hits = collections.Counter()
            counts = []
            for attempt in range(100):
                for suffix in ("txt", "folded"):
                    (base / f"out.{suffix}").unlink(missing_ok=True)
                proc = subprocess.run(
                    [exe],
                    input=data,
                    capture_output=True,
                    env=dict(env, VU_PROF_OUT=str(base / "out")),
                    check=True,
                    timeout=240,
                )
                run.require(run.digest(proc.stdout) == expected, name.name)
                if (
                    not (base / "out.txt").stat().st_size
                    and b"vu profile: 0 samples" in proc.stderr
                ):
                    counts.append(0)
                    continue
                report = (base / "out.txt").read_text()
                counts.append(int(report.split()[2]))
                for line in (base / "out.folded").read_text().splitlines():
                    stack, n = line.rsplit(" ", 1)
                    hits[stack.split(";")[-1]] += int(n)
                if sum(counts) >= 500:
                    break
            run.require(sum(hits.values()) == sum(counts) > 0, name.name)
            results[name.name] = dict(
                samples_per_run=counts, locations=dict(hits.most_common())
            )
            print(name.name, sum(counts), hits.most_common(4), flush=True)
            Path(sys.argv[1]).write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
