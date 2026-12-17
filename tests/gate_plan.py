"""Plans CI's gate (.github/workflows/gate.yml): which suites a change needs, and how to split them into
PARTS jobs of about the same length.

  python3 tests/gate_plan.py [--parts N] [--base REF | --all] [--json]

Which suites (test-impact selection, conservative: anything it can't place runs everything):
  - documentation (*.md, LICENSE, NOTICE, docs/, attic/): no suite;
  - a folder of programs the compiler doesn't use (golint/, ts/, char/, examples/, mcp/, bench/, ...):
    only the suites whose scripts name it (`../golint/`), none if none does;
  - a file under tests/ (a suite's script, its Python half, a helper, a folder of test programs): the
    suites whose scripts name it, by file name or folder; everything if none does;
  - anything else (compiler/, std/, lib/, tools/, the vu script, tests/gate.sh, the workflows): every suite.
How: each suite's weight is in tests/gate_times.tsv; a suite that can be sharded (SHARD=I/N) gets as many
shards as it takes to fit a part; then longest first into the part that has least so far.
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
        name, sec, shards, fixed = line.split("\t")
        t[name] = (float(sec), int(shards), float(fixed))
    return t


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


def plan(selected, parts, t):
    units = []   # (weight, name)
    total = sum(t.get(s, (30, 1, 0))[0] for s in selected)
    target = max(total / parts, 1)
    for s in selected:
        sec, maxsh, fixed = t.get(s, (30.0, 1, 0.0))
        k = min(maxsh, max(1, math.ceil((sec - fixed) / max(target - fixed, target / 4)))) if maxsh > 1 else 1
        if k == 1:
            units.append((sec, s))
        else:
            share = (sec - fixed) / k
            for i in range(1, k + 1):
                units.append((share + (fixed if i == 1 else 0), f"{s}@{i}of{k}"))
    units.sort(reverse=True)
    n = min(parts, len(units)) or 1
    bins = [[0.0, []] for _ in range(n)]
    for w, u in units:
        b = min(bins, key=lambda b: b[0])
        b[0] += w; b[1].append(u)
    return [b for b in bins if b[1]]


# Install the independent references alongside the suites that exercise
# them. In particular keep Django and Stripe even where a local run can
# use a fallback implementation. MCP reference servers use their own venv.
WHEELS = {
    "run_auth.sh": ("django",),
    "run_stripe.sh": ("stripe",),
    "run_s3.sh": ("boto3", "moto[server]"),
    "run_saas.sh": ("boto3", "moto[server]"),
    "run_mail.sh": ("aiosmtpd",),
    "run_ws.sh": ("websockets",),
    "run_web_sockets.sh": ("websockets",),
    "run_h2.sh": ("httpx", "h2", "hpack"),
    "run_http_client.sh": ("h2", "hpack"),
    "run_sse.sh": ("h2",),
    "run_wasm.sh": ("wasmtime", "ziglang"),
    "run_macos.sh": ("ziglang",),
}


def part(number, weight, units):
    names = {unit.split("@")[0] for unit in units}
    wheels = sorted({dep for name in names for dep in WHEELS.get(name, ())})
    return dict(part=number, suites=" ".join(units), est=int(weight),
                wheels=" ".join(wheels), cross="run_arm64.sh" in names)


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
    if "--base" in a and "--all" not in a:
        paths = changed(a[a.index("--base") + 1])
        if paths is None:
            why = {"(git diff failed)": "everything"}
        else:
            selected, why = affected(paths, suites)
    bins = plan(sorted(selected), parts, t)
    if "--json" in a:
        inc = [part(i + 1, *b) for i, b in enumerate(bins)]
        print(json.dumps({"include": inc}))
        return
    print(f"{len(selected)} of {len(suites)} suites")
    for p, w in sorted(why.items()):
        print(f"  {p}: {w if isinstance(w, str) else ' '.join(w)}")
    for i, b in enumerate(bins):
        print(f"part {i + 1}: ~{int(b[0])} s: {' '.join(b[1])}")


main()
