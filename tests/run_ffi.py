"""Calling C: each tests/ffi/<case>/ is a program whose extern blocks name glue files in tests/ffi/glue/.
main.vu's header says what must happen (reject MSG / output TEXT / panic MSG), as in the module tests;
programs are built with AddressSanitizer/LeakSanitizer/UBSan, so a handle freed twice or never is a
failure. Then generated checks: a program built from another directory, and a release build."""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
VU = os.environ.get('VU', f'{HERE}/../vu').split()
work = tempfile.mkdtemp()
passed = failed = 0


def check(name, ok, detail=''):
    global passed, failed
    if ok:
        passed += 1
        print(f'ok    {name}')
    else:
        failed += 1
        print(f'FAIL  {name}\n      {detail[:600]}')


def run(args, cwd=None, env=None, timeout=300):
    e = dict(os.environ)
    e.update(env or {})
    r = subprocess.run(args, cwd=cwd, capture_output=True, env=e, timeout=timeout)
    return r.returncode, r.stdout.decode('utf-8', 'replace'), r.stderr.decode('utf-8', 'replace')


def release_cases(cases, xenv={}):
    """Those whose glue decides the x28 mode or carving, as release builds (see below)."""
    if os.environ.get('SUITE_QUICK'):   # (a pull request: the sanitizer builds only; tests/quick.py)
        return
    for case in cases:
        if not ('_x28_' in case or '_carve' in case):
            continue
        d = os.path.join(D, case)
        head = open(os.path.join(d, 'main.vu')).read().split('\n')
        kind, _, want = head[1].removeprefix('# expect: ').partition(' ')
        if kind != 'output':
            continue
        exe = os.path.join(work, case + '_release')
        rc, out, err = run(VU + ['build', '--release', 'main.vu', '-o', exe], cwd=d)
        if rc == 0:
            rc, out, err = run([exe], cwd=d, env=xenv if case.startswith('52_') else None)
        check(f'{case}: the same in a release build', rc == 0 and out.rstrip('\n') == want, f'exit {rc}, output [{out.rstrip()}], {err[:300]}')


D = os.path.join(HERE, 'ffi')
# SHARD=I/N (CI's gate): every Nth case from the Ith; the checks after the cases are shard 1's, and so
# is 52, which they set up
si, sn = (int(x) for x in (os.environ.get('SHARD') or '1/1').split('/'))
mine = [c for i, c in enumerate(sorted(os.listdir(D))) if (i % sn == si - 1 and not c.startswith('52_')) or (si == 1 and c.startswith('52_'))]
for case in mine:
    if case in ('glue', 'elf'):
        continue
    # libvips (vips/, the vuvips package) is tested only where it's installed
    if 'vips' in case and subprocess.run(['pkg-config', '--exists', 'vips']).returncode != 0:
        print(f'skip  {case}: no libvips (pkg-config vips)')
        continue
    d = os.path.join(D, case)
    head = open(os.path.join(d, 'main.vu')).read().split('\n')
    attack = head[0].removeprefix('# attack: ')
    kind, _, want = head[1].removeprefix('# expect: ').partition(' ')
    exe = os.path.join(work, case)
    rc, out, err = run(VU + ['build', '--san', 'main.vu', '-o', exe], cwd=d)
    name = f'{case}: {attack}'
    if kind == 'reject':
        check(name, rc == 1 and want in err, f'exit {rc}: {err}')
        continue
    if rc != 0:
        check(name, False, f'failed to compile: {err}')
        continue
    rc, out, err = run([exe], cwd=d, env={'ASAN_OPTIONS': 'detect_leaks=1'})
    if kind == 'panic':
        check(name, rc == 101 and want in err and 'ERROR' not in err, f'exit {rc}: {err}')
    else:
        got = out.rstrip('\n')
        check(name, rc == 0 and got == want and 'ERROR' not in err and 'runtime error' not in err,
              f'exit {rc}, output [{got}], {err[:300]}')

if si != 1:
    release_cases(mine)
    print(f'{passed} passed, {failed} failed')
    sys.exit(1 if failed else 0)

# The par-loop check is left out (VU_FFI_OFF) of a function no par loop can reach, and kept where one can.
def ffi_marks(case):
    cf = os.path.join(work, case + '.c')
    rc, _, err = run(VU + ['build', '--emit-c', cf, 'main.vu', '-o', os.path.join(work, case + '_c')], cwd=os.path.join(D, case))
    marks = {}
    if rc == 0:
        fn = None
        for ln in open(cf).read().split('\n'):
            if ln.lstrip().startswith('VU_ENTER("'): fn = ln.split('"')[1]
            elif fn and ln.strip() in ('VU_FFI_ENTRY;', 'VU_FFI_OFF;'): marks[fn] = ln.strip()
    return marks


m43 = ffi_marks('43_par_unreachable_off')
m40 = ffi_marks('40_par_made_elsewhere')
check('a function that calls C and that no par loop reaches has no check; one a par loop can reach keeps it',
      m43.get('fill') == 'VU_FFI_OFF;' and m40.get('closure') == 'VU_FFI_ENTRY;', f'{m43} {m40}')
# From another directory: the C file is found next to the Vu file that names it.
exe = os.path.join(work, 'from_elsewhere')
rc, out, err = run(VU + ['build', 'ffi/01_sqlite/main.vu', '-o', exe], cwd=HERE)
rc2, out2, err2 = run([exe]) if rc == 0 else (rc, '', err)
check('built from another directory', rc2 == 0 and out2.startswith('1 ada|'), err2)
# Optimized, without sanitizers.
exe = os.path.join(work, 'release')
rc, out, err = run(VU + ['build', '--release', 'main.vu', '-o', exe], cwd=os.path.join(D, '03_handles_drop'))
rc2, out2, err2 = run([exe]) if rc == 0 else (rc, '', err)
check('release build', rc2 == 0 and out2.strip() == 'live 5 -> 0', out2 + err2)
# Glue that calls free and realloc only as calls, and links no library, keeps the runtime's carved
# buffers (release builds: the sanitizer builds above malloc each one); glue that names free any other
# way doesn't, and still builds.
def release_c(case, want):
    cf = os.path.join(work, case + '_rel.c')
    exe = os.path.join(work, case + '_rel')
    rc, out, err = run(VU + ['build', '--release', '--emit-c', cf, 'main.vu', '-o', exe], cwd=os.path.join(D, case),
                       env={'VU_GLUE_WHY': '2'})
    rc2, out2, err2 = run([exe]) if rc == 0 else (rc, '', err)
    carved = rc == 0 and '#define VU_NO_CARVE 1' not in open(cf).read()
    # (the glue scan's reasons first, so a failing check says why a mode was turned off)
    why = ' / '.join(l.strip() for l in err.splitlines() if 'glue' in l or 'carve' in l or 'x28' in l)
    return rc2 == 0 and out2.strip() == want, carved, (why + ' | ' if why else '') + out2 + err2


ok48, carved48, d48 = release_c('48_glue_carves', '3000 kept, 13890 bytes back, 27780 doubled, 1500 lists 6000 ints, cleared 3000')
ok49, carved49, d49 = release_c('49_glue_free_member', '500 rounds, 300 words')
ok01, carved01, d01 = release_c('01_sqlite', '1 ada|2 grace|error: no such table: nope|true')
check('glue that only calls free and realloc keeps carved buffers; a member or pointer named free, or a linked library, turns them off',
      ok48 and carved48 and ok49 and not carved49 and ok01 and not carved01, f'{ok48} {carved48} {ok49} {carved49} {carved01} {d48[:1500]} {d49[:300]}')
# (glue that includes the allocator's header, frees right after an #endif, and includes an optional
# header that isn't there keeps them too: the runtime includes the header before its macros, VU_MALLOC_H)
ok56, carved56, d56 = release_c('56_glue_carve_kept', '2000 words 17780 bytes 999000 sum')
mh56 = '#define VU_MALLOC_H 1' in open(os.path.join(work, '56_glue_carve_kept_rel.c')).read()
# (61 hands its buffer to malloc_zone_free on macOS; elsewhere, with no zones, it frees its own buffer
# with free, which keeps carving)
ok61, carved61, d61 = release_c('61_glue_zone_free', '1000 copies 6890 bytes')
check('glue with the allocator\'s header, a free after #endif and an optional include keeps carved buffers; a zone function handed a buffer turns them off',
      ok56 and carved56 and mh56 and ok61 and carved61 == (os.uname().sysname != 'Darwin'), f'{ok56} {carved56} {mh56} {ok61} {carved61} {d56[:2500]} {d61[:300]}')
# Glue that decides the x28 mode or carving (the glue scan in c5_build.vu, glue_choose) runs as a
# release build too: its wrong mode crashes there, where the sanitizer builds above malloc each buffer.
# ffi 52's code compiled apart that calls back with its own value in x28: a bsearch put in its release
# build's place by the dynamic linker (macOS arm64)
import platform
xenv = {}
if platform.system() == 'Darwin' and platform.machine() == 'arm64':
    vxf = os.path.join(work, 'libvxforeign.dylib')
    rc, _, err = run(['cc', '-O1', '-dynamiclib', os.path.join(D, 'glue', 'vxforeign.c'), '-o', vxf])
    check('the stand-in for code compiled apart builds', rc == 0, err)
    xenv = {'DYLD_INSERT_LIBRARIES': vxf}
release_cases(mine, xenv)
# The build cache (VU_CACHE) keeps programs that call C too, keyed by their C files as well: the
# same build again is a copy, and an edit to the glue is built again.
import shutil
cache = os.path.join(work, 'cache')
cdir = os.path.join(work, 'cached')
shutil.copytree(os.path.join(D, '03_handles_drop'), os.path.join(cdir, 'prog'))
shutil.copytree(os.path.join(D, 'glue'), os.path.join(cdir, 'glue'))
env = {'VU_CACHE': cache}
exe = os.path.join(work, 'cached_exe')
rc1, _, e1 = run(VU + ['build', 'main.vu', '-o', exe], cwd=os.path.join(cdir, 'prog'), env=env)
n1 = len(os.listdir(cache)) if os.path.isdir(cache) else 0
rc2, _, e2 = run(VU + ['build', 'main.vu', '-o', exe], cwd=os.path.join(cdir, 'prog'), env=env)
n2 = len(os.listdir(cache)) if os.path.isdir(cache) else 0
glue = os.path.join(cdir, 'glue', 't.c')
gtxt = open(glue).read()
open(glue, 'w').write(gtxt.replace('static int64_t box_live(void) { return live; }', 'static int64_t box_live(void) { return live + 100; }'))
rc3, _, e3 = run(VU + ['build', 'main.vu', '-o', exe], cwd=os.path.join(cdir, 'prog'), env=env)
n3 = len(os.listdir(cache)) if os.path.isdir(cache) else 0
rc4, out4, _ = run([exe]) if rc3 == 0 else (rc3, '', e3)
check('the build cache keeps a program that calls C, and an edit to its C file builds again',
      rc1 == 0 and rc2 == 0 and n1 == 1 and n2 == 1 and n3 == 2 and rc4 == 0 and out4.strip() == 'live 105 -> 100',
      f'{rc1} {rc2} {rc3} entries {n1} {n2} {n3}, output {out4!r} {e1[:200]} {e3[:200]}')
# vu check never runs the C compiler, so a broken C file is only found by build.
rc, out, err = run(VU + ['check', 'main.vu'], cwd=os.path.join(D, '17_bad_signature'))
check('check passes a program whose C file is broken (only build compiles C)', rc == 0, err)
# A glue header in a split build: every part includes it and inlines its functions, and the parts
# kept between builds are keyed by its text, so an edit to the header builds them again.
hdir = os.path.join(work, 'hdr')
shutil.copytree(os.path.join(D, '36_glue_header'), os.path.join(hdir, 'prog'))
shutil.copytree(os.path.join(D, 'glue'), os.path.join(hdir, 'glue'))
henv = {'VU_SPLIT': 'always', 'VU_SPLIT_LINES': '20', 'XDG_CACHE_HOME': os.path.join(work, 'hxdg'), 'VU_CACHE': ''}
exe = os.path.join(work, 'hdr_exe')
rc1, _, e1 = run(VU + ['build', '--release', 'main.vu', '-o', exe], cwd=os.path.join(hdir, 'prog'), env=henv)
r1 = run([exe]) if rc1 == 0 else (rc1, '', e1)
hfile = os.path.join(hdir, 'glue', 'cols.h')
htxt = open(hfile).read()
open(hfile, 'w').write(htxt.replace('#define COL_SCALE 1', '#define COL_SCALE 2'))
rc2, _, e2 = run(VU + ['build', '--release', 'main.vu', '-o', exe], cwd=os.path.join(hdir, 'prog'), env=henv)
r2 = run([exe]) if rc2 == 0 else (rc2, '', e2)
parts = os.path.join(work, 'hxdg', 'vu', 'parts')
nparts = sum(len(fs) for _, _, fs in os.walk(parts)) if os.path.isdir(parts) else 0
check('a glue header in a split build: inlined in every part, and an edit to it builds the parts again',
      r1[0] == 0 and r1[1].strip() == '10 45 285 9 3' and r2[0] == 0 and r2[1].strip() == '10 90 1140 18 3' and nparts > 4,
      f'{r1} {r2} parts {nparts}')
# Glue that frees a buffer only in a split build's parts (VU_PART0, VU_PART): the scan reads it as each
# part's compile does, so a split build turns carving off too.
sdir = os.path.join(work, 'splitfree')
shutil.copytree(os.path.join(D, '86_carve_split_part'), os.path.join(sdir, 'prog'))
shutil.copytree(os.path.join(D, 'glue'), os.path.join(sdir, 'glue'))
senv = {'VU_SPLIT': 'always', 'VU_SPLIT_LINES': '20', 'XDG_CACHE_HOME': os.path.join(work, 'sxdg'), 'VU_CACHE': ''}
exe = os.path.join(work, 'splitfree_exe')
rc1, _, e1 = run(VU + ['build', '--release', 'main.vu', '-o', exe], cwd=os.path.join(sdir, 'prog'), env=senv)
r1 = run([exe]) if rc1 == 0 else (rc1, '', e1)
check('glue that frees a buffer only in a split build\'s parts: carving is off in the split build', r1[0] == 0 and r1[1].strip() == '36 36', f'{r1}')
# A glue header that hands qsort, only in a split build's other parts, a string-making function part 0
# defines: that part's scan sees only an undefined name taken as a value, and part 0's scan that the
# function isn't pure, so the split build doesn't keep x28.
vdir = os.path.join(work, 'splitval')
shutil.copytree(os.path.join(D, '102_x28_split_value'), os.path.join(vdir, 'prog'))
shutil.copytree(os.path.join(D, 'glue'), os.path.join(vdir, 'glue'))
venv = {'VU_SPLIT': 'always', 'VU_SPLIT_LINES': '20', 'XDG_CACHE_HOME': os.path.join(work, 'vxdg'), 'VU_CACHE': ''}
exe = os.path.join(work, 'splitval_exe')
rc1, _, e1 = run(VU + ['build', 'main.vu', '-o', exe], cwd=os.path.join(vdir, 'prog'), env=venv)
r1 = run([exe]) if rc1 == 0 else (rc1, '', e1)
want = '0 bcefhiknooqrtuwx 8' if os.uname().sysname == 'Darwin' and os.uname().machine == 'arm64' else '1 bcefhiknooqrtuwx 8'
check('a split build whose other parts hand qsort part 0\'s string-making function: no x28 there', r1[0] == 0 and r1[1].strip() == want, f'{r1}')
# Nothing about the glue is cached between builds: a header that appears later where __has_include
# looks (in a folder next to the glue, or on CPATH) is seen by the next build.
ldir = os.path.join(work, 'later')
os.makedirs(os.path.join(ldir, 'sub'))
os.makedirs(os.path.join(ldir, 'cp1'))
os.makedirs(os.path.join(ldir, 'cp2'))
open(os.path.join(ldir, 'sub', 'keep.txt'), 'w').write('a folder that is there from the start\n')
open(os.path.join(ldir, 'main.vu'), 'w').write('extern "later.c":\n  fn lt_take(ffi: Ffi) -> Int\n\nfn main(ffi: Ffi):\n  print("{lt_take(ffi)}")\n')
open(os.path.join(ldir, 'later.c'), 'w').write("""#include <stdint.h>
#include <stdlib.h>
#if __has_include("sub/conf.h")
#include "sub/conf.h"
#endif
#if __has_include(<ltconf.h>)
#include <ltconf.h>
#endif
#ifndef LT_RELEASE
#define LT_RELEASE(s) drop_Str(&(s))
#endif
static int64_t lt_take(void) {
    vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789", 36);
    int64_t n = s.len;
    LT_RELEASE(s);
    return n;
}
""")
lenv = {'XDG_CACHE_HOME': os.path.join(work, 'lxdg'), 'VU_CACHE': '', 'CPATH': os.path.join(ldir, 'cp1')}
exe = os.path.join(work, 'later_exe')
def later_run(env):
    rc, _, e = run(VU + ['build', '--release', 'main.vu', '-o', exe], cwd=ldir, env=env)
    return run([exe]) if rc == 0 else (rc, '', e)
l1 = later_run(lenv)
conf = '#include <stdlib.h>\nstatic void (*lt_rel)(void *) = free;\n#define LT_RELEASE(s) lt_rel((s).data)\n'
open(os.path.join(ldir, 'sub', 'conf.h'), 'w').write(conf)
l2 = later_run(lenv)
os.remove(os.path.join(ldir, 'sub', 'conf.h'))
l3 = later_run(lenv)
open(os.path.join(ldir, 'cp2', 'ltconf.h'), 'w').write(conf)
l4 = later_run(dict(lenv, CPATH=os.path.join(ldir, 'cp2')))
check('a header that appears later in a folder next to the glue, or on CPATH, is read by the next build (carving off)',
      all(r[0] == 0 and r[1].strip() == '36' for r in (l1, l2, l3, l4)), f'{l1} {l2} {l3} {l4}')
# Glue that frees a buffer only when compiled with a --pgo build's profile: carving is off there.
pdir2 = os.path.join(work, 'pgouse')
shutil.copytree(os.path.join(D, '90_carve_pgo_use'), os.path.join(pdir2, 'prog'))
shutil.copytree(os.path.join(D, 'glue'), os.path.join(pdir2, 'glue'))
exe = os.path.join(work, 'pgouse_exe')
rc1, _, e1 = run(VU + ['build', '--pgo', '', 'main.vu', '-o', exe], cwd=os.path.join(pdir2, 'prog'), env={'XDG_CACHE_HOME': os.path.join(work, 'pxdg')})
if rc1 != 0 and 'llvm-profdata' in e1:
    print('skip  --pgo glue: no llvm-profdata')
else:
    r1 = run([exe]) if rc1 == 0 else (rc1, '', e1)
    check('glue that frees a buffer only with a --pgo build\'s profile: carving is off there', r1[0] == 0 and r1[1].strip() == '36', f'{r1}')
# The glue's quoted includes are looked for next to the C file the build compiles: with --emit-c in
# another folder, a file of the glue's name there is the one compiled, and the one scanned.
edir = os.path.join(work, 'emitdir')
os.makedirs(os.path.join(edir, 'prog'))
os.makedirs(os.path.join(edir, 'out'))
open(os.path.join(edir, 'prog', 'main.vu'), 'w').write('extern "ed.c":\n  fn ed_take(ffi: Ffi) -> Int\n\nfn main(ffi: Ffi):\n  print("{ed_take(ffi)}")\n')
etake = """#include <stdint.h>
#include <stdlib.h>
static int64_t ed_take(void) {
    vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789", 36);
    int64_t n = s.len;
    RELEASE;
    return n;
}
"""
open(os.path.join(edir, 'prog', 'ed.c'), 'w').write(etake.replace('RELEASE', 'drop_Str(&s)'))
open(os.path.join(edir, 'out', 'ed.c'), 'w').write(etake.replace('RELEASE', 'void (*rel)(void *) = free; rel(s.data)'))
exe = os.path.join(work, 'emitdir_exe')
rc1, _, e1 = run(VU + ['build', '--release', '--emit-c', os.path.join(edir, 'out', 'p.c'), 'main.vu', '-o', exe], cwd=os.path.join(edir, 'prog'))
r1 = run([exe]) if rc1 == 0 else (rc1, '', e1)
left = [f for f in os.listdir(os.path.join(edir, 'out')) if f.startswith('.vu_glue_scan')]
check('glue found next to the --emit-c file is the glue scanned (carving off), and the scan leaves no file there',
      r1[0] == 0 and r1[1].strip() == '36' and not left, f'{r1} {left}')
# A system include folder named where the token scan reads file names: an #ident line with one in
# quotes, and an include whose path goes through a symbolic link and back up with .. to a project
# file in a folder named as a system one. The decision is made on the glue's object, so neither
# hides the glue's free from it.
vrc, _, verr = run(['cc', '-E', '-v', '-x', 'c', '/dev/null', '-o', '/dev/null'])
sysd = []
on = False
for ln in verr.split('\n'):
    if ln.startswith('#include <...> search starts here'):
        on = True
    elif ln.startswith('End of search list'):
        on = False
    elif on:
        sysd.append(os.path.normpath(ln.strip().removesuffix(' (framework directory)')))
sysdir = next((x for x in sysd if os.path.isdir(x) and '/include' in x), '')
take_free = """static int64_t sy_take(void) {
    vu_str s = vu_str_from("abcdefghijklmnopqrstuvwxyz0123456789", 36);
    int64_t n = s.len;
    SY_RELEASE(s.data);
    return n;
}
"""
if not sysdir:
    print('skip  system folder names in the glue: no system include folder found')
else:
    idir = os.path.join(work, 'ident')
    os.makedirs(idir)
    open(os.path.join(idir, 'main.vu'), 'w').write('extern "ident.c":\n  fn sy_take(ffi: Ffi) -> Int\n\nfn main(ffi: Ffi):\n  print("{sy_take(ffi)}")\n')
    open(os.path.join(idir, 'ident.c'), 'w').write('#include <stdint.h>\n#include <stdlib.h>\n#ident "' + sysdir + '/version.h"\nstatic void (*sy_rel)(void *) = free;\n#define SY_RELEASE(p) sy_rel(p)\n' + take_free)
    exe = os.path.join(work, 'ident_exe')
    rc1, _, e1 = run(VU + ['build', '--release', 'main.vu', '-o', exe], cwd=idir)
    r1 = run([exe]) if rc1 == 0 else (rc1, '', e1)
    check('glue after an #ident naming a system header: carving is off', r1[0] == 0 and r1[1].strip() == '36', f'{sysdir} {r1}')
    # (l points into deep/: l/.. and the ..s after it climb, as written, to /, then down to the system
    # folder; through the link they stop at work, under which a folder of the same name holds release.h)
    ldir2 = os.path.join(os.path.realpath(work), 'linkdots')
    proj = os.path.join(ldir2, 'proj')
    wdepth = len([c for c in ldir2.split('/') if c])
    deep = os.path.join(ldir2, *['d'] * (wdepth + 2))
    os.makedirs(proj)
    os.makedirs(deep)
    os.symlink(deep, os.path.join(proj, 'l'))
    fake = os.path.join(ldir2 + sysdir)
    os.makedirs(fake)
    open(os.path.join(fake, 'release.h'), 'w').write('#include <stdlib.h>\nstatic void (*sy_rel)(void *) = free;\n#define SY_RELEASE(p) sy_rel(p)\n')
    inc = 'l/' + '../' * (wdepth + 2) + sysdir.lstrip('/') + '/release.h'
    open(os.path.join(proj, 'main.vu'), 'w').write('extern "dots.c":\n  fn sy_take(ffi: Ffi) -> Int\n\nfn main(ffi: Ffi):\n  print("{sy_take(ffi)}")\n')
    open(os.path.join(proj, 'dots.c'), 'w').write('#include <stdint.h>\n#include "' + inc + '"\n' + take_free)
    exe = os.path.join(work, 'linkdots_exe')
    rc1, _, e1 = run(VU + ['build', '--release', 'main.vu', '-o', exe], cwd=proj)
    r1 = run([exe]) if rc1 == 0 else (rc1, '', e1)
    check('glue whose header is reached through a link and .. that reads, as written, as a system folder: carving is off',
          r1[0] == 0 and r1[1].strip() == '36', f'{inc} {r1}')
# The judging of a glue scan's object on ELF (Linux), on objdump output saved in tests/ffi/elf/ (the
# objects made by clang for aarch64 and x86-64 Linux from the .c files there, read with llvm-objdump,
# whose ELF output has GNU objdump's form; the .gnu.h files are GNU objdump -h's form): a C library
# function under a symbol version (free@GLIBC_2.17), one that reallocates or reads a buffer it's given,
# and code in a section of its own turn carving off; plain calls keep it, and so does a relocation to a
# section with no symbol at its start and no offset (.rodata.str1.1: once read past the target's end).
E = os.path.join(D, 'elf')
for case in [('symver_a64', 'carve off: free'), ('symver_x64', 'carve off: free'), ('plain_a64', 'carve kept'),
                   ('usable_a64', 'carve off: malloc_usable_size'), ('getline_x64', 'carve off: getline'),
                   ('section_x64', 'carve off: code in a section of its own, vucode'),
                   ('bare_x64', 'carve kept'),
                   # (the runtime's definitions named (glue-judge's fifth argument), the rest the glue's: a
                   # relocation in data with no symbol after a runtime table is the glue's (a switch table,
                   # a local array's initializer, holding free); a weak definition of free is one; LLVM's
                   # split cold part `.text.unlikely.f.cold.1` is f's; jump tables in `.rodata.f` into f's
                   # own code are f's, the runtime's and the glue's alike)
                   ('runtab_x64', 'carve off: free', 'vu_drop_a,vu_drop_b,vu_drops,vu_drop'),
                   ('localarr_a64', 'carve off: free', 'vu_kind_names,vu_kind_name'),
                   ('weak_x64', 'carve off: a definition of free'),
                   ('coldsplit_a64', 'carve kept'),
                   ('jumptab_x64', 'carve kept', 'g,vu_sw')]:
    name, want = case[0], case[1]
    rt = [] if len(case) == 2 else [case[2]]
    for h in ['.h', '.gnu.h']:
        hp = os.path.join(E, name + h)
        if not os.path.exists(hp):
            continue
        rc, out, err = run(VU + ['glue-judge', os.path.join(E, name + '.t'), os.path.join(E, name + '.r'), hp] + rt)
        check(f'ELF object {name} ({h}): {want}', rc == 0 and out.startswith(want + ';'), f'{rc} {out} {err}')
print(f'{passed} passed, {failed} failed')
sys.exit(1 if failed else 0)
