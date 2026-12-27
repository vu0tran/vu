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

    def scope(self, *files, extra=()):
        """(scope, the suites, ci.yml's groups, whether macOS runs them all) for a change to these files."""
        with tempfile.TemporaryDirectory() as root:
            repo = Path(root) / 'r'
            (repo / 'tests').mkdir(parents=True)
            for f in HERE.iterdir():
                if f.is_file() and (f.name.startswith('run_') or f.name in ('gate.sh', 'gate_plan.py', 'gate_times.tsv')):
                    (repo / 'tests' / f.name).write_bytes(f.read_bytes())
            git = lambda *a: subprocess.run(['git', '-C', repo, '-c', 'user.name=t', '-c', 'user.email=t@t', *a], check=True, capture_output=True)
            git('init', '-q'); git('add', '-A'); git('commit', '-qm', 'a')
            for f in files:
                (repo / f).parent.mkdir(parents=True, exist_ok=True)
                with open(repo / f, 'a') as out:
                    out.write('\n')
            git('add', '-A'); git('commit', '-qm', 'b')
            cmd = [sys.executable, repo / 'tests/gate_plan.py', '--base', 'HEAD^1', '--skip', 'run_arm64.sh', *extra]
            ask = lambda *a: subprocess.check_output(cmd + list(a), text=True)
            suites = {u.partition('@')[0] for row in json.loads(ask('--json'))['include'] for u in row['suites'].split()}
            pick = lambda *a: subprocess.check_output([sys.executable, HERE / 'ci_select.py', *a, '--files', *files], text=True).strip()
            return ask('--scope').strip(), suites, pick(), pick('--mac')

    def test_a_pull_request_runs_less(self):
        later = {'run_split.sh', 'run_differential.sh', 'run_mt.sh', 'run_wasm.sh'}
        light = ('--light',)
        # the direct backend: nothing here
        for extra in ((), light):
            self.assertEqual(self.scope('compiler/x64/direct/emit.vu', 'CHANGELOG.md', extra=extra)[:3], ('part', set(), '[]'))
        # the compiler's source, with its seed and a test
        change = ('compiler/c4_stmt.vu', 'compiler/vuc_seed.c', 'tests/targeted/9_x.vu')
        scope, some, groups, mac = self.scope(*change, extra=light)
        whole = self.scope(*change)
        self.assertEqual((scope, groups, mac), ('light', 'all', 'no'))
        self.assertEqual(whole[0], 'all')
        self.assertEqual(whole[1] - some, later)
        # with the backend too: as without it
        self.assertEqual(self.scope('compiler/x64/direct/emit.vu', *change, extra=light)[1], some)
        # the runtime keeps the threads' and WebAssembly's, and macOS
        scope, some, _, mac = self.scope('compiler/rt/tasks.c', extra=light)
        self.assertEqual((scope, whole[1] - some, mac), ('light', {'run_split.sh', 'run_differential.sh'}, 'yes'))
        # a suite whose script changed runs
        self.assertIn('run_mt.sh', self.scope('compiler/c4_stmt.vu', 'tests/run_mt.sh', extra=light)[1])
        # what can't be placed runs everything, whatever came with it
        for f in ('.github/workflows/gate.yml', 'tests/gate.sh', 'vu', 'std/dir_glue.c', 'tools/x.py', 'compiler/build.sh', 'new/file'):
            self.assertEqual(self.scope('compiler/c4_stmt.vu', f, extra=light)[:2], ('all', whole[1]), f)
        # part of the targeted tests, or none
        scope, some, *_ = self.scope(*change, extra=light + ('--targeted', '0.1'))
        self.assertEqual((scope, 'run_targeted.sh' in some), ('light', True))
        scope, some, *_ = self.scope(*change, extra=light + ('--targeted', '0'))
        self.assertEqual((scope, 'run_targeted.sh' in some), ('light', False))

    def test_only_some_targeted_tests(self):
        with tempfile.TemporaryDirectory() as root:
            t = Path(root)
            (t / 'targeted').mkdir()
            for f in ('run_targeted.sh', 'shard.py', 'tsan.supp'):
                (t / f).write_bytes((HERE / f).read_bytes())
            for i in range(9):
                (t / f'targeted/{i}_a.vu').write_text('# attack: x\n# expect: reject nope\n')
            (t / 'vu').write_text('#!/bin/sh\necho nope >&2; exit 1\n'); (t / 'vu').chmod(0o755)

            def ran(only, shard='1/1'):
                env = dict(os.environ, VU=str(t / 'vu'), VU_TARGETED_ONLY=only, SHARD=shard, VU_CACHE='')
                out = subprocess.run(['sh', t / 'run_targeted.sh'], env=env, capture_output=True, text=True, cwd=t).stdout
                return re.findall(r'targeted/(\d)_a', out)
            self.assertEqual(ran(''), list('012345678'))
            self.assertEqual(ran('3_a.vu 5_a.vu 77_a.vu '), ['3', '5'])
            self.assertEqual(sorted(ran('3_a.vu 5_a.vu 8_a.vu', '1/2') + ran('3_a.vu 5_a.vu 8_a.vu', '2/2')), ['3', '5', '8'])

    def test_gate_reports(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            tests = base / 'tests'
            tests.mkdir()
            (base / 'compiler/rt').mkdir(parents=True)
            (base / 'compiler/vuc').touch(mode=0o755)
            (tests / 'gate.sh').write_bytes((HERE / 'gate.sh').read_bytes())
            log = tests / 'calls'
            for name in ('run_arm64.sh', 'run_split.sh', 'run_targeted.sh'):
                script = tests / name
                script.write_text("""#!/bin/sh
echo "$SHARD $VU_TARGETED_JOBS" >> calls
case "$RESULT" in
  skip) echo '0 passed, 0 failed (skipped: missing)' ;;
  fail) echo '0 passed, 1 failed'; exit 1 ;;
  *) echo '2 passed, 0 failed' ;;
esac
""")
                script.chmod(0o755)

            times = base / 'times'
            times.mkdir()

            def run(units, result='pass', workers=''):
                log.write_text('')
                env = dict(os.environ, GATE_JOBS='4', VU_CACHE='', GATE_SUITES=units, VU_SHARD_LOG=str(times),
                           VU_TARGETED_JOBS=workers, RESULT=result, GATE_NO_SKIPS='1')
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
            # the threads' suite runs alone, its shards too, and its counts are added up
            (tests / 'run_mt.sh').write_text((tests / 'run_split.sh').read_text())
            (tests / 'run_mt.sh').chmod(0o755)
            calls, report = run('run_mt.sh@1of2 run_mt.sh@2of2')
            self.assertEqual([c.split()[0] for c in calls], ['1/2', '2/2'])
            self.assertIn('run_mt.sh: 4 passed, 0 failed', report)
            run('run_mt.sh@1of2 run_mt.sh@2of2', 'fail')
            # the self-host check's verdict: PASS only if every shard's last line is PASS and it exits 0
            (tests / 'run_selfhost.sh').write_text("""#!/bin/sh
echo "$SHARD" >> calls
[ "$RESULT" = pass ] || [ "$SHARD" = 1/3 ] && { echo PASS; exit 0; }
[ "$RESULT" = quiet ] && exit 0
echo FAIL; exit 1
""")
            (tests / 'run_selfhost.sh').chmod(0o755)
            units = 'run_selfhost.sh@1of3 run_selfhost.sh@2of3 run_selfhost.sh@3of3'
            calls, report = run(units)
            self.assertCountEqual(calls, ['1/3', '2/3', '3/3'])
            self.assertIn('run_selfhost.sh: PASS', report)
            for bad in ('fail', 'quiet'):
                self.assertIn('run_selfhost.sh: FAIL', run(units, bad)[1])
            self.assertIn('run_selfhost.sh: PASS', run('run_selfhost.sh')[1])
            # a short suite beside a shard leaves it every worker; a long one shares them
            (tests / 'gate_times.tsv').write_text('# suite\tload\tshards\tfixed\tfloor\nrun_split.sh\t50\t16\t0\t0\n')
            self.assertIn('1/5 4', run('run_targeted.sh@1of5 run_split.sh')[0])
            (tests / 'gate_times.tsv').write_text('run_split.sh\t500\t16\t0\t0\n')
            self.assertIn('1/5 2', run('run_targeted.sh@1of5 run_split.sh')[0])
            # each unit's seconds and processor seconds, for tools/shard_times.py
            rows = [l.split('\t') for l in (times / 'gate_units.tsv').read_text().splitlines()]
            self.assertTrue(all(len(r) == 6 and r[1].isdigit() and r[2].isdigit() and r[3] == ('a' if 'run_mt' in r[0] else 't') for r in rows), rows)
            self.assertIn('run_targeted.sh@1of5', [r[0] for r in rows])


if __name__ == '__main__':
    unittest.main()
