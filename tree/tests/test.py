#!/usr/bin/env python3
"""Tests of tree, on repositories made for them in a temporary folder:

    tests/test.py PROGRAM [NAME ...]        only the tests whose names hold NAME
    tests/test.py PROGRAM --big             also the slow ones (100,000 files, a full disk on a disk image)

Most tests of clones need a disk that can share blocks (APFS, btrfs, XFS): elsewhere they are left out, and said to be.
On Linux TREE_OTHER_DISK names a folder on another disk, and TREE_SMALL_DISK an empty one of about 300 MB that shares
blocks: with them --big tries those cases too. macOS makes disk images of its own for that.

Nothing outside of these folders is touched. The rule behind most of them: no byte anybody wrote is ever lost.
"""
import hashlib, os, re, shutil, signal, socket, subprocess, sys, tempfile, time
from pathlib import Path

args = [a for a in sys.argv[1:] if a != '--big']; BIG = '--big' in sys.argv
if not args: sys.exit(__doc__)
TREE = str(Path(args[0]).resolve()); ONLY = args[1:]
MAC = sys.platform == 'darwin'
TOP = Path(tempfile.mkdtemp(prefix='tree-test-')).resolve()
ENV = {**{k: v for k, v in os.environ.items() if not k.startswith('GIT_')}, 'HOME': str(TOP / 'home'), 'GIT_CONFIG_NOSYSTEM': '1',
       'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@example.org', 'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@example.org'}
(TOP / 'home').mkdir()
TESTS, BIGS = [], []


def shares_blocks(at):
    a, b = Path(at) / 'probe', Path(at) / 'probe2'; a.write_text('x' * 9000)
    ok = subprocess.run(['cp', '-c', a, b] if MAC else ['cp', '--reflink=always', a, b], capture_output=True).returncode == 0
    a.unlink(); b.unlink(missing_ok=True); return ok


SHARES = shares_blocks(TOP)


def test(f): TESTS.append(f); return f
def big(f): BIGS.append(f); return f
def clones(f): f.clones = True; return f


def git(at, *a, ok=True):
    r = subprocess.run(['git', '-C', str(at), *a], capture_output=True, text=True, env=ENV)
    if ok and r.returncode: raise AssertionError(f'git {a}: {r.stderr}')
    return r.stdout.strip()


def tree(at, *a, ok=True, env=None):
    r = subprocess.run([TREE, *a], cwd=at, capture_output=True, text=True, env={**ENV, **(env or {})}, timeout=300)
    if ok is True and r.returncode: raise AssertionError(f'tree {a} failed ({r.returncode}): {r.stdout}{r.stderr}')
    if ok is False and not r.returncode: raise AssertionError(f'tree {a} should have refused: {r.stdout}{r.stderr}')
    if r.returncode not in (0, 1): raise AssertionError(f'tree {a} broke ({r.returncode}): {r.stdout}{r.stderr}')
    return r


def put(at, text='x'):
    at = Path(at); at.parent.mkdir(parents=True, exist_ok=True)
    at.write_bytes(text) if isinstance(text, bytes) else at.write_text(text)
    return at


def repo(name='app', files=None, ignore='node_modules/\nbuild/\ntarget/\n.env\nnotes.txt\n.venv/\n*.log\n', under=None):
    """A repository with a commit, whose files are older than its index, as they are in real life."""
    at = (under or TOP / test.now) / name; at.mkdir(parents=True)
    git(at, 'init', '-q', '-b', 'main')
    put(at / '.gitignore', ignore)
    for n, t in (files or {'a.txt': 'a\n', 'src/b.txt': 'b\n', 'src/deep/c.txt': 'c\n'}).items(): put(at / n, t)
    old(at)
    git(at, 'add', '-A'); git(at, 'commit', '-qm', 'first')
    return at


def old(at, seconds=100):
    for d, _, names in os.walk(at):
        if '.git' in Path(d).parts: continue
        for n in names:
            f = os.path.join(d, n)
            if not os.path.islink(f) and os.path.exists(f): t = time.time() - seconds; os.utime(f, (t, t))


def state(at):
    """Every byte, right and time under a folder, .git's insides left out."""
    out = {}
    for d, dirs, names in os.walk(at):
        if '.git' in dirs: dirs.remove('.git')
        if d == str(at) and '.git' in names: names.remove('.git')  # a worktree's says where it belongs
        for n in names + [x for x in dirs if os.path.islink(os.path.join(d, x))]:
            f = os.path.join(d, n); s = os.lstat(f); rel = os.path.relpath(f, at)
            if os.path.islink(f): out[rel] = ('link', os.readlink(f))
            elif os.path.isfile(f):
                try: h = hashlib.sha1(open(f, 'rb').read()).hexdigest()
                except PermissionError: h = '?'
                out[rel] = (h, s.st_mode, s.st_mtime_ns)
    return out


def private(at):
    """Bytes of a file that no other file shares."""
    if not MAC:
        os.sync(); rows = [l.split(':') for l in subprocess.run(['filefrag', '-v', '-s', at], capture_output=True, text=True, check=True).stdout.splitlines() if re.match(r' *\d+:', l)]
        return sum(int(x[3]) for x in rows if 'shared' not in x[-1]) * 4096
    import ctypes, struct
    class L(ctypes.Structure): _fields_ = [('n', ctypes.c_ushort), ('r', ctypes.c_ushort), *[(x, ctypes.c_uint32) for x in 'cvdfx']]
    b = ctypes.create_string_buffer(64)
    assert ctypes.CDLL(None).getattrlist(os.fsencode(at), ctypes.byref(L(5, 0, 0, 0, 0, 0, 8)), b, 64, 0x21) == 0
    return struct.unpack_from('<q', b, 4)[0]


def new(at, *a, **k): return Path(tree(at, 'new', *a, **k).stdout.strip().splitlines()[-1])
def same(a, b, why=''): assert a == b, f'{why}: {a!r} is not {b!r}'
def clean(at): same(git(at, 'status', '--porcelain'), '', f'{at} should be clean')
def nothing_left(at):
    names = [n for n in os.listdir(at) if n.startswith('.tree-')]
    same(names, [], 'left behind')


# ---- new ----

@test
@clones
def new_plain():
    r = repo(); put(r / 'node_modules/x/index.js', 'js'); put(r / 'target/o.o', 'o' * 50000); before = state(r)
    w = new(r, 'one')
    same(w, r.parent / 'app-one'); clean(w); same(git(w, 'branch', '--show-current'), 'one')
    same(state(w), before, 'all of it, with its times'); same(state(r), before, 'the source')
    same(git(w, 'fsck', '--no-dangling'), ''); same(git(r, 'worktree', 'list').count('\n'), 1)
    assert 'locked' not in git(r, 'worktree', 'list', '--porcelain'); nothing_left(r.parent)


@test
@clones
def new_shares_blocks():
    r = repo(files={'big.bin': os.urandom(3_000_000).hex()}); put(r / 'target/big.o', os.urandom(4_000_000))
    w = new(r, 'one'); same(private(w / 'target/big.o'), 0); same(private(w / 'big.bin'), 0, 'tracked files are clones too')
    put(w / 'target/big.o', b'new'); same((r / 'target/big.o').stat().st_size, 4_000_000, 'the source keeps its own')


@test
def new_does_not_bring_unsaved_work():
    r = repo(); put(r / 'a.txt', 'changed, not saved\n'); put(r / 'mine.txt', 'mine'); put(r / 'src/new/idea.txt', 'idea')
    put(r / 'staged.txt', 's'); git(r, 'add', 'staged.txt'); put(r / 'src/b.txt', 'staged change'); git(r, 'add', 'src/b.txt'); git(r, 'rm', '-q', '--cached', 'src/deep/c.txt')
    before, index = state(r), git(r, 'status', '--porcelain')
    o = tree(r, 'new', 'one'); w = r.parent / 'app-one'
    clean(w); same((w / 'a.txt').read_text(), 'a\n'); same((w / 'src/b.txt').read_text(), 'b\n'); same((w / 'src/deep/c.txt').read_text(), 'c\n')
    for n in ('mine.txt', 'src/new', 'staged.txt'): assert not (w / n).exists(), n
    assert 'mine.txt' in o.stderr and 'staged.txt' in o.stderr, 'it says what it left'
    same(state(r), before, 'the source'); same(git(r, 'status', '--porcelain'), index)


@test
def new_same_size_same_second():
    """A change git itself finds only by the nanoseconds or the time of change."""
    r = repo(); f = r / 'a.txt'; s = f.stat(); f.write_text('b\n'); os.utime(f, ns=(s.st_atime_ns, s.st_mtime_ns))
    w = new(r, 'one'); same((w / 'a.txt').read_text(), 'a\n', 'the commit, not the change'); clean(w)


@test
def new_racy_index():
    """Files changed in the very moment the index was written."""
    for i in range(5):
        r = repo(f'racy{i}'); put(r / 'a.txt', '1\n'); git(r, 'add', 'a.txt'); put(r / 'a.txt', '2\n')
        w = new(r, 'one'); same((w / 'a.txt').read_text(), 'a\n'); clean(w)


@test
def new_overlooked_files():
    r = repo(); git(r, 'update-index', '--assume-unchanged', 'a.txt'); git(r, 'update-index', '--skip-worktree', 'src/b.txt')
    put(r / 'a.txt', 'secretly changed'); put(r / 'src/b.txt', 'this too')
    w = new(r, 'one'); same((w / 'a.txt').read_text(), 'a\n'); same((w / 'src/b.txt').read_text(), 'b\n'); clean(w)


@test
@clones
def new_other_commit():
    r = repo(); put(r / 'a.txt', 'second\n'); put(r / 'only-new.txt', 'n'); os.unlink(r / 'src/b.txt'); old(r, 50); git(r, 'add', '-A'); git(r, 'commit', '-qm', 'second')
    put(r / 'target/x.o', 'o'); old(r, 40)
    w = new(r, 'one', '--from', 'HEAD~1'); clean(w); same((w / 'a.txt').read_text(), 'a\n'); same((w / 'src/b.txt').read_text(), 'b\n'); assert not (w / 'only-new.txt').exists()
    assert (w / 'a.txt').stat().st_mtime > (w / 'target/x.o').stat().st_mtime, 'a build must see that it is another file'
    same((w / 'src/deep/c.txt').stat().st_mtime_ns, (r / 'src/deep/c.txt').stat().st_mtime_ns, 'and that this one is the same')


@test
@clones
def new_secrets():
    r = repo(ignore='.env\n.env.*\nconfig/\nnode_modules/\ntarget/\n*.pem\n')
    for n in ('.env', '.env.local', 'my.pem', 'config/.env', 'config/plain.txt', 'node_modules/tls/test.pem', 'target/.env', 'target/debug/out/test.pem'): put(r / n, 'KEY=1')
    o = tree(r, 'new', 'one'); w = r.parent / 'app-one'
    for n in ('.env', '.env.local', 'my.pem', 'config/.env'): assert not (w / n).exists() and n in o.stderr, n
    for n in ('config/plain.txt', 'node_modules/tls/test.pem'): assert (w / n).exists(), n
    assert not (w / 'target/.env').exists() and 'target/.env' in o.stderr and (w / 'target/debug/out/test.pem').exists()
    w = new(r, 'two', '--secrets')
    for n in ('.env', '.env.local', 'my.pem', 'config/.env'): assert (w / n).exists(), n
    put(r / '.treeconfig', 'bring .env\n'); git(r, 'add', '-A'); git(r, 'commit', '-qm', 'c'); w = new(r, 'three'); assert (w / '.env').exists() and not (w / '.env.local').exists()


@test
@clones
def new_config():
    r = repo(); put(r / '.treeconfig', '# ours\nleave build\nbring build/keep/this\nshare node_modules\npaths target/gen\n'); git(r, 'add', '-A'); git(r, 'commit', '-qm', 'c')
    put(r / 'build/log/x', 'x'); put(r / 'build/keep/this/y', 'y'); put(r / 'build/keep/other', 'z'); put(r / 'node_modules/m/i.js', 'i'); put(r / 'target/gen/where', f'{r}/src {r}2/src -I{r}/inc /y{r}/z file://{r}')
    w = new(r, 'one')
    same(sorted(str(f.relative_to(w)) for f in (w / 'build').rglob('*') if f.is_file()), ['build/keep/this/y'])
    same(os.readlink(w / 'node_modules'), str(r / 'node_modules')); same((w / 'target/gen/where').read_text(), f'{w}/src {r}2/src -I{w}/inc /y{r}/z file://{w}')
    for bad in ('leave ../x', 'leave /etc', 'eat x', 'leave'):
        put(r / '.treeconfig', bad + '\n'); assert '.treeconfig, line 1' in tree(r, 'new', 'bad', ok=False).stderr, bad
    assert not (r.parent / 'app-bad').exists()


@test
@clones
def new_names():
    r = repo('my app'); w = new(r, 'with a space'); same(w.name, 'my app-with a space'); same(git(w, 'branch', '--show-current'), 'with-a-space'); clean(w)
    w = new(r, 'feature/x'); same(w.name, 'my app-feature-x'); same(git(w, 'branch', '--show-current'), 'feature/x'); clean(w)
    w = new(r, 'größe'); clean(w)
    for bad in ('..', 'a..b', '-x', 'x.lock', ''): tree(r, 'new', '--', bad, ok=False)
    same(len(git(r, 'worktree', 'list').splitlines()), 4); nothing_left(r.parent)
    for f in ('ein ä.txt', 'new\nline.txt', ' lead', 'q"uote', 'tab\t.txt', '-dash'): put(r / f, f)
    git(r, 'add', '-A'); git(r, 'commit', '-qm', 'odd'); put(r / 'un known\n?.txt', 'u'); before = state(r); w = new(r, 'odd'); clean(w)
    del before['un known\n?.txt']; same(state(w), before)


@test
def new_branch_exists():
    r = repo(); git(r, 'branch', 'there'); w = new(r, 'there'); same(git(w, 'branch', '--show-current'), 'there')
    git(r, 'branch', 'other'); tree(r, 'new', 'other', '--from', 'main', ok=False); assert not (r.parent / 'app-other').exists(); git(r, 'rev-parse', 'refs/heads/other')
    before = git(r, 'worktree', 'list'); assert 'already' in tree(r, 'new', 'there', ok=False).stderr; same(git(r, 'worktree', 'list'), before)
    put(r.parent / 'app-full/file', 'mine'); tree(r, 'new', 'full', ok=False); same((r.parent / 'app-full/file').read_text(), 'mine'); same(git(r, 'branch', '--list', 'full'), '')


@test
@clones
def new_detached_and_like():
    r = repo(); put(r / 'target/x', 'main'); a = new(r, 'a'); put(a / 'target/x', 'of a'); put(a / 'a.txt', 'a2\n'); git(a, 'commit', '-qam', 'a2')
    w = new(r, 'b', '--detach'); same(git(w, 'branch', '--show-current'), ''); same((w / 'target/x').read_text(), 'main')
    w = new(r, 'c', '--like', 'a'); same((w / 'target/x').read_text(), 'of a'); same((w / 'a.txt').read_text(), 'a2\n'); clean(w)
    w = new(a / 'src', 'd'); same((w / 'target/x').read_text(), 'of a', 'the folder one stands in'); same(w, r.parent / 'app-d')
    w = new(r, 'e', '--at', '../elsewhere'); same(w, r.parent / 'elsewhere'); clean(w)


@test
@clones
def new_nested_worktrees():
    r = repo(ignore='trees/\nbuild/\n'); inner = r / 'trees/inner'; git(r, 'worktree', 'add', '-q', '-b', 'inner', str(inner)); put(inner / 'work.txt', 'work')
    other = repo('other'); git(other, 'worktree', 'add', '-q', '-b', 'z', str(r / 'build/deep/of-other')); put(r / 'build/deep/kept', 'k')
    whole = r / 'build/whole'; shutil.copytree(other, whole); before = state(r)
    w = new(r, 'one'); clean(w)
    assert not (w / 'trees/inner').exists() and not (w / 'build/deep/of-other').exists(); assert (w / 'build/deep/kept').exists() and (w / 'build/whole/.git').is_dir()
    same(state(r), before); same(git(inner, 'status', '--porcelain'), '?? work.txt'); same(git(r / 'build/deep/of-other', 'status', '--porcelain'), '')


@test
def new_submodule():
    s = repo('lib'); r = repo(); git(r, '-c', 'protocol.file.allow=always', 'submodule', 'add', '-q', str(s), 'dep'); git(r, 'commit', '-qm', 'sub')
    w = new(r, 'one'); clean(w); same(os.listdir(w / 'dep'), [], 'as git worktree add leaves it'); git(w, '-c', 'protocol.file.allow=always', 'submodule', 'update', '--init', '-q'); clean(w); clean(r / 'dep')


@test
@clones
def new_links_and_odd_files():
    r = repo(); put(r / 'build/real', 'r'); os.symlink(r / 'build/real', r / 'build/abs'); os.symlink('real', r / 'build/rel'); os.symlink('/etc/hosts', r / 'build/out'); os.symlink(r / 'gone', r / 'build/broken'); os.symlink(r / '.env', r / 'build/secret'); put(r / '.env', 'k')
    os.mkfifo(r / 'build/pipe'); here = os.getcwd(); os.chdir(r / 'build'); s = socket.socket(socket.AF_UNIX); s.bind('sock'); os.chdir(here)
    put(r / 'build/shut', 's'); os.chmod(r / 'build/shut', 0); put(r / 'build/run.sh', '#!/bin/sh'); os.chmod(r / 'build/run.sh', 0o755); os.link(r / 'build/real', r / 'build/hard')
    o = tree(r, 'new', 'one'); w = r.parent / 'app-one'; s.close(); os.chmod(r / 'build/shut', 0o644)
    same(os.readlink(w / 'build/abs'), str(w / 'build/real')); same(os.readlink(w / 'build/rel'), 'real'); same(os.readlink(w / 'build/out'), '/etc/hosts')
    same(os.readlink(w / 'build/broken'), str(r / 'gone')); same(os.readlink(w / 'build/secret'), str(r / '.env'), 'what stayed behind is still reached')
    for n in ('pipe', 'sock', 'shut'): assert not os.path.lexists(w / 'build' / n), n
    assert 'build/shut' in o.stderr and 'unreadable' in o.stderr; same((w / 'build/run.sh').stat().st_mode & 0o777, 0o755)
    put(w / 'build/hard', 'other'); same((r / 'build/real').read_text(), 'r')


@test
@clones
def new_while_a_build_writes():
    r = repo(); put(r / 'target/done.o', 'done'); f = open(r / 'target/half.o', 'w'); f.write('half'); f.flush()
    o = tree(r, 'new', 'one'); f.close(); w = r.parent / 'app-one'
    assert not (w / 'target/half.o').exists() and 'half.o' in o.stderr; assert (w / 'target/done.o').exists(), 'finished just now is finished'


@test
def new_during_busy_source():
    """Files come and go in the source all the time."""
    r = repo()
    for i in range(300): put(r / f'target/{i % 7}/{i}.o', 'o' * i)
    p = subprocess.Popen([sys.executable, '-c', '''
import os, sys, itertools
os.chdir(sys.argv[1])
for i in itertools.count():
    n = f"target/{i % 7}/t{i % 50}.o"; open(n + ".tmp", "w").write("t" * 5000); os.rename(n + ".tmp", n)
    open(f"untracked{i % 9}.txt", "w").write("u"); i % 3 or os.unlink(f"untracked{i % 9}.txt")''', str(r)])
    try:
        for i in range(8): w = new(r, f'w{i}'); clean(w); same([n for n in os.listdir(w) if n.startswith('untracked')], [])
    finally: p.kill(); p.wait()


@test
@clones
def new_two_at_once():
    r = repo()
    for i in range(500): put(r / f'node_modules/{i % 20}/{i}.js', str(i))
    before = state(r)
    ps = [subprocess.Popen([TREE, 'new', f'p{i}'], cwd=r, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for i in range(8)]
    for i, p in enumerate(ps): o, e = p.communicate(); same(p.returncode, 0, e); w = r.parent / f'app-p{i}'; clean(w); same(state(w), before)
    ps = [subprocess.Popen([TREE, 'new', 'same'], cwd=r, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(6)]
    codes = sorted((p.communicate(), p.returncode)[1] for p in ps); same(codes, [0, 1, 1, 1, 1, 1], 'one of them gets the name'); clean(r.parent / 'app-same'); same(state(r.parent / 'app-same'), before); nothing_left(r.parent)
    git(r, 'branch', 'mine')
    for a in (['mine'], ['spot', '--detach'], ['mine', 'other']):   # a branch that exists; none at all; one branch, two places
        for n in range(6):
            ps = [subprocess.Popen([TREE, 'new', a[0], *(['--detach'] if '--detach' in a else []), '--at', str(r.parent / (f'{a[-1]}{i % 2}' if a[-1] == 'other' else 'place'))], cwd=r, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for i in range(6)]
            said = [(p.communicate(), p.returncode) for p in ps]; won = [o.strip() for (o, e), code in said if code == 0]; same(len(won), 1, said); clean(Path(won[0])); same(state(Path(won[0])), before); same(len(git(r, 'worktree', 'list').splitlines()), 11, said)
            tree(r, 'done', won[0], '--yes'); same([n for n in os.listdir(r.parent) if n[:5] in ('place', 'other')], [])


@test
@clones
def new_cut_off():
    """Killed at any moment: the source is whole, the name can be had again, no half worktree looks like a whole one."""
    r = repo()
    for i in range(3000): put(r / f'node_modules/{i % 100}/{i}.js', str(i))
    before = state(r)
    for i in range(12):
        p = subprocess.Popen([TREE, 'new', 'cut'], cwd=r, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE); time.sleep(0.02 * i + 0.01); p.kill(); p.wait(); time.sleep(0.05)
        w = r.parent / 'app-cut'; same(state(r), before)
        listed = 'app-cut' in git(r, 'worktree', 'list')
        if listed and w.exists() and set(os.listdir(w)) != {'.git'}: clean(w); same(state(w), before)
        if listed: git(r, 'worktree', 'unlock', str(w), ok=False) if set(os.listdir(w) if w.exists() else []) - {'.git'} else None; o = tree(r, 'done', 'cut', '--yes'); assert not w.exists(), o.stdout
        git(r, 'branch', '-D', 'cut', ok=False)
        for n in os.listdir(r.parent):
            if n.startswith('.tree-'): shutil.rmtree(r.parent / n)


@test
def new_from_odd_places():
    r = repo(); empty = TOP / test.now / 'none'; empty.mkdir(); assert 'no git repository' in tree(empty, 'new', 'x', ok=False).stderr
    git(empty, 'init', '-q'); tree(empty, 'new', 'x', ok=False)
    bare = TOP / test.now / 'b.git'; git(r, 'clone', '-q', '--bare', str(r), str(bare)); git(bare, 'worktree', 'add', '-q', str(TOP / test.now / 'b-main'), 'main')
    w = new(bare, 'x'); same(w.name, 'b-x'); clean(w)
    w = new(r, 'hook', env={'GIT_DIR': '/nowhere', 'GIT_INDEX_FILE': '/nowhere/i'}); clean(w)


@test
@clones
def new_index_kinds():
    for v in ('2', '3', '4'):
        r = repo(f'v{v}'); git(r, 'update-index', '--index-version', v); put(r / 'target/x', 'x'); before = state(r); w = new(r, 'one'); clean(w); same(state(w), before, f'version {v}: nothing written anew')
    r = repo('split'); git(r, 'update-index', '--split-index'); w = new(r, 'one'); clean(w)
    r = TOP / test.now / 'long'; r.mkdir(); git(r, 'init', '-q', '-b', 'main', '--object-format=sha256'); put(r / 'a', 'a'); old(r); git(r, 'add', '-A'); git(r, 'commit', '-qm', 'x'); before = state(r); w = new(r, 'one'); clean(w); same(state(w), before)
    r = repo('merge'); git(r, 'checkout', '-qb', 'x'); put(r / 'a.txt', 'x'); git(r, 'commit', '-qam', 'x'); git(r, 'checkout', '-q', 'main'); put(r / 'a.txt', 'm'); git(r, 'commit', '-qam', 'm'); git(r, 'merge', 'x', ok=False)
    w = new(r, 'one'); clean(w); same((w / 'a.txt').read_text(), 'm')


# ---- builds that name their folder ----

@test
@clones
def paths_cmake():
    if not shutil.which('cmake'): return
    r = repo('cm', files={'CMakeLists.txt': 'cmake_minimum_required(VERSION 3.10)\nproject(x C)\nadd_executable(x main.c a.c)\n', 'main.c': '#include <stdio.h>\nint a(void);int main(void){printf("%d",a());}', 'a.c': 'int a(void){return 1;}'})
    for c in (['-S', '.', '-B', 'build'], ['--build', 'build']): subprocess.run(['cmake', *c], cwd=r, check=True, capture_output=True)
    before = state(r); w = new(r, 'one'); o = subprocess.run(['make', '-C', 'build'], cwd=w, capture_output=True, text=True, check=True).stdout
    assert 'Building' not in o, 'nothing to do in a fresh clone: ' + o
    time.sleep(1.1)  # Apple's make compares whole seconds
    put(w / 'a.c', 'int a(void){return 2;}'); o = subprocess.run(['cmake', '--build', 'build'], cwd=w, capture_output=True, text=True, check=True).stdout
    same(o.count('Building C'), 1, o); same(subprocess.run([w / 'build/x'], capture_output=True, text=True).stdout, '2'); same(state(r), before, "the source's build is its own")
    o = tree(r, 'new', 'with space'); assert not (r.parent / 'cm-with space/build').exists() and 'special characters' in o.stderr


@test
@clones
def paths_cargo():
    if not shutil.which('cargo'): return
    r = repo('rs', files={'Cargo.toml': '[package]\nname="app"\nversion="0.1.0"\nedition="2021"\n[workspace]\n', 'src/main.rs': 'mod m;fn main(){println!("{}",m::f())}', 'src/m.rs': 'pub fn f()->u32{7}'}, ignore='target/\nCargo.lock\n')
    env = {**os.environ, 'CARGO_NET_OFFLINE': 'true'}; go = lambda at: subprocess.run(['cargo', 'build'], cwd=at, env=env, capture_output=True, text=True, check=True).stderr
    go(r); w = new(r, 'one'); assert 'Compiling' not in go(w); put(w / 'src/m.rs', 'pub fn f()->u32{8}'); assert 'Compiling app' in go(w)
    same(subprocess.run([w / 'target/debug/app'], capture_output=True, text=True).stdout, '8\n'); same(subprocess.run([r / 'target/debug/app'], capture_output=True, text=True).stdout, '7\n'); assert 'Compiling' not in go(r)


@test
@clones
def paths_venv():
    r = repo('py', files={'mod.py': 'x = 1\n'}); subprocess.run([sys.executable, '-m', 'venv', '--without-pip', '.venv'], cwd=r, check=True)
    lib = next((r / '.venv/lib').glob('python*/site-packages')); put(lib / 'app.pth', f'{r}\n'); put(r / '.venv/bin/tool', f'#!{r}/.venv/bin/python\nprint(1)\n')
    w = new(r, 'one'); put(w / 'mod.py', 'x = 2\n'); same(subprocess.run([w / '.venv/bin/python', '-c', 'import mod, sys; print(mod.x, sys.prefix)'], cwd='/', capture_output=True, text=True).stdout, f'2 {w}/.venv\n')
    same((w / '.venv/bin/tool').read_text().splitlines()[0], f'#!{w}/.venv/bin/python'); same((r / '.venv/bin/tool').read_text().splitlines()[0], f'#!{r}/.venv/bin/python')


# ---- the prepared clone ----

@test
@clones
def ready_follows_the_source():
    r = repo()
    for i in range(400): put(r / f'target/d{i % 9}/e{i % 5}/{i}.o', str(i))
    put(r / 'target/moved/old', '1'); put(r / 'target/swap/same', 'first'); put(r / 'target/swap2/same', 'other'); old(r)
    tree(r, 'ready'); spare = r.parent / '.app-ready'; assert spare.exists()
    t = r / 'target'; put(t / 'd1/e1/1.o', 'changed'); os.unlink(t / 'd2/e2/2.o'); put(t / 'fresh/x', 'x'); shutil.rmtree(t / 'd3'); os.rename(t / 'moved', t / 'gone-to')
    shutil.rmtree(t / 'swap'); os.rename(t / 'swap2', t / 'swap'); put(r / 'a.txt', 'a2\n'); git(r, 'commit', '-qam', 'a2'); os.chmod(t / 'd4/e4/4.o', 0o755); s = (t / 'd5/e0/5.o').stat(); put(t / 'd5/e0/5.o', '9'); os.utime(t / 'd5/e0/5.o', ns=(s.st_atime_ns, s.st_mtime_ns))
    put(r / 'notes', 'untracked'); git(r, 'rm', '-q', '--cached', 'src/b.txt'); git(r, 'commit', '-qm', 'b goes')
    before = state(r); w = new(r, 'one'); clean(w); want = {k: v for k, v in before.items() if k not in ('notes', 'src/b.txt')}; same(state(w), want)
    for _ in range(200):
        if spare.exists(): break
        time.sleep(.05)
    assert spare.exists(), 'the next one is prepared'; w = new(r, 'two'); clean(w); same(state(w), want); wait_for(r)
    tree(r, 'ready', '--off'); assert not spare.exists()


def wait_for(r):
    """Until no process prepares a clone beside this repository."""
    for _ in range(400):
        if not [n for n in os.listdir(r.parent) if n.startswith(f'.{r.name}-ready.')] and (r.parent / f'.{r.name}-ready').exists(): return
        time.sleep(.05)
    raise AssertionError('the next clone never came')


@test
@clones
def ready_at_random():
    """Random changes in the source; the worktree made from the prepared clone must always equal one cloned anew."""
    import random
    rnd = random.Random(5); r = repo()
    for i in range(120): put(r / f'target/{rnd.randrange(6)}/{rnd.randrange(4)}/{i}', str(i))
    old(r); tree(r, 'ready')
    for turn in range(12):
        for _ in range(rnd.randrange(1, 12)):
            everything = [p for p in (r / 'target').rglob('*')]; files = [p for p in everything if p.is_file()]; dirs = [p for p in everything if p.is_dir()] or [r / 'target']
            k = rnd.randrange(7)
            if k == 0 and files: os.unlink(rnd.choice(files))
            elif k == 1 and files: put(rnd.choice(files), str(rnd.random()))
            elif k == 2: put(rnd.choice(dirs) / f'n{rnd.randrange(99)}', 'n') if not (d := rnd.choice(dirs) / 'x').exists() else None
            elif k == 3: shutil.rmtree(rnd.choice(dirs))
            elif k == 4:
                a, b = rnd.choice(dirs), r / 'target' / f'm{rnd.randrange(9)}'
                if a.exists() and not b.exists(): os.rename(a, b)
            elif k == 5 and files:
                f = rnd.choice(files)
                if f.exists(): s = f.stat(); f.write_text('?' * s.st_size); os.utime(f, ns=(s.st_atime_ns, s.st_mtime_ns))
            else: put(r / f'target/{rnd.randrange(6)}/deep/er/{rnd.randrange(50)}', 'd')
            (r / 'target').mkdir(exist_ok=True)
        want = state(r); w = new(r, f't{turn}'); clean(w); same(state(w), want, f'turn {turn}'); wait_for(r)


@test
@clones
def ready_two_takers():
    r = repo()
    for i in range(300): put(r / f'target/{i}', str(i))
    tree(r, 'ready'); before = state(r)
    ps = [subprocess.Popen([TREE, 'new', f'p{i}'], cwd=r, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for i in range(5)] + [subprocess.Popen([TREE, 'ready'], cwd=r, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)]
    for p in ps: o, e = p.communicate(); same(p.returncode, 0, e)
    for i in range(5): clean(r.parent / f'app-p{i}'); same(state(r.parent / f'app-p{i}'), before)
    wait_for(r)
    for n in range(8):
        ps = [subprocess.Popen([TREE, 'ready'], cwd=r, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for i in range(6)]
        for p in ps: o, e = p.communicate(); same(p.returncode, 0, e)
        same([x for x in os.listdir(r.parent) if 'ready' in x], ['.app-ready'])


# ---- done ----

def refuses(r, name, *words, more=()):
    """Refuses, says why, and changes nothing."""
    w = r.parent / f'app-{name}'; before, trees, refs = state(w), git(r, 'worktree', 'list'), git(r, 'show-ref')
    for a in ([], ['--yes']):
        o = tree(r, 'done', name, *a, *more, ok=False).stdout
        for x in words: assert x in o, f'{x!r} should be said: {o}'
    same(state(w), before); same(git(r, 'worktree', 'list'), trees); same(git(r, 'show-ref'), refs); nothing_left(r.parent)


def goes(r, name, *more):
    w = r.parent / f'app-{name}'; before = state(w); refs = git(r, 'show-ref'); o = tree(r, 'done', name, *more).stdout; assert 'Nothing was done' in o, o; same(state(w), before)
    tree(r, 'done', name, '--yes', *more); assert not w.exists(); assert str(w) not in git(r, 'worktree', 'list'); same(git(r, 'show-ref'), refs, 'every branch stays'); nothing_left(r.parent)


@test
def done_fresh():
    r = repo(); put(r / 'node_modules/x', 'x'); put(r / 'notes.txt', 'my notes'); put(r / 'build/plan.md', 'plan'); before = state(r); w = new(r, 'one'); put(w / 'target/o.o', 'o'); put(w / 'x.log', 'log'); goes(r, 'one'); same(state(r), before)


@test
def done_unsaved():
    r = repo()
    def case(name, f, *words): w = new(r, name); f(w); refuses(r, name, *words)
    case('edit', lambda w: put(w / 'a.txt', 'edit'), 'unsaved changes', 'a.txt')
    case('gone', lambda w: os.unlink(w / 'a.txt'), 'unsaved changes')
    case('staged', lambda w: (put(w / 'a.txt', 'edit'), git(w, 'add', '-A')), 'unsaved changes')
    case('unknown', lambda w: put(w / 'idea/x.txt', 'idea'), 'never told of', 'idea')
    case('notes', lambda w: put(w / 'notes.txt', 'notes'), 'somebody', 'notes.txt')
    case('env', lambda w: put(w / '.env', 'KEY=new'), 'somebody', '.env')
    case('handmade', lambda w: put(w / 'build/PLAN.md', 'plan'), 'build/PLAN.md')
    case('hidden', lambda w: (git(w, 'update-index', '--assume-unchanged', 'a.txt'), put(w / 'a.txt', 'edit')), 'overlook', 'a.txt')
    case('hidden2', lambda w: (git(w, 'update-index', '--skip-worktree', 'a.txt'), put(w / 'a.txt', 'edit')), 'overlook')
    case('locked', lambda w: git(w, 'worktree', 'lock', '--reason', 'mine', str(w)), 'locked: mine')
    case('nested', lambda w: git(w, 'worktree', 'add', '-q', '-b', 'inside', str(w / 'build/in')), 'another worktree')
    def own(w): put(w / 'build/lib/a', 'a'); git(w / 'build/lib', 'init', '-q'); git(w / 'build/lib', 'add', '-A'); git(w / 'build/lib', 'commit', '-qm', 'x')
    case('repo', own, 'repositories of their own', 'build/lib')
    def rebasing(w): put(w / 'a.txt', '1'); git(w, 'commit', '-qam', '1'); git(w, 'checkout', '-qb', 'side', 'main'); put(w / 'a.txt', '2'); git(w, 'commit', '-qam', '2'); git(w, 'rebase', 'reb', ok=False)
    case('reb', rebasing, 'under way')
    tree(r, 'done', 'notes', '--drop', 'notes.txt', '--yes'); assert not (r.parent / 'app-notes').exists()


@test
def done_old_file_moved_in():
    """A file whose times are old, put there later: the time of change tells."""
    r = repo(); w = new(r, 'one'); f = put(r.parent / 'old.txt', 'years of work'); os.utime(f, (1e9, 1e9)); os.rename(f, w / 'notes.txt'); refuses(r, 'one', 'notes.txt')


@test
def done_unreadable():
    r = repo(); w = new(r, 'one'); put(w / 'build/shut/idea.md', 'x'); os.chmod(w / 'build/shut', 0); o = tree(r, 'done', 'one', '--yes', ok=False).stdout; os.chmod(w / 'build/shut', 0o755); assert "can't be read" in o, o; assert (w / 'build/shut/idea.md').exists()


@test
def done_commits():
    r = repo(); w = new(r, 'one'); put(w / 'a.txt', 'mine\n'); git(w, 'commit', '-qam', 'mine'); refuses(r, 'one', '1 commits are only in its branch')
    w = new(r, 'lost', '--detach'); put(w / 'a.txt', 'lost\n'); git(w, 'commit', '-qam', 'lost'); refuses(r, 'lost', 'in no branch'); refuses(r, 'lost', 'in no branch', more=['--unmerged']); git(w, 'branch', 'found', 'HEAD'); goes(r, 'lost')
    head = git(r, 'rev-parse', 'one'); goes(r, 'one', '--unmerged'); same(git(r, 'rev-parse', 'one'), head)
    w = new(r, 'two'); put(w / 'a.txt', 'two\n'); git(w, 'commit', '-qam', 'two'); sha = git(w, 'rev-parse', 'HEAD'); git(w, 'reset', '-q', '--hard', 'main'); goes(r, 'two')
    assert any(sha in f.read_text() for f in (r / '.git/tree-done').iterdir()), 'the number of a commit that was reset away is kept'
    w = new(r, 'three'); put(w / 'a.txt', 'three\n'); git(w, 'commit', '-qam', 'three'); git(r, 'merge', '-q', 'three'); goes(r, 'three')


@test
def done_in_use():
    r = repo(); w = new(r, 'one'); p = subprocess.Popen(['sleep', '100'], cwd=w / 'src')
    try: time.sleep(.1); refuses(r, 'one', f'process {p.pid} works in it')
    finally: p.kill(); p.wait()
    p = subprocess.Popen([sys.executable, '-c', 'import sys, time; f = open(sys.argv[1]); print(1, flush=True); time.sleep(100)', str(w / 'a.txt')], cwd='/', stdout=subprocess.PIPE); p.stdout.readline()
    try: refuses(r, 'one', 'has a file of it open')
    finally: p.kill(); p.wait()
    assert 'you are in it' in tree(w / 'src', 'done', 'one', '--yes', ok=False).stdout; goes(r, 'one')


@test
def done_wrong_name():
    r = repo(); tree(r, 'done', 'nothing', '--yes', ok=False); assert 'main folder' in tree(r, 'done', 'main', '--yes', ok=False).stdout; assert (r / 'a.txt').exists(); tree(r, 'done', str(r), '--yes', ok=False)
    w = new(r, 'one'); shutil.rmtree(w); tree(r, 'done', 'one', '--yes', ok=False); outside = put(r.parent / 'out/file', 'mine'); w = new(r, 'two'); os.symlink(outside.parent, w / 'target'); refuses(r, 'two', 'never told of: target'); os.unlink(w / 'target'); os.makedirs(w / 'target', exist_ok=True); os.symlink(outside.parent, w / 'target/out'); goes(r, 'two'); same(outside.read_text(), 'mine')
    git(r, 'worktree', 'add', '-q', '-b', 'byhand', str(r.parent / 'app-byhand')); goes(r, 'byhand')


@test
def done_submodule():
    s = repo('lib'); r = repo(); git(r, '-c', 'protocol.file.allow=always', 'submodule', 'add', '-q', str(s), 'dep'); git(r, 'commit', '-qm', 'sub'); w = new(r, 'one'); git(w, '-c', 'protocol.file.allow=always', 'submodule', 'update', '--init', '-q'); refuses(r, 'one', 'submodules')


# ---- slim and list ----

@test
@clones
def slim_equal():
    r = repo(); data = os.urandom(2_000_000); a = new(r, 'a'); b = new(r, 'b')
    put(a / 'target/x.o', data); put(b / 'target/x.o', data); put(b / 'target/again.o', data); put(b / 'target/near.o', data[:-1] + bytes([data[-1] ^ 1])); os.chmod(b / 'target/x.o', 0o751); old(b, 1000)
    before = state(a), state(b); o = tree(r, 'slim', 'a', 'b', '--equal').stdout; assert 'Nothing was changed' in o; same((state(a), state(b)), before)
    assert private(b / 'target/x.o') > 0; tree(r, 'slim', 'a', 'b', '--equal', '--yes'); same((state(a), state(b)), before, 'contents, rights and times')
    same([private(b / 'target/x.o'), private(b / 'target/again.o'), private(a / 'target/x.o')], [0, 0, 0]); assert private(b / 'target/near.o') > 0; clean(a); clean(b); nothing_left(r.parent)
    put(a / 'target/x.o', 'new'); same((b / 'target/x.o').read_bytes(), data, 'each stays its own file')


@test
@clones
def slim_leaves_used_folders():
    r = repo(); data = os.urandom(2_000_000); a = new(r, 'a'); b = new(r, 'b'); put(a / 'target/x.o', data); put(b / 'target/x.o', data); inode = (b / 'target/x.o').stat().st_ino, (a / 'target/x.o').stat().st_ino
    ps = [subprocess.Popen(['sleep', '100'], cwd=x) for x in (a, b)]
    try: time.sleep(.1); tree(r, 'slim', 'a', 'b', '--yes'); same(((b / 'target/x.o').stat().st_ino, (a / 'target/x.o').stat().st_ino), inode); assert (a / 'target').exists()
    finally: [p.kill() or p.wait() for p in ps]


@test
def slim_built():
    r = repo(); a = new(r, 'a'); put(a / 'target/x.o', os.urandom(2_000_000)); b = new(r, 'b'); put(b / 'target/x.o', os.urandom(2_000_000)); put(b / 'a.txt', 'unsaved'); c = new(r, 'c'); put(c / 'build/x.o', os.urandom(2_000_000)); put(c / 'build/how.md', 'by hand'); put(r / 'target/m.o', os.urandom(2_000_000))
    before = [state(x) for x in (r, a, b, c)]; tree(r, 'slim', '--all', '--built'); same([state(x) for x in (r, a, b, c)], before)
    tree(r, 'slim', '--all', '--built', '--yes'); assert not (a / 'target').exists(); same([state(x) for x in (r, b, c)], [before[0], *before[2:]]); clean(a); nothing_left(r.parent)


@test
def list_shows():
    r = repo(); a = new(r, 'a'); put(a / 'x', 'x'); put(a / 'a.txt', 'y'); b = new(r, 'b', '--detach'); g = new(r, 'g'); shutil.rmtree(g); p = subprocess.Popen(['sleep', '100'], cwd=b); time.sleep(.1)
    try: o = tree(r, 'list', '--size').stdout
    finally: p.kill(); p.wait()
    row = lambda n: next(l for l in o.splitlines() if l.startswith(n + ' ')); assert re.search(r' 2 +0 ', row('app-a')), o; assert re.search(r' 0 +1 ', row('app-b')), o; assert 'folder is gone' in row('app-g') and 'main folder' in row('app'); assert tree(r, 'list', '--md').stdout.startswith('| folder |')


@test
def help_and_mistakes():
    r = repo(); assert 'tree new NAME' in tree(r, 'help').stdout
    for a in (['nonsense'], ['new'], ['new', 'a', '--what'], ['done'], ['slim'], ['list', 'nobody'], ['new', 'a', '--from', 'nowhere'], ['new', 'a', '--like', 'nobody'], ['new', 'a', '--at', '/nowhere/x']): assert tree(r, *a, ok=False).stderr.startswith('tree: '), a
    for c in ('new', 'list', 'done', 'slim', 'ready'): tree(r, c, '--help')
    same(len(git(r, 'worktree', 'list').splitlines()), 1)


@test
def done_against_a_writer():
    """Somebody writes while the folder goes: either it stays with everything, or nothing had been written."""
    import threading
    r = repo(); stayed = 0
    for turn in range(16):
        w = new(r, f'w{turn}'); written, stop = {}, threading.Event()
        def write():
            time.sleep(turn * .03); i = 0
            while not stop.is_set():
                f = w / ('src' if i % 2 else 'target') / f'idea{i}.md'
                try: f.write_text(str(i)); written[f] = str(i)
                except OSError: pass
                i += 1; time.sleep(.004)
        (w / 'target').mkdir(exist_ok=True); t = threading.Thread(target=write); t.start()
        try: o = tree(r, 'done', f'w{turn}', '--yes', ok=None)
        finally: stop.set(); t.join()
        if o.returncode:
            stayed += 1; assert w.exists(), o.stdout + o.stderr
            for f, x in written.items(): same(f.read_text(), x)
            git(w, 'status')
        else: assert not w.exists() and not written, (o.stdout, list(written)[:3])
        nothing_left(r.parent)
    assert stayed, 'the writer never came first'


@test
def done_cut_off():
    """Killed at any moment, done leaves the folder whole where it was, whole beside it, or gone after the second look."""
    r = repo(); aside = 0
    for i in range(2000): put(r / f'node_modules/{i % 50}/{i}.js', str(i))
    for turn in range(24):
        w = new(r, f'k{turn}'); before = state(w)
        p = subprocess.Popen([TREE, 'done', f'k{turn}', '--yes'], cwd=r, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if turn % 3 == 0: time.sleep(.05 + .02 * turn)
        else:  # in the middle of it: from the move on
            while p.poll() is None and not any('-gone-' in n for n in os.listdir(r.parent)): pass
            time.sleep(.012 * (turn - 1))
        p.kill(); p.wait(); time.sleep(.2); assert git(r, 'rev-parse', f'k{turn}')
        if w.exists(): same(state(w), before); clean(w); continue
        for n in [n for n in os.listdir(r.parent) if n.startswith('.tree-')]:
            aside += 1; o = tree(r, 'list').stdout; assert 'to have it back' in o and n in o, o
            if state(r.parent / n) == before:
                # Git's note of the place may be the new one already: always here, as that is rarely hit. What is printed must do.
                note = r / f'.git/worktrees/app-k{turn}/gitdir'; assert note.exists(); note.write_text(f'{r.parent / n}/.git\n')
                line = next(l for l in o.splitlines() if 'to have it back: ' in l and n in l); subprocess.run(['sh', '-c', line.split('to have it back: ')[1]], check=True, capture_output=True, env=ENV)
                assert str(w) + '\n' in git(r, 'worktree', 'list', '--porcelain') and 'prunable' not in git(r, 'worktree', 'list', '--porcelain'); clean(w); same(state(w), before); goes(r, f'k{turn}')
            else: shutil.rmtree(r.parent / n)  # git was removing it, after the second look
    assert aside, 'never caught in the middle'


@test
@clones
def new_with_filters():
    """Files whose bytes on disk aren't the ones git keeps."""
    r = repo(files={'a.txt': 'a\n', 'x.up': 'loud\n', '.gitattributes': '*.up filter=up\n*.crlf text eol=crlf\n', 'w.crlf': 'one\ntwo\n'}); git(r, 'config', 'filter.up.clean', 'tr A-Z a-z'); git(r, 'config', 'filter.up.smudge', 'tr a-z A-Z')
    os.unlink(r / 'x.up'); os.unlink(r / 'w.crlf'); git(r, 'checkout', '--', '.'); same((r / 'x.up').read_text(), 'LOUD\n'); same((r / 'w.crlf').read_bytes(), b'one\r\ntwo\r\n')
    w = new(r, 'one'); clean(w); same(state(w), state(r)); old(r); w = new(r, 'two'); clean(w); same(state(w), state(r)); put(r / 'x.up', 'EDIT\n'); w = new(r, 'three'); clean(w); same((w / 'x.up').read_text(), 'LOUD\n'); goes(r, 'three')


@test
def new_sparse():
    r = repo(files={'a.txt': 'a\n', 'in/b': 'b\n', 'out/c': 'c\n'}); git(r, 'sparse-checkout', 'set', 'in'); assert not (r / 'out/c').exists(); before = state(r); w = new(r, 'one'); clean(w); same(state(r), before); same((w / 'in/b').read_text(), 'b\n'); git(w, 'sparse-checkout', 'disable'); clean(w); same((w / 'out/c').read_text(), 'c\n'); goes(r, 'one')


@test
def two_done_at_once():
    r = repo()
    for turn in range(6):
        w = new(r, f'x{turn}'); ps = [subprocess.Popen([TREE, 'done', f'x{turn}', '--yes'], cwd=r, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for _ in range(3)]; outs = [p.communicate()[0] for p in ps]
        assert sum(p.returncode == 0 for p in ps) <= 1 and all(p.returncode in (0, 1) for p in ps), outs
        if w.exists(): clean(w); tree(r, 'done', f'x{turn}', '--yes')  # each saw the others at work there
        assert not w.exists(); nothing_left(r.parent); assert git(r, 'rev-parse', f'x{turn}'); assert f'/app-x{turn} ' not in git(r, 'worktree', 'list')


@test
@clones
def patterns_for_what_is_inside():
    """build/* and **/gen/*.o: the folders themselves aren't ignored, only what is in them."""
    r = repo(ignore='build/*\n!build/keep\n**/gen/*.o\n*.tmp.d\n'); put(r / 'build/keep', 'k'); git(r, 'add', '-A'); git(r, 'commit', '-qm', 'k'); put(r / 'build/x.o', 'o'); put(r / 'build/deep/er/y.o', 'o'); put(r / 'src/gen/z.o', 'z'); put(r / 'lib/gen/z.o', 'z'); put(r / 'src/gen/not-ignored', 'n'); put(r / 'all/ignored/x.tmp.d', 'd')
    before = state(r); w = new(r, 'one'); clean(w); same(state(w), {k: v for k, v in before.items() if not k.startswith('src/gen/')}, 'a folder with unsaved files stays away whole'); goes(r, 'one')
    w = new(r, 'two'); put(w / 'build/PLAN.md', 'plan'); refuses(r, 'two', 'build/PLAN.md'); os.unlink(w / 'build/PLAN.md'); put(w / 'lib/gen/plan.txt', 'by hand'); refuses(r, 'two', 'never told of: lib')


@test
@clones
def ready_with_paths():
    """A prepared clone knows which texts name the source, and learns of new ones."""
    r = repo(); put(r / 'build/one/CMakeCache.txt', f'dir={r}\n'); put(r / 'build/one/a.txt', f'x {r}/a.txt'); put(r / 'build/one/b.txt', 'nothing'); put(r / 'build/one/sub/c.txt', 'nothing')
    old(r); tree(r, 'ready'); put(r / 'build/one/b.txt', f'now {r}/b'); put(r / 'build/one/a.txt', 'no more'); put(r / 'build/one/sub/new.txt', f'-I{r}/inc'); put(r / 'build/two/build.ninja', f'root={r}\n'); put(r / 'build/two/deep/t.txt', f'{r}'); put(r / 'build/one/sub/two/t.txt', f'{r}')
    w = new(r, 'one'); texts = {k: (w / k).read_text() for k in state(w) if k.startswith('build/')}; want = {k: (r / k).read_text().replace(str(r), str(w)) for k in state(r) if k.startswith('build/')}; same(texts, want); same((w / 'build/one/a.txt').read_text(), 'no more')
    for k in texts: same((w / k).stat().st_mtime_ns // 1000, (r / k).stat().st_mtime_ns // 1000, k)


@test
def done_deep_and_wide():
    """Nothing is overlooked in deep folders, big ones, long names; a path too long for the system keeps the worktree."""
    r = repo(); w = new(r, 'one')
    for i in range(3000): put(w / f'target/wide/{i:04}' / 'x.o', '')
    d = w / 'target'
    for i in range(60): d = d / f'd{i}'
    put(w / 'elsewhere/notes.txt', 'mine'); refuses(r, 'one', 'elsewhere/notes.txt'); shutil.rmtree(w / 'elsewhere')
    o = os.getcwd()
    try:
        os.chdir(w / 'target')
        for i in range(24): os.mkdir('n' * 200); os.chdir('n' * 200)  # longer than any system's paths
        Path('notes.txt').write_text('mine')
    finally: os.chdir(o)
    out = tree(r, 'done', 'one', '--yes', ok=None); deep = subprocess.run([sys.executable, '-c', 'import os\nfor i in range(24): os.chdir("n" * 200)\nprint(open("notes.txt").read(), end="")'], cwd=w / 'target', capture_output=True, text=True).stdout if w.exists() else ''
    assert out.returncode and deep == 'mine' and "can't be read" in out.stdout, out.stdout + out.stderr
    subprocess.run(['rm', '-rf', 'target'], cwd=w); goes(r, 'one')


@test
@clones
def ready_by_itself():
    """From 20,000 files on the next clone is prepared without being asked for, unless somebody said never."""
    r = repo(); spare = r.parent / '.app-ready'; new(r, 'small'); time.sleep(.5); assert not spare.exists(), 'a small project needs none'
    for i in range(20100): put(r / f'node_modules/{i // 200}/{i}', '')
    new(r, 'plain', '--plain'); time.sleep(.5); assert not [n for n in os.listdir(r.parent) if '-ready' in n]
    dead = subprocess.Popen(['true']); dead.wait(); put(r.parent / f'.app-ready.{dead.pid}/body/x', 'cut off'); put(r.parent / '.app-ready.mine/x', 'not ours')
    o = tree(r, 'new', 'one').stderr; assert 'in the background' in o, o; assert not spare.exists(), 'tree new waited for the next clone'
    for _ in range(600):
        if spare.exists(): break
        time.sleep(.1)
    assert spare.exists() and not (r.parent / f'.app-ready.{dead.pid}').exists() and (r.parent / '.app-ready.mine/x').exists()
    put(r / 'node_modules/3/600', 'changed'); before = state(r); w = new(r, 'two'); clean(w); same(state(w), before)
    tree(r, 'ready', '--off'); time.sleep(3)
    for _ in range(600):
        if not [n for n in os.listdir(r.parent) if n.startswith('.app-ready') and n != '.app-ready.mine']: break
        time.sleep(.1)
    assert not spare.exists(); assert 'in the background' not in tree(r, 'new', 'three').stderr; time.sleep(1); assert not spare.exists(), 'never means never'
    tree(r, 'ready'); assert spare.exists(); w = new(r, 'four'); clean(w); same(state(w), before)


@test
def new_when_nothing_must_be_written():
    """The quick way, without git writing: only when the source is just what its commit says."""
    r = repo(); w = new(r, 'one'); clean(w); same(git(w, 'ls-files', '-s'), git(r, 'ls-files', '-s')); put(r / 'a.txt', 'staged\n'); git(r, 'add', '-A'); w = new(r, 'two'); clean(w); same((w / 'a.txt').read_text(), 'a\n'); git(r, 'reset', '-q', '--hard')
    git(r, 'branch', 'side'); put(r / 'a.txt', 'more\n'); git(r, 'commit', '-qam', 'more'); time.sleep(1.1); git(r, 'status'); w = new(r, 'side'); clean(w); same((w / 'a.txt').read_text(), 'a\n'); same(git(w, 'rev-parse', 'HEAD'), git(r, 'rev-parse', 'side')); w = new(r, 'last'); clean(w); same((w / 'a.txt').read_text(), 'more\n'); goes(r, 'last')


@test
@clones
def new_beside_a_big_unknown_folder():
    """An untracked folder isn't cloned, so nothing in it is looked at, whatever git ignores there."""
    r = repo(); put(r / 'target/x.o', 'x'); trace = r.parent / 'trace'
    def visited(*a): trace.unlink(missing_ok=True); o = tree(r, 'new', *a, env={'GIT_TRACE2_EVENT': str(trace)}); return sum(int(x) for x in re.findall(r'"directories-visited","value":"(\d+)"', trace.read_text())), o.stderr
    n0, before = visited('before')
    for i in range(50_000): put(r / f'theirs/d{i // 100}/{i}.{"log" if i % 5 else "txt"}', 'x')
    for n in ('theirs/.env', 'theirs/d1/.env', 'theirs/d2/node_modules/x/i.js', 'theirs/d3/key.pem', 'theirs/d4/target/y.o'): put(r / n, 'KEY=1')
    git(r / 'theirs/d5', 'init', '-q')
    n1, after = visited('after'); assert n1 <= n0 + 10, f'git looked into {n1} folders, {n0} before'
    lines = lambda s: [l for l in s.splitlines() if 'ready in' not in l]; same([l for l in lines(after) if l not in lines(before)], ['  not brought, not saved in git: theirs'])
    w = r.parent / 'app-after'; assert not (w / 'theirs').exists() and (w / 'target/x.o').exists(); clean(w)
    n2, o = visited('secrets', '--secrets'); assert not (r.parent / 'app-secrets/theirs').exists() and '.env' not in o, o


def on_a_disk_that_cannot_share(at):
    """Sources written by git, everything else left out and named; with --copy all of it, in whole copies."""
    r = repo(files={'a.txt': 'a\n', 'src/b.txt': 'b\n', 'src/deep/c.txt': 'c\n'}, ignore='node_modules/\nbuild/\ntarget/\n.env\n*.log\n')
    put(r / 'node_modules/m/i.js', 'i'); os.symlink('m', r / 'node_modules/link'); put(r / 'target/x.o', 'o' * 9000); put(r / 'target/.env', 'KEY=1'); put(r / '.env', 'KEY=1'); put(r / 'some.log', 'log'); put(r / 'build/CMakeCache.txt', f'dir={r}/build\n'); put(r / 'mine.txt', 'mine')
    old(r); os.chmod(r / 'target/x.o', 0o751); before = state(r); sources = {k: v[:2] for k, v in before.items() if k in ('a.txt', 'src/b.txt', 'src/deep/c.txt', '.gitignore')}; plain = lambda w: {k: v[:2] for k, v in state(w).items()}
    o = tree(r, 'new', 'one', '--at', str(at / 'one')).stderr; w = at / 'one'; clean(w); same(plain(w), sources, 'the sources and nothing else')
    named = ' '.join(l for l in o.splitlines() if "can't share blocks" in l and '--copy' in l)
    for n in ('node_modules', 'target', 'build', 'some.log'): assert n in named, o
    assert 'secrets: ' in o and '.env' in o and 'not saved in git: mine.txt' in o and 'brought along' not in o, o
    o = tree(r, 'new', 'two', '--at', str(at / 'two'), '--copy').stderr; w = at / 'two'; clean(w); got = state(w)
    for k, v in before.items():
        if k in ('mine.txt', '.env', 'target/.env'): assert k not in got, k
        elif k == 'build/CMakeCache.txt': same((w / k).read_text(), f'dir={w}/build\n')
        elif k in sources: same(got[k][:2], v[:2], k)
        elif v[0] == 'link': same(got[k], v, k)
        else: same((*got[k][:2], got[k][2] // 10**9), (*v[:2], v[2] // 10**9), k)
    assert 'brought along' in o and '.env' in o, o; same(set(got) - set(before), set())
    w = Path(tree(r, 'new', 'three', '--at', str(at / 'three'), '--copy', '--secrets').stdout.strip()); same((w / '.env').read_text(), 'KEY=1'); same((w / 'target/.env').read_text(), 'KEY=1')
    put(r / 'a.txt', 'two\n'); git(r, 'commit', '-qam', 'two'); w = Path(tree(r, 'new', 'four', '--at', str(at / 'four'), '--from', 'HEAD~1', '--copy').stdout.strip()); clean(w); same((w / 'a.txt').read_text(), 'a\n'); same((w / 'target/x.o').stat().st_size, 9000); same(state(r)['target/x.o'], before['target/x.o'])
    put(at / 'two/idea.txt', 'idea'); tree(r, 'done', 'two', '--yes', ok=False); assert (at / 'two/idea.txt').exists()
    for n in ('one', 'three', 'four'): tree(r, 'done', str(at / n), '--yes'); assert not (at / n).exists()
    same(len(git(r, 'worktree', 'list').splitlines()), 2); nothing_left(at)
    return r


@test
def without_shared_blocks():
    if SHARES: return print('   this disk shares blocks: see other_disk')
    at = TOP / test.now / 'at'; at.mkdir(); r = on_a_disk_that_cannot_share(at); assert "can't share blocks" in tree(r, 'ready', ok=False).stderr; same([n for n in os.listdir(r.parent) if 'ready' in n], [])


@test
def new_when_git_fails_halfway():
    """git worktree add makes the branch first: when the folder then fails, this call's branch goes, and no other."""
    r = repo(); git(r, 'branch', 'mine'); put(r / '.git/worktrees', 'in the way'); refs = git(r, 'show-ref'); before = state(r)
    for a in (['fresh'], ['mine'], ['third', '--from', 'mine']): assert 'worktrees' in tree(r, 'new', *a, ok=False).stderr; same(git(r, 'show-ref'), refs, a)
    same(state(r), before); same(os.listdir(r.parent), ['app']); os.unlink(r / '.git/worktrees'); clean(new(r, 'fresh')); clean(new(r, 'mine'))
    refs = git(r, 'show-ref'); tree(r, 'new', 'fresh', '--at', str(r.parent / 'elsewhere'), ok=False); same(git(r, 'show-ref'), refs); assert not (r.parent / 'elsewhere').exists()


@test
def new_when_another_makes_the_branch_first():
    """Between the look and git's own try somebody makes the same branch, at the same commit: it stays, in any language."""
    r = repo(); real = shutil.which('git'); own = r.parent / 'bin'; put(own / 'git', f'''#!/bin/sh
case "$*" in *"update-ref"*) {real} -C {r} branch raced;; esac
exec {real} "$@"
'''); os.chmod(own / 'git', 0o755)
    for language in ({}, {'LC_ALL': 'de_DE.UTF-8', 'LANGUAGE': 'de'}):
        tree(r, 'new', 'raced', ok=False, env={'PATH': f'{own}:{ENV["PATH"]}', **language}); assert git(r, 'rev-parse', '-q', '--verify', 'refs/heads/raced'), language
        same(sorted(os.listdir(r.parent)), ['app', 'bin']); git(r, 'branch', '-D', 'raced')


@test
def new_beside_a_half_written_entry():
    """Another git worktree add is in the middle of its entry: wait for it. One that stays like that is said, nothing is left."""
    r = repo(); git(r, 'worktree', 'add', '-q', '-b', 'other', str(r.parent / 'other')); half = r / '.git/worktrees/other/commondir'; whole = half.read_text(); half.write_text('')
    p = subprocess.Popen([TREE, 'new', 'late'], cwd=r, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True); time.sleep(0.5); half.write_text(whole)
    o, e = p.communicate(); same(p.returncode, 0, e); clean(r.parent / 'app-late'); half.write_text('')
    tree(r, 'new', 'never', ok=False); half.write_text(whole); assert 'never' not in git(r, 'show-ref') + git(r, 'worktree', 'list'); same(sorted(os.listdir(r.parent)), ['app', 'app-late', 'other'])


# ---- slow ones ----

def made_disk(name, size, kind):
    """An empty folder on a disk of its own, or None where nobody gave one."""
    if not MAC: at = os.environ.get({'small': 'TREE_SMALL_DISK', 'other': 'TREE_OTHER_DISK'}[name]); return Path(at).resolve() if at else print(f'   no {name} disk was given')
    img = TOP / f'{name}.sparseimage'; at = TOP / name; at.mkdir()
    subprocess.run(['hdiutil', 'create', '-size', size, '-type', 'SPARSE', '-fs', kind, '-volname', f'tree{name}', str(img)], check=True, capture_output=True); subprocess.run(['hdiutil', 'attach', str(img), '-nobrowse', '-mountpoint', str(at)], check=True, capture_output=True)
    return at


def give_back(at):
    if MAC: subprocess.run(['hdiutil', 'detach', str(at), '-force'], capture_output=True)

@big
def full_disk():
    at = made_disk('small', '140m', 'APFS')
    if not at: return
    try:
        r = repo(under=at)
        for i in range(20000): put(r / f'node_modules/{i // 100}/{i}', 'x')
        put(r / 'a.txt', 'second'); git(r, 'commit', '-qam', 's'); before = state(r); refs = git(r, 'show-ref')
        with open(at / 'fill', 'wb') as f:
            try:
                while True: f.write(os.urandom(1 << 20)); f.flush()
            except OSError: pass
        for i in range(12):
            o = tree(r, 'new', f'n{i}', ok=None)
            if o.returncode: break
            clean(at / f'app-n{i}')
        assert o.returncode, 'the disk never got full'; assert 'full' in o.stderr or 'space' in o.stderr or 'free on this disk' in o.stderr, o.stderr; assert not (at / f'app-n{i}').exists(); same(state(r), before); assert f'n{i}' not in git(r, 'branch'); nothing_left(at)
        same(len(git(r, 'worktree', 'list').splitlines()), i + 1); same([n for n in os.listdir(r / '.git') if n.startswith('tree-')], []); assert f'app-n{i}' not in (os.listdir(r / '.git/worktrees') if (r / '.git/worktrees').exists() else [])
    finally: give_back(at)


@big
def other_disk():
    at = made_disk('other', '100m', 'HFS+')
    if not at: return
    try: on_a_disk_that_cannot_share(at)
    finally: give_back(at)


@big
@clones
def many_files():
    r = repo()
    for i in range(100_000): put(r / f'node_modules/p{i // 4000}/q{i // 400}/r{i // 40}/{i}.js', 'x' * (i % 900))
    old(r)
    for what in ('plain', 'prepared'):
        if what == 'prepared': tree(r, 'ready')
        for i in range(3): t = time.time(); o = tree(r, 'new', f'{what}{i}', '--time', *(['--plain'] if what == 'plain' else [])); print('  ', what, f'{time.time() - t:.2f} s from outside,', o.stderr.splitlines()[-1] if 'ready in' not in o.stderr else re.search(r'ready in .*? s', o.stderr)[0]); clean(r.parent / f'app-{what}{i}'); what == 'prepared' and wait_for(r)


def main():
    failed = 0; todo = [t for t in TESTS + (BIGS if BIG else []) if not ONLY or any(o in t.__name__ for o in ONLY)]
    if not SHARES: print('this disk can\'t share blocks, left out:', ', '.join(t.__name__ for t in todo if hasattr(t, 'clones'))); todo = [t for t in todo if not hasattr(t, 'clones')]
    for t in todo:
        test.now = t.__name__; (TOP / t.__name__).mkdir(); start = time.time()
        try: t(); print(f'ok      {t.__name__}  {time.time() - start:.1f} s', flush=True)
        except Exception as e:
            import traceback
            failed += 1; print(f'FAILED  {t.__name__}: {traceback.format_exc(limit=-3)}', flush=True)
    print(f'{len(todo) - failed} of {len(todo)} passed')
    for d, dirs, names in os.walk(TOP): len(d) < 900 and [os.chmod(os.path.join(d, x), 0o700) for x in dirs if not os.path.islink(os.path.join(d, x))]
    if not failed: shutil.rmtree(TOP, ignore_errors=True)
    else: print(f'what they left is in {TOP}')
    sys.exit(bool(failed))


if __name__ == '__main__': main()
