#!/usr/bin/env python3
"""Run only the development cases present in this checkout."""
import argparse
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FILES = ("README.md", "app.rs", "app.vu", "example.json", "fixture.py", "golden.json")
RUST = ["rustc", "--edition=2021", "-O"]
DARWIN = sys.platform == "darwin"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(directory):
    # Hash fixed-width file digests in a fixed order.
    return digest(b"".join(hashlib.sha256((directory / f).read_bytes()).digest()
                           for f in FILES))


def lock():
    record = json.loads((HERE / "split.json").read_text())
    require(record["version"] == 1 and len(record["development"]) == 15,
            "expected a frozen v1 development set")
    return record


def verify(root, cases):
    actual = {p.name for p in root.iterdir() if p.is_dir()}
    require(actual == set(cases), "case inventory differs from the frozen split")
    for name, expected in cases.items():
        require(fingerprint(root / name) == expected, f"{name} differs from its frozen version")


def load_inputs(case):
    small = json.loads((case / "example.json").read_text())
    expected = (bytes.fromhex(small["stdout_hex"]) if "stdout_hex" in small
                else small["stdout"].encode())
    yield "example", small["stdin"].encode(), digest(expected)
    golden = json.loads((case / "golden.json").read_text())
    for tag in ("smoke", "work"):
        f = golden[tag]
        data = subprocess.check_output([sys.executable, str(case / "fixture.py"),
                                        str(f["scale"]), str(f["seed"])], timeout=240)
        require(digest(data) == f["stdin"], f"{case.name} {tag} input changed")
        yield tag, data, f["stdout"]


def build(case, work, repo):
    programs = {"vu": work / "app_vu", "rust": work / "app_rs"}
    env = os.environ.copy()
    # Derive std from the same tree as the compiler. No optimization overrides.
    for key in list(env):
        if key.startswith("VU_"):
            del env[key]
    subprocess.run([repo / "vu", "build", case / "app.vu", "-o", programs["vu"]],
                   cwd=repo, env=env, check=True, timeout=600)
    subprocess.run([*RUST, case / "app.rs", "-o", programs["rust"]],
                   env=env, check=True, timeout=240)
    return programs


@lru_cache(maxsize=1)
def counters_available():
    if not DARWIN:
        return False
    # Probe independently. A sandbox can allow exec but reject kern.clockrate.
    probe = subprocess.run(["/usr/bin/time", "-l", "/usr/bin/true"], capture_output=True)
    if probe.returncode:
        print("macOS counters unavailable, measuring wall time only", file=sys.stderr)
        return False
    return True


def execute(binary, data, expected, measured):
    cmd = [str(binary)]
    if measured and counters_available():
        cmd = ["/usr/bin/time", "-l", *cmd]
    start = time.perf_counter_ns()
    child = subprocess.run(cmd, input=data, capture_output=True, timeout=240)
    elapsed = time.perf_counter_ns() - start
    require(child.returncode == 0, f"{binary.name} exit {child.returncode} "
            + child.stderr[:500].decode(errors="replace"))
    require(digest(child.stdout) == expected, f"{binary.name} output mismatch")
    if not measured:
        return child.stdout
    sample = {"wall_ns": elapsed}
    if counters_available():
        for key, label in (("instructions", b"instructions retired"),
                           ("rss_bytes", b"maximum resident set size")):
            match = re.search(rb"(\d+)\s+" + label, child.stderr)
            if match and int(match[1]) > 0:
                sample[key] = int(match[1])
    return sample


def run_case(case, repo, runs):
    with tempfile.TemporaryDirectory() as tmp:
        pair = build(case, Path(tmp), repo)
        for tag, data, expected in load_inputs(case):
            results = [execute(binary, data, expected, False) for binary in pair.values()]
            require(results[0] == results[1], f"{case.name} {tag} output mismatch")
        if not runs:
            return {"checked": True}
        # The last validated fixture is the workload. Input generation and
        # compilation are excluded. Recheck all bytes on every trial.
        samples = {lang: [] for lang in pair}
        for i in range(runs):
            order = ("rust", "vu") if i % 2 else ("vu", "rust")
            for lang in order:
                samples[lang].append(execute(pair[lang], data, expected, True))
        medians = {}
        for lang, rows in samples.items():
            keys = set.intersection(*(set(row) for row in rows))
            medians[lang] = {k: statistics.median(row[k] for row in rows)
                             for k in sorted(keys)}
        return {"samples": samples, "median": medians}


def compare(root, cases, repo, runs, selected=None):
    verify(root, cases)
    names = sorted(selected or cases)
    require(set(names) <= set(cases), "unknown development case")
    results = {}
    for name in names:
        try:
            results[name] = run_case(root / name, repo, runs)
        except (ValueError, subprocess.SubprocessError) as exc:
            raise RuntimeError(f"{name} failed: {exc}") from exc
        print("PASS", name, json.dumps(results[name].get("median", {})), flush=True)
    return results


def report(results, revision, runs, split):
    return {"corpus": split["corpus"], "revision": revision, "trials": runs,
            "platform": platform.platform(), "arch": platform.machine(),
            "rustc": subprocess.check_output(["rustc", "-V"], text=True).strip(),
            "cases": results}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["check", "bench"], nargs="?", default="check")
    p.add_argument("--case", action="append", help="repeat to run a subset")
    p.add_argument("--runs", type=int, default=5)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    require(args.runs > 0, "runs must be positive")
    split = lock()
    runs = args.runs if args.mode == "bench" else 0
    results = compare(HERE / "cases", split["development"], REPO, runs, args.case)
    if args.output:
        rev = subprocess.check_output(["git", "describe", "--always", "--dirty"],
                                      cwd=REPO, text=True).strip()
        with args.output.open("x") as f:
            json.dump(report(results, rev, runs, split), f, indent=2)
    print(f"Passed {len(results)} development cases")


if __name__ == "__main__":
    main()
