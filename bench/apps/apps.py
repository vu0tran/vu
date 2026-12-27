#!/usr/bin/env python3
"""apps.py OUT_DIR ROUNDS LABEL=CHECKOUT... : real programs, built by each checkout's compiler, under the same load.

What the small benchmarks (bench/automatic/survey.py) can't say: whether an optimization reaches a
web server, a database or a command line tool. The programs' sources come from THIS checkout for every
label, so only the compiler, the runtime and std differ. Each round runs every label once, in a rotating order:

  http NAME     the servers in bench/http, one thread on one core, wrk on another (50 connections): JSON
                orders and hello. The figure is the server's CPU microseconds a request (user + system),
                since wrk is the limit for hello; requests a second and the p99 are kept beside it
  redis         redis/main.vu under redis-benchmark (16 commands a batch): CPU microseconds a command
  jq, shellcheck, grep   the tools on generated records, this repository's scripts and its sources: CPU ms
  browser       layout and painting of a 100-item page, with BROWSER=a checkout of vu-browser: CPU ms

Every program's output must be the same for every label (servers: bench/http/check.py). A label is
compared with the first: the median of the rounds' ratios, and their spread (the middle half). A change
smaller than the spread, or under 2%, is not a result (on a Mac, more: nothing can be pinned to a core there): running the same compiler under two labels
(a=X b=X) shows how much two equal builds differ. Needs wrk and redis-benchmark (else those are left out, and
it says so). APPS="http json*, jq*" picks (commas between). Linux or macOS, 4 cores or more, and nothing else running."""
import fnmatch, hashlib, json, os, shutil, statistics as st, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
out, rounds = Path(sys.argv[1]).resolve(), int(sys.argv[2])
labels = {k: Path(v).resolve() for k, v in (a.split("=", 1) for a in sys.argv[3:])}
names = list(labels)
(out / "bin").mkdir(parents=True, exist_ok=True)
SECONDS = float(os.environ.get("SECONDS_EACH", "3"))
TICK = os.sysconf("SC_CLK_TCK")
PIN = shutil.which("taskset") is not None
env = {k: v for k, v in os.environ.items() if not k.startswith("VU_")}
only = [a.strip() for a in os.environ.get("APPS", "*").split(",")]
PORT = 18200


def sh(cmd, **kw): return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)


def on(cores): return ["taskset", "-c", cores] if PIN else []


def ps_time(text):
    """ps's processor time, [[days-]hours:]minutes:seconds, in seconds"""
    days, _, rest = text.strip().rpartition("-")
    s = 0.0
    for part in rest.split(":"): s = s * 60 + float(part)
    return s + 86400 * int(days or 0)


def cpu_of(pid):
    if sys.platform == "darwin": return ps_time(sh(["ps", "-o", "time=", "-p", pid]).stdout)   # (to 0.01 s, as the ticks are)
    f = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return (int(f[11]) + int(f[12])) / TICK


class Server:
    """A server on core 0 (two for redis), up when it answers a connection"""
    def __init__(self, exe, cores, port):
        self.p = subprocess.Popen([*on(cores), str(exe), str(port)], env={**env, "VU_THREADS": str(cores.count(",") + 1)},
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        import socket
        for _ in range(200):
            try: socket.create_connection(("127.0.0.1", port), 1).close(); return
            except OSError: time.sleep(0.02)
        self.p.kill(); sys.exit(f"{exe}: doesn't listen")
    def __enter__(self): return self.p
    def __exit__(self, *_): self.p.kill(); self.p.wait()


def http(exe, test):
    load = ["-s", ROOT / "bench/http/post.lua"] if test == "json" else []
    def wrk(s): return sh([*on("1"), "wrk", "-t1", "-c50", f"-d{s:g}s", "--latency", *load, f"http://127.0.0.1:{PORT}/"], cwd=ROOT / "bench/http").stdout
    with Server(exe, "0", PORT) as p:
        c = sh([sys.executable, "check.py", PORT], cwd=ROOT / "bench/http")
        if c.returncode: sys.exit(f"{exe}: wrong answers: {c.stdout}{c.stderr}")
        wrk(1); a = cpu_of(p.pid); text = wrk(SECONDS); b = cpu_of(p.pid)
    words = text.split()
    if "Non-2xx" in text or "Socket errors" in text: sys.exit(f"{exe}: errors under load:\n{text}")
    n = int(words[words.index("requests") - 1])
    return {"cost": (b - a) * 1e6 / n, "rate": float(words[words.index("Requests/sec:") + 1]), "p99": words[words.index("99%") + 1]}, None


def redis(exe):
    n = int(400_000 * SECONDS)
    with Server(exe, "0,1", PORT + 1) as p:
        a = cpu_of(p.pid)
        r = sh([*on("2,3"), "redis-benchmark", "-p", PORT + 1, "-t", "set,get,incr,lpush,hset", "-n", n, "-r", 100000, "-c", 50, "-P", 16, "--csv"])
        b = cpu_of(p.pid)
    if r.returncode or "ERR" in r.stdout: sys.exit(f"{exe}: {r.stdout}{r.stderr}")
    return {"cost": (b - a) * 1e6 / (5 * n)}, None


def tool(exe, args):
    with open(out / "stdout", "wb") as f:
        p = subprocess.Popen([*on("0-3"), str(exe), *map(str, args)], stdout=f, stderr=subprocess.DEVNULL, env=env)
        _, status, use = os.wait4(p.pid, 0); p.returncode = status
    if os.waitstatus_to_exitcode(status) not in (0, 1): sys.exit(f"{exe}: exit {os.waitstatus_to_exitcode(status)}")
    # (sorted: grep's files come in any order)
    said = hashlib.sha256(b"\n".join(sorted((out / "stdout").read_bytes().split(b"\n")))).hexdigest()
    return {"cost": (use.ru_utime + use.ru_stime) * 1e3}, said


have = lambda c: shutil.which(c) is not None
apps, skipped = {}, []   # name: (source, unit, run(exe))
for t in ("json", "hello"):
    for s, what in (("server", "by hand"), ("server_std", "std/http"), ("server_tree", "a JSON tree")):
        apps[f"http {t}, {what}"] = (ROOT / f"bench/http/{s}.vu", "us/request", lambda e, t=t: http(e, t))
apps["redis"] = (ROOT / "redis/main.vu", "us/command", redis)
R = out / "records.json"
for n, a in (("jq .", ["."]), ("jq names", [".[] | .name"]), ("jq group_by", ["-c", "group_by(.address.city) | map({city: .[0].address.city, n: length})"])):
    apps[n] = (ROOT / "jq/vjq.vu", "ms", lambda e, a=a: tool(e, [*a, R]))
scripts = sorted(str(p) for p in ROOT.rglob("*.sh") if p.is_file())
apps["shellcheck"] = (ROOT / "shellcheck/vsc.vu", "ms", lambda e: tool(e, scripts * 4))
apps["grep"] = (ROOT / "grep/main.vu", "ms", lambda e: tool(e, ["-n", r"fn [a-z_]+\(var", ROOT / "compiler", ROOT / "ts", ROOT / "golint"]))
if os.environ.get("BROWSER"):
    B = Path(os.environ["BROWSER"]).resolve(); page = out / "browser"; shutil.rmtree(page, ignore_errors=True); shutil.copytree(B / "src", page)
    shutil.copy(B / "tools/count_layout.vu", page)
    for m, (n, steps) in enumerate((("toggle a class", 2000), ("hide an item", 2000), ("from nothing", 200))):
        apps[f"browser {n}"] = (page / "count_layout.vu", "ms", lambda e, m=m, steps=steps: tool(e, [steps, m]))
else: skipped.append("browser (BROWSER isn't set)")
for need, pre in (("wrk", "http"), ("redis-benchmark", "redis")):
    if not have(need):
        skipped.append(f"{pre} (no {need})"); apps = {k: v for k, v in apps.items() if not k.startswith(pre)}
apps = {k: v for k, v in apps.items() if any(fnmatch.fnmatch(k, o) for o in only)}
if any(k.startswith("jq") for k in apps) and not R.exists():
    subprocess.run([sys.executable, ROOT / "jq/tools/gen_records.py", "30000000", out], check=True, stdout=subprocess.DEVNULL)
if any(k.startswith("http") for k in apps) and not (ROOT / "bench/http/order.json").exists():
    subprocess.run([sys.executable, "gen_order.py"], cwd=ROOT / "bench/http", check=True, stdout=subprocess.DEVNULL)

for o in only:
    if not any(fnmatch.fnmatch(k, o) for k in apps): sys.exit(f"APPS: no app is named {o!r} (left out: {', '.join(skipped) or 'none'})")

exes = {}
for src in dict.fromkeys(v[0] for v in apps.values()):
    for l in names:
        exe = out / "bin" / f"{l}-{src.parent.name}-{src.stem}"; exes[l, src] = exe
        t = time.time(); r = sh([labels[l] / "vu", "build", "--release", src, "-o", exe], env=env, cwd=labels[l])
        if r.returncode: sys.exit(f"{l}: {src} doesn't build: {r.stderr[-800:]}")
        print(f"built {exe.name} [{time.time() - t:.0f} s]", file=sys.stderr, flush=True)

res = {n: {l: [] for l in names} for n in apps}
for i in range(rounds):
    for n, (src, unit, run) in apps.items():
        said = {}
        for l in names[i % len(names):] + names[:i % len(names)]:
            m, said[l] = run(exes[l, src]); res[n][l].append(m)
        if len(set(said.values())) > 1: sys.exit(f"{n}: the outputs differ")
    (out / "apps.json").write_text(json.dumps({"labels": {k: str(v) for k, v in labels.items()}, "rounds": i + 1, "res": res}, indent=1))

print(f"{rounds} rounds. Cost is processor time; below 1 is faster than {names[0]}.\n")
print("| app | " + " | ".join(f"{l}" for l in names) + " | " + " | ".join(f"{l}/{names[0]} (middle half)" for l in names[1:]) + " |")
print("|---|" + "---:|" * (2 * len(names) - 1))
mean = {l: [] for l in names[1:]}
for n, (src, unit, _) in apps.items():
    med = [st.median(m["cost"] for m in res[n][l]) for l in names]; cells = []
    for l in names[1:]:
        r = sorted(b["cost"] / a["cost"] for a, b in zip(res[n][names[0]], res[n][l])); q = len(r) // 4
        mean[l].append(st.median(r)); cells.append(f"{st.median(r):.3f} ({r[q]:.3f}-{r[-1 - q]:.3f})")
    print(f"| {n} | " + " | ".join(f"{m:.2f} {unit if k == 0 else ''}".strip() for k, m in enumerate(med)) + " | " + " | ".join(cells) + " |")
print("| **geometric mean** | " + " | ".join("" for _ in names) + " | " + " | ".join(f"**{st.geometric_mean(v):.3f}**" for v in mean.values()) + " |")
if skipped: print("\nLeft out: " + ", ".join(skipped) + ".")
