#!/usr/bin/env python3
"""hitrate.py [--json OUT.json] [--min N] (list the marks that at most N untuned programs reach; default 2): which of the compiler's optimizations fire on which programs.

For every program of a corpus (the groups below) the compiler writes its C, with no C compiler run
(CC=true), and prints its loop report (vu check --checks). Two things are read off each program:

  marks  the names from Vu's runtime (vu_... and VU_...) that the program's own C refers to: the code
         after the runtime, where the program's functions are. A name the runtime defines for one
         optimization (vu_sints_drop, VU_DEX, vu_nl_...) appears there only when that optimization
         was applied.
  notes  the kinds of note in the loop report ("indexes ... are checked once before it").

A mark or a note that only the tuned programs reach (the 15 of bench/field, and the programs written
to show one optimization) is a candidate for an optimization that fits its benchmark and little else.
The table gives, for each, the number of programs per group that have it.

Nothing is timed and no program is run. VU=/path/to/vu picks the compiler (default: ../vu).
"""
import collections, glob, json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VU = os.environ.get("VU", os.path.join(ROOT, "vu"))

# group -> (what it is, tuned?, files). "tuned": the compiler was worked on with these in front of it.
def files(*pats, skip=()):
    out = []
    for p in pats:
        out += sorted(glob.glob(os.path.join(ROOT, p)))
    return [f for f in out if not any(s in f for s in skip)]

GROUPS = [
    ("field",     "bench/field: the 15 applications the rounds were tuned on", True,
        files("bench/field/cases/*/app.vu")),
    ("demos",     "programs written to show one optimization (bench/design, round4, automatic, next, gather)", True,
        files("bench/design/*.vu", "bench/design/*/*.vu", "bench/round4/*/*.vu", "bench/automatic/*.vu",
              "bench/automatic/*/*.vu", "bench/next/*.vu", "bench/gather/*.vu")),
    ("classic",   "examples/: the classic benchmarks and small examples", True,
        files("examples/*.vu")),
    ("general",   "bench/general: ten string and map programs written after the rounds, never tuned on", False,
        files("bench/general/cases/*/app.vu")),
    ("llm",       "bench/llm: ten tasks, each written by several models from a spec", False,
        files("bench/llm/vu/*.vu", "bench/llm/vu_sonnet/*.vu", "bench/llm/vu_haiku/*.vu", "bench/llm/v2_vu/*.vu",
              "bench/llm/v2_vu_sonnet/*.vu", "bench/llm/v2_vu_haiku/*.vu", "bench/llm/idiomatic/*.vu")),
    ("workloads", "bench/workloads: older general workloads", False,
        files("bench/workloads/*.vu")),
    ("tools",     "the tools and servers written in Vu (vlint, vtsc, vknip, vgolint, vjq, ...)", False,
        files("ts/vlint.vu", "ts/vtsc.vu", "ts/vuprettier.vu", "golint/main.vu", "knip/vknip.vu", "jq/vjq.vu",
              "shellcheck/vsc.vu", "mcp/*/main.vu", "grep/main.vu", "zstd/vuzstd.vu", "redis/main.vu",
              "proto/vuprotoc.vu", "mosaic/mosaic.vu", "char/vchar.vu", "bench/http/server*.vu", "web/app.vu")),
]

IDENT = re.compile(r"\b(?:vu|VU)_[A-Za-z0-9_]+")
NOTE = re.compile(r"^\s+\((.*)\)\s*$")
SOA_NOTE = re.compile(r"^\S+:\d+: \[\w+\] lists: (.*)$")
CATALOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hitrate_catalog.json")

# The runtime's own names (compiler/rt/*.c): a mark is one of these, not a name made for the program.
# A template's names (lists, maps and boxes are written out once for each type: vu_mslot_@@M@@) are
# known by their start, and a use of one is recorded with T for the type (vu_mslot_T).
RT_NAMES, RT_TEMPLATES = set(), set()
for f in glob.glob(os.path.join(ROOT, "compiler", "rt", "*.c")) + glob.glob(os.path.join(ROOT, "compiler", "rt", "*", "*.c")):
    text = open(f, errors="replace").read()
    RT_NAMES |= set(IDENT.findall(text))
    RT_TEMPLATES |= set(re.findall(r"\b((?:vu|VU)_[A-Za-z0-9_]*_)@@", text))

def rt_marks(own):
    out = set()
    for name in set(IDENT.findall(own)):
        # (a function's copy with deferred checks is named vu_vf_ and the function's own name)
        if name.startswith("vu_vf_") and name not in RT_NAMES: out.add("vu_vf_T"); continue
        if name in RT_NAMES and name + "_" not in RT_TEMPLATES and not name.endswith("_"): out.add(name); continue
        parts = name.split("_")
        for k in range(len(parts) - 1, 1, -1):
            if "_".join(parts[:k]) + "_" in RT_TEMPLATES: out.add("_".join(parts[:k]) + "_T"); break
        else:
            if name in RT_NAMES: out.add(name)
    return out
# The words the compiler's own messages are made of: any other word in a note is a name from the program.
VOCAB = set()
for f in glob.glob(os.path.join(ROOT, "compiler", "c[2-5]*.vu")):
    for lit in re.findall(r'"((?:[^"\\]|\\.)*)"', open(f, errors="replace").read()):
        VOCAB |= set(re.findall(r"[A-Za-z]{2,}", re.sub(r"\{[^}]*\}", " ", lit)))

def note_kind(text):
    """A note with its names and numbers taken out, so the same kind of note is counted together."""
    t = re.sub(r"'[^']*'", "X", text)
    t = re.sub(r"\b\d[\d,.]*\b", "N", t)
    t = re.sub(r"\bline N: ", "", t)
    t = re.sub(r"[\w.]+\((\.\.\.)?\)", "F()", t)
    t = re.sub(r"testing .*", "testing X", t)
    t = re.sub(r"(run in the order|in the order) .*", r"\1 ...", t)
    t = re.sub(r"^a map or filter, kept in order on one thread: ", "not run on threads: ", t)
    t = re.sub(r"\([^()]*\)", "(X)", t)
    t = re.sub(r"[A-Za-z_][A-Za-z_0-9]*", lambda m: m.group(0) if m.group(0) in VOCAB or m.group(0) in ("N", "F", "X") else "X", t)
    t = re.sub(r"X(, X)+", "X", t)
    t = re.sub(r"^(searches of|a search of|indexes read from|lookups in|reads of|inserts into|calls of|lists in|room for|tree|a list kept narrow passed to) \w+", r"\1 X", t)
    t = re.sub(r"^\w+ (is|are) kept narrow", "X is kept narrow", t)
    t = re.sub(r"(it (?:changes|writes|reads|uses|calls)) \w+", r"\1 X", t)
    return t[:100]

def one(path, work):
    c = os.path.join(work, "p.c")
    if os.path.exists(c): os.remove(c)
    env = {**os.environ, "CC": "true"}
    r = subprocess.run([VU, "build", path, "--emit-c", c, "-o", os.path.join(work, "p.bin")],
                       cwd=os.path.dirname(path), env=env, capture_output=True, text=True, timeout=600)
    if not os.path.exists(c): return None, (r.stderr or r.stdout).strip().splitlines()[:1]
    src = open(c, errors="replace").read()
    # the program's own code: its functions' bodies, which come last, after the runtime and after the
    # list, map and box code written out for its types (the compiler marks where they start)
    at = src.find("/* vu-parts */")
    own = src[at:] if at >= 0 else ""
    marks = rt_marks(own)
    r = subprocess.run([VU, "check", "--checks", path], cwd=os.path.dirname(path), capture_output=True, text=True, timeout=600)
    notes = set()
    for line in (r.stdout + r.stderr).splitlines():
        n = NOTE.match(line)
        if n: notes.add(note_kind(n.group(1)))
        n = SOA_NOTE.match(line)
        if n: notes.add("struct lists: " + n.group(1)[:60])
    return {"marks": sorted(marks), "notes": sorted(notes), "lines": own.count("\n"), "c": own}, None

def main():
    args = sys.argv[1:]
    out_json = args[args.index("--json") + 1] if "--json" in args else None
    show_max = int(args[args.index("--min") + 1]) if "--min" in args else 2
    progs, failed = {}, []
    with tempfile.TemporaryDirectory() as work:
        for g, _, _, fs in GROUPS:
            for f in fs:
                rel = os.path.relpath(f, ROOT)
                res, err = one(f, work)
                if res is None: failed.append((rel, err)); continue
                res["group"] = g
                del res["c"]   # (the program's own C: for tools/cliffs.py, not for the table)
                progs[rel] = res
    names = [g for g, _, _, _ in GROUPS]
    tuned = {g for g, _, t, _ in GROUPS if t}
    size = collections.Counter(p["group"] for p in progs.values())
    print("corpus: " + ", ".join(f"{g} {size[g]}" for g in names) + f"; {len(failed)} did not compile")
    for rel, err in failed: print("  no C:", rel, (err or [""])[0][:120])
    for kind in ("marks", "notes"):
        by = collections.defaultdict(lambda: collections.Counter())
        for p in progs.values():
            for x in p[kind]: by[x][p["group"]] += 1
        rows = []
        for x, cnt in by.items():
            t = sum(cnt[g] for g in names if g in tuned); u = sum(cnt[g] for g in names if g not in tuned)
            rows.append((u, t, x, cnt))
        n_t = sum(size[g] for g in tuned); n_u = sum(size[g] for g in names if g not in tuned)
        only_tuned = [r for r in rows if r[0] == 0]
        print(f"\n{kind}: {len(rows)} kinds; {len(only_tuned)} reached only by tuned programs "
              f"({n_t} tuned programs, {n_u} others)")
        hist = collections.Counter("0" if u == 0 else "1-2" if u <= 2 else "3-10" if u <= 10 else "11-50" if u <= 50 else "over 50" for u, _, _, _ in rows)
        print("  by number of untuned programs reaching them: " + ", ".join(f"{k}: {hist[k]}" for k in ("0", "1-2", "3-10", "11-50", "over 50")))
        shown = [r for r in rows if kind == "notes" or r[0] <= show_max]
        if kind == "marks": print(f"  (listed: those reached by at most {show_max} untuned programs; all are in the JSON)")
        print(f"{'untuned':>8} {'tuned':>6}  " + " ".join(f"{g[:7]:>7}" for g in names) + "  " + kind[:-1])
        for u, t, x, cnt in sorted(shown, key=lambda r: (r[0], -r[1], r[2])):
            print(f"{u:>8} {t:>6}  " + " ".join(f"{cnt[g] or '.':>7}" for g in names) + "  " + x)
    # The catalogue names the optimizations: each is the marks and notes (regexes on whole names, and
    # on a note's start) that show it was applied. Its row counts the programs with any of them.
    if os.path.exists(CATALOG):
        cat = [c for c in json.load(open(CATALOG)) if c.get("kind") == "optimization"]
        rows = []
        for c in cat:
            mre = [re.compile(x) for x in c.get("marks", [])]; nre = [re.compile(x) for x in c.get("notes", [])]
            cnt = collections.Counter()
            for p in progs.values():
                if any(r.fullmatch(m) for r in mre for m in p["marks"]) or any(r.match(n) for r in nre for n in p["notes"]):
                    cnt[p["group"]] += 1
            t = sum(cnt[g] for g in names if g in tuned); u = sum(cnt[g] for g in names if g not in tuned)
            rows.append((u, t, c["name"], cnt))
        n_u = sum(size[g] for g in names if g not in tuned)
        print(f"\noptimizations ({len(rows)} in the catalogue), by how many of the {n_u} untuned programs they are applied in")
        for lo, hi, title in ((0, 0, "none: applied only in programs the compiler was tuned on, or in none"), (1, 2, "1 or 2"),
                              (3, 10, "3 to 10"), (11, 10 ** 9, "more than 10")):
            part = [r for r in rows if lo <= r[0] <= hi]
            print(f"\n  {title}: {len(part)}")
            print(f"  {'untuned':>8} {'tuned':>6}  " + " ".join(f"{g[:7]:>7}" for g in names) + "  optimization")
            for u, t, x, cnt in sorted(part, key=lambda r: (r[0], -r[1], r[2])):
                print(f"  {u:>8} {t:>6}  " + " ".join(f"{cnt[g] or '.':>7}" for g in names) + "  " + x)
    if out_json:
        json.dump({"groups": {g: {"what": w, "tuned": t, "programs": size[g]} for g, w, t, _ in GROUPS},
                   "programs": progs, "failed": [f for f, _ in failed]}, open(out_json, "w"), indent=1, sort_keys=True)

if __name__ == "__main__":
    main()
