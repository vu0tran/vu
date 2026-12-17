"""From the repository root, run python3 bench/fast/run.py on a quiet machine."""
from pathlib import Path
from statistics import median
from subprocess import check_output, run
from tempfile import TemporaryDirectory
from time import perf_counter
import os
import random

os.environ["OMP_NUM_THREADS"] = "1"
rng = random.Random(65)


def compare(label, commands):
    samples = {name: [] for name in commands}
    expected = None
    order = list(commands)
    for _ in range(5):
        rng.shuffle(order)
        for name in order:
            start = perf_counter()
            result = check_output(commands[name])
            samples[name].append(perf_counter() - start)
            if expected is None:
                expected = result
            if result != expected:
                raise ValueError((label, name, result, expected))
    print(label, " ".join(f"{name} {median(ts)*1000:.2f} ms" for name, ts in samples.items()), flush=True)


with TemporaryDirectory() as tmp:
    work = Path(tmp)
    for name, src in (("original", "examples/fannkuch.vu"), ("shuffle", "bench/fast/permute.vu"),
                      ("rows", "bench/fast/rows.vu")):
        run(["./vu", "build", src, "-o", work / name], check=True)
    run([os.environ.get("CC", "clang"), "-O3", "-march=native", "bench/fk.c", "-o", work / "C"], check=True)
    run(["rustc", "-C", "opt-level=3", "-C", "target-cpu=native", "bench/fk.rs", "-o", work / "Rust"], check=True)
    compare("fannkuch 11", {s: [work / s, "11"] for s in ("original", "shuffle", "C", "Rust")})
    for i, (name, n, passes) in enumerate([
            ("graph walk", 250000, 100), ("group", 200000, 50),
            ("JSON", 250000, 24), ("matrix", 512, 800), ("graph build", 500000, 1)]):
        compare(f"{name} {n} x {passes}", {
            mode: [work / "rows", str(i), str(j), str(n), str(passes)]
            for j, mode in enumerate(("original", "packed" if i != 2 else "streaming"))})
