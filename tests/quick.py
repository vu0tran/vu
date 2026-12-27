"""Plans what a pull request runs (.github/workflows/gate.yml): the quick tier, meant to finish within five
minutes of the push. The whole gate runs on main after the merge, or before it by hand:
gh workflow run gate.yml --ref BRANCH.

  python3 tests/quick.py --base REF [--draft]     writes the plan to $GITHUB_OUTPUT, a summary to stdout
  python3 tests/quick.py --base REF --list        the targeted tests it would run, most telling first

It runs what the change can affect, once:
  - documentation and compiler/x64/ (direct-arm.yml tests that): nothing;
  - a program's folder, or a suite's own files: the suites that name them (gate_plan.py's affected);
  - compiler/ or std/: both compilers, this one and REF's, write the C of every program (no C compiler runs).
    A targeted test, or a suite of PROGRAMS, whose C and errors are the same as before does what it did and
    isn't run. The suites that try the compiler itself (ALWAYS) are;
  - anything else (the workflows, tools/, the vu script): every suite but LATER's, and SMOKE targeted tests.
A suite builds its programs once, with the sanitizers (SUITE_QUICK=--san), not two or three times.

When a change alters most programs' C (the allocator, a template), running them all takes over an hour of
runners. Then the targeted tests are chosen up to BUDGET: those the change adds or edits; then, for each piece
of C that the change wrote differently in two programs or more, two that have it; then others, in an order
that depends on the files, so the next push tries different ones. The summary says how many were left out.
"""
import collections, concurrent.futures, glob, hashlib, json, math, os, re, shutil, subprocess, sys, tempfile

import gate_plan

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)

# The whole gate's only: they build and run again, in other ways, programs that run here once, or measure time
LATER = {"run_split.sh", "run_differential.sh", "run_mt.sh", "run_wasm.sh", "run_memo.sh", "run_arm64.sh",
         "run_macos.sh", "run_tool_speed.sh", "run_cold.sh", "run_speedup.sh"}
# (what runs of those when a change edits their own files: a shard, or the whole)
TOUCHED = {"run_differential.sh": "@1of40", "run_mt.sh": "@2of8", "run_wasm.sh": "@2of9"}
# (nor these, whatever changed: the ARM64 jobs run the first's programs on ARM64, and the second's long checks don't
# get shorter in a shard)
NEVER = {"run_arm64.sh", "run_split.sh"}

# The suites that only build and run programs of the repository: they run when the C of one of them changed.
# A suite that isn't here (it writes its own programs, or tries the compiler) runs for any change to the compiler.
PROGRAMS = {
    "run_ai.sh": ["tests/ai/*.vu"],
    "run_auth.sh": ["tests/auth/*.vu", "examples/*/main.vu"],
    "run_cli_std.sh": ["tests/cli/*.vu"],
    "run_cors.sh": ["tests/cors/*.vu"],
    "run_crypto.sh": ["tests/crypto/*.vu"],
    "run_ffi.sh": ["tests/ffi/*/main.vu"],
    "run_h2.sh": ["tests/net/h2_*.vu"],
    "run_http.sh": ["tests/net/http_*.vu", "tests/http/*.vu"],
    "run_http_client.sh": ["tests/net/*.vu", "tests/http_client/*.vu"],
    "run_jobs.sh": ["tests/jobs/*.vu"],
    "run_json.sh": ["examples/json.vu", "tests/json/*.vu"],
    "run_mail.sh": ["tests/mail/*.vu"],
    "run_mcp.sh": ["mcp/filesystem/main.vu"],
    "run_mcp_fetch.sh": ["mcp/fetch/main.vu", "tests/mcp_fetch/*_driver.vu"],
    "run_mcp_git.sh": ["mcp/git/main.vu"],
    "run_mcp_sqlite.sh": ["mcp/sqlite/main.vu"],
    "run_mcp_time.sh": ["mcp/time/main.vu"],
    "run_memory.sh": ["tests/memory/*.vu"],
    "run_net.sh": ["tests/net/*.vu", "bench/http/server.vu"],
    "run_path.sh": ["tests/path/*.vu"],
    "run_pg.sh": ["tests/pg/*.vu"],
    "run_pg_hostile.sh": ["tests/pg/*.vu"],
    "run_pg_tls.sh": ["tests/pg/*.vu"],
    "run_re.sh": ["tests/re/ops.vu"],
    "run_re_inner.sh": ["tests/re/inner.vu"],
    "run_s3.sh": ["tests/s3/*.vu"],
    "run_saas.sh": ["examples/saas/main.vu"],
    "run_sse.sh": ["tests/sse/*.vu"],
    "run_stripe.sh": ["tests/stripe/*.vu"],
    "run_text.sh": ["tests/text/*.vu"],
    "run_tls.sh": ["tests/net/tls_*.vu"],
    "run_tool_builds.sh": ["golint/main.vu", "ts/vtsc.vu", "ts/vlint.vu", "ts/vuprettier.vu", "knip/vknip.vu", "jq/vjq.vu",
                           "shellcheck/vsc.vu", "grep/main.vu", "char/vchar.vu", "redis/main.vu", "proto/vuprotoc.vu"],
    "run_web.sh": ["tests/web/*.vu"],
    "run_web_sockets.sh": ["tests/web/*.vu"],
    "run_ws.sh": ["tests/net/ws_*.vu"],
    "run_zlib.sh": ["tests/zlib/*.vu"],
    "run_zstd.sh": ["zstd/vuzstd.vu"],
}

PARTS = 13          # x86-64 runners at most: with the other jobs, what the account's 20 leave beside main's runs
PART = 150          # seconds of suites a part should take
BUDGET = 500        # seconds of a runner for the targeted tests on x86-64
OTHER = {"ubuntu-24.04-arm": (2, 130), "macos-15": (1, 110)}   # jobs, and each one's seconds of targeted tests
SMOKE = 150         # targeted tests when the change isn't the compiler's but can't be placed
TWICE = 2           # programs that run each shared piece of changed C


def git(*a):
    return subprocess.run(["git", "-C", root, *a], capture_output=True, text=True)


def compiler_of(ref, folder):
    """REF's compiler (built from its seed, unoptimized: it writes the same C) with its std/."""
    ar = subprocess.Popen(["git", "-C", root, "archive", ref, "compiler/vuc_seed.c", "compiler/vuc_seed_tail.h", "std"],
                          stdout=subprocess.PIPE)
    subprocess.run(["tar", "-x", "-C", folder], stdin=ar.stdout, check=True)
    if ar.wait() != 0:
        raise OSError(f"git archive {ref} failed")
    # (this tree's scripts, for what an older one's lacks)
    shutil.copy(os.path.join(root, "compiler", "bootstrap.sh"), os.path.join(folder, "compiler"))
    subprocess.run(["sh", os.path.join(here, "quick_compiler.sh"), folder], check=True)
    return os.path.join(folder, "compiler", "vuc")


def written(vuc, std, path, out):
    """What a compiler makes of a program: (its status and what it says, the C)."""
    c = out + ".c"
    r = subprocess.run([vuc, "build", os.path.basename(path), "--emit-c", c, "-o", out + ".bin"],
                       env=dict(os.environ, CC="true", VU_CACHE="", VU_STD=std), capture_output=True,
                       cwd=os.path.dirname(path), timeout=120)
    text = b""
    try:
        with open(c, "rb") as f:
            text = f.read()
        os.remove(c)
    except OSError:
        pass
    return b"%d\n" % r.returncode + r.stdout + r.stderr, text


def pieces(text):
    """The C's top-level pieces (functions, types), each as a hash."""
    return {hashlib.blake2b(p, digest_size=8).digest() for p in text.split(b"\n}\n")}


def compared(job):
    """(the program, None if both compilers make the same of it, else the changed pieces)"""
    path, old, new, work = job
    out = os.path.join(work, hashlib.md5(path.encode()).hexdigest())
    try:
        said0, c0 = written(old[0], old[1], path, out + "a")
        said1, c1 = written(new[0], new[1], path, out + "b")
    except (OSError, subprocess.SubprocessError) as e:
        return path, {str(e).encode()[:80]}
    # (glue of std/ is named by its folder)
    said0, c0 = (t.replace(old[1].encode(), new[1].encode()) for t in (said0, c0))
    if said0 == said1 and c0 == c1:
        return path, None
    diff = pieces(c1) - pieces(c0)
    if said0 != said1:
        diff.add(b"said" + hashlib.blake2b(said1, digest_size=8).digest())
    return path, diff or {b"removed"}


def compare(paths, ref):
    """{path: changed pieces} for the programs that REF's compiler makes something else of."""
    shm = "/dev/shm" if os.access("/dev/shm", os.W_OK) else None
    with tempfile.TemporaryDirectory() as base, tempfile.TemporaryDirectory(dir=shm) as work:
        old = (compiler_of(ref, base), os.path.join(base, "std"))
        new = (os.path.join(root, "compiler", "vuc"), os.path.join(root, "std"))
        with concurrent.futures.ProcessPoolExecutor(os.cpu_count()) as ex:
            got = ex.map(compared, [(p, old, new, work) for p in paths], chunksize=8)
            return {p: d for p, d in got if d is not None}


def costs(names):
    """The seconds of a runner each targeted test takes here: one sanitizer build of the two or three it was timed with."""
    t = {}
    for line in open(os.path.join(here, "shard_times", "run_targeted.sh.tsv")):
        if "\t" in line and not line.startswith("#"):
            n, s = line.rstrip("\n").split("\t")[:2]
            t[n.removeprefix("targeted/")] = float(s)
    load = gate_plan.times()["run_targeted.sh"][0]
    unit = 0.9 * load / max(sum(t.values()), 1)
    mid = sorted(t.values())[len(t) // 2] if t else 1.0
    return {n: t.get(n, mid) * unit for n in names}


def ranked(changed, touched, seed):
    """The changed tests, most telling first: the touched, then two for each shared piece, then the others."""
    order = sorted(changed, key=lambda n: hashlib.md5((seed + n).encode()).digest())
    first = [n for n in order if n in touched]
    shared = collections.Counter(p for d in changed.values() for p in d)
    left = {p: TWICE for p, k in shared.items() if k > 1}
    for n in first:
        for p in changed[n]:
            if p in left:
                left[p] -= 1
    cover, rest = [], []
    # (the most widely shared pieces first: a bug in those breaks the most programs)
    for n in sorted((n for n in order if n not in touched), key=lambda n: -max((shared[p] for p in changed[n]), default=0)):
        want = [p for p in changed[n] if left.get(p, 0) > 0]
        (cover if want else rest).append(n)
        for p in want:
            left[p] -= 1
    place = {n: i for i, n in enumerate(order)}
    return first + cover + sorted(rest, key=place.get)


def within(names, cost, budget, always=()):
    """The first of NAMES that fit in BUDGET seconds (and all of ALWAYS)."""
    out, spent = [], 0.0
    for n in names:
        if n in always or spent + cost[n] <= budget:
            out.append(n)
            spent += cost[n]
    return out, spent


def quick_times():
    """tests/quick_times.tsv: {suite: (load, shards, fixed, floor)}, as gate_plan.times()."""
    t = {}
    for line in open(os.path.join(here, "quick_times.tsv")):
        if line.strip() and not line.startswith("#"):
            f = line.rstrip("\n").split("\t")
            t[f[0]] = (float(f[1]), int(f[2]), 0.0, float(f[3]))
    return t


def select(paths):
    """(the suites, those to run only if their programs' C changed, whether the compiler changed, whether the
    targeted tests need a sample, why)"""
    suites = set(gate_plan.gate_suites())
    pick, maybe, why = set(), set(), {}
    compiler = sample = False
    for p in paths:
        if gate_plan.DOCS.search(p) or p.startswith(("compiler/x64/", "tests/targeted/")):
            continue
        if p.startswith(("compiler/", "std/")):
            compiler = True
            why[p] = "what the compiler writes"
            continue
        got, _ = gate_plan.affected([p], suites)
        if got == suites:
            pick |= suites - LATER - {"run_targeted.sh"}
            sample = True
            why[p] = "every quick suite"
        else:
            pick |= got
            why[p] = " ".join(sorted(got)) or "no suite"
    if compiler:
        pick |= suites - LATER - set(PROGRAMS) - {"run_targeted.sh"}
        maybe = set(PROGRAMS) - pick
    return pick, maybe, compiler, sample, why


def parts_of(suites, targeted_load):
    """The suites on as few runners as keep each to about PART seconds, PARTS at most."""
    t = quick_times()
    t["run_targeted.sh"] = (targeted_load, 64, 0.0, 0.0)
    unit = {s: s + TOUCHED.get(s, "") for s in suites}
    for s, u in unit.items():
        if u != s:
            t[u] = t.get(s, (60.0, 1, 0.0, 0.0))
    alone = gate_plan.alone_suites()
    alone |= {unit[s] for s in alone & set(suites)}
    chosen = sorted(unit.values())
    n = max(1, math.ceil(sum(t.get(s, (30.0,))[0] for s in chosen) / PART))
    while True:
        bins = gate_plan.plan(chosen, min(n, PARTS), t, alone)
        if n >= PARTS or max((b[0] for b in bins), default=0) <= PART:
            return bins
        n += 1


def main():
    a = sys.argv[1:]
    ref = a[a.index("--base") + 1]
    paths = gate_plan.changed(ref)
    if paths is None:
        sys.exit(f"quick: no diff against {ref}")
    pick, maybe, compiler, sample, why = select(paths)
    tests = sorted(os.path.basename(p) for p in glob.glob(os.path.join(here, "targeted", "*.vu")))
    touched = {os.path.basename(p) for p in paths if p.startswith("tests/targeted/")} & set(tests)
    changed = {n: {b"touched"} for n in touched}
    if compiler:
        programs = {s: [p for g in PROGRAMS[s] for p in glob.glob(os.path.join(root, g))] for s in maybe}
        todo = sorted({p for ps in programs.values() for p in ps}) + [os.path.join(here, "targeted", n) for n in tests]
        # (C and headers of std/ are compiled in, and what the compiler writes doesn't show them)
        glue = any(p.startswith("std/") and not p.endswith((".vu", ".md")) for p in paths)
        # (the same seed and std/ write the same C: a change to a script or to a part nobody rebuilt, which
        # run_selfhost.sh then finds)
        made = ["compiler/vuc_seed.c", "compiler/vuc_seed_tail.h", "std"]
        same = git("diff", "--quiet", ref, "HEAD", "--", *made).returncode == 0
        differs = {} if same else compare(todo, ref)
        for p, d in differs.items():
            if p.startswith(os.path.join(here, "targeted") + os.sep):
                changed.setdefault(os.path.basename(p), set()).update(d)
        # (a suite whose programs weren't found runs: its list here is out of date)
        pick |= {s for s, ps in programs.items() if glue or not ps or any(p in differs for p in ps)}
        why["(unchanged C)"] = "not run: " + (" ".join(sorted(maybe - pick)) or "none")
    if sample:
        extra = sorted(tests, key=lambda n: hashlib.md5(n.encode()).digest())[:SMOKE]
        for n in extra:
            changed.setdefault(n, {b"sample"})
    seed = git("rev-parse", "HEAD^{tree}").stdout.strip()
    order, cost = ranked(changed, touched, seed), costs(tests)
    chosen, load = within(order, cost, BUDGET, touched)
    if "--list" in a:
        print("\n".join(chosen))
        return
    pick -= NEVER | {"run_targeted.sh"}
    if chosen:
        pick.add("run_targeted.sh")
    bins = parts_of(pick, load) if pick else []
    matrix = {"include": [{"part": i + 1, "suites": " ".join(b[1]), "est": int(b[0])} for i, b in enumerate(bins)]}
    # the other processors and systems: what can differ there is in the C, so only for a change to what's written
    other = []
    if (compiler or sample) and "--draft" not in a:
        for system, (jobs, seconds) in OTHER.items():
            names, _ = within(order, cost, jobs * seconds)
            other += [{"os": system, "shard": f"{i + 1}/{jobs}", "targeted": " ".join(names)} for i in range(jobs)]
    print(f"### Quick tier: {len(pick)} suites, {len(chosen)} of the {len(changed)} targeted tests the change can affect ({len(tests)} in all)")
    if len(chosen) < len(changed):
        print(f"\n**{len(changed) - len(chosen)} affected tests are left to the whole gate on main.** Before merging a risky "
              "change: `gh workflow run gate.yml --ref BRANCH`\n")
    for p, w in sorted(why.items()):
        print(f"- {p}: {w}")
    for i, b in enumerate(bins):
        print(f"- part {i + 1}, ~{int(b[0])} s: {' '.join(b[1])}")
    if os.environ.get("GITHUB_OUTPUT"):
        dump = lambda x: json.dumps(x, separators=(",", ":"))
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            # (an empty matrix is an error in Actions: the jobs look at any and other_any first)
            f.write(f"any={'true' if bins else 'false'}\nmatrix={dump(matrix)}\ntargeted={' '.join(chosen)}\n"
                    f"other_any={'true' if other else 'false'}\nother={dump({'include': [o for o in other if o['os'] != 'macos-15']})}\n"
                    f"macos={dump({'include': [o for o in other if o['os'] == 'macos-15']})}\n"
                    f"scope={'light' if bins else 'part'}\n")


if __name__ == "__main__":
    main()
