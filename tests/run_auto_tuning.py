"""Use actual invocations and set only the timing history to avoid CI timing races."""
import hashlib
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

vu = str(Path(sys.argv[1]).resolve())
argument = "two words * ' ; $(touch unexpected)"
# The gate may run Vu via vu_record.sh. Keep its compiler path even
# while isolating tuning from the gate's caches and recording settings.
env = {k: v for k, v in os.environ.items()
       if not k.startswith('VU_') or k in ('VU_STD', 'VU_REAL')}
for name in ['CC', 'CPATH', 'C_INCLUDE_PATH', 'LIBRARY_PATH', 'GCOV_PREFIX',
             'LLVM_PROFILE_FILE', 'SOURCE_DATE_EPOCH']:
    env.pop(name, None)


def invoke(*args, stdin='', status=0, **extra):
    p = subprocess.run([vu, *args], input=stdin, text=True, capture_output=True,
                       env=dict(env, **extra), timeout=90)
    assert p.returncode == status and not p.stderr, (args, p.stderr, p.returncode)
    return p.stdout


def damage(exe, code):
    # Linux can still have the old executable open. Replace the entry
    # atomically and keep it executable so an unchecked hit would run.
    assert exe.is_file() and os.access(exe, os.X_OK)
    bad = exe.with_name(exe.name + '.replacement')
    bad.write_text(f'#!/bin/sh\nexit {code}\n')
    bad.chmod(0o755)
    bad.replace(exe)
    assert os.access(exe, os.X_OK)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def request(data='text', **extra):
    old = ledger.read_bytes() if ledger.exists() else b''
    out = invoke('run', 'app.vu', argument, stdin=data,
                 status=71 if data == 'stop' else 0, **extra)
    assert ledger.read_bytes() == old + b'X', (old, ledger.read_bytes())
    assert out == f'{argument}/{data}\n', out
    assert not Path('unexpected').exists()
    assert not list(Path('.').glob('*.profraw')) and not Path('vu-memo.profile').exists()


def prepare():
    request()
    # Promote even a tiny test script, then get its real binary, key and
    # argument hash. The ordinary slow-run promotion has its own CLI test.
    key, = run.glob('*.key')
    key.with_suffix('.hot').write_text(digest(source))
    request()
    request()
    tune, = run.glob('*.tune')
    assert argument not in tune.read_text()
    return tune


def train(tune, kind):
    state = tune.read_text().split('\n')
    assert kind in state[2], state
    state[2:] = [state[2][state[2].index(kind):], '', '', '0.5', '']
    tune.write_text('\n'.join(state))


body = '''fn main(fs: Fs, os: Os) throws:
  let data = os.read_stdin()?
  let s = fs.read("ledger") else ""
  fs.write("ledger", s + "X")?
  print("{args()[1]}/{data}")
  if data == "stop": exit(71)
'''
with tempfile.TemporaryDirectory(prefix='vu tune ') as work:
    os.chdir(work)
    root = Path(work)
    source = root / 'app.vu'
    ledger = root / 'ledger'
    wrappers = root / 'drivers'
    wrappers.mkdir()
    for cc in ['clang', 'cc', 'gcc']:
        real = shutil.which(cc)
        if real:
            exe = wrappers / cc
            exe.write_text('''#!/bin/sh
printf "%s\\n" "$*" >> "$LOG"
case "$*" in
  *-fprofile-generate=*) if [ "$FAIL_TRAIN" = "yes" ]; then exit 1; fi ;;
esac
exec ''' + shlex.quote(real) + ' "$@"\n')
            exe.chmod(0o755)
    log = root / 'flags'
    env.update(PATH=str(wrappers) + os.pathsep + env['PATH'], LOG=str(log),
               XDG_CACHE_HOME=str(root / 'cache'))
    source.write_text(body)
    run = root / 'cache/vu/run'
    tune = prepare()
    train(tune, 'p')
    prepared = tune.read_text()
    request(FAIL_TRAIN='yes')
    assert '-fprofile-generate=' in log.read_text()
    assert not tune.with_suffix('.trial').exists()
    # A nonzero exit of an instrumented program is never retried.
    tune.write_text(prepared)
    request('stop')
    assert not tune.with_suffix('.trial').exists()
    tune.write_text(prepared)
    request()
    if '-fprofile-use=' in log.read_text():
        trial = tune.with_suffix('.trial')
        assert trial.exists()
        # Damage a cached trial. Its hash must fail before it can run.
        damage(trial, 23)
        request(FAIL_TRAIN='yes')
    # Exercise the allocator candidate independently of llvm-profdata.
    env.update(XDG_CACHE_HOME=str(root / 'alloc'))
    run = root / 'alloc/vu/run'
    source.write_text(body + '''  var xs: [Str] = []
  xs.push(data)
  if xs.len > 1: exit(3)
''')
    tune = prepare()
    train(tune, 'a')
    request()
    assert '-DVU_MALLOC' in log.read_text() and tune.with_suffix('.trial').exists()
    request('stop')
    assert not tune.read_text().split('\n')[4]
    # A pure numeric function with a Float argument is expensive but
    # not statically memoized. The private profile must not escape to cwd.
    env.update(XDG_CACHE_HOME=str(root / 'memo'))
    run = root / 'memo/vu/run'
    source.write_text("""fn compute(x: Float) -> Float:
  var y = x
  for j in 0..750: y = (y + 1.0027) * 0.9998
  return y

""" + body + """  var total = 0.0
  for i in 0..5000: total += compute(float(i % 17))
  if total < 0.0: exit(72)
""")
    tune = prepare()
    train(tune, 'm')
    log.write_text('')
    request()
    assert '-DVU_LIVE_MEMO=' in log.read_text()
    # An unchanged build needs no new C compilation and never runs main.
    old = ledger.read_bytes()
    log.write_text('')
    assert invoke('build', 'app.vu', '-o', 'one') == ''
    assert '-O3' in log.read_text()
    original = digest(Path('one'))
    Path('one').write_text('replaced by the user')
    log.write_text('')
    invoke('build', 'app.vu', '-o', 'two')
    assert '-O3' not in log.read_text() and digest(Path('two')) == original
    key, = (root / 'memo/vu/build').glob('*.key')
    damage(key.with_suffix(''), 24)
    invoke('build', 'app.vu', '-o', 'three')
    assert '-O3' in log.read_text()
    assert ledger.read_bytes() == old
    request(VU_RUN_CACHE='off')
    assert not list(root.glob('*.profile'))

    # A bare -o name is local even if PATH has a command by that name.
    # A warm cache hit still has to produce a separate executable.
    env.update(XDG_CACHE_HOME=str(root / 'outputs'))
    source.write_text(body)
    shadow = wrappers / 'shadow'
    shadow.write_text('#!/bin/sh\nexit 26\n')
    shadow.chmod(0o755)
    before = ledger.read_bytes()
    expected = f'{argument}/one\n'
    assert invoke('run', '-o', 'shadow', 'app.vu', argument, stdin='one') == expected
    first = digest(Path('shadow'))
    Path('shadow').write_text('changed by user')
    log.write_text('')
    assert invoke('run', '-o', 'copy', 'app.vu', argument, stdin='two') == f'{argument}/two\n'
    assert os.access('copy', os.X_OK) and digest(Path('copy')) == first
    assert '-o ' not in log.read_text()
    assert ledger.read_bytes() == before + b'XX'
    key, = (root / 'outputs/vu/run').glob('*.key')
    damage(key.with_suffix(''), 26)
    assert invoke('run', '-o', 'fresh', 'app.vu', argument, stdin='one') == expected
    assert '-o ' in log.read_text() and ledger.read_bytes() == before + b'XXX'
    # Without an output name a damaged executable must also miss.
    env.update(XDG_CACHE_HOME=str(root / 'direct'))
    request()
    key, = (root / 'direct/vu/run').glob('*.key')
    damage(key.with_suffix(''), 26)
    request()
    assert invoke('run', '-o', 'uncached', 'app.vu', argument, stdin='one',
                  VU_RUN_CACHE='off') == expected
    assert os.access('uncached', os.X_OK)

    # Share the runtime header only when the options and defines match.
    # A damaged snapshot must not prevent a standalone compile.
    for driver in ['clang', 'gcc']:
        if not shutil.which(driver) or (driver == 'gcc' and sys.platform != 'linux'):
            continue
        home = root / ('headers-' + driver)
        home.mkdir()
        flags = dict(CC=driver, XDG_CACHE_HOME=str(home), VU_RUN_CACHE='off')
        ext = '*.pch'
        if driver == 'gcc':
            # GCC snapshots are local to a single CI job.
            flags.update(GITHUB_ACTIONS='true', RUNNER_TEMP=str(home))
            ext = '*.gch'
        for i in range(6):
            # Vary the generated C so even the explicit build cache must miss.
            text = f"shared-{i}"
            source.write_text('fn main():\n  print("' + text + '")\n')
            if driver == 'gcc':
                flags.update(VU_CACHE=str(home / 'binaries'))
            opts = dict(flags)
            if i == 3:
                opts['VU_SYS_PCH'] = 'off'
            if i == 5:
                source.write_text('fn main():\n  let m = {1: "' + text + '"}\n  print(m[1])\n')
            log.write_text('')
            invoke('build', 'app.vu', '--emit-c', 'app.c', '-o', 'p' + str(i), **opts)
            assert subprocess.check_output(['./p' + str(i)], timeout=15) == (text + '\n').encode()
            pch = home / 'vu/pch'
            if i == 0:
                h, = pch.glob('*.h')
                snap, = pch.glob(ext)
                assert 'VU_RUNTIME_INCLUDED' in h.read_text()
                assert Path('app.c').read_bytes().startswith(h.read_bytes())
                stamp = snap.stat().st_mtime_ns
            elif i == 1:
                assert snap.stat().st_mtime_ns == stamp
                assert '-include' in log.read_text(), log.read_text()
                snap.write_bytes(b'bad precompiled file')
            elif i == 2:
                before = {f: f.stat().st_mtime_ns for f in pch.glob(ext)}
            elif i == 3:
                assert {f: f.stat().st_mtime_ns for f in pch.glob(ext)} == before
                assert '-include' not in log.read_text()
                # A rejected GCC snapshot may silently use its source.
                # A damaged header must be replaced before that happens.
                snap.write_bytes(b'bad precompiled file')
                h.write_text('#error stale cache entry\n')
            elif i == 4:
                assert Path('app.c').read_bytes().startswith(h.read_bytes())
                assert b'VU_RUNTIME_INCLUDED' in h.read_bytes()
            else:
                # A runtime with hashing enabled must get a new header.
                assert any(f != snap for f in pch.glob(ext)), list(pch.iterdir())
                assert not Path('app.c').read_bytes().startswith(h.read_bytes())
