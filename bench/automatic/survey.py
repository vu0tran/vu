#!/usr/bin/env python3
"""survey.py OUT_DIR TRIALS LABEL=CHECKOUT... : the untuned programs, one Vu compiler against others and Rust.

Every program is built by each checkout's ./vu (a plain `vu build`) and, where it has a Rust twin, by
rustc -O for this CPU, as Vu builds. Outputs must be equal. Then TRIALS runs each, taking turns in a rotating order: wall and CPU
(user + system) medians, saved and printed before anything else. With SURVEY_CG=1 it times nothing: it takes that run's
binaries and counts each program's instructions once under callgrind, and lists the functions that hold them
(OUT_DIR/NAME.LABEL.txt), two at a time, only programs of at most SURVEY_CG_MS (250) CPU ms (a program is
some 50 times slower there). SURVEY_ONLY="a b*" picks programs.
For CI runners (bench-auto.yml): compare within one run, not across runs."""
import json, math, os, re, statistics, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
B = ROOT / "bench"
out, trials = Path(sys.argv[1]).resolve(), int(sys.argv[2])
labels = dict(a.split("=", 1) for a in sys.argv[3:])
out.mkdir(parents=True, exist_ok=True)
IN = out / "in"; IN.mkdir(exist_ok=True)
subprocess.run([sys.executable, B / "lib" / "gen.py", IN], check=True)
doc = IN / "text.md"
doc.write_bytes((ROOT / "CHANGELOG.md").read_bytes() + (ROOT / "SPEC.md").read_bytes())
seed = ROOT / "compiler" / "vuc_seed.c"

P = {}   # name: (vu source, rust source or None, args, stdin)
for d in sorted((B / "general" / "cases").iterdir()): P["g_" + d.name] = (d / "app.vu", d / "app.rs", [], None)
a = B / "automatic"
for i, (n, k) in enumerate([("headers", 3_000_000), ("logfields", 1_500_000), ("keywords", 24_000_000), ("purekey", 1_500_000),
                            ("scratch", 100_000), ("page", 50), ("paths", 1_500_000)], 1):
    P["s_" + n] = (a / "services.vu", a / "services.rs", [i, k, "Mosaic-View"], None)
P["t_lines"] = (a / "text_lines.vu", a / "text_lines.rs", [doc], None)
P["t_tokens"] = (a / "tokens.vu", a / "tokens.rs", [seed, 2], None)
for n, args, stdin in [("wordfreq", [IN / "words.txt"], None), ("knucleotide", [IN / "dna.fa"], None), ("revcomp", [IN / "dna.fa"], None),
                       ("lines", [], IN / "rows.csv"), ("sort", [1000000], None), ("strings", [300000], None), ("numfmt", [2000000], None),
                       ("json", [100000], None), ("fasta", [5000000], None), ("intmap", [2000000], None), ("idmap", [2000000], None),
                       ("textops", [IN / "rows.csv"], None)]:
    P["l_" + n] = (B / "lib" / f"{n}.vu", B / "lib" / f"{n}.rs", args, stdin)
for n in ("groupsum", "distinct", "topk", "join"):
    for mode in (0, 1, 2): P[f"i_{n}{mode}"] = (B / "intent" / f"{n}.vu", B / "intent" / f"{n}.rs", [3_000_000, mode], None)
for i, (n, size, passes) in enumerate([("group", 100000, 80), ("parse", 100000, 40), ("products", 512, 600), ("build", 400000, 1),
                                       ("translate", 100003, 2001), ("orders", 100000, 20)], 1):
    P["r_" + n] = (a / "rows.vu", None, [i, size, passes], None)
only = os.environ.get("SURVEY_ONLY", "").split()
if only: P = {k: v for k, v in P.items() if k in only or any(k.startswith(o[:-1]) for o in only if o.endswith("*"))}

env = {k: v for k, v in os.environ.items() if not k.startswith("VU_")}
bins = out / "bin"; bins.mkdir(exist_ok=True)
built = {}

def build(job):
    label, src = job
    exe = bins / f"{label}-{src.parent.name}-{src.stem}"
    if label == "rust": cmd, cwd = ["rustc", "--edition=2021", "-O", "-C", "target-cpu=native", src, "-o", exe], ROOT
    else: cmd, cwd = [f"{labels[label]}/vu", "build", src, "-o", exe], labels[label]
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=900)
    if r.returncode: print(f"BUILD FAILED {label} {src}: {r.stderr[-600:]}", file=sys.stderr); return job, None
    return job, exe

CG = os.environ.get("SURVEY_CG") == "1"
saved = out / "survey.json"
if not CG:
    jobs = {(l, s) for v, r, _, _ in P.values() for l, s in [*((l, v) for l in labels), ("rust", r)] if s and s.exists()}
    with ThreadPoolExecutor(2) as ex: built = dict(ex.map(build, sorted(jobs, key=str)))

def run(exe, args, stdin, pre=()):
    fin = open(stdin, "rb") if stdin else subprocess.DEVNULL
    t = time.perf_counter_ns()
    p = subprocess.Popen([*map(str, pre), str(exe), *map(str, args)], stdin=fin, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    data = p.stdout.read(); err = p.stderr.read()
    _, st, ru = os.wait4(p.pid, 0); p.returncode = os.waitstatus_to_exitcode(st)
    return (time.perf_counter_ns() - t) / 1e6, (ru.ru_utime + ru.ru_stime) * 1e3, p.returncode, data, err

def callgrind(job):
    name, label, exe, args, stdin = job
    f = out / f"{name}.{label}.cg"
    fin = open(stdin, "rb") if stdin else subprocess.DEVNULL
    try: p = subprocess.run(["valgrind", "--tool=callgrind", f"--callgrind-out-file={f}", str(exe), *map(str, args)], stdin=fin, capture_output=True, timeout=120, env={**env, "VU_THREADS": "1", "OMP_NUM_THREADS": "1"})
    except subprocess.TimeoutExpired: return name, label, None
    m = re.search(rb"Collected : (\d+)", p.stderr)
    if m:
        t = subprocess.run(["callgrind_annotate", "--threshold=97", str(f)], capture_output=True, text=True).stdout
        (out / f"{name}.{label}.txt").write_text("\n".join(l[:200] for l in t.splitlines()[:60]))
    f.unlink(missing_ok=True)
    return name, label, int(m[1]) if m else None

res, bad = {}, []
def save(): saved.write_text(json.dumps({"labels": labels, "res": res, "bad": bad}, indent=1))

if CG:
    was = json.loads(saved.read_text()); res, bad = was["res"], was["bad"]
    top = float(os.environ.get("SURVEY_CG_MS", "250"))
    cg = [(n, l, bins / f"{l}-{(r if l == 'rust' else v).parent.name}-{(r if l == 'rust' else v).stem}", args, stdin)
          for n, (v, r, args, stdin) in P.items() for l in res.get(n, {}) if max(m["cpu"] for m in res[n].values()) <= top]
    with ThreadPoolExecutor(2) as ex:
        for n, l, c in ex.map(callgrind, cg):
            res[n][l]["instr"] = c; save()
else:
    for name, (v, r, args, stdin) in P.items():
        exes = {l: built.get((l, v)) for l in labels} | ({"rust": built.get(("rust", r))} if r and r.exists() else {})
        exes = {l: e for l, e in exes.items() if e}
        S, want = {l: [] for l in exes}, None
        order = list(exes)
        for i in range(trials + 1):
            k = i % len(order)
            for l in order[k:] + order[:k]:
                w, c, rc, data, err = run(exes[l], args, stdin)
                if want is None: want = data
                if rc or data != want:
                    bad.append(f"{name} {l}: exit {rc}, output differs: {data[:80]!r} / {want[:80]!r} {err[-200:]!r}"); break
                if i: S[l].append((w, c))
        res[name] = {l: {"wall": statistics.median(x[0] for x in s), "cpu": statistics.median(x[1] for x in s), "samples": s} for l, s in S.items() if s}
        save(); print("timed", name, file=sys.stderr, flush=True)

L = [*labels, "rust"]; new, old = list(labels)[-1], list(labels)[0]
gm = lambda xs: math.exp(sum(map(math.log, xs)) / len(xs)) if xs else float("nan")
for key, title, div in ((("instr", "Instructions, M (one thread)", 1e6),) if CG else (("cpu", "CPU ms", 1), ("wall", "Wall ms", 1))):
    print(f"\n### {title}\n\n| program | " + " | ".join(L) + f" | {new}/{old} | {new}/rust |\n|---|" + "---:|" * (len(L) + 2))
    R1, R2 = [], []
    for n, m in res.items():
        g = {l: m.get(l, {}).get(key) for l in L}
        q1 = g[new] / g[old] if g[new] and g[old] else None; q2 = g[new] / g["rust"] if g[new] and g["rust"] else None
        if q1: R1.append(q1)
        if q2: R2.append(q2)
        print(f"| {n} | " + " | ".join(f"{g[l] / div:.2f}" if g[l] else "-" for l in L) + f" | {f'{q1:.3f}' if q1 else '-'} | {f'{q2:.3f}' if q2 else '-'} |")
    print(f"| **geometric mean** |" + " |" * len(L) + f" **{gm(R1):.3f}** | **{gm(R2):.3f}** |")
for b in bad: print("\nMISMATCH", b)
sys.exit(1 if bad else 0)
