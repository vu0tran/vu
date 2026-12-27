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
