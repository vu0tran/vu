"""Which CI groups (.github/workflows/ci.yml's matrix) a pull request needs, from the files it changes.

  python3 tests/ci_select.py BASE_SHA        (diffs BASE_SHA...HEAD)
  python3 tests/ci_select.py --files PATH... (for trying the rules)
  python3 tests/ci_select.py --mac BASE_SHA | --mac --files PATH...

Prints a JSON list of groups, or "all" for every group. Conservative: anything it can't place runs everything.
  - documentation only (*.md, docs/, LICENSE, NOTICE): no group;
  - compiler/x64/, the experimental direct backend: no group (direct-arm.yml tests it);
  - only tool folders the compiler doesn't use (golint/, ts/, knip/, jq/, char/, mcp/): core;
  - anything else (compiler/, std/, lib/, tools/, tests/, the vu script, .github/, ...): every group.

--mac prints "yes" if macOS runs those groups on the pull request, "no" if only core: GitHub runs 5 macOS jobs
at once on this plan. The C a program becomes is nearly the same on every system, so what can go wrong on
macOS alone is in C written by hand (compiler/rt/, std/'s glue), a shell script or a workflow. A push to main
runs every group there.
"""
import json, re, subprocess, sys

ALL = ["core", "services", "mcp", "fetch", "split", "split2", "split3", "targeted2", "targeted3"]
DOCS = re.compile(r"(\.md$|^docs/|^LICENSE$|^NOTICE$|^compiler/x64/)")
MAC = re.compile(r"(\.(c|h|m|sh|yml)$|^vu$)")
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


def mac(paths):
    """Whether macOS runs every group for these files."""
    return not paths or any(MAC.search(p) and not DOCS.search(p) and not p.startswith("compiler/vuc_seed") for p in paths)


def main(argv):
    ask_mac = argv[:1] == ["--mac"]
    if ask_mac:
        argv = argv[1:]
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
    if ask_mac:
        print("yes" if mac(paths) else "no")
        return
    g = groups(paths)
    print("all" if g == ALL else json.dumps(g))


if __name__ == "__main__":
    main(sys.argv[1:])
