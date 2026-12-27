#!/usr/bin/env python3
"""Measures scans kept between calls (compiler/c4e_keep.vu): run.py [--quick] [-o out.json]

Each program is built twice by the same compiler, with VU_KEEP=off (every scan runs in full) and as
usual, and must print the same. Where there is one, a hand-written incremental program is measured too.
Times are the median of the runs' figures; p95 and p99 are of one run's rounds after the first ten."""
import json, os, re, resource, statistics, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
VU = os.environ.get('VU', str(HERE.parents[1] / 'vu'))
QUICK = '--quick' in sys.argv


def build(src, out, keep):
    t = time.time()
    subprocess.run([VU, 'build', str(HERE / src), '-o', str(out)], check=True, capture_output=True, env={**os.environ, 'VU_KEEP': '' if keep else 'off'})
    return time.time() - t, os.path.getsize(out)


def run(cmd):
    t = time.perf_counter()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    out, err = p.communicate()
    wall = time.perf_counter() - t
    if p.returncode: sys.exit(f'{cmd}: {err[-300:]}')
    return out.strip(), err, wall


def peak(cmd):
    code = 'import resource,subprocess,sys; subprocess.run(sys.argv[1:],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); print(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)'
    return int(subprocess.run([sys.executable, '-c', code, *cmd], capture_output=True, text=True).stdout)


def rounds(err):
    rows = [tuple(map(int, l.split())) for l in err.split('\n') if l.strip()]
    later = sorted(a for a, _ in rows[10:]); upd = sorted(b for _, b in rows[10:])
    q = lambda xs, p: xs[min(len(xs) - 1, int(len(xs) * p))]
    return dict(first=rows[0][0], p50=q(later, .5), p95=q(later, .95), p99=q(later, .99), mean=statistics.mean(later), update=q(upd, .5))


def main():
    res = {'scan': [], 'apps': []}
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        off, on = build('scan.vu', d / 'off', False), build('scan.vu', d / 'on', True)
        print(f'scan.vu: build {off[0]:.1f} s, {on[0]:.1f} s; binary {off[1]}, {on[1]} bytes')
        cases = []
        sizes = [1000, 10000, 100000, 1000000] + ([] if QUICK else [4000000])
        for w in ['sum', 'filter', 'count', 'best', 'some', 'first']:
            for n in sizes: cases.append((w, n, 1, 'random'))
        n = 1000000
        for share in [.0001, .001, .01, .1, .5, 1]:
            for w in ['sum', 'some']: cases.append((w, n, max(1, int(n * share)), 'random'))
        for pat in ['cluster', 'same', 'append']: cases += [('sum', n, 1000, pat), ('some', n, 1000, pat)]
        print(f'{"what":7}{"n":>9}{"changed":>9} {"pattern":8}{"off p50":>11}{"kept p50":>11}{"faster":>8}{"p95":>10}{"p99":>10}{"first":>7}{"update":>8}{"memory":>8}')
        for w, n, c, pat in cases:
            r = 60 if n >= 1000000 else 200
            if n * 40 > 30000000 and c > 100000: r = 40
            got = {}
            for name in ('off', 'on'):
                runs = []
                for _ in range(3):
                    out, err, wall = run([str(d / name), w, str(n), str(c), pat, str(r)])
                    runs.append((out, rounds(err), wall))
                assert len({x[0] for x in runs}) == 1
                got[name] = dict(out=runs[0][0], wall=statistics.median(x[2] for x in runs), rss=peak([str(d / name), w, str(n), str(c), pat, str(r)]),
                                 **{k: statistics.median(x[1][k] for x in runs) for k in runs[0][1]})
            a, b = got['off'], got['on']
            if a['out'] != b['out']: sys.exit(f'DIFFERENT ANSWERS: {w} {n} {c} {pat}')
            res['scan'].append(dict(what=w, n=n, changed=c, pattern=pat, off=a, on=b))
            print(f'{w:7}{n:9}{c:9} {pat:8}{a["p50"]/1000:9.1f}us{b["p50"]/1000:9.1f}us{a["p50"]/max(1, b["p50"]):7.1f}x{b["p95"]/1000:8.1f}us{b["p99"]/1000:8.1f}us{b["first"]/a["first"]:6.2f}x{b["update"]/max(1, a["update"]):7.2f}x{b["rss"]/a["rss"]:7.3f}x', flush=True)
        for app, args in [('sheet.vu', (1000, 20000)), ('sheet.vu', (100000, 500)), ('sheet.vu', (1000000, 200)), ('world.vu', (1000, 20000)), ('world.vu', (100000, 1000)), ('world.vu', (1000000, 200))]:
            a0, a1 = d / (app + '0'), d / (app + '1')
            if not a0.exists(): build(app, a0, False); build(app, a1, True)
            t = {}
            for p in (a0, a1):
                rs = [run([str(p), *map(str, args)]) for _ in range(3)]
                t[p] = (rs[0][0], min(x[2] for x in rs), peak([str(p), *map(str, args)]))
            if t[a0][0] != t[a1][0]: sys.exit(f'DIFFERENT ANSWERS: {app} {args}')
            res['apps'].append(dict(app=app, args=args, off=t[a0][1], on=t[a1][1]))
            print(f'{app} {args}: whole program {t[a0][1]*1000:.0f} ms -> {t[a1][1]*1000:.0f} ms, {t[a0][1]/t[a1][1]:.1f}x; memory {t[a1][2]/t[a0][2]:.3f}x', flush=True)
    if '-o' in sys.argv: Path(sys.argv[sys.argv.index('-o') + 1]).write_text(json.dumps(res, indent=1))


main()
