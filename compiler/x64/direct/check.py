"""Additional differential CLI checks. Run on the two built apps."""
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from bench import project

binaries = [Path(x).resolve() for x in sys.argv[1:]]
if len(binaries) != 2:
    sys.exit("usage: python3 check.py NATIVE REFERENCE")
with TemporaryDirectory() as tmp:
    root = Path(tmp)
    project(root, 1)
    env = dict(PATH="/usr/bin:/bin", LANG="C", LC_ALL="C", HOME=tmp,
               VKNIP_COMPAT="6.44", VU_REQUIRE_UPSTREAM="0")
    for flags in (["--version"], ["--help"], ["--reporter", "compact"],
                  ["--reporter", "markdown"], ["--reporter", "json", "--production"],
                  ["--include","exports","--reporter","json"], ["--bogus"]):
        results = []
        for binary in binaries:
            p = subprocess.run([binary, *flags], cwd=root, env=env, capture_output=True,
                               timeout=20)
            results.append((p.returncode, p.stdout, p.stderr))
        if results[0] != results[1] or results[0][0] < 0:
            raise RuntimeError((flags,"mismatch"))
        print(*flags, "matched", results[0][0])
    (root/"src/dead.ts").unlink()
    (root/"src/m0.ts").write_text("export const fn0 = (x: number) => x;\n")
    (root/"package.json").write_text('{"name":"probe","main":"src/index.ts"}')
    reports = []
    for binary in binaries:
        p = subprocess.run([binary,"--reporter","json"],cwd=root,env=env,
                           capture_output=True,timeout=20,check=True)
        reports.append((p.stdout,p.stderr))
    if reports[0]!=reports[1]:
        raise RuntimeError("clean project mismatch")
    print("clean project matched, exit 0")

# A control character in a name is written \\u0001 in the report.
with TemporaryDirectory() as tmp:
    root = Path(tmp)
    project(root, 1)
    (root/"src/c\x01d.ts").write_text("export const a = 1;\n")
    env["HOME"] = tmp
    reports = [subprocess.run([b,"--reporter","json"],cwd=root,env=env,capture_output=True,timeout=20).stdout
               for b in binaries]
    if reports[0]!=reports[1] or b"c\\u0001d" not in reports[0]:
        raise RuntimeError("control character mismatch")
    print("control characters matched")

# Use the same source files and timestamps. Check cold and warm reads in
# both directions and compare the actual serialized cache.
with TemporaryDirectory() as tmp:
    root=Path(tmp)
    project(root,16)
    env["HOME"]=tmp
    report=None
    cache=None
    directory=root/"node_modules"/".cache"/"knip"
    for order in (binaries,binaries[::-1]):
        for binary in order:
            r=subprocess.run([binary,"--cache","--reporter","json"],cwd=root,
                             env=env,capture_output=True,timeout=30)
            files={f.name:f.read_bytes() for f in directory.glob("vknip-*")}
            if r.returncode!=1 or not files or not any(b'"imps"' in x for x in files.values()):
                raise RuntimeError(("missing cache data",binary,r.returncode,r.stderr[:160]))
            if report is None:
                report=(r.stdout,r.stderr)
                cache=files
            if report!=(r.stdout,r.stderr) or cache!=files:
                raise RuntimeError(("cache mismatch",binary))
        for f in directory.glob("vknip-*"):
            f.unlink()
    print("cold and cross-backend cache reads matched")
