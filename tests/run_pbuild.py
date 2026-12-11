#!/usr/bin/env python3
# Build's queue in parts (pbuild, compiler/c5_build.vu): every program's C built in parts
# (VU_PBUILD=all: however small the program) must be the C built in order (VU_PBUILD=0), byte for
# byte, and say the same on stderr (the first error, when there is one). Every targeted test, module
# program and example, and programs from pbuild_gen.py (big enough to be cut into parts by default
# too). SHARD=i/n runs every n-th program from the i-th. Prints FAIL lines and "N passed, M failed".
import concurrent.futures as cf, glob, os, subprocess, sys, tempfile
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
vuc = os.path.join(root, 'compiler', 'vuc')
files = sorted(glob.glob(here + '/targeted/*.vu')) + sorted(glob.glob(here + '/modules/*/main.vu')) \
    + sorted(glob.glob(root + '/examples/*.vu'))
gens = [('gen', s) for s in range(1, 5)]
# the big programs, at the default, optimized and --debug (golint --debug alone once used s.normalize)
bigs = [('big', root + '/' + f, m) for f in ['ts/vlint.vu', 'ts/vtsc.vu', 'compiler/vuc.vu', 'golint/main.vu'] for m in ['', '--debug']]
work = bigs + list(files) + gens
sh = (os.environ.get('SHARD') or '1/1').split('/')   # (the gate sets SHARD= for a suite it doesn't shard)
work = work[int(sh[0]) - 1::int(sh[1])]

def build(f, v, d, m=''):
    e = dict(os.environ); e['VU_PBUILD'] = v; e['CC'] = 'true'
    e.pop('VU_CACHE', None)
    c = os.path.join(d, v + '.c')
    r = subprocess.run([vuc, 'build'] + ([m] if m else []) + [f, '-o', os.path.join(d, 'x' + v), '--emit-c', c], env=e,
                       capture_output=True, timeout=600, cwd=os.path.dirname(f))
    out = open(c, 'rb').read() if os.path.exists(c) else b''
    # (CC=true makes no object files: a split build's moving them fails after the C is written)
    err = b'\n'.join(l for l in r.stderr.replace(d.encode(), b'D').split(b'\n') if b'error' in l or b'panic' in l)
    return err, out

def one(w):
    with tempfile.TemporaryDirectory() as d:
        if isinstance(w, tuple) and w[0] == 'big':
            f = w[1]
            a = build(f, '1', d, w[2]); b = build(f, '0', d, w[2])
            name = os.path.relpath(f, root) + ' ' + w[2]
            if a == b: return None
            return '%s: %s' % (name, 'stderr differs' if a[0] != b[0] else 'the C differs')
        if isinstance(w, tuple):
            f = os.path.join(d, 'gen.vu')
            src = subprocess.run([sys.executable, os.path.join(here, 'pbuild_gen.py'), str(w[1]), '450'], capture_output=True, text=True).stdout
            open(f, 'w').write(src)
            a = build(f, '1', d)    # the default: cut into parts as any big program is
            name = 'pbuild_gen.py %d 450' % w[1]
        else:
            f = w
            a = build(f, 'all', d)
            name = os.path.relpath(f, root)
        b = build(f, '0', d)
        if a == b: return None
        what = 'stderr differs: %r / %r' % (a[0][:200], b[0][:200]) if a[0] != b[0] else 'the C differs (%d / %d bytes)' % (len(a[1]), len(b[1]))
        return '%s: %s' % (name, what)

bad = []
with cf.ThreadPoolExecutor(os.cpu_count() or 2) as ex:
    for r in ex.map(one, work):
        if r: bad.append(r)
for b in bad: print('FAIL  pbuild ' + b)
print('%d passed, %d failed' % (len(work) - len(bad), len(bad)))
sys.exit(1 if bad else 0)
