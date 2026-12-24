#!/usr/bin/env python3
"""ci_repeat.py OUT.json TRIALS [CASE...]: the alternating repeat for a CI runner, Linux or macOS.

As repeat.py: for each development application the baseline's Vu build, the candidate's Vu build
and the Rust reference are built once with the field runner's own build() and checked on the
example, smoke and work inputs. Then two passes on the work input, the three programs taking turns
in an order that rotates, every output's digest checked:

  timing    TRIALS runs each, started exactly as the runner starts them (subprocess: Popen and
            communicate, so the input arrives in the same pieces), with the child's own rusage
            from wait4: wall time, CPU time (user + system), system time, peak RSS, and voluntary
            context switches (a blocked read is one)
  counters  up to 5 runs each for retired instructions, where the machine counts them:
            /usr/bin/time -l on macOS (the runner's own execute()), perf stat on Linux.
            A hosted runner is a virtual machine and may count nothing: then the column is left out.
            On Linux also peak RSS from GNU time (wait4's figure for a child of this process is
            never under this process's own size when it forked), and one run under valgrind for
            the instructions the program itself executes (none of the kernel's; a program under
            valgrind is slow, so its input is all there at nearly every read).

Runners are shared machines: compare within one run, not across runs. Wall time is the noisiest
column; CPU time and context switches say what the program did.
FIELD_BASE and FIELD_NEXT name the two checkouts. FIELD_VARIANTS ("NAME=WORDS;NAME=WORDS") adds the
candidate's compiler with those words in VU_CDEFS (a word CC=NAME: built with that C compiler instead) (build-time switches of the runtime, for comparing
forms of one change) as more programs in the same rotation, with a table of each one's change."""
import json, math, os, platform, re, statistics, subprocess, sys, tempfile, time
from pathlib import Path

base, cand = Path(os.environ["FIELD_BASE"]), Path(os.environ["FIELD_NEXT"])
sys.path.insert(0, str(cand / "bench" / "field"))
import run as field

DARWIN = sys.platform == "darwin"


class Child(subprocess.Popen):
    """Popen whose wait keeps the child's rusage (CPython's POSIX Popen reaps in _try_wait)."""
    ru = None

    def _try_wait(self, wait_flags):
        try:
            pid, sts, ru = os.wait4(self.pid, wait_flags)
        except ChildProcessError:
            return self.pid, 0
        if pid == self.pid: self.ru = ru
        return pid, sts


def timed(binary, data, expected):
    start = time.perf_counter_ns()
    with Child([str(binary)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
        out, err = p.communicate(data, timeout=240)
    wall = time.perf_counter_ns() - start
    field.require(p.returncode == 0, f"{binary.name} exit {p.returncode} " + err[:500].decode(errors="replace"))
    field.require(field.digest(out) == expected, f"{binary.name} output mismatch")
    ru = p.ru
    sample = {"wall_ns": wall, "cpu_ns": round((ru.ru_utime + ru.ru_stime) * 1e9), "sys_ns": round(ru.ru_stime * 1e9),
              "switches": ru.ru_nvcsw}
    if DARWIN: sample["rss_bytes"] = ru.ru_maxrss
    return sample


def perf_works():
    try:
        r = subprocess.run(["perf", "stat", "-x,", "-e", "instructions", "--", "true"], capture_output=True, text=True)
    except OSError:
        return False
    m = re.search(r"^(\d+),", r.stderr, re.M)
    return r.returncode == 0 and bool(m) and int(m[1]) > 0


PERF = (not DARWIN) and perf_works()


def instructions(binary, data, expected):
    if DARWIN:
        return field.execute(binary, data, expected, True).get("instructions")
    if not PERF: return None
    with tempfile.NamedTemporaryFile() as f:
        child = subprocess.run(["perf", "stat", "-x,", "-e", "instructions", "-o", f.name, "--", str(binary)],
                               input=data, capture_output=True, timeout=240)
        field.require(child.returncode == 0 and field.digest(child.stdout) == expected, f"{binary.name} under perf")
        m = re.search(r"^(\d+),", Path(f.name).read_text(), re.M)
    return int(m[1]) if m and int(m[1]) > 0 else None


def wrapped(cmd, binary, data, expected, what):
    child = subprocess.run([*cmd, str(binary)], input=data, capture_output=True, timeout=600)
    if child.returncode != 0 or field.digest(child.stdout) != expected:
        print(f"{binary.name} under {what}: exit {child.returncode}", child.stderr[-300:].decode(errors="replace"), file=sys.stderr)
        return None
    return child.stderr


GNU_TIME = (not DARWIN) and os.path.exists("/usr/bin/time")
VALGRIND = (not DARWIN) and subprocess.run(["sh", "-c", "command -v valgrind"], capture_output=True).returncode == 0


def linux_rss(binary, data, expected):
    with tempfile.NamedTemporaryFile() as f:
        if wrapped(["/usr/bin/time", "-f", "%M", "-o", f.name], binary, data, expected, "time") is None: return None
        m = re.search(r"^(\d+)\s*$", Path(f.name).read_text(), re.M)
    return int(m[1]) * 1024 if m else None


def user_instructions(binary, data, expected):
    err = wrapped(["valgrind", "--tool=callgrind", "--callgrind-out-file=/dev/null"], binary, data, expected, "valgrind")
    m = err and re.search(rb"Collected : (\d+)", err)
    return int(m[1]) if m else None


def build_variant(case, work, words):
    env = {k: v for k, v in os.environ.items() if not k.startswith("VU_")}
    # (a word CC=NAME picks the C compiler for the build instead)
    cdefs = [w for w in words.split() if not w.startswith("CC=")]
    for w in words.split():
        if w.startswith("CC="): env["CC"] = w[3:]
    if cdefs: env["VU_CDEFS"] = " ".join(cdefs)
    subprocess.run([cand / "vu", "build", case / "app.vu", "-o", work / "app_vu"], cwd=cand, env=env, check=True, timeout=600)
    return work / "app_vu"


VARIANTS = dict(v.split("=", 1) for v in os.environ.get("FIELD_VARIANTS", "").split(";") if v.strip())
out, trials = Path(sys.argv[1]), int(sys.argv[2])
split = field.lock()
field.verify(field.HERE / "cases", split["development"])
names = sorted(sys.argv[3:] or split["development"])
rev = lambda d: subprocess.check_output(["git", "-C", str(d), "rev-parse", "HEAD"], text=True).strip()
result = {"corpus": split["corpus"], "trials": trials, "before": rev(base), "after": rev(cand),
          "platform": platform.platform(), "arch": platform.machine(), "cpus": os.cpu_count(),
          "rustc": subprocess.check_output(["rustc", "-V"], text=True).strip(), "cases": {}}


def first_line(cmd):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout.splitlines()[0].strip()
    except (OSError, IndexError, subprocess.TimeoutExpired): return None


# (vu's optimized builds use clang on Linux when it is on the path, cc otherwise and everywhere else)
result["cc"] = {"cc": first_line(["cc", "--version"]), "clang": first_line(["clang", "--version"])}
KEYS = ("wall_ns", "cpu_ns", "sys_ns", "rss_bytes", "switches")
for name in names:
    case = field.HERE / "cases" / name
    with tempfile.TemporaryDirectory() as tmp:
        wb, wc = Path(tmp) / "b", Path(tmp) / "c"; wb.mkdir(); wc.mkdir()
        progs = {"vu_before": field.build(base / "bench" / "field" / "cases" / name, wb, base)["vu"]}
        pair = field.build(case, wc, cand)
        progs["vu_after"], progs["rust"] = pair["vu"], pair["rust"]
        for v, words in VARIANTS.items():
            (Path(tmp) / v).mkdir()
            progs["var_" + v] = build_variant(case, Path(tmp) / v, words)
        for tag, data, expected in field.load_inputs(case):
            for b in progs.values(): field.execute(b, data, expected, False)
        samples = {k: [] for k in progs}
        order = list(progs)
        for i in range(trials):
            for k in order[i % len(order):] + order[:i % len(order)]:
                samples[k].append(timed(progs[k], data, expected))
        counted, rss, user = {k: [] for k in progs}, {k: [] for k in progs}, {}
        for i in range(min(trials, 5)):
            for k in order[i % len(order):] + order[:i % len(order)]:
                n = instructions(progs[k], data, expected)
                if n: counted[k].append(n)
                n = GNU_TIME and linux_rss(progs[k], data, expected)
                if n: rss[k].append(n)
        if VALGRIND:
            for k in order: user[k] = user_instructions(progs[k], data, expected)
    med = {k: {m: statistics.median(r[m] for r in rows) for m in KEYS if m in rows[0]} for k, rows in samples.items()}
    if all(len(v) >= 3 for v in counted.values()):
        for k, v in counted.items(): med[k]["instructions"] = statistics.median(v)
    if all(len(v) >= 3 for v in rss.values()):
        for k, v in rss.items(): med[k]["rss_bytes"] = statistics.median(v)
    if user and all(user.values()):
        for k, v in user.items(): med[k]["user_instructions"] = v
    result["cases"][name] = {"samples": samples, "instructions": counted, "rss": rss, "median": med, "input_bytes": len(data)}
    out.write_text(json.dumps(result, indent=1))
    print("measured", name, file=sys.stderr, flush=True)

gm = lambda xs: math.exp(sum(math.log(x) for x in xs) / len(xs))
cs = result["cases"]
print(f"## Field input: `{result['before'][:12]}` to `{result['after'][:12]}`\n")
print(f"{result['platform']}, {result['arch']}, {result['cpus']} CPUs, {result['rustc']}, cc: {result['cc']['cc']}, clang: {result['cc']['clang']}, medians of {trials} alternating trials"
      + ("" if any("instructions" in c["median"]["vu_after"] for c in cs.values()) else "; this machine counts no instructions"))
COLS = (("instructions", "Retired instructions, millions", 1e6, "{:.2f}"),
        ("user_instructions", "Instructions of the program itself under valgrind (input all there, no kernel), millions", 1e6, "{:.2f}"),
        ("cpu_ns", "CPU time (user + system), ms", 1e6, "{:.2f}"),
        ("wall_ns", "Wall time, ms", 1e6, "{:.2f}"), ("sys_ns", "System time, ms", 1e6, "{:.2f}"),
        ("switches", "Voluntary context switches", 1, "{:.0f}"), ("rss_bytes", "Peak RSS, MiB", 2 ** 20, "{:.2f}"))
for key, title, div, fmt in COLS:
    rows = [(n, c["median"]) for n, c in sorted(cs.items()) if key in c["median"]["vu_after"]]
    if not rows: continue
    print(f"\n### {title}\n")
    print("| Application | Vu before | Vu after | Change | Rust | Vu before / Rust | Vu after / Rust |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    ch, rb, ra = [], [], []
    for n, m in rows:
        b, a, r = m["vu_before"][key], m["vu_after"][key], m["rust"][key]
        if min(b, a, r) > 0: ch.append(a / b); rb.append(b / r); ra.append(a / r)
        pct = f"{(a / b - 1) * 100:+.1f}%" if b > 0 else "n/a"
        rel = (f"{b / r:.3f}", f"{a / r:.3f}") if r > 0 else ("n/a", "n/a")
        print(f"| {n} | {fmt.format(b / div)} | {fmt.format(a / div)} | {pct} | {fmt.format(r / div)} | {rel[0]} | {rel[1]} |")
    if ch: print(f"| **Geometric mean** ({len(ch)}) | | | **{(gm(ch) - 1) * 100:+.1f}%** | | **{gm(rb):.3f}** | **{gm(ra):.3f}** |")

if VARIANTS:
    names = ["vu_after"] + ["var_" + v for v in VARIANTS]
    print("\n## Variants: change against Vu before\n")
    print("`after` is the candidate as committed; " + "; ".join(f"`{v}` is `{w}`" for v, w in VARIANTS.items()))
    for key, title, div, fmt in COLS[:4]:
        rows = [(n, c["median"]) for n, c in sorted(cs.items()) if all(key in c["median"][k] for k in names)]
        if not rows: continue
        print(f"\n### {title}\n")
        print("| Application | before | " + " | ".join(k.replace("vu_", "").replace("var_", "") for k in names) + " |")
        print("|---|---:|" + "---:|" * len(names))
        ch = {k: [] for k in names}
        for n, m in rows:
            b = m["vu_before"][key]
            for k in names: ch[k].append(m[k][key] / b)
            print(f"| {n} | {fmt.format(b / div)} | " + " | ".join(f"{(m[k][key] / b - 1) * 100:+.1f}%" for k in names) + " |")
        print("| **Geometric mean** | | " + " | ".join(f"**{(gm(ch[k]) - 1) * 100:+.1f}%**" for k in names) + " |")
