"""The edit-test loop. Everything that doesn't depend on the backend is built once and kept.

    dev.py test  [NAME...]   quick emitter; cases/ and the bench programs against stock vuc's output,
                             and (without a NAME) names.py
    dev.py bench [NAME...]   optimized emitter; the bench programs' speed and memory against LLVM
    dev.py vknip             optimized emitter; builds vknip, check.py, paired.py on $PDF_LIB
    dev.py arm   [NAME...]   test for ARM64 (arm64.vu): natively on an ARM64 machine, else under
                             qemu-aarch64 with aarch64-linux-gnu-gcc
    dev.py accept            rewrites cases/*.out from stock vuc

NAME is part of a program's path. Kept in ~/.cache/vu-x64: the C runtime's object, stock vuc's
binaries (clang-19) with their output, each under a hash of what it was made from.
measure.py doesn't use any of it: a cold build is timed with nothing kept."""
import functools, hashlib, json, os, platform, re, statistics as S, struct, subprocess, sys, tempfile, threading, time
from pathlib import Path

D = Path(__file__).resolve().parent
ROOT = D.parents[2]
VUC = ROOT / "compiler/vuc"
STORE = Path(os.environ.get("VU_X64_CACHE", Path.home() / ".cache/vu-x64"))
ENV = dict(os.environ, VU_STD=str(ROOT / "std"))
WRAP = "-Wl,--gc-sections,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=free"
MAC = platform.system() == "Darwin"
CORES = list(range(os.cpu_count())) if MAC else sorted(os.sched_getaffinity(0))
CLANG = "cc" if MAC else "clang-19"
PROGRAMS = {
    "everyday": ["general/cases/%s/app" % x for x in
                 "bigrams calc deps join ledger logstats sessions template trie wordfreq".split()],
    "workloads": ["workloads/" + x for x in "csvroll graph life vm wordfreq".split()],
    "text and maps": ["lib/strings", "strmap/dict", "strmap/wc", "scan/tokens", "scan/skipws",
                      "design/parse_strip", "design/strbuild"],
    "memory layout": ["mem/bst", "mem/recs", "mem/grid", "mem/rays", "interleave/small",
                      "collection_paths/join"],
    "numeric": ["round4/tiling/addt", "round4/tiling/stc", "round4/narrow_lists/sum",
                "design/msort", "design/hof"],
}

def digest(*parts):
    h = hashlib.sha256()
    for p in parts: h.update(of_file(p, p.stat().st_mtime_ns) if isinstance(p, Path) else str(p).encode())
    return h.hexdigest()[:16]

@functools.lru_cache(None)
def of_file(p, changed): return hashlib.sha256(p.read_bytes()).digest()

def kept(name, make):
    """The file STORE/name, made by make(path) the first time."""
    out = STORE / name
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(out.name + ".tmp%d-%d" % (os.getpid(), threading.get_ident()))
        make(tmp)
        os.replace(tmp, out)
    return out

VERBOSE = "VERBOSE" in os.environ
ARM = platform.machine() in ("aarch64", "arm64")   # this machine
CROSS = "" if ARM else "aarch64-linux-gnu-"

def runtime(arm=ARM, own=()):   # own: the program's C files
    opt = os.environ.get("VU_RT_OPT", "-O1")
    parts = [*sorted((ROOT / "compiler/rt").glob("*.c")), *sorted((ROOT / "std").glob("*.c")),
             ROOT / "knip/term_glue.c", D / "runtime.sh", *map(Path, own)]
    return kept("lib-" + digest(opt, arm, *parts) + ".o", lambda out: subprocess.run(
        ["sh", D / "runtime.sh", out, *own], check=True, env=dict(ENV, VU_X64_CROSS=CROSS if arm else "")))

def lowering():
    return kept("arm64-" + digest(VUC, D / "arm64.vu", D / "macho.vu"), lambda out: subprocess.run(
        [VUC, "build", D / "arm64.vu", "-o", out], check=True, stdout=subprocess.DEVNULL))

def emitter(fast):
    """fast: an unoptimized emitter, built in a second or two and about four times slower."""
    def make(out):
        cmd = ["build", D / "emit.vu", "-o", out] + (["--debug"] if fast else [])
        subprocess.run([VUC, *cmd], check=True, stdout=subprocess.DEVNULL)
    return kept(("q" if fast else "o") + "-" + digest(VUC, D / "emit.vu", D / "regalloc.vu"), make)

def checker():   # front, built the first time as compile.sh does (after a change to the checker: front.sh)
    with LOCK:
        if not (D / "front").exists(): subprocess.run(["sh", D / "front.sh"], check=True, stdout=sys.stderr)
    return D / "front"

LOCK = threading.Lock()

def tree(src, glue=""):
    """The checked program. glue: a file for the names of its C files and libraries (front.vu)."""
    env = dict(ENV, VU_X64_GLUE=str(glue))
    r = subprocess.run([checker(), src], env=env, capture_output=True)
    # (a list per field, front.vu's choice, can't be made of a list declared in a loop: as written then)
    if r.returncode: r = subprocess.run([D / "front", src], env=dict(env, VU_X64_SOA="0"), capture_output=True)
    if r.returncode: raise RuntimeError(r.stderr.decode()[:300])
    return r.stdout

def modules(src):
    """src and the modules beside it that it imports, and that these do."""
    found, todo = {}, [Path(src)]
    while todo:
        p = todo.pop()
        if p in found or not p.exists(): continue
        found[p] = True
        todo += [p.parent / (m + ".vu") for m in re.findall(r"^(?:import|from)\s+(\w+)", p.read_text(errors="replace"), re.M)]
    return sorted(found)

def tree_of(src):   # (the checked tree depends on the source and what it imports, never on emit.vu)
    parts = [checker(), *modules(src), *sorted((ROOT / "std").glob("*.vu"))]
    name = "tree-" + digest(str(src), *parts)
    return kept(name, lambda out: out.write_bytes(tree(src, STORE / (name + ".glue"))))

def glue_of(src):
    """A program's own C files, and the flags for its libraries."""
    lines = Path(str(tree_of(src)) + ".glue").read_text().split()
    return [x for x in lines if not x.startswith("-l")], [x for x in lines if x.startswith("-l")]

def sections(path):
    """A Mach-O file's sections: name -> address, size, alignment and bytes (none for what's all zero)."""
    d, found, at = Path(path).read_bytes(), {}, 32
    for _ in range(struct.unpack_from("<I", d, 16)[0]):
        kind, size = struct.unpack_from("<II", d, at)
        if kind == 0x19:   # LC_SEGMENT_64
            for i in range(struct.unpack_from("<I", d, at + 64)[0]):
                name, segment, addr, n, place, align, _, _, flags = struct.unpack_from("<16s16sQQIIIII", d, at + 72 + 80 * i)
                found[segment.strip(b"\0") + b"," + name.strip(b"\0")] = addr, n, align, b"" if flags & 255 in (1, 0x12) else d[place:place + n]
        at += size
    return found

class Differs(Exception): pass

def differ(a, b):
    """Where two files' sections aren't the same, or None."""
    for name in sorted(a.keys() | b.keys()):
        x, y = a.get(name), b.get(name)
        if x == y: continue
        if not x or not y or x[:3] != y[:3]: return "%s: %s, %s" % (name.decode(), x and x[:3], y and y[:3])
        at = next(i for i in range(len(x[3])) if x[3][i] != y[3][i])
        return "%s at %#x: %s, %s" % (name.decode(), x[0] + at, x[3][at:at + 8].hex(), y[3][at:at + 8].hex())

def build(emit, src, out, arm=ARM, tree=None):
    """None, or why the backend refused the program."""
    with tempfile.TemporaryDirectory() as t:
        with open(t + "/a.s", "w") as f:
            r = subprocess.run([emit, tree_of(D / "support.vu"), tree or tree_of(src)] + ["--macos" if MAC else "--arm64"] * arm,
                               stdout=f, stderr=subprocess.PIPE)
        if r.returncode: return r.stderr.decode().split("\n")[0]
        cross = CROSS if arm else ""
        own, libs = glue_of(src) if src else ([], [])   # (fuzz.py gives the tree itself)
        if MAC:
            # (straight to an object file; VU_X64_OBJECT=text: by way of text and the system's assembler, both: compared)
            how = os.environ.get("VU_X64_OBJECT", "own")
            link = lambda o, to: subprocess.run(["cc", "-Wl,-dead_strip", o, runtime(arm, own), *libs, "-o", to], check=True)
            if how != "text": subprocess.run([lowering(), t + "/a.s", "--macos", "--object", t + "/a.o"], check=True)
            if how != "own":
                with open(t + "/b.s", "w") as f: subprocess.run([lowering(), t + "/a.s", "--macos"], stdout=f, check=True)
                subprocess.run(["cc", "-c", t + "/b.s", "-o", t + "/b.o"], check=True)
                if how == "text": os.replace(t + "/b.o", t + "/a.o")
            link(t + "/a.o", out)
            if how == "both":
                link(t + "/b.o", t + "/b")
                for one, other in ((t + "/a.o", t + "/b.o"), (out, t + "/b")):
                    why = differ(sections(one), sections(other))
                    if why: raise Differs("the object file isn't the assembler's: " + why)
            return
        if arm:
            with open(t + "/b.s", "w") as f: subprocess.run([lowering(), t + "/a.s"], stdout=f, check=True)
            os.replace(t + "/b.s", t + "/a.s")
        subprocess.run([cross + "as", t + "/a.s", "-o", t + "/a.o"], check=True)
        subprocess.run([cross + "gcc", "-no-pie", WRAP, t + "/a.o", runtime(arm, own), *libs, "-lm", "-pthread", "-o", out], check=True)

def launch(exe, core, cwd, emulate=False):
    with tempfile.TemporaryFile() as o:
        t = time.perf_counter()
        how = ["qemu-aarch64", "-L", "/usr/aarch64-linux-gnu"] if emulate else [] if MAC else ["taskset", "-c", str(core)]
        p = subprocess.Popen(how + [exe], stdout=o, stderr=subprocess.DEVNULL,
                             stdin=subprocess.DEVNULL, cwd=cwd)
        limit = threading.Timer(120, p.kill)   # (a hang shows as exit code -9)
        limit.start()
        _, st, u = os.wait4(p.pid, 0)
        limit.cancel()
        ms = (time.perf_counter() - t) * 1000
        p.returncode = os.waitstatus_to_exitcode(st)
        o.seek(0)
        return p.returncode, o.read(), ms, u.ru_maxrss / (1 << 20 if MAC else 1024)   # (macOS counts bytes)

def reference(src):
    """Stock vuc's build of a program, and {code, out (its output's hash)}."""
    key = "ref-" + digest(VUC, CLANG, str(src), *sorted(src.parent.glob("*.vu")))
    def make(out):
        with tempfile.TemporaryDirectory() as t:
            subprocess.run([VUC, "build", src, "-o", out], check=True, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, env=dict(ENV, CC=CLANG, XDG_CACHE_HOME=t))
    exe = kept(key, make)
    def result(out):
        code, text, _, _ = launch(exe, CORES[-1], src.parent)
        out.write_text(json.dumps(dict(code=code, out=digest(text.hex()))))
    return exe, json.loads(kept(key + ".json", result).read_text())

def programs(names):
    for group, files in PROGRAMS.items():
        for f in files:
            if not names or any(n in f for n in names): yield group, f, ROOT / "bench" / (f + ".vu")

def test(names, arm=ARM):
    from concurrent.futures import ThreadPoolExecutor   # (not above: a child's peak memory starts at this process's)
    emit, lib = emitter(True), runtime(arm)
    emulate = arm and not ARM
    if arm: lowering()
    tmp = tempfile.TemporaryDirectory()
    def one(job):
        kind, name, src = job
        exe = Path(tmp.name) / name.replace("/", "_")
        t = time.time()
        why = build(emit, src, exe, arm)
        if VERBOSE: print("%-40s built in %.1f s" % (name, time.time() - t), flush=True)
        if kind == "case":
            want = src.with_suffix(".out").read_text()
            if why: got = "refused\n"
            else:
                code, out, _, _ = launch(exe, CORES[-1], src.parent, emulate)
                # (a failed check aborts here, and exits with 101 and a message in stock vuc)
                got = "stops\n" if code in (-6, -8, 101) else "exit %d\n" % code + out.decode()
            return None if got == want else (name, want, got)
        if why: return name, "a build", why
        code, out, _, _ = launch(exe, CORES[-1], src.parent, emulate)
        ref = reference(src)[1]
        return None if (code, digest(out.hex())) == (ref["code"], ref["out"]) else (name, ref, (code, out[:200]))
    def told(job):
        r = one(job)
        if VERBOSE: print("%-40s %s" % (job[1], "DIFFERS" if r else "ok"), flush=True)
        return r
    jobs = [("case", p.stem, p) for p in sorted((D / "cases").glob("*.vu")) if not names or any(n in p.stem for n in names)]
    jobs += [("bench", f, src) for _, f, src in programs(names)]
    with ThreadPoolExecutor(len(CORES)) as pool: bad = [r for r in pool.map(told, jobs) if r]
    for name, want, got in bad: print("DIFFERS %s\n  want %r\n  got  %r" % (name, want, got))
    print("%d of %d match" % (len(jobs) - len(bad), len(jobs)))
    return bool(bad)

def bench(names, save=None):
    emit, rows = emitter(False), []
    last = STORE / "last.json"
    before = json.loads(last.read_text()) if last.exists() else {}
    tmp = tempfile.TemporaryDirectory()
    for group, f, src in programs(names):
        exe = Path(tmp.name) / f.replace("/", "_")
        why = build(emit, src, exe)
        if why:
            print("%-28s refused: %s" % (f, why))
            continue
        llvm, ref = reference(src)
        # (side by side in time: a shared machine's speed moves by 20% within minutes)
        runs, others = [], []
        for _ in range(4):
            runs.append(launch(exe, CORES[-1], src.parent))
            others.append(launch(llvm, CORES[-1], src.parent))
        ref = dict(ref, ms=S.median(r[2] for r in others[1:]), mib=others[0][3])
        same = (runs[0][0], digest(runs[0][1].hex())) == (ref["code"], ref["out"])
        ms = S.median(r[2] for r in runs[1:])
        rows.append(dict(group=group, name=f, native_ms=ms, llvm_ms=ref["ms"], pct=100 * ref["ms"] / ms,
                         native_mib=runs[0][3], llvm_mib=ref["mib"], same=same))
        was = before.get(f)
        print("%-28s %8.1f %8.1f %6.1f%%  %s mem %5.0f %5.0f %s" % (f, ms, ref["ms"], rows[-1]["pct"],
              "(was %5.1f%%)" % was if was else " " * 12, runs[0][3], ref["mib"], "" if same else "OUTPUT DIFFERS"), flush=True)
        before[f] = rows[-1]["pct"]
    last.write_text(json.dumps(before))
    for g in PROGRAMS:
        v = [r["pct"] for r in rows if r["group"] == g]
        if v: print("%-14s median %3.0f%%  geometric mean %3.0f%%" % (g, S.median(v), S.geometric_mean(v)))
    v = [r["pct"] for r in rows]
    print("all %d: median %.0f%%, geometric mean %.0f%%, memory %.1fx" % (len(v), S.median(v), S.geometric_mean(v),
          S.geometric_mean(r["native_mib"] / r["llvm_mib"] for r in rows)))
    if save: Path(save).write_text(json.dumps(rows, indent=1))
    return any(not r["same"] for r in rows)

def vknip():
    exe = STORE / "vknip-native"
    ref = kept("vknip-llvm-" + digest(VUC, *sorted((ROOT / "knip").glob("*.vu"))), lambda out: subprocess.run(
        [VUC, "build", ROOT / "knip/vknip.vu", "-o", out], check=True, env=dict(ENV, CC=CLANG)))
    kit = dict(VU_X64_LIB=str(runtime()), VU_X64_EMIT=str(emitter(False)))
    if ARM: kit["VU_X64_ARM64"] = str(lowering())
    subprocess.run(["sh", D / "build.sh", exe], check=True, env=dict(ENV, **kit))
    bad = subprocess.run([sys.executable, D / "check.py", exe, ref]).returncode
    if not bad and "PDF_LIB" in os.environ:
        bad = subprocess.run([sys.executable, D / "paired.py", os.environ["PDF_LIB"], ref, exe]).returncode
    if not bad:
        from bench import project
        with tempfile.TemporaryDirectory() as t:   # (the larger generated project: 1,002 files)
            project(Path(t), 1000)
            bad = subprocess.run([sys.executable, D / "paired.py", t, ref, exe]).returncode
    return bad

def accept():
    for p in sorted((D / "cases").glob("*.vu")):
        if build(emitter(True), p, STORE / "accept.tmp"): p.with_suffix(".out").write_text("refused\n")
        else:
            with tempfile.TemporaryDirectory() as t:
                subprocess.run([VUC, "build", "--debug", p, "-o", t + "/x"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                code, out, _, _ = launch(t + "/x", CORES[-1], p.parent)
            p.with_suffix(".out").write_text("stops\n" if code == 101 else "exit %d\n" % code + out.decode())

if __name__ == "__main__":
    what, names = sys.argv[1] if len(sys.argv) > 1 else "test", sys.argv[2:]
    if what == "bench" and names[:1] == ["--save"]: sys.exit(bench([], names[1]))
    if what not in ("test", "bench", "vknip", "arm", "accept"): sys.exit(__doc__)
    def every():
        bad = test(names)
        if names: return bad
        import names as own_names   # (names.py: functions named like what's built in)
        return own_names.run() or bad
    sys.exit({"test": every, "bench": lambda: bench(names), "vknip": vknip, "arm": lambda: test(names, True), "accept": accept}[what]())
