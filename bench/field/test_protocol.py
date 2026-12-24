"""Exercise the protocol with made-up cases only. Never access the real archive."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
import evaluate
import partition
import run


class Protocol(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.base = Path(d.name)
        self.repo = self.base / "fake"
        self.repo.mkdir()
        self.git("init", "-q")
        for i in range(20):
            directory = self.repo / str(i)
            directory.mkdir()
            for filename in run.FILES:
                (directory / filename).write_text(f"{filename} {i}\n")
        self.git("add", ".")
        self.commit()
        self.first = self.git("rev-parse", "HEAD")

    def git(self, *args):
        return evaluate.git(self.repo, *args)

    def commit(self):
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org",
                 "-c", "commit.gpgsign=false", "commit", "-q", "-m", "test")

    def test_partition_and_replay(self):
        bundle = self.base / "test.bundle"
        self.git("bundle", "create", str(bundle), "--all")
        public = self.base / "public"
        public.mkdir()
        partition.initial_draw(self.repo, public)
        record = json.loads((public / "split.json").read_text())
        run.verify(public / "cases", record["development"])
        with self.assertRaises(ValueError):
            partition.initial_draw(self.repo, public)
        scoring = self.base / "scoring"
        scoring.mkdir()
        root, held = evaluate.private_cases(bundle, record, scoring)
        run.verify(root, held)
        self.assertEqual(len(record["development"]), 15)
        self.assertEqual(len(held), 5)
        self.assertEqual(set(held) | set(record["development"]), set(map(str, range(20))))
        (root / next(iter(held)) / "app.vu").write_text("changed")
        with self.assertRaises(ValueError):
            run.verify(root, held)

    def test_seal(self):
        evaluate.seal(self.repo, self.first)
        evaluate.seal(self.repo, self.first)
        (self.repo / "0/app.rs").write_text("updated")
        self.git("add", ".")
        self.commit()
        with self.assertRaises(ValueError):
            evaluate.seal(self.repo, self.git("rev-parse", "HEAD"))
        self.assertEqual(self.git("rev-parse", evaluate.SEAL), self.first)

    def test_reject_failure_or_wrong_bytes(self):
        sample = self.base / "example"
        sample.write_text("#!/bin/sh\nprintf ready\n")
        sample.chmod(0o755)
        good = run.digest(b"ready")
        self.assertEqual(run.execute(sample, b"", good, False), b"ready")
        with self.assertRaises(ValueError):
            run.execute(sample, b"", run.digest(b"other"), False)
        sample.write_text("#!/bin/sh\nprintf ready\nexit 2\n")
        with self.assertRaises(ValueError):
            run.execute(sample, b"", good, False)


if __name__ == "__main__":
    unittest.main()
