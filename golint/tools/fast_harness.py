# fast_harness.py VG OUT SEED N MOD...: the fast path's mutation harness (go on PATH, offline settings
# such as GOPROXY=off GOFLAGS=-mod=mod in the environment). In a copy of each module, N seeded
# mutations of a buildable package's files; vgolint's verdict (VGOLINT_T's "T fast path"), and when it's
# "certain", the go command's (go list -e -export -test): a miss is certain with the go command failing.
import os, re, random, subprocess, sys, shutil, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fast_mut as mut
FH = os.path.dirname(os.path.abspath(__file__))
VG, OUT, SEED, N = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
mods = sys.argv[5:]
env = dict(os.environ)
for k in ['CI', 'VGOLINT_REQUIRE_ALL', 'VGOLINT_FAST']: env.pop(k, None)
env['XDG_CACHE_HOME'] = OUT + '.xdg'
env['VGOLINT_T'] = '1'
log = open(OUT, 'a')
def go_ok(cwd, d):
    r = subprocess.run(['go', 'list', '-e', '-export', '-test', '-f', '{{if or .Error .DepsErrors}}E {{.ImportPath}}{{end}}', d], cwd=cwd, env=env, capture_output=True, text=True, timeout=600)
    return r.returncode == 0 and 'E ' not in r.stdout, (r.stdout + r.stderr)[-2000:]
def vg(cwd, d):
    r = subprocess.run([VG, 'run', '-c', FH + '/fast_min.yml', d], cwd=cwd, env=env, capture_output=True, text=True, timeout=600)
    why = None
    for l in r.stderr.split('\n'):
        if l.startswith('T fast path: '): why = l[len('T fast path: '):].rsplit(' (', 1)[0]
        if l.startswith('panic') or ('index' in l and 'out of bounds' in l): why = 'PANIC ' + l
    if r.returncode not in (0, 1, 3, 5, 7): why = 'PANIC rc=%d' % r.returncode
    return r.returncode, why, r.stderr
rng = random.Random(SEED)
work = OUT + '.mods'
os.makedirs(work, exist_ok=True)
pk = {}
for m in mods:
    dst = os.path.join(work, os.path.basename(m))
    if not os.path.exists(dst):
        shutil.copytree(m, dst, symlinks=True)
        subprocess.run(['chmod', '-R', 'u+w', dst])
    gv = os.environ.get('HARNESS_GO')
    if gv:
        # (the module's go version set to HARNESS_GO: the language version's gates)
        gm = open(os.path.join(dst, 'go.mod')).read()
        gm = re.sub(r'(?m)^go \S+$', 'go ' + gv, gm)
        gm = re.sub(r'(?m)^toolchain .*$', '', gm)
        open(os.path.join(dst, 'go.mod'), 'w').write(gm)
    r = subprocess.run(['go', 'list', '-e', '-export', '-test', '-f', '{{.Dir}} {{if or .Error .DepsErrors}}E{{end}}', './...'], cwd=dst, env=env, capture_output=True, text=True)
    bad = set(); dirs = set()
    for l in r.stdout.split('\n'):
        if not l.strip(): continue
        d, _, e = l.partition(' ')
        if not d.startswith(dst): continue
        (bad if e.strip() else dirs).add(d)
    good = sorted(dirs - bad)
    pk[dst] = good
    print('module %s: %d buildable package folders' % (dst, len(good)), file=sys.stderr)
mlist = [m for m in pk if pk[m]]
stats = {}
warm = set()
def du(p):
    t = 0
    for root, _, fs in os.walk(p):
        for f in fs:
            try: t += os.lstat(os.path.join(root, f)).st_size
            except OSError: pass
    return t
for i in range(N):
    # (disk: stop below 4 GB free; vgolint's cache folder emptied past 300 MB)
    if i % 25 == 0:
        st = os.statvfs(OUT + '.mods')
        if st.f_bavail * st.f_frsize < 4 << 30:
            print('stopped: under 4 GB free', file=sys.stderr); break
        if du(env['XDG_CACHE_HOME']) > 300 << 20:
            shutil.rmtree(env['XDG_CACHE_HOME'], ignore_errors=True)
            warm = set()
    m = rng.choice(mlist)
    d = rng.choice(pk[m])
    rel = './' + os.path.relpath(d, m) if d != m else '.'
    gofiles = sorted(f for f in os.listdir(d) if f.endswith('.go'))
    if not gofiles: continue
    f = os.path.join(d, rng.choice(gofiles))
    orig = open(f).read()
    if d not in warm:
        warm.add(d)
        vg(m, rel)
    # (the snapshot: a build of the package as it is, the run before)
    s = rng.randrange(1 << 30)
    out, op = None, None
    r2 = random.Random(s)
    for _ in range(20):
        out, op = mut.mutate(orig, r2)
        if out is not None and out != orig: break
    else: continue
    open(f, 'w').write(out)
    try:
        rc, why, err = vg(m, rel)
        rec = dict(i=i, mod=os.path.basename(m), dir=rel, file=os.path.relpath(f, m), seed=s, op=op, rc=rc, why=why)
        if why is not None and why.startswith('PANIC'):
            rec['kind'] = 'panic'
        elif why == 'certain':
            ok, txt = go_ok(m, rel)
            rec['kind'] = 'certain-ok' if ok else 'MISS'
            if not ok: rec['go'] = txt; rec['src'] = out
        elif why is None: rec['kind'] = 'noverdict'; rec['err'] = err[-1500:]
        else: rec['kind'] = 'unsure'
        stats[rec['kind']] = stats.get(rec['kind'], 0) + 1
        log.write(json.dumps(rec) + '\n'); log.flush()
    finally:
        open(f, 'w').write(orig)
print(json.dumps(stats), file=sys.stderr)
shutil.rmtree(work, ignore_errors=True)
shutil.rmtree(env['XDG_CACHE_HOME'], ignore_errors=True)
