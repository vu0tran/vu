#!/usr/bin/env python3
"""Final scoring only. Bind v1 to one immutable compiler before opening the archive."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from partition import draw
from run import REPO, compare, lock, report, require

SEAL = "refs/vu-field/v1/evaluated"


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def seal(repo, commit):
    require(re.fullmatch("[a-f0-9]{40}", commit), "provide a full compiler commit ID")
    require(git(repo, "rev-parse", "--verify", commit+"^{commit}") == commit,
            "missing candidate")
    existing = git(repo, "for-each-ref", "--format=%(objectname)", SEAL)
    if existing:
        require(existing == commit, "v1 has already been opened for another compiler")
    else:
        git(repo, "update-ref", SEAL, commit, "0"*40)


def private_cases(bundle, record, work):
    source = work / "source"
    subprocess.run(["git", "clone", "--quiet", bundle, source], check=True)
    revision = git(source, "rev-parse", "HEAD")
    require(revision == record["corpus"], "incorrect archive revision")
    expected, held = draw(source, revision, record["seed"])
    require(expected == record, "development sample differs from original draw")
    require(len(held) == 5 and not held.keys() & record["development"].keys(),
            "invalid partition")
    root = work / "cases"
    root.mkdir()
    for name in held:
        shutil.copytree(source / name, root / name)
    return root, held


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate", required=True, help="final 40-character Git commit ID")
    p.add_argument("--bundle", type=Path, help="optional path to the original v1 bundle")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    record = lock()
    common = REPO / git(REPO, "rev-parse", "--git-common-dir")
    bundle = args.bundle or common / "field-v1.bundle"
    require(bundle.is_file(), "restore the v1 bundle before final evaluation")
    require(args.output.parent.is_dir() and not args.output.exists(), "need a new output path")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        compiler = work / "compiler-tree"
        # Build only the exact candidate's seed. Do not inherit an installed vuc.
        subprocess.run(["git", "clone", "-q", "--local", "--no-checkout", REPO, compiler],
                       check=True)
        require(re.fullmatch("[a-f0-9]{40}", args.candidate), "expected a full commit ID")
        git(compiler, "checkout", "--quiet", "--detach", args.candidate)
        require(git(compiler, "rev-parse", "HEAD") == args.candidate, "incorrect checkout")
        require((compiler / "compiler/vuc_seed.c").is_file(), "missing compiler seed")
        seal(REPO, args.candidate)
        root, held = private_cases(bundle, record, work)
        results = compare(root, held, compiler, runs=5)
        with args.output.open("x") as f:
            json.dump(report(results, args.candidate, 5, record), f, indent=2)
    print("All five holdouts verified. Retire v1 from blind use.")


if __name__ == "__main__":
    main()
