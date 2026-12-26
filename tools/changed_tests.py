#!/usr/bin/env python3
"""Which tests can a change to the compiler change? Run before pushing, instead of guessing by name.

  python3 tools/changed_tests.py [--base REF] [--jobs N] [--run] [--list]

A targeted test (tests/targeted/*.vu) is built from the C the compiler writes for it. So this writes each
test's C with the compiler REF has (origin/main by default: built once from its seed, kept in
~/.cache/vu/base) and with this tree's compiler/vuc, for an optimized and a quick build, without running
the C compiler, and compares them, with the errors of the tests that don't compile. A test whose C and
errors are the same does what it did; the others, and the tests the branch adds or changes, are the ones
to run:

  --list   prints their names, one per line
  --run    runs them with tests/run_targeted.sh (under the sanitizers), as tests/run_quick.sh runs its matches

A change to the runtime or a template changes every test's C: then this says so, and CI is the place to
run them all. It takes about a minute on four cores the first time for a REF, half that afterwards
(what REF's compiler writes is kept). It doesn't cover the other suites (servers, tools, packages).
"""
import concurrent.futures, hashlib, os, shutil, subprocess, sys, tempfile

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODES = {"release": [], "debug": ["--debug"]}


def git(*a):
    return subprocess.run(["git", "-C", root] + list(a), capture_output=True, text=True)


def base_compiler(ref):
    """REF's compiler and std/, in a folder of their own; (folder, the commit)."""
    mb = git("merge-base", "HEAD", ref).stdout.strip()
    if not mb:
        sys.exit(f"changed_tests: no common commit with {ref} (git fetch origin main?)")
    trees = git("rev-parse", *[f"{mb}:{p}" for p in ("compiler/vuc_seed.c", "compiler/vuc_seed_tail.h",
                                                     "compiler/bootstrap.sh", "std")]).stdout
    key = hashlib.sha256(trees.encode()).hexdigest()[:16]
    d = os.path.join(os.environ.get("VU_BASE_CACHE") or os.path.expanduser("~/.cache/vu/base"), key)
    if not os.access(os.path.join(d, "compiler", "vuc"), os.X_OK):
        os.makedirs(d, exist_ok=True)
        print(f"changed_tests: building {ref}'s compiler ({mb[:9]}) from its seed, once", file=sys.stderr)
        ar = subprocess.Popen(["git", "-C", root, "archive", mb, "compiler/vuc_seed.c", "compiler/vuc_seed_tail.h",
                               "compiler/bootstrap.sh", "std", "vu"], stdout=subprocess.PIPE)
        subprocess.run(["tar", "-x", "-C", d], stdin=ar.stdout, check=True)
        ar.wait()
        env = dict(os.environ, VU_BOOTSTRAP_JOBS=os.environ.get("VU_BOOTSTRAP_JOBS", "4"))
        r = subprocess.run(["sh", os.path.join(d, "compiler", "bootstrap.sh")], env=env, capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit("changed_tests: the base compiler didn't build:\n" + r.stderr[-2000:])
    return d, mb


def signature(vuc, path, mode, work):
    """What the compiler makes of a test: its exit status, what it says, and the C."""
    c = os.path.join(work, hashlib.md5((vuc + path + mode).encode()).hexdigest())
    # (named from its own folder: what the compiler says and writes then doesn't depend on where the
    # repository is, and what the base compiler made of a file can be kept by the file's bytes alone)
    r = subprocess.run([vuc, "build", os.path.basename(path)] + MODES[mode] + ["--emit-c", c + ".c", "-o", c + ".bin"],
                       env=dict(os.environ, CC="true", VU_CACHE=""), capture_output=True, cwd=os.path.dirname(path))
    h = hashlib.sha256(b"%d\n" % r.returncode + r.stdout + r.stderr)
    try:
        with open(c + ".c", "rb") as f:
            h.update(f.read())
        os.remove(c + ".c")
    except OSError:
        pass
    return h.hexdigest()


def main():
    a = sys.argv[1:]
    ref = a[a.index("--base") + 1] if "--base" in a else "origin/main"
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 4
    vuc = os.path.join(root, "compiler", "vuc")
    src = [os.path.join(root, "compiler", f) for f in os.listdir(os.path.join(root, "compiler"))
           if f.startswith("c") and f.endswith(".vu")]
    src += [os.path.join(root, "compiler", "rt", f) for f in os.listdir(os.path.join(root, "compiler", "rt"))]
    if not os.access(vuc, os.X_OK) or any(os.path.getmtime(f) > os.path.getmtime(vuc) for f in src):
        sys.exit("changed_tests: compiler/vuc is older than its source: run compiler/build.sh first")
    based, mb = base_compiler(ref)
    old_vuc = os.path.join(based, "compiler", "vuc")
    tdir = os.path.join(root, "tests", "targeted")
    tests = sorted(f for f in os.listdir(tdir) if f.endswith(".vu"))
    # the tests the branch adds or changes (committed or not) run whatever their C
    touched = set()
    for out in (git("diff", "--name-only", mb, "--", "tests/targeted").stdout,
                git("ls-files", "--others", "--exclude-standard", "--", "tests/targeted").stdout):
        touched |= {os.path.basename(p) for p in out.splitlines() if p.endswith(".vu")}
    kept = os.path.join(based, "sigs")   # what the base compiler made of a file with these bytes
    os.makedirs(kept, exist_ok=True)
    work = tempfile.mkdtemp()

    def one(name):
        path = os.path.join(tdir, name)
        if name in touched:
            return name, True
        with open(path, "rb") as f:
            blob = hashlib.sha256(f.read()).hexdigest()[:24]
        for mode in MODES:
            k = os.path.join(kept, f"{blob}.{mode}")
            try:
                with open(k) as f:
                    old = f.read()
            except OSError:
                old = signature(old_vuc, path, mode, work)
                with open(k + f".{os.getpid()}", "w") as f:
                    f.write(old)
                os.replace(k + f".{os.getpid()}", k)
            if signature(vuc, path, mode, work) != old:
                return name, True
        return name, False

    try:
        with concurrent.futures.ThreadPoolExecutor(jobs) as ex:
            picked = [n for n, changed in ex.map(one, tests) if changed]
    finally:
        shutil.rmtree(work, ignore_errors=True)
    new = [n for n in picked if n in touched]
    print(f"changed_tests: {len(picked)} of {len(tests)} targeted tests can change against {ref} ({mb[:9]}): "
          f"{len(picked) - len(new)} whose C or error changed, {len(new)} the branch adds or changes", file=sys.stderr)
    if len(picked) - len(new) > 0.8 * len(tests):
        print("changed_tests: nearly every test's C changed (the runtime, a template, or code every program has): "
              "that is a full run, which CI does in parallel", file=sys.stderr)
    if "--list" in a or "--run" not in a:
        for n in picked:
            print(n)
    if "--run" in a and picked:
        t = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(t, "targeted"))
            for f in ("run_targeted.sh", "tsan.supp", "shard.py"):
                shutil.copy(os.path.join(root, "tests", f), t)
            for n in picked:
                shutil.copy(os.path.join(tdir, n), os.path.join(t, "targeted"))
            env = dict(os.environ, VU=os.path.join(root, "vu"), VU_TARGETED_JOBS=str(jobs))
            r = subprocess.run(["sh", os.path.join(t, "run_targeted.sh")], env=env, capture_output=True, text=True)
            lines = r.stdout.splitlines()
            for i, l in enumerate(lines):
                if l.startswith("FAIL"):
                    print("\n".join(lines[i:i + 3]))
            print(lines[-1] if lines else r.stderr[-500:])
            sys.exit(0 if lines and " 0 failed" in lines[-1] else 1)
        finally:
            shutil.rmtree(t, ignore_errors=True)


main()
