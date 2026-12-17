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
    for cc in ['clang', 'cc']:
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
        trial.write_text('#!/bin/sh\nexit 23\n')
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
    key.with_suffix('').write_text('bad cache')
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
    key.with_suffix('').write_text('#!/bin/sh\nexit 26\n')
    assert invoke('run', '-o', 'fresh', 'app.vu', argument, stdin='one') == expected
    assert '-o ' in log.read_text() and ledger.read_bytes() == before + b'XXX'
    # Without an output name a damaged executable must also miss.
    env.update(XDG_CACHE_HOME=str(root / 'direct'))
    request()
    key, = (root / 'direct/vu/run').glob('*.key')
    key.with_suffix('').write_text('#!/bin/sh\nexit 26\n')
    request()
    assert invoke('run', '-o', 'uncached', 'app.vu', argument, stdin='one',
                  VU_RUN_CACHE='off') == expected
    assert os.access('uncached', os.X_OK)
