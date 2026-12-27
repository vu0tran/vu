"""Whether CI's gate has already passed on exactly these files (.github/workflows/gate.yml, the plan job).

  python3 tests/gate_seen.py TREE [BASE_TREE]     prints "yes: why" or "no: why"
  python3 tests/gate_seen.py --light TREE [BASE_TREE]     also "light: why"
  python3 tests/gate_seen.py --stores TREE        the same for "main's stores were filled from TREE"

A merge to main usually puts there the very files its pull request's gate has just tested, and the whole
gate ran again on them (18 of 22 merges, Dec 19-26), holding 16 of the account's runners while the next
pull request waited. So a gate that passes leaves an empty artifact named by its files' git tree:

  gate-passed-TREE         every suite passed on TREE
  gate-part-TREE-BASE      the suites that the change from BASE to TREE can affect passed on TREE

and a later gate on TREE is done at once if there is a gate-passed-TREE, or a gate-part-TREE-BASE with a
gate-passed-BASE (the other suites passed on BASE, and the change can't affect them); it then leaves a
gate-passed-TREE itself, so the next one finds it in one step.

  gate-light-TREE          what a pull request runs passed on TREE (gate_plan.py --light); some suites the
                           change can affect are left to the scheduled run on main

With --light (a pull request's gate, and a merge's) that is enough to run nothing more, and so is a
gate-part-TREE-BASE whose BASE hasn't passed everything yet. It never becomes a gate-passed-TREE: the
scheduled run on main asks only for those, and runs every suite.

Only artifacts of gate.yml's own successful runs from this repository's branches count: a fork's pull
request can name an artifact anything. Whatever can't be read or isn't as expected is a "no", and the
gate runs.
"""
import json, os, re, subprocess, sys

WORKFLOW = ".github/workflows/gate.yml"


def gh(path):
    r = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise OSError(r.stderr.strip()[:200])
    return json.loads(r.stdout)


def left_by(name, repo, api):
    """The run that left artifact `name` and passed, or None."""
    for a in api(f"repos/{repo}/actions/artifacts?name={name}&per_page=30").get("artifacts", []):
        run = a.get("workflow_run") or {}
        if a.get("name") != name or a.get("expired") or not run.get("id"):
            continue
        if not run.get("repository_id") or run.get("head_repository_id") != run["repository_id"]:
            continue
        r = api(f"repos/{repo}/actions/runs/{run['id']}")
        # (the path may carry the branch: gate.yml@refs/heads/x)
        if r.get("conclusion") == "success" and (r.get("path") or "").split("@")[0] == WORKFLOW:
            return run["id"]
    return None


def seen(tree, base, repo, api=gh):
    for t in (tree, base):
        if t and not re.fullmatch(r"[0-9a-f]{40}", t):
            return False, f"not a tree: {t}"
    try:
        run = left_by(f"gate-passed-{tree}", repo, api)
        if run:
            return True, f"run {run} passed every suite on these files"
        if base:
            part = left_by(f"gate-part-{tree}-{base}", repo, api)
            full = part and left_by(f"gate-passed-{base}", repo, api)
            if full:
                return True, f"run {part} passed the suites this change can affect, run {full} every suite before it"
        return False, "no gate has passed on these files"
    except Exception as e:   # (any answer but a clear yes runs the gate)
        return False, f"couldn't tell ({type(e).__name__}: {e})"


def light(tree, base, repo, api=gh):
    """Whether what a pull request runs has passed on TREE, though not every suite has."""
    names = [f"gate-light-{tree}"] + ([f"gate-part-{tree}-{base}"] if base else [])
    if any(not re.fullmatch(r"[0-9a-f]{40}", t) for t in (tree, base) if t):
        return False, "not a tree"
    try:
        for n in names:
            run = left_by(n, repo, api)
            if run:
                return True, f"run {run} passed what this change runs before a merge; the rest is the scheduled run's"
        return False, "no gate has passed on these files"
    except Exception as e:
        return False, f"couldn't tell ({type(e).__name__}: {e})"


def stores(tree, repo, api=gh):
    try:
        run = left_by(f"gate-stores-{tree}", repo, api)
        return bool(run), f"run {run} filled them from these files" if run else "not filled from these files"
    except Exception as e:
        return False, f"couldn't tell ({type(e).__name__}: {e})"


if __name__ == "__main__":
    a = sys.argv[1:]
    repo = os.environ["GITHUB_REPOSITORY"]
    ask = a.pop(0) if a[0].startswith("--") else ""
    base = a[1] if len(a) > 1 else ""
    ok, why = stores(a[0], repo) if ask == "--stores" else seen(a[0], base, repo)
    word = "yes: " if ok else "no: "
    if ask == "--light" and not ok:
        ok, less = light(a[0], base, repo)
        if ok:
            word, why = "light: ", less
    print(word + why)
