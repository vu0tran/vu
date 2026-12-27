"""How far the backend goes on programs nobody tuned it for: the repository's own tests and benchmarks.

    sweep.py tests [PATTERN]    tests/targeted and tests/modules: each program's output, or that it stops, against its header
    sweep.py tests --part 2/6   a sixth of them, by name: a long sweep in pieces that leave the machine to others in between
    sweep.py bench [PATTERN]    every bench/ program dev.py doesn't have: output and speed against stock vuc

A program is right, refused (the backend says what it can't do), or WRONG. Wrong ones are listed with
what they were meant to do; so are the reasons for refusals, most frequent first.
"""
import collections, os, re, statistics as S, subprocess, sys, tempfile, time, zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import dev

def name(p): return p.name if p.parent.name == "targeted" else "modules/" + p.parent.name

def run(exe, cwd, limit=20, args=()):
    env = {k: v for k, v in os.environ.items()}
    try: r = subprocess.run([exe, *args], capture_output=True, stdin=subprocess.DEVNULL, timeout=limit, cwd=cwd, env=env)
    except subprocess.TimeoutExpired: return "timeout", b""
    return r.returncode, r.stdout

def tests(pattern, part=0, parts=1):
    emit, lib = dev.emitter(False), dev.runtime()
    if dev.ARM: dev.lowering()
    jobs = []
    for p in [*sorted((dev.ROOT / "tests/targeted").glob("*.vu")), *sorted((dev.ROOT / "tests/modules").glob("*/main.vu"))]:
        if pattern and pattern not in name(p): continue
        if zlib.crc32(name(p).encode()) % parts != part % parts: continue
        head = p.read_text(errors="replace").split("\n")[:4]
        given = next((line[7:].split() for line in head if line.startswith("# args:")), [])
        for line in head:
            m = re.match(r"# expect: (output|panic) ?(.*)", line)
            if m: jobs.append((p, m[1], m[2], given))
    tmp = tempfile.TemporaryDirectory()
    def one(job):
        p, kind, text, given = job
        exe = Path(tmp.name) / name(p).replace("/", "_")
        try: why = dev.build(emit, p, exe)
        except subprocess.CalledProcessError as e: return "WRONG", name(p), "doesn't assemble or link"
        except dev.Differs as e: return "WRONG", name(p), str(e)
        except RuntimeError as e: return "refused", name(p), "front: " + str(e).split("\n")[0][-80:]
        if why: return "refused", name(p), why
        with tempfile.TemporaryDirectory() as cwd: code, out = run(exe, cwd, args=given)
        exe.unlink()
        out = out.decode(errors="replace").replace("\0", "")   # (as the shell that runs them does)
        if kind == "panic":
            return ("right", name(p), "") if code not in (0, "timeout") else ("WRONG", name(p), "ran on, exit %s, instead of: %s" % (code, text[:70]))
        if code == 0 and out.rstrip("\n") == text.rstrip("\n"): return "right", name(p), ""
        return "WRONG", name(p), "exit %s, want %r got %r" % (code, text[:90], out[:90])
    with ThreadPoolExecutor(int(os.environ.get("JOBS",0)) or len(dev.CORES)) as pool: rows = list(pool.map(one, jobs))
    n = collections.Counter(r[0] for r in rows)
    print("%d programs: %d right, %d refused, %d WRONG" % (len(rows), n["right"], n["refused"], n["WRONG"]))
    why = collections.Counter(re.sub(r"^\S+:\d+ ", "", r[2])[:60] for r in rows if r[0] == "refused")
    for k, c in why.most_common(25): print("  refused %4d  %s" % (c, k))
    for r in rows:
        if r[0] == "WRONG": print("  WRONG %s: %s" % (r[1], r[2]))

def bench(pattern):
    known = {f for _, f, _ in dev.programs([])}
    emit, rows, why_not = dev.emitter(False), [], collections.Counter()
    tmp = tempfile.TemporaryDirectory()
    for p in sorted((dev.ROOT / "bench").rglob("*.vu")):
        name = str(p.relative_to(dev.ROOT / "bench"))[:-3]
        if name in known or (pattern and pattern not in name) or "fn main(" not in p.read_text(errors="replace"): continue
        exe = Path(tmp.name) / "x"
        try: why = dev.build(emit, p, exe)
        except (RuntimeError, subprocess.CalledProcessError) as e: why = "front, as or ld: " + str(e)[:60].replace("\n", " ")
        if why:
            why_not[re.sub(r"^\S+:\d+ ", "", why)[:60]] += 1
            continue
        try: llvm, _ = dev.reference(p)
        except subprocess.CalledProcessError: continue
        runs = []
        for x in (exe, llvm, exe, llvm):
            t = time.perf_counter()
            r = run(x, p.parent, 30)
            runs.append((time.perf_counter() - t, r))
        a, b = runs[0][1], runs[1][1]
        same = a == b
        if b[0] != 0 or b[0] == "timeout": continue
        rows.append((100 * min(runs[1][0], runs[3][0]) / min(runs[0][0], runs[2][0]), name, same, a[0]))
        if not same: print("  DIFFERS %s: exit %s; %r against %r" % (name, a[0], a[1][:80], b[1][:80]), flush=True)
    v = sorted(r[0] for r in rows if r[2])
    print("%d programs ran as stock's do, %d differ, %d refused" % (len(v), len(rows) - len(v), sum(why_not.values())))
    if v: print("of LLVM's speed: median %.0f%%, a quarter under %.0f%%, geometric mean %.0f%%" % (S.median(v), v[len(v) // 4], S.geometric_mean(v)))
    for pct, name, same, _ in sorted(rows):
        if same: print("  %6.1f%%  %s" % (pct, name))
    for k, c in why_not.most_common(20): print("  refused %3d  %s" % (c, k))

if sys.argv[1:3] == ["tests", "--part"]: tests("", *map(int, sys.argv[3].split("/")))
else: {"tests": tests, "bench": bench}[sys.argv[1]](sys.argv[2] if len(sys.argv) > 2 else "")
