# fast_harness.py VG OUT SEED N MOD...: the fast path's mutation harness (go on PATH, offline settings
# such as GOPROXY=off GOFLAGS=-mod=mod in the environment). In a copy of each module, N seeded
# mutations of a buildable package's files; vgolint's verdict (VGOLINT_T's "T fast path"), and when it's
# "certain", the go command's (go list -e -export -test): a miss is certain with the go command failing.
# A third of the trials (HARNESS_PRIMED sets the share) are primed: declarations the run before
# already had (in a _test.go file of the package: names the plain package doesn't have; or a local
# type whose underlying struct is another package's, with unexported fields), then a body changed to
# use them.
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
# (each module's struct types with fields, by package folder: [(name, [field...])])
modpath = {}
structs = {}
STRUCT = re.compile(r'(?m)^type ([A-Za-z_]\w*) struct \{\n((?:\t[^\n]*\n)*?)\}')
for m in pk:
    gm = open(os.path.join(m, 'go.mod')).read()
    mm = re.search(r'(?m)^module (\S+)', gm)
    modpath[m] = mm.group(1) if mm else ''
    for d in pk[m]:
        for fn in os.listdir(d):
            if not fn.endswith('.go') or fn.endswith('_test.go'): continue
            try: src = open(os.path.join(d, fn)).read()
            except OSError: continue
            for sm in STRUCT.finditer(src):
                fl = []
                for fl_line in sm.group(2).split('\n'):
                    fm = re.match(r'\t([A-Za-z_]\w*) [^,]', fl_line)
                    if fm: fl.append(fm.group(1))
                if fl: structs.setdefault(d, []).append((sm.group(1), fl))
def pkg_clause(src):
    mm = re.search(r'(?m)^package (\w+)', src)
    return mm.group(1) if mm else ''
def prime(m, d, f, rng):
    # a declaration the snapshot has, and uses of it for a body: ([(path, new text)], [statement...])
    src = open(f).read()
    lines = src.split('\n')
    if f.endswith('_test.go') or not mut.funcs(lines): return None
    if rng.random() < 0.5:
        tests = [os.path.join(d, x) for x in sorted(os.listdir(d)) if x.endswith('_test.go')]
        tests = [t for t in tests if pkg_clause(open(t).read()) == pkg_clause(src)]
        if not tests: return None
        t = rng.choice(tests)
        decl = '\nfunc vglTH() int { return 1 }\n\ntype vglTT struct{ x int }\n\nvar vglTV = 1\n\nconst vglTC = 2\n'
        uses = ['_ = vglTH()', 'var _ vglTT', '_ = vglTV', '_ = vglTC', '_ = vglTT{x: 1}', 'vglTV++']
        if rng.random() < 0.3:
            own = [sm.group(1) for sm in STRUCT.finditer(src)]
            recv = rng.choice(own) if own and rng.random() < 0.5 else 'vglTT'
            decl += '\nfunc (%s) vglTM() {}\n' % recv
            uses += ['%s{}.vglTM()' % recv, 'var _ interface{ vglTM() } = %s{}' % recv, '_ = %s.vglTM' % recv]
        return [(t, open(t).read() + decl)], uses
    imps = [x for x in re.findall(r'"([^"]+)"', src[:src.find('\nfunc ')] if '\nfunc ' in src else '') if modpath[m] and (x == modpath[m] or x.startswith(modpath[m] + '/'))]
    cands = []
    for ip in imps:
        od = os.path.join(m, ip[len(modpath[m]) + 1:]) if ip != modpath[m] else m
        name = None
        for fn in sorted(os.listdir(od)) if os.path.isdir(od) else []:
            if fn.endswith('.go') and not fn.endswith('_test.go'):
                name = pkg_clause(open(os.path.join(od, fn)).read()); break
        alias = re.search(r'(?m)^\s*(?:import\s+)?(\w+)\s+"%s"' % re.escape(ip), src)
        q = alias.group(1) if alias else name
        if not q or q == '_' or q == '.': continue
        for (tn, fl) in structs.get(od, []):
            if tn[0].isupper(): cands.append((q, tn, fl))
    if not cands: return None
    q, tn, fl = rng.choice(cands)
    decl = '\ntype vglMS %s.%s\n' % (q, tn)
    f0 = rng.choice(fl)
    uses = ['_ = vglMS{}', '{ var z vglMS; _ = vglMS{%s: z.%s} }' % (f0, f0), '{ var z vglMS; _ = z.%s }' % f0,
            '{ var z vglMS; _ = vglMS{%s} }' % ', '.join('z.' + x for x in fl), '{ var z vglMS; _ = []vglMS{{%s: z.%s}} }' % (f0, f0),
            '{ var z vglMS; _ = map[int]vglMS{1: {%s}} }' % ', '.join('z.' + x for x in fl), '_ = []vglMS{{}}',
            '{ var z vglMS; z.%s = z.%s }' % (f0, f0), '_ = %s.%s(vglMS{})' % (q, tn)]
    return [(f, src + decl)], uses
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
    s = rng.randrange(1 << 30)
    r2 = random.Random(s)
    saved = {}
    pr = prime(m, d, f, r2) if rng.random() < float(os.environ.get('HARNESS_PRIMED', '0.33')) else None
    if pr:
        # (the snapshot has the declarations: a run with them, then the body changed to use them)
        for (path, txt) in pr[0]:
            saved[path] = open(path).read()
            open(path, 'w').write(txt)
        warm.discard(d)
    orig = open(f).read()
    if f not in saved: saved[f] = orig
    if d not in warm:
        warm.add(d)
        vg(m, rel)
    # (the snapshot: a build of the package as it is, the run before)
    out, op = None, None
    if pr:
        lines = orig.split('\n')
        a, b = r2.choice(mut.funcs(lines))
        lines.insert(a + 1 if r2.random() < 0.8 else r2.randrange(a + 1, b + 1), '\t' + r2.choice(pr[1]))
        out, op = '\n'.join(lines), 'primed-' + ('test' if pr[0][0][0] != f else 'foreign')
        if r2.random() < 0.3:
            o2, op2 = mut.mutate(out, r2)
            if o2 is not None: out, op = o2, op + '+' + op2
    else:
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
        for path in saved: open(path, 'w').write(saved[path])
        if pr: warm.discard(d)
print(json.dumps(stats), file=sys.stderr)
shutil.rmtree(work, ignore_errors=True)
shutil.rmtree(env['XDG_CACHE_HOME'], ignore_errors=True)
