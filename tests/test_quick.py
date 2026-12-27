"""Checks what a pull request runs (tests/quick.py), without building a compiler."""
import collections
import unittest

import gate_plan
import quick

SUITES = set(gate_plan.gate_suites())


class QuickTests(unittest.TestCase):
    def test_nothing_for_docs_and_the_direct_backend(self):
        pick, maybe, compiler, sample, _ = quick.select(["CHANGELOG.md", "docs/a.html", "compiler/x64/direct/emit.vu"])
        self.assertEqual((pick, maybe, compiler, sample), (set(), set(), False, False))

    def test_the_compiler(self):
        pick, maybe, compiler, sample, _ = quick.select(["compiler/c4_stmt.vu", "compiler/vuc_seed.c", "tests/targeted/9_x.vu"])
        self.assertTrue(compiler and not sample)
        self.assertFalse(pick & quick.LATER)
        self.assertEqual(maybe, set(quick.PROGRAMS))
        self.assertIn("run_selfhost.sh", pick)
        # every suite is somewhere: run, run if its programs' C changed, or left to main
        self.assertEqual(pick | maybe | quick.LATER | {"run_targeted.sh"}, SUITES)

    def test_a_suites_own_files(self):
        pick, _, compiler, sample, _ = quick.select(["tests/run_http.py"])
        self.assertIn("run_http.sh", pick)
        self.assertFalse(compiler or sample)

    def test_what_cant_be_placed(self):
        for f in (".github/workflows/gate.yml", "tests/gate.sh", "vu", "tools/x.py", "new/file"):
            pick, _, _, sample, _ = quick.select([f])
            self.assertTrue(sample, f)
            self.assertEqual(pick, SUITES - quick.LATER - {"run_targeted.sh"}, f)

    def test_the_lists_name_suites_with_times(self):
        self.assertLessEqual(set(quick.PROGRAMS) | quick.LATER | set(quick.TOUCHED), SUITES)
        # (a new suite without a time counts as 30 s, so that adding one doesn't fail here)
        self.assertLessEqual(set(quick.quick_times()), SUITES)

    def test_ranked(self):
        # a and b share a piece with many others: two of those come before the rest
        changed = {f"{i}.vu": {b"shared", str(i).encode()} for i in range(20)}
        changed["touched.vu"] = {b"touched"}
        order = quick.ranked(changed, {"touched.vu"}, "seed")
        self.assertEqual(order[0], "touched.vu")
        self.assertCountEqual(order, changed)
        rare = {f"{i}.vu": {b"shared"} for i in range(20)} | {"x.vu": {b"rare"}, "y.vu": {b"rare"}}
        self.assertCountEqual(sorted(quick.ranked(rare, set(), "s")[:4], key=str)[-2:], ["x.vu", "y.vu"])

    def test_the_budget(self):
        cost = {"a": 5, "b": 5, "c": 1}
        self.assertEqual(quick.within(["a", "b", "c"], cost, 6), (["a", "c"], 6.0))
        self.assertEqual(quick.within(["a", "b"], cost, 0, {"b"})[0], ["b"])

    def test_every_unit_once(self):
        suites = SUITES - quick.LATER | {"run_differential.sh"}
        bins = quick.parts_of(suites, quick.BUDGET)
        self.assertLessEqual(len(bins), quick.PARTS)
        got = collections.defaultdict(list)
        for _, units in bins:
            for u in units:
                name, _, shard = u.partition("@")
                got[name].append(shard or "1of1")
        self.assertEqual(set(got), suites)
        self.assertEqual(got.pop("run_differential.sh"), ["1of40"])
        for name, shards in got.items():
            self.assertCountEqual(shards, [f"{i + 1}of{len(shards)}" for i in range(len(shards))], name)


if __name__ == "__main__":
    unittest.main()
