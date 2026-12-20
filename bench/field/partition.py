"""Deterministic split of an already committed, independently stored corpus."""
import hashlib
import json
from pathlib import Path
import secrets
import shutil
import subprocess
import sys

from run import FILES, fingerprint, require


def draw(root, revision, seed):
    names = sorted(p.name for p in root.iterdir() if p.is_dir() and p.name != ".git")
    require(len(names) == 20, "need 20 case directories")
    for name in names:
        require({f.name for f in (root / name).iterdir()} == set(FILES),
                "unexpected files in corpus")
    nonce = bytes.fromhex(seed)
    require(len(nonce) == 32, "expected a 256-bit draw")
    order = sorted(names, key=lambda n: hashlib.sha256(nonce + n.encode()).digest())
    hashes = {n: fingerprint(root / n) for n in names}
    public = {n: hashes[n] for n in sorted(order[5:])}
    private = {n: hashes[n] for n in sorted(order[:5])}
    return (dict(version=1, corpus=revision, seed=seed, development=public), private)


def materialize(root, dest, record):
    dest.mkdir()
    for name in record["development"]:
        shutil.copytree(root / name, dest / name)


def initial_draw(root, dest):
    """Run once, after committing the independent corpus repository."""
    def git(*args):
        return subprocess.check_output(["git", "-C", root, *args], text=True).strip()

    require(Path(git("rev-parse", "--show-toplevel")).resolve() == root.resolve(),
            "corpus must be the root of its own repository")
    require(not git("status", "--porcelain", "--ignored"), "uncommitted corpus changes")
    revision = git("rev-parse", "HEAD")
    require(not (dest / "cases").exists(), "destination already populated")
    lock = dest / "split.json"
    # Persist the nonce before selecting cases. Never redraw on an I/O error.
    nonce = dest / "draw.seed"
    if not nonce.exists():
        with nonce.open("x") as f:
            f.write(secrets.token_hex(32))
    record, _ = draw(root, revision, nonce.read_text().strip())
    with lock.open("x") as f:
        json.dump(record, f, indent=2)
        f.write("\n")
    materialize(root, dest / "cases", record)


if __name__ == "__main__":
    initial_draw(Path(sys.argv[1]), Path(sys.argv[2]))
