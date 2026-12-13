"""Which CI groups (.github/workflows/ci.yml's matrix) a pull request needs, from the files it changes.

  python3 tests/ci_select.py BASE_SHA        (diffs BASE_SHA...HEAD)
  python3 tests/ci_select.py --files PATH... (for trying the rules)

Prints a JSON list of groups, or "all" for every group. Conservative: anything it can't place runs everything.
  - documentation only (*.md, docs/, LICENSE, NOTICE): no group;
  - only tool folders the compiler doesn't use (golint/, ts/, knip/, jq/, char/, mcp/): core;
  - anything else (compiler/, std/, lib/, tools/, tests/, the vu script, .github/, ...): every group.
"""
import json, re, subprocess, sys

ALL = ["core", "services", "mcp", "fetch", "split", "split2", "split3", "targeted2", "targeted3"]
DOCS = re.compile(r"(\.md$|^docs/|^LICENSE$|^NOTICE$)")
TOOLS = {"golint", "ts", "knip", "jq", "char", "mcp"}


def groups(paths):
    if not paths:
        return ALL   # an empty or unreadable diff: unsure
    need = set()
    for p in paths:
        if DOCS.search(p):
            continue
        if "/" in p and p.split("/")[0] in TOOLS:
            need.add("core")
            continue
        return ALL
    return [g for g in ALL if g in need]


def main(argv):
    if argv[:1] == ["--files"]:
        paths = argv[1:]
    else:
        try:
            out = subprocess.run(["git", "diff", "--name-only", argv[0] + "...HEAD"],
                                 capture_output=True, text=True, check=True).stdout
            paths = [l for l in out.splitlines() if l.strip()]
        except Exception as e:   # no base, a shallow clone: run everything
            print("ci_select: " + str(e), file=sys.stderr)
            paths = []
    g = groups(paths)
    print("all" if g == ALL else json.dumps(g))


if __name__ == "__main__":
    main(sys.argv[1:])
