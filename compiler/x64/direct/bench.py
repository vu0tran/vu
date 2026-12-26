"""Alternate complete vknip scans, without upstream delegation or --cache."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import tempfile
import time

def project(root, count):
    src = root / "src"
    src.mkdir()
    (root/"package.json").write_text(json.dumps(dict(name="probe", version="1.0.0",
        main="src/index.ts", dependencies={"unused-pkg":"1.0.0"})))
    (src/"dead.ts").write_text("export const unreachable = 42;\n")
    imports = []
    for i in range(count):
        body = f"export const extra{i} = {i};\n"
        if i % 8:
            body += f'import {{fn{i-1}}} from "./m{i-1}";\n'
            body += f'export function fn{i}(x: number): number {{return fn{i-1}(x) + {i};}}\n'
        else:
            body += f'export const fn{i} = (x: number) => x * {i};\n'
        (src/f"m{i}.ts").write_text(body)
        if i % 8 == 7 or i == count-1:
            imports.append(f'import {{fn{i}}} from "./m{i}";\nconsole.log(fn{i}(42));\n')
    (src/"index.ts").write_text("".join(imports))

def trial(root, label, binaries, reps):
    times = {k:[] for k in binaries}
    rss = {k:[] for k in binaries}
    reference = None
    env = dict(PATH="/usr/bin:/bin", LANG="C", LC_ALL="C", HOME=str(root),
               VKNIP_COMPAT="6.44", VU_REQUIRE_UPSTREAM="0")
    for i in range(reps+1):
        order = list(binaries)
        for k in order if i%2 else reversed(order):
            t = time.perf_counter()
            r = subprocess.run([binaries[k],"--reporter","json"], cwd=root,
                capture_output=True, env=env,timeout=90)
            ms = (time.perf_counter()-t)*1000
            result = (r.returncode,r.stdout,r.stderr)
            if reference is None:
                reference = result
                if r.returncode != 1 or not json.loads(r.stdout)["issues"]:
                    raise RuntimeError((label,k,r.returncode,r.stderr[:300]))
                if label.startswith("generated") and not all(s in r.stdout for s in
                        (b"unused-pkg",b"dead.ts",b"extra0")):
                    raise RuntimeError("missing expected findings")
            if result != reference:
                raise RuntimeError((label,k,i,r.returncode,r.stderr[:300],"report mismatch"))
            if i: times[k].append(round(ms,3))
    # RSS probes are separate so they cannot add overhead to wall times.
    for k in binaries:
        for _ in range(3):
            with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
                p = subprocess.Popen([binaries[k],"--reporter","json"],cwd=root,
                                     env=env,stdout=out,stderr=err)
                _,status,usage = os.wait4(p.pid,0)
                p.returncode = os.waitstatus_to_exitcode(status)
                out.seek(0)
                err.seek(0)
                if (p.returncode,out.read(),err.read()) != reference:
                    raise RuntimeError((label,k,"RSS probe mismatch"))
                rss[k].append(usage.ru_maxrss)
    print(json.dumps(dict(project=label,peak_kib=rss,medians_ms={k:statistics.median(v)
        for k,v in times.items()}, raw_ms=times,exit=reference[0],bytes=len(reference[1]),
        sha256=hashlib.sha256(reference[1]).hexdigest())),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("native",type=Path)
    parser.add_argument("llvm",type=Path)
    parser.add_argument("--pdf-lib",type=Path)
    parser.add_argument("--runs",type=int,default=7)
    args=parser.parse_args()
    binaries={"native":args.native.resolve(),"llvm":args.llvm.resolve()}
    for n in [1,1000]:
        with tempfile.TemporaryDirectory() as d:
            project(Path(d),n)
            trial(Path(d),f"generated-{n+2}",binaries,args.runs)
    if args.pdf_lib:
        trial(args.pdf_lib.resolve(),"pdf-lib-1.17.1",binaries,args.runs)
