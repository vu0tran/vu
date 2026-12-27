"""Plans CI's gate (.github/workflows/gate.yml): which suites a change needs, and how to split them into
PARTS jobs of about the same length.

  python3 tests/gate_plan.py [--parts N] [--base REF | --all] [--skip SUITE,...] [--light [--targeted SHARE]] [--json | --scope | --fewer]

Which suites (test-impact selection, conservative: anything it can't place runs everything):
  - documentation (*.md, LICENSE, NOTICE, docs/, attic/): no suite;
  - a folder of programs the compiler doesn't use (golint/, ts/, char/, examples/, mcp/, bench/, ...):
    only the suites whose scripts name it (`../golint/`), none if none does;
  - a file under tests/ (a suite's script, its Python half, a helper, a folder of test programs): the
    suites whose scripts name it, by file name or folder; everything if none does;
  - compiler/x64/, the experimental direct backend: no suite. None builds it, and it is no part of vuc: its
    own workflow (direct-arm.yml) tests it on Linux x86-64, Linux ARM64 and macOS;
  - anything else (compiler/, std/, lib/, tools/, the vu script, tests/gate.sh, the workflows): every suite.
--light (a pull request, and a merge to main): a change to the compiler's or std/'s Vu source alone leaves the
suites of LATER to the scheduled run of everything on main, at most two hours after the merge. They build and
run again, in other ways, the programs that run_targeted.sh has. A change to the runtime (compiler/rt/) keeps
the threads' and WebAssembly's.
--targeted SHARE: only that part (0 to 1) of the targeted tests will run (tools/changed_tests.py), so
run_targeted.sh takes that much less time; 0 leaves it out.
How: tests/gate_times.tsv has, for each suite, its load (the seconds of a runner it takes when the runner
is busy: its processor seconds over the cores, or its own seconds if the gate runs it alone) and its floor
(the least it takes however idle the runner). A part runs its suites side by side, then the ones that
must run alone, so it takes about  max(the loads added up, the largest floor) + the alone ones' seconds.
A suite that can be sharded (SHARD=I/N) is cut into shards of about half a part; then, longest first,
each unit goes to the part that would take least with it.
--scope prints "all" when every suite (but the skipped) runs, "part" when the others can't be affected, and
"light" when some that can were left for later (gate_seen.py).
--fewer prints how many parts to use, PARTS at most: each with 10 minutes' work or more.
Prints a summary, or with --json the matrix for GitHub Actions ({"include": [{"part", "suites"}...]}).
"""
import json, math, os, re, subprocess, sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)


def gate_suites():
    """Every suite of the gate, from its report loop (the list it checks)."""
    src = open(os.path.join(here, "gate.sh")).read()
    m = re.search(r"for s in (run_selfhost\.sh.*?); do", src, re.S)
    return [w for w in m.group(1).replace("\\\n", " ").split() if w.startswith("run_")]


def times():
    t = {}
    for line in open(os.path.join(here, "gate_times.tsv")):
        if line.startswith("#") or not line.strip():
            continue
        f = line.rstrip("\n").split("\t")
        t[f[0]] = (float(f[1]), int(f[2]), float(f[3]), float(f[4]) if len(f) > 4 else 0.0)
    return t


def alone_suites():
    """The suites the gate runs one at a time, after the others (its `alone=(...)` list)."""
    src = open(os.path.join(here, "gate.sh")).read()
    m = re.search(r"^alone=\((.*?)\)", src, re.S | re.M)
    return set(m.group(1).split()) if m else set()


def script_text(suite):
    """A suite's script and its Python half (run_x.sh and run_x.py), for what it names."""
    out = ""
    for f in (suite, suite[:-3] + ".py"):
        p = os.path.join(here, f)
        if os.path.exists(p):
            out += open(p, errors="replace").read()
    return out


DOCS = re.compile(r"(\.md$|^LICENSE$|^NOTICE$|^docs/|^attic/|^llms\.txt$|^Formula/|^\.gitignore$)")
# folders of programs written in Vu (or other tools) that the compiler itself doesn't read
APPS = {"golint", "ts", "char", "examples", "mcp", "bench", "eval", "knip", "jq", "shellcheck",
        "packaging", "ilse-tripo"}


# left to the scheduled run on main when a pull request changes only the compiler's or std/'s Vu source
LATER = {"run_split.sh", "run_differential.sh", "run_mt.sh", "run_wasm.sh"}
RUNTIME = {"run_mt.sh", "run_wasm.sh"}   # (of those, what a change to the runtime keeps)
SOURCE = re.compile(r"^(compiler/[A-Za-z0-9_]+\.vu|compiler/vuc_seed(_tail)?\.[ch]|compiler/rt/[^/]+|std/.*\.vu)$")


def lighter(paths, suites):
    """What a pull request runs, or None if its files need the usual choice (affected)."""
    source = [p for p in paths if SOURCE.match(p)]
    if not source:
        return None
    # (nearly every change to the compiler brings targeted tests: run_targeted.sh runs those)
    pick, why = affected([p for p in paths if p not in source and not p.startswith("tests/targeted/")], suites)
    if pick == set(suites):
        return None
    later = LATER - RUNTIME if any(p.startswith("compiler/rt/") for p in source) else LATER
    # (a suite whose own files the change touches runs)
    left = later - pick
    why.update({p: "everything but " + " ".join(sorted(left)) for p in source})
    return set(suites) - left, why


def affected(paths, suites):
    texts = {s: script_text(s) for s in suites}

    def naming(word):
        pat = re.compile(r"(^|[^A-Za-z0-9_.-])" + re.escape(word) + r"($|[^A-Za-z0-9_-])")
        return {s for s, t in texts.items() if pat.search(t)}

    pick, why = set(), {}
    for p in paths:
        top = p.split("/")[0]
        if DOCS.search(p):
            continue
        if p.startswith("compiler/x64/"):
            why[p] = "no suite (direct-arm.yml tests it)"
            continue
        if top in APPS and "/" in p:
            got = naming(top + "/") | naming("../" + top)
            pick |= got; why[p] = sorted(got) or "no suite"
            continue
        if top == "tests" and p.count("/") >= 1:
            rest = p[len("tests/"):]
            if rest in ("gate.sh", "prebuild.sh", "vu_record.sh", "gate_times.tsv", "gate_plan.py"):
                return set(suites), {p: "the gate itself: everything"}
            name = rest.split("/")[0]
            if "/" in rest:   # a folder of programs: tests/targeted/..., tests/mt/...
                got = naming(name + "/")
            else:
                base = os.path.splitext(name)[0]
                got = ({name} if name in suites else set()) | ({base + ".sh"} if base + ".sh" in suites else set())
                got |= naming(name) | naming(base)
            if not got:
                return set(suites), {p: "named by no suite: everything"}
            pick |= got; why[p] = sorted(got)
            continue
        return set(suites), {p: "everything"}
    return pick, why


def estimate(b):
    return max(b["load"], b["floor"]) + b["alone"]


def plan(selected, parts, t, alone=()):
    unknown = (30.0, 1, 0.0, 0.0)
    total = sum(t.get(s, unknown)[0] for s in selected)
    target = max(total / parts, 1)
    units = []   # (load, floor, runs alone, name)
    for s in selected:
        load, maxsh, fixed, floor = t.get(s, unknown)
        # (half a part each: with shards as long as a part, one that ran long made its part the last)
        # (a suite that takes long however idle its runner, its floor, is cut by that)
        k = min(maxsh, max(1, math.ceil(max(load - fixed, 0 if fixed else floor) / (target / 2)))) if maxsh > 1 else 1
        if k == 1:
            units.append((load, floor, s in alone, s))
        else:
            for i in range(1, k + 1):
                units.append(((load - fixed) / k + (fixed if i == 1 else 0), floor / k, s in alone, f"{s}@{i}of{k}"))
    units.sort(key=lambda u: (-max(u[0], u[1]), u[3]))
    n = min(parts, len(units)) or 1
    bins = [{"load": 0.0, "floor": 0.0, "alone": 0.0, "units": []} for _ in range(n)]

    def with_unit(b, u):
        c = dict(b)
        if u[2]:
            c["alone"] += u[0]
        else:
            c["load"] += u[0]; c["floor"] = max(c["floor"], u[1])
        return c

    for u in units:
        i = min(range(n), key=lambda i: (estimate(with_unit(bins[i], u)), estimate(bins[i]), i))
        names = bins[i]["units"] + [u[3]]
        bins[i] = with_unit(bins[i], u); bins[i]["units"] = names
    return [[estimate(b), b["units"]] for b in bins if b["units"]]


def changed(base):
    out = subprocess.run(["git", "-C", root, "diff", "--name-only", f"{base}...HEAD"],
                         capture_output=True, text=True)
    if out.returncode != 0:
        return None
    return [l for l in out.stdout.splitlines() if l]


def main():
    a = sys.argv[1:]
    parts = int(a[a.index("--parts") + 1]) if "--parts" in a else 16
    suites, t = gate_suites(), times()
    missing = [s for s in suites if s not in t]
    if missing:
        print("gate_plan: no time for " + " ".join(missing) + " (30 s assumed)", file=sys.stderr)
    why = {"(all)": "asked"}
    selected = set(suites)
    light = False
    if "--base" in a and "--all" not in a:
        paths = changed(a[a.index("--base") + 1])
        if paths is None:
            why = {"(git diff failed)": "everything"}
        else:
            less = lighter(paths, suites) if "--light" in a else None
            selected, why = less or affected(paths, suites)
            light = less is not None
    if "--targeted" in a and "run_targeted.sh" in selected:
        share = float(a[a.index("--targeted") + 1])
        light = light or share < 1
        if share == 0:
            selected = set(selected) - {"run_targeted.sh"}
        elif "run_targeted.sh" in t:
            load, *rest = t["run_targeted.sh"]
            t["run_targeted.sh"] = (load * share, *rest)
    if "--skip" in a:
        # (suites run elsewhere: CI's gate leaves out run_arm64.sh, which ci.yml's ARM64 jobs cover)
        selected = set(selected) - set(a[a.index("--skip") + 1].split(","))
    if "--scope" in a:
        skip = set(a[a.index("--skip") + 1].split(",")) if "--skip" in a else set()
        print("light" if light else "all" if set(selected) == set(suites) - skip else "part")
        return
    if "--fewer" in a:
        work = sum(t.get(s, (30.0,))[0] for s in selected)
        print(max(1, min(parts, math.ceil(work / 600))))
        return
    bins = plan(sorted(selected), parts, t, alone_suites())
    if "--json" in a:
        inc = [{"part": i + 1, "suites": " ".join(b[1]), "est": int(b[0])} for i, b in enumerate(bins)]
        print(json.dumps({"include": inc}))
        return
    print(f"{len(selected)} of {len(suites)} suites")
    for p, w in sorted(why.items()):
        print(f"  {p}: {w if isinstance(w, str) else ' '.join(w)}")
    for i, b in enumerate(bins):
        print(f"part {i + 1}: ~{int(b[0])} s: {' '.join(b[1])}")


main()
