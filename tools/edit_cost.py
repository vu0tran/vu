#!/usr/bin/env python3
"""How much of a program is compiled again after a small edit, without compiling anything.

    tools/edit_cost.py VUC FOLDER EDITS.json [--debug] [--keep DIR] PROGRAM.vu

A split build (vu build) is run with a C compiler that compiles nothing: it notes the parts it is given
and makes empty objects. First from nothing, then once after each edit, each from the cache of the first.
EDITS.json: [[NAME, FILE, TEXT IN IT, WHAT REPLACES IT], ...], FILE relative to FOLDER, which is put
back after each edit (it must not be edited meanwhile).
--keep DIR: the shared header after each run, to compare: DIR/NAME.h
"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

FAKE = r'''#!/usr/bin/env python3
import os, sys
a = sys.argv[1:]
scan = any('glue_scan' in x for x in a)
if scan or '-E' in a or not ('-o' in a or '-c' in a): os.execv('/usr/bin/cc', ['cc'] + a)
log = open(os.environ['EDIT_COST_LOG'], 'a')
src = [x for x in a if x.endswith('.c')]
lines = lambda x: open(x, errors='replace').read().count('\n')
if '-MF' in a: open(a[a.index('-MF') + 1], 'w').write('x: ' + ' '.join(src) + '\n')
if 'c-header' in a:
    h = next(x for x in a if x.endswith('.h')); log.write('header %d\n' % lines(h))
    if os.environ.get('EDIT_COST_KEEP'): open(os.environ['EDIT_COST_KEEP'], 'w').write(open(h).read())
elif '-c' in a:
    for x in src: log.write('part %d\n' % lines(x))
if '-o' in a:
    o = a[a.index('-o') + 1]; open(o, 'w').write('x'); os.chmod(o, 0o755)
else:
    for x in src: open(os.path.basename(x)[:-2] + '.o', 'w').write('x')
'''


def main():
    a = sys.argv[1:]
    debug = '--debug' in a
    if debug: a.remove('--debug')
    def option(name, n):
        if name not in a: return None
        i = a.index(name); got = a[i + 1:i + 1 + n]; del a[i:i + 1 + n]; return got
    keep = option('--keep', 1)
    vuc, folder, edits, program = a
    os.chdir(folder)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        cc = tmp / 'cc'; cc.write_text(FAKE); cc.chmod(0o755)
        first, cache, log = tmp / 'first', tmp / 'cache', tmp / 'log'
        cache.mkdir()

        def build(name):
            log.write_text('')
            env = {**os.environ, 'XDG_CACHE_HOME': str(cache), 'EDIT_COST_LOG': str(log), 'CC': str(cc)}
            if keep: Path(keep[0]).mkdir(parents=True, exist_ok=True); env['EDIT_COST_KEEP'] = f'{os.path.abspath(keep[0])}/{name}.h'
            more = ['--debug'] if debug else []
            r = subprocess.run([vuc, 'build', program, *more, '-o', str(tmp / 'out')], env=env, capture_output=True, text=True)
            if r.returncode: print(f'{name}: the build failed: {r.stderr.strip()[:500]}', flush=True); return
            got = [l.split() for l in log.read_text().splitlines()]
            parts = [int(n) for k, n in got if k == 'part']
            print(f"{name}: {len(parts)} parts, {sum(parts)} lines{', header' if any(k == 'header' for k, _ in got) else ''}", flush=True)

        build('from nothing')
        cache.rename(first)
        for name, file, old, new in [['no edit', '', '', '']] + json.load(open(edits)):
            subprocess.run(['cp', '-Rp', str(first), str(cache)], check=True)
            if file:
                was = Path(file).read_bytes()
                assert was.count(old.encode()) >= 1, f'{file} has no {old!r}'
                try: Path(file).write_bytes(was.replace(old.encode(), new.encode(), 1)); build(name)
                finally: Path(file).write_bytes(was)
            else: build(name)
            shutil.rmtree(cache)


main()
