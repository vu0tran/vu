"""Diagnostic builds only. Run from the repository root on macOS."""
import json
import os
from pathlib import Path
import random
import statistics
import subprocess
import sys
import tempfile

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / "bench/field"))
import run


def measure(case, temp):
    builds = {"default": {}, "wide": {"VU_NL": "0"}}
    if case.name == "picker":
        builds.update(
            no_prefetch={"VU_CDEFS": "VU_GPF_BYTES=UINT64_MAX"},
            both={"VU_NL": "0", "VU_CDEFS": "VU_GPF_BYTES=UINT64_MAX"},
        )
    env = {k: v for k, v in os.environ.items() if not k.startswith("VU_")}
    paths = {}
    for name, settings in builds.items():
        paths[name] = temp / name
        subprocess.run(
            [ROOT / "vu", "build", case / "app.vu", "-o", paths[name]],
            env={**env, **settings},
            check=True,
            timeout=600,
        )
    for tag, data, expected in run.load_inputs(case):
        for path in paths.values():
            run.execute(path, data, expected, False)
    assert tag == "work"
    samples = {name: [] for name in builds}
    rng = random.Random(int(sys.argv[2]))
    order = list(paths)
    for i in range(24):
        if i % 2 == 0:
            rng.shuffle(order)
        else:
            order.reverse()
        for name in order:
            samples[name].append(run.execute(paths[name], data, expected, True))
    for name, rows in samples.items():
        print(
            case.name,
            name,
            {k: statistics.median(r[k] for r in rows) for k in rows[0]},
            flush=True,
        )
    return samples


def main():
    cases = run.HERE / "cases"
    run.verify(cases, run.lock()["development"])
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("picker", "sheet", "transit"):
            results[name] = measure(cases / name, Path(tmp))
    Path(sys.argv[1]).write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
