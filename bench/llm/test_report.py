#!/usr/bin/env python3
import importlib.util
import io
import pathlib
import types
import unittest


HERE = pathlib.Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


report = load('report')


class ReportTest(unittest.TestCase):
    def test_all_pairs_and_passing_pairs_are_separate(self):
        results = {
            'short/vu': self.result(80, 2, 2),
            'short/rs': self.result(100, 2, 2),
            'broken/vu': self.result(130, 1, 2, nonzero=1),
            'broken/rs': self.result(90, 2, 2),
        }
        pairs, failures = report.summarize(results)
        self.assertEqual((210, 190), (report.totals(pairs)['vu'], report.totals(pairs)['rs']))
        passing = [pair for pair in pairs if pair[2]]
        self.assertEqual((80, 100), (report.totals(passing)['vu'], report.totals(passing)['rs']))
        self.assertEqual([('broken', 'vu')], [(task, lang) for task, lang, _ in failures])
        self.assertEqual('1 nonzero exit, 1/2 tests passed', report.failure_reason(failures[0][2]))

    def test_missing_or_invalid_token_count_is_not_a_pair(self):
        results = {
            'a/vu': self.result(10, 1, 1),
            'a/rs': self.result('?', 1, 1),
            'b/vu': self.result(20, 1, 1),
            'b/rs': self.result(30, 1, 1),
        }
        pairs, failures = report.summarize(results)
        self.assertEqual(['b'], [pair[0] for pair in pairs])
        self.assertFalse(failures)

    def test_empty_test_set_never_counts_as_passing(self):
        result = self.result(10, 0, 0)
        self.assertFalse(report.passed(result))
        self.assertEqual('no tests recorded', report.failure_reason(result))

    def test_combined_runs_keep_same_named_tasks_distinct(self):
        first = {'same/vu': self.result(10, 1, 1), 'same/rs': self.result(20, 1, 1)}
        second = {'same/vu': self.result(30, 1, 1), 'same/rs': self.result(40, 1, 1)}
        pairs, failures = report.summarize(report.combine([('one', first), ('two', second)]))
        self.assertEqual(2, len(pairs))
        self.assertEqual((40, 60), (report.totals(pairs)['vu'], report.totals(pairs)['rs']))
        self.assertFalse(failures)

    @staticmethod
    def result(tokens, passed, total, nonzero=0):
        return {'exists': True, 'compiles': True, 'tokens': tokens, 'passed': passed,
                'total': total, 'nonzero': nonzero}


class RunnerRuleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # run.py imports these sibling modules by their plain names.
        import sys
        sys.modules['report'] = report
        sys.modules['tasks'] = types.SimpleNamespace(TASKS=[])
        cls.runner = load('run')

    def test_matching_stdout_with_nonzero_exit_fails(self):
        process = types.SimpleNamespace(returncode=7, stdout='right output\n')
        self.assertFalse(self.runner.output_matches(process, 'right output\n'))

    def test_matching_stdout_with_zero_exit_passes(self):
        process = types.SimpleNamespace(returncode=0, stdout='right output\n')
        self.assertTrue(self.runner.output_matches(process, 'right output\n'))

    def test_wrong_stdout_with_zero_exit_fails(self):
        process = types.SimpleNamespace(returncode=0, stdout='wrong output\n')
        self.assertFalse(self.runner.output_matches(process, 'right output\n'))


if __name__ == '__main__':
    unittest.main()
