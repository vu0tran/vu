#!/usr/bin/env python3
"""Whether macho.vu writes what the system's assembler does, without a Mac: every program of cases/ and bench/ (or the FILEs) is
lowered both ways, clang assembles the text for a Mac, and the two object files are compared, section by section. Run it
after arm64.vu learns an instruction: one that macho.vu doesn't know stops every build on a Mac that uses it.

    python3 macho_check.py [FILE.vu...]

Needs clang (its ARM64 target is enough) and front.sh to have been run.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import dev

def check(src, t):
    """'same', 'not compiled', or what differs."""
    emit, low = dev.emitter(False), dev.lowering()
    try: tree = dev.tree_of(src)
    except subprocess.CalledProcessError: return "not compiled"
    with open(t + "/a.s", "w") as f:
        if subprocess.run([emit, dev.tree_of(dev.D / "support.vu"), tree, "--macos"], stdout=f, stderr=subprocess.DEVNULL).returncode: return "not compiled"
    r = subprocess.run([low, t + "/a.s", "--macos", "--object", t + "/a.o"], capture_output=True, text=True)
    if r.returncode: return (r.stderr + r.stdout).strip().split("\n")[0]
    with open(t + "/b.s", "w") as f: subprocess.run([low, t + "/a.s", "--macos"], stdout=f, check=True)
    subprocess.run(["clang", "-target", "arm64-apple-macos13", "-c", t + "/b.s", "-o", t + "/b.o"], check=True)
    return dev.differ(dev.sections(t + "/a.o"), dev.sections(t + "/b.o")) or "same"

def main():
    files = [Path(x).resolve() for x in sys.argv[1:]] or sorted((dev.D / "cases").glob("*.vu")) + sorted((dev.ROOT / "bench").rglob("*.vu"))
    counts = {"same": 0, "not compiled": 0}
    wrong = 0
    with tempfile.TemporaryDirectory() as t:
        for f in files:
            how = check(f, t)
            if how in counts: counts[how] += 1
            else:
                wrong += 1
                print(f"{f}: {how}", flush=True)
    print(f"{counts['same']} the same, {wrong} not, {counts['not compiled']} not compiled")
    sys.exit(wrong > 0)

main()
