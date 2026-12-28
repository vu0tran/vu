"""Compare builds on one project with interleaved runs: python3 paired.py PROJECT REFERENCE BUILD...

Runs alternate, and each build's ratio is the median of (reference time / its time) over neighbouring
runs, so slow spells of a shared machine cancel. Also prints CPU time, which bench.py doesn't."""
import os, statistics as S, subprocess, sys, time
project, bins, n = sys.argv[1], sys.argv[2:], 60
env = dict(PATH="/usr/bin:/bin", LANG="C", LC_ALL="C", HOME="/tmp", VKNIP_COMPAT="6.44", VU_REQUIRE_UPSTREAM="0")
# (a build that stops early would look fast)
said = [subprocess.run([os.path.abspath(b), "--reporter", "json"], cwd=project, env=env, capture_output=True) for b in bins]
for b, r in zip(bins, said):
    if (r.returncode, r.stdout) != (said[0].returncode, said[0].stdout):
        sys.exit(f"{os.path.basename(b)}: another report than {os.path.basename(bins[0])}'s: exit {r.returncode} {r.stderr[-200:]!r}")
runs = {b: [] for b in bins}
for i in range(n):
    for b in bins if i % 2 else bins[::-1]:
        t = time.perf_counter()
        p = subprocess.Popen([os.path.abspath(b), "--reporter", "json"], cwd=project, env=env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _, _, u = os.wait4(p.pid, 0)
        p.returncode = 0
        runs[b].append(((time.perf_counter() - t) * 1000, u.ru_utime * 1000, u.ru_stime * 1000))
for b in bins:
    wall = [r[0] for r in runs[b]]
    ratio = S.median(a[0] / c[0] for a, c in zip(runs[bins[0]], runs[b]))
    print(f"{os.path.basename(b):12s} wall median {S.median(wall):.1f} ms, mean {S.mean(wall):.1f} +- {S.stdev(wall) / n ** .5:.1f}; "
          f"user {S.mean(r[1] for r in runs[b]):.1f}, system {S.mean(r[2] for r in runs[b]):.1f}; paired {100 * ratio:.1f}%")
