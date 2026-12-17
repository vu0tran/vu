"""Check CI scheduling without installing toolchains or compiling fixtures."""
import collections
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import ci_cache
import ci_matrix

HERE = Path(__file__).resolve().parent


class GateTests(unittest.TestCase):
    def test_all_suites_and_shards_once(self):
        source = (HERE / 'gate.sh').read_text()
        report = re.search(r'for s in (run_selfhost\.sh.*?); do', source, re.S)[1]
        suites = set(re.findall(r'run_\w+\.sh', report))
        for count in (1, 2, 4, 8, 16, 24, 64):
            with self.subTest(parts=count):
                command = [sys.executable, HERE / 'gate_plan.py', '--all', '--json', '--parts', str(count)]
                plan = json.loads(subprocess.check_output(command))['include']
                self.assertLessEqual(len(plan), count)
                groups = collections.defaultdict(list)
                for row in plan:
                    for unit in row['suites'].split():
                        name, _, shard = unit.partition('@')
                        groups[name].append(shard or '1of1')
                self.assertEqual(set(groups), suites)
                for name, shards in groups.items():
                    n = len(shards)
                    self.assertCountEqual(shards, [f'{i+1}of{n}' for i in range(n)], name)

    def test_planned_tools(self):
        required = {
            'ziglang': {'wasm', 'macos'}, 'wasmtime': {'wasm'},
            'django': {'auth'}, 'stripe': {'stripe'}, 'aiosmtpd': {'mail'},
            'boto3': {'s3', 'saas'}, 'moto[server]': {'s3', 'saas'},
            'websockets': {'ws', 'web_sockets'}, 'httpx': {'h2'},
            'h2': {'sse', 'http_client', 'h2'}, 'hpack': {'http_client', 'h2'},
        }
        for count in (1, 16, 64):
            planned = json.loads(subprocess.check_output([
                sys.executable, HERE / 'gate_plan.py', '--all', '--json',
                '--parts', str(count)]))['include']
            for job in planned:
                units = {s[4:].split('.sh')[0] for s in job['suites'].split()}
                self.assertEqual(job['cross'], 'arm64' in units)
                self.assertCountEqual(job['wheels'].split(),
                                      [k for k, need in required.items() if need & units])

    def test_regular_ci(self):
        full = set(ci_matrix.FULL)
        portable = full - {'split', 'split2', 'split3', 'services'}
        for event in ('push', 'pull_request', 'workflow_dispatch'):
            jobs = ci_matrix.matrix(event, 'all', False)
            mac = portable if event == 'pull_request' else full
            expected = {ci_matrix.LINUX: full, ci_matrix.ARM: portable, ci_matrix.MAC: mac - {'fetch'}}
            for image, wanted in expected.items():
                groups = []
                for row in jobs:
                    if row['os'] != image:
                        continue
                    if row['group'].startswith('targeted') or row['group'] in ('core', 'fetch'):
                        groups.append(row['group'])
                    if row['split']:
                        groups.append(row['split'])
                    groups.extend(g for g in ('mcp', 'services') if row[g])
                    if event != 'push':
                        self.assertEqual(row['name'], row['group'])
                self.assertCountEqual(groups, wanted)
        self.assertEqual(len(ci_matrix.matrix('push', 'all', False)), 23)
        self.assertEqual(len(ci_matrix.matrix('pull_request', 'all', False)), 24)
        self.assertEqual(len(ci_matrix.matrix('workflow_dispatch', 'all', False)), 28)
        self.assertEqual(ci_matrix.matrix('pull_request', '[]', True), [])
        self.assertEqual(ci_matrix.matrix('pull_request', 'all', True),
                         [ci_matrix.job(ci_matrix.LINUX, 'core')])
        self.assertEqual(len(ci_matrix.matrix('pull_request', '["core"]', False)), 3)

    def test_gate_reports(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            tests = base / 'tests'
            tests.mkdir()
            (base / 'compiler/rt').mkdir(parents=True)
            (base / 'compiler/vuc').touch(mode=0o755)
            (tests / 'gate.sh').write_bytes((HERE / 'gate.sh').read_bytes())
            log = tests / 'calls'
            for name in ('run_arm64.sh', 'run_split.sh', 'run_targeted.sh', 'run_fmt.sh', 'run_path.sh', 'run_ffi.sh'):
                script = tests / name
                script.write_text("""#!/bin/sh
echo "$SHARD $VU_TARGETED_JOBS" >> calls
echo "$SHARD $VU_ARM64_JOBS $VU_DIFF_JOBS" >> workers
case "$RESULT" in
  skip) echo '0 passed, 0 failed (skipped: missing)' ;;
  fail) echo '0 passed, 1 failed'; exit 1 ;;
  *) echo '2 passed, 0 failed' ;;
esac
""")
                script.chmod(0o755)

            def run(units, result='pass', workers=''):
                log.write_text('')
                (tests / 'workers').write_text('')
                env = dict(os.environ, GATE_JOBS='4', VU_CACHE='', GATE_SUITES=units,
                           VU_TARGETED_JOBS=workers, VU_ARM64_JOBS='', VU_DIFF_JOBS='', RESULT=result, GATE_NO_SKIPS='1')
                p = subprocess.run(['bash', tests / 'gate.sh'], env=env, capture_output=True, text=True)
                self.assertEqual(p.returncode, int(result != 'pass'), p.stdout + p.stderr)
                return log.read_text().splitlines(), p.stdout

            for name in ('run_arm64.sh', 'run_split.sh'):
                self.assertEqual(len(run(name)[0]), 1)
                units = f'{name}@1of2 {name}@2of2'
                calls, report = run(units)
                self.assertCountEqual(calls, ['1/2 2', '2/2 2'])
                self.assertIn('4 passed', report)
                run(units, 'fail')
                run(units, 'skip')
            self.assertEqual(run('run_targeted.sh@1of5')[0], ['1/5 4'])
            self.assertEqual(run('run_targeted.sh@1of5', workers='3')[0], ['1/5 3'])

            waves = 'run_targeted.sh@1of4 run_fmt.sh run_path.sh'
            calls, _ = run(waves)
            self.assertEqual(calls[-1], '1/4 4')
            self.assertCountEqual(calls[:-1], [' 4', ' 4'])
            run(waves, 'fail')

            mixed = 'run_arm64.sh@2of3 run_fmt.sh run_path.sh run_ffi.sh'
            calls, _ = run(mixed)
            self.assertEqual(calls[-1], '2/3 4')
            self.assertEqual(calls[:-1], [' 4', ' 4', ' 4'])
            self.assertIn('2/3 4 4', (tests / 'workers').read_text().splitlines())
            run(mixed, 'fail')

    def test_binary_cache(self):
        self.assertEqual(ci_cache.allowance(0), 128 * 1024 ** 2)
        self.assertEqual(ci_cache.allowance(8_000_000_000), 0)
        self.assertEqual(ci_cache.allowance(-1), 0)
        self.assertLessEqual(ci_cache.allowance(6_000_000_000) * 44, 2_000_000_000)
        with patch.dict(os.environ, GITHUB_REPOSITORY='owner/repo'), \
             patch('ci_cache.subprocess.check_output', return_value='unavailable'):
            self.assertEqual(ci_cache.budget(), 0)
        with tempfile.TemporaryDirectory(prefix='store with spaces ') as parent:
            temp = Path(parent)
            archive = temp / 'vu-binaries'
            archive.mkdir()
            (archive / ('a' * 64)).write_text('binary')
            (archive / ('a' * 64)).chmod(0o755)
            store = temp / 'vu-builds'
            with patch.dict(os.environ, GITHUB_ENV=str(temp / 'env')):
                ci_cache.start(temp)
            self.assertEqual((temp / 'env').read_text(), f'VU_CACHE={store}\n')
            self.assertEqual((store / ('a' * 64)).read_text(), 'binary')
            (store / 'system').write_text('test')
            (store / 'builds.list').write_text('private')
            (store / ('b' * 64)).symlink_to(temp / 'env')
            (store / ('c' * 64)).write_bytes(bytes(4096))
            (store / ('c' * 64)).chmod(0o755)
            (store / ('d' * 64)).write_text('not executable')
            self.assertFalse(ci_cache.cache_entry(store / ('d' * 64)))
            self.assertEqual(ci_cache.stage(temp, 0), 0)
            size = ci_cache.stage(temp, 5000)
            self.assertTrue(0 < size <= 5000)
            self.assertCountEqual([p.name for p in archive.iterdir()], ['a' * 64, 'system'])

    def test_differential(self):
        # Shard two has one output test, its arguments and four binaries.
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            for directory in ('valid', 'targeted', 'json', 'cache'):
                (base / directory).mkdir()
            script = base / 'run_differential.sh'
            script.write_bytes((HERE / script.name).read_bytes())
            script.chmod(0o755)
            (base / 'valid/empty.vu').touch()
            (base / 'json/gen.py').touch()
            (base / 'targeted/a.vu').write_text('# attack: stub\n# expect: output yes\n# args: one two\n')
            (base / 'targeted/b.vu').write_text('# attack: stub\n# expect: reject no\n')

            def install(name, body):
                path = base / name
                path.write_text('#!/bin/bash\n' + body)
                path.chmod(0o755)

            install('vu', r'''
echo "$CC $*" >> builds
while (($#)); do
  case "$1" in
    -o) shift; out=$1 ;;
    --emit-c) shift; [ "$MODE" = no-c ] || echo "$MODE" > "$1" ;;
  esac
  shift
done
[ "$MODE:$CC" != build:clang ] || exit 1
printf '#!/bin/bash\necho "$*"\n' > "$out"
if [ "$MODE:$CC" = mismatch:clang ]; then echo 'echo wrong' >> "$out"; fi
chmod +x "$out"
''')
            install('gcc', r'''
if [ "$1" = --version ]; then echo stub; exit 0; fi
echo "$MODE" >> audits
if [ "$MODE" = error ]; then echo 'error: bad C' >&2; exit 1; fi
if [ "$MODE" = warn ]; then echo 'warning: check' >&2; fi
''')
            install('timeout', r'''
if [ "$MODE" = timeout ]; then exit 124; fi
shift
[ "$2 $3" = 'one two' ] || { echo 'missing args' >> "$LOG"; exit 2; }
exec "$@"
''')

            def run(mode):
                env = dict(os.environ, PATH=str(base) + os.pathsep + os.environ['PATH'],
                           MODE=mode, LOG=str(base / 'errors'), SHARD='2/10', CC='',
                           VU=str(base / 'vu'), VU_CACHE=str(base / 'cache'), VU_DIFF_JOBS='1')
                return subprocess.run([script], env=env, capture_output=True, text=True, timeout=20)

            for _ in range(2):
                result = run('pass')
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn('1 identical', result.stdout)
            builds = (base / 'builds').read_text().splitlines()
            self.assertEqual(len(builds), 8)
            self.assertTrue(builds[0].startswith('gcc build targeted/a.vu --emit-c'))
            self.assertTrue(builds[2].startswith('clang build targeted/a.vu'))
            self.assertEqual((base / 'audits').read_text().splitlines(), ['pass'])
            self.assertFalse((base / 'errors').exists())
            for mode in ('error', 'error', 'warn', 'warn', 'no-c', 'build', 'mismatch', 'timeout'):
                result = run(mode)
                self.assertEqual(result.returncode, 1, (mode, result.stdout, result.stderr))
            audits = (base / 'audits').read_text().splitlines()
            self.assertEqual(audits.count('error'), 2)
            self.assertEqual(audits.count('warn'), 2)
            install('xargs', 'cat >/dev/null')
            self.assertEqual(run('missing').returncode, 1)

    def test_clean_audits_only(self):
        with tempfile.TemporaryDirectory() as root:
            for version, value, allowed in ((6, b'0\n', True), (5, b'0\n', False),
                                            (6, b'1\n', False), (6, b'', False)):
                p = Path(root) / (f'audit{version}-' + 'a' * 64)
                p.write_bytes(value)
                self.assertEqual(ci_cache.cache_entry(p), allowed)

    def test_targeted_shards(self):
        from targeted_shard import cksum
        for data in [b'', b'a', b'targeted/10_args.vu', bytes(range(256)), b'x' * 1025]:
            ref = subprocess.check_output(['cksum'], input=data)
            self.assertEqual(cksum(data), int(ref.split()[0]))
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            (base / 'targeted').mkdir()
            runner = base / 'run_targeted.sh'
            runner.write_bytes((HERE / runner.name).read_bytes())
            fast = base / 'targeted_shard.py'
            fast.write_bytes((HERE / fast.name).read_bytes())
            fake = base / 'vu'
            fake.write_text(r"""#!/bin/sh
case "$2" in
  *reject*) echo 'bad code' >&2; exit 1 ;;
  *timed*) echo 'vu: front end 1 ms' >&2; exit 0 ;;
esac
for exe do :; done
cat > "$exe" <<'END'
#!/bin/sh
printf '  %s\\t %s  \n' "$1" "$2"
END
chmod +x "$exe"
""")
            fake.chmod(0o755)
            for i, name in enumerate(('reject', 'args', 'timed', 'more')):
                spec = {'reject': 'reject bad code', 'timed': 'compile 9999'}.get(
                    name, r'output   a\t b  ')
                (base / f'targeted/{i}_{name}.vu').write_text(
                    f'# attack: {name}\n# expect: {spec}\n# args: a b\n')

            def run(shard, **extra):
                env = dict(os.environ, VU=str(fake), ONLY='*', SHARD=shard,
                           VU_TARGETED_JOBS='2', VU_TARGETED_POOL='0')
                return subprocess.run(['sh', runner], env=dict(env, **extra),
                                      capture_output=True, text=True, timeout=20)
            expected = sorted(f'targeted/{p.name}' for p in (base / 'targeted').iterdir())
            chunks = []
            for shard in ('1/3', '2/3', '3/3'):
                result = run(shard)
                self.assertEqual(result.returncode, 0, (result.stdout, result.stderr))
                chunks.append(result.stdout)
            self.assertCountEqual(re.findall(r'^ok    (.*)$', ''.join(chunks), re.M), expected)
            for shard in ('1/0', '3/2', '0/4', '2', 'foo'):
                self.assertEqual(run(shard).returncode, 2)
            self.assertEqual(run('1/1', VU_TARGETED_JOBS='0').returncode, 2)
            # A runner failure cannot turn a missing result into a pass.
            bad = base / 'xargs'
            bad.write_text('#!/bin/sh\nexit 0\n')
            bad.chmod(0o755)
            result = run('1/1', PATH=str(base) + os.pathsep + os.environ['PATH'])
            self.assertEqual(result.returncode, 1)
            self.assertIn('NO RESULT', result.stdout)
            bad.write_text('#!/bin/sh\nexit 1\n')
            self.assertIn('worker exited early', run(
                '1/1', PATH=str(base) + os.pathsep + os.environ['PATH']).stdout)
            # The fallback used by a copied test script gives the same report.
            fast.unlink()
            for shard, chunk in enumerate(chunks, 1):
                self.assertEqual(run(f'{shard}/3').stdout, chunk)

    def test_split_shards(self):
        script = (HERE / 'run_split.sh').read_text()
        blocks = re.findall(r'^(chk_\w+)\(\)', script, re.M)
        self.assertIn('chk_golint', blocks)
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            tests = base / 'tests'
            (tests / 'targeted').mkdir(parents=True)
            (base / 'examples').mkdir()
            (tests / 'run_split.sh').write_text(script)
            paths = []
            for i in range(13):
                path = f'targeted/{i}.vu'
                (tests / path).write_text('# expect: output 5\n' if i % 2 else '# expect: panic boom\n')
                paths.append(path)
            (tests / 'targeted/error.vu').write_text('# expect: reject error\n')
            (base / 'examples/demo.vu').touch()
            paths.append('../examples/demo.vu')

            def run(shard):
                return subprocess.run(['bash', tests / 'run_split.sh'], capture_output=True,
                                      text=True, timeout=10, env=dict(os.environ, ONLY='',
                                      SHARD=shard, SPLIT_LIST='files'))

            for count in (1, 2, 3, 4, 16):
                files, checks = [], []
                for i in range(1, count + 1):
                    proc = run(f'{i}/{count}')
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    lines = proc.stdout.splitlines()
                    files.extend(filter(None, lines[:-1]))
                    mine = lines[-1].split('checks:')[1].split()
                    checks.extend(mine)
                    if count >= 3 and 'chk_golint' in mine:
                        self.assertFalse({'chk_compiler_opt', 'chk_compiler_debug'} & set(mine))
                self.assertCountEqual(files, paths)
                self.assertCountEqual(checks, blocks)
            for shard in ('1/0', '8/7', 'foo'):
                self.assertEqual(run(shard).returncode, 2)

    def test_cross_shards(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            tests = base / 'tests'
            (tests / 'targeted').mkdir(parents=True)
            (base / 'examples').mkdir()
            (tests / 'run_arm64.sh').write_bytes((HERE / 'run_arm64.sh').read_bytes())

            def install(name, body):
                exe = base / name
                exe.write_text('#!/bin/sh\n' + body)
                exe.chmod(0o755)

            install('aarch64-linux-gnu-gcc', """
test "$RESULT" != bad-warn || exit 1
for file in "$@"; do
  case "$file" in *.c) test -s "$file" && exit 0 ;; esac
done
exit 1
""")
            install('timeout', 'shift; exec "$@"')
            install('md5sum', 'cat')
            install('qemu-aarch64', '''
cat "$1"
if [ "$RESULT" = bad-run ]; then exit 9; fi
''')
            install('vu', '''
if [ "$1" = run ]; then
  echo example
  if [ "$RESULT" = bad-ref ]; then exit 1; fi
  exit 0
fi
name=$2
echo "$name $3" >> "$LOG"
while [ $# -gt 0 ]; do
  case "$1" in
    --emit-c) echo code > "$2"; shift ;;
    -o) out=$2; shift ;;
  esac
  shift
done
case "$name" in
  ../examples/*)
    if [ "$RESULT" = bad-build ]; then exit 1; fi
    echo example > "$out" ;;
  *) if [ "$RESULT" = bad-target ]; then exit 1; fi
     basename "$name" > "$out" ;;
esac
''')
            for i in range(6):
                p = tests / 'targeted' / f'{i}.vu'
                p.write_text(f'# test\n# expect: output {i}.vu\n')
            log = base / 'calls'
            env = dict(os.environ, VU=str(base / 'vu'), PATH=f'{base}:{os.environ["PATH"]}',
                       LOG=str(log), VU_ARM64_JOBS='2')

            def run(shard, result='ok', jobs='2'):
                p = subprocess.run(['bash', tests / 'run_arm64.sh'], capture_output=True,
                                   env=dict(env, SHARD=shard, RESULT=result, VU_ARM64_JOBS=jobs),
                                   text=True, timeout=30)
                return p.returncode, p.stdout + p.stderr

            for i in range(1, 4):
                status, report = run(f'{i}/3')
                self.assertEqual(status, 0, report)
                self.assertIn(f'{11 if i == 1 else 4} passed, 0 failed', report)
            lines = log.read_text().splitlines()
            targets = [s for s in lines if s.startswith('targeted/') and 'emit-c' not in s]
            self.assertCountEqual(targets, [f'targeted/{i}.vu {mode}' for i in range(6)
                                            for mode in ('--debug', '-o')])
            self.assertEqual(len(lines), 19)
            for result in ('bad-run', 'bad-ref', 'bad-build', 'bad-warn', 'bad-target'):
                self.assertEqual(run('1/3', result)[0], 1)
            install('xargs', 'exit 0')
            self.assertEqual(run('2/3')[0], 1)  # no worker reported a result
            install('xargs', 'exit 1')
            self.assertEqual(run('2/3')[0], 1)
            for shard, jobs in [('0/1', '1'), ('2/1', '1'), ('1/1', '0')]:
                self.assertEqual(run(shard, jobs=jobs)[0], 2)


if __name__ == '__main__':
    unittest.main()
