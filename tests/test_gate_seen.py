"""gate_seen.py against a made-up GitHub: what counts as "this gate has already passed", and what doesn't."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_seen

T, B, X = "a" * 40, "b" * 40, "c" * 40


def fake(arts, runs):
    """arts: (name, run id, fields changed); runs: id -> fields changed"""
    def api(path):
        if "/artifacts?name=" in path:
            want = path.split("name=")[1].split("&")[0]
            out = []
            for name, rid, ch in arts:
                a = {"name": name, "expired": False, "workflow_run": {"id": rid, "repository_id": 7, "head_repository_id": 7}}
                a["workflow_run"].update({k: v for k, v in ch.items() if k != "expired"})
                a["expired"] = ch.get("expired", False)
                if name == want or ch.get("loose"):
                    out.append(a)
            return {"artifacts": out}
        rid = int(path.rsplit("/", 1)[1])
        return {"conclusion": "success", "path": gate_seen.WORKFLOW, **runs.get(rid, {})}
    return api


class Seen(unittest.TestCase):
    def yes(self, arts, runs={}, base=B): self.assertTrue(gate_seen.seen(T, base, "o/r", fake(arts, runs))[0])
    def no(self, arts, runs={}, base=B): self.assertFalse(gate_seen.seen(T, base, "o/r", fake(arts, runs))[0])

    def test_passed(self):
        self.yes([(f"gate-passed-{T}", 1, {})])
        self.yes([(f"gate-passed-{T}", 1, {})], base="")
        self.yes([(f"gate-passed-{T}", 1, {})], {1: {"path": gate_seen.WORKFLOW + "@refs/heads/x"}})
        self.no([])
        self.no([(f"gate-passed-{X}", 1, {})])

    def test_part_needs_its_base(self):
        part = (f"gate-part-{T}-{B}", 1, {})
        self.no([part])
        self.yes([part, (f"gate-passed-{B}", 2, {})])
        self.no([part, (f"gate-passed-{B}", 2, {})], base="")
        self.no([part, (f"gate-passed-{B}", 2, {})], {2: {"conclusion": "failure"}})
        self.no([(f"gate-part-{T}-{X}", 1, {}), (f"gate-passed-{B}", 2, {})])
        self.no([(f"gate-passed-{B}", 2, {})])   # the base alone says nothing about the change

    def test_light(self):
        def light(arts, runs={}, base=B): return gate_seen.light(T, base, "o/r", fake(arts, runs))[0]
        n = f"gate-light-{T}"
        self.no([(n, 1, {})])                                              # not every suite
        self.no([(n, 1, {}), (f"gate-passed-{B}", 2, {})])
        self.assertTrue(light([(n, 1, {})]))
        self.assertTrue(light([(f"gate-part-{T}-{B}", 1, {})]))
        self.assertFalse(light([(f"gate-part-{T}-{X}", 1, {})]))
        self.assertFalse(light([(n, 1, {})], {1: {"conclusion": "failure"}}))
        self.assertFalse(light([(n, 1, {"head_repository_id": 8})]))
        self.assertFalse(light([(f"gate-light-{X}", 1, {})]))

    def test_what_does_not_count(self):
        n = f"gate-passed-{T}"
        self.no([(n, 1, {"head_repository_id": 8})])                       # a fork's
        self.no([(n, 1, {"repository_id": None, "head_repository_id": None})])
        self.no([(n, 1, {"expired": True})])
        for bad in ("failure", "cancelled", None):                         # (None: still running)
            self.no([(n, 1, {})], {1: {"conclusion": bad}})
        self.no([(n, 1, {})], {1: {"path": ".github/workflows/other.yml"}})
        self.no([(f"gate-passed-{X}", 1, {"loose": True})])                # an answer for another name
        # a good one after bad ones still counts
        self.yes([(n, 1, {"head_repository_id": 8}), (n, 2, {}), (n, 3, {})], {2: {"conclusion": "failure"}})

    def test_errors_run_the_gate(self):
        def broken(path): raise OSError("HTTP 502")
        self.assertFalse(gate_seen.seen(T, B, "o/r", broken)[0])
        self.assertFalse(gate_seen.seen(T, B, "o/r", lambda p: {"artifacts": [{}]})[0])
        self.assertFalse(gate_seen.seen("main", "", "o/r", broken)[0])
        self.assertFalse(gate_seen.stores(T, "o/r", broken)[0])

    def test_stores(self):
        self.assertTrue(gate_seen.stores(T, "o/r", fake([(f"gate-stores-{T}", 1, {})], {}))[0])
        self.assertFalse(gate_seen.stores(T, "o/r", fake([(f"gate-passed-{T}", 1, {})], {}))[0])


if __name__ == "__main__":
    unittest.main()
