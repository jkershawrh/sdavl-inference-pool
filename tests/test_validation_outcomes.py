"""Actual unittest outcomes must veto a collector's optimistic parent claim."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import sdavl.document_experiment as document_experiment
import sdavl.validation as validation


def probe_case(kind, name='FaultProbe'):
    def test_probe(self):
        if kind == 'failure':
            self.fail('intentional parent failure')
        elif kind == 'error':
            raise RuntimeError('intentional parent error')
        elif kind == 'skip':
            self.skipTest('intentional missing evidence')
        elif kind.startswith('subtest_'):
            with self.subTest(case='observed-child'):
                if kind == 'subtest_failure':
                    self.fail('intentional child failure')
                elif kind == 'subtest_error':
                    raise RuntimeError('intentional child error')
                elif kind == 'subtest_skip':
                    self.skipTest('intentional missing child evidence')
                else:
                    self.assertTrue(True)
        elif kind == 'expected_failure':
            self.fail('intentional expected failure')
        else:
            self.assertTrue(True)

    if kind in ('expected_failure', 'unexpected_success'):
        test_probe = unittest.expectedFailure(test_probe)
    namespace = {'__module__': __name__, 'test_probe': test_probe}
    if kind in ('setup_class_error', 'teardown_class_error'):
        def fixture(cls):
            raise RuntimeError('intentional class fixture error')
        namespace['setUpClass' if kind == 'setup_class_error' else 'tearDownClass'] = classmethod(fixture)
    if kind == 'missing_parent_terminal':
        def run(self, result, debug=False):
            result.startTest(self)
            result.addSubTest(self, unittest.case._SubTest(self, None, {'case': 'passed-child'}), None)
            result.stopTest(self)
            return result
        namespace['run'] = run
    return type(name, (unittest.TestCase,), namespace)


class CollectorOutcomeTests(unittest.TestCase):
    def collect_probe(self, kind):
        affected = probe_case(kind)('test_probe')
        other = probe_case('success', 'OtherProbe')('test_probe')
        suite = unittest.TestSuite([affected, other])
        modules = {}
        if kind in ('setup_module_error', 'teardown_module_error'):
            module = types.ModuleType(__name__ + '.isolated_fixture')
            def fixture():
                raise RuntimeError('intentional module fixture error')
            setattr(module, 'setUpModule' if kind == 'setup_module_error' else 'tearDownModule', fixture)
            type(affected).__module__ = module.__name__
            modules[module.__name__] = module
        if kind == 'substituted_inventory':
            class SubstitutedSuite(unittest.TestSuite):
                def run(self, result, debug=False):
                    unplanned = probe_case('success', 'UnplannedProbe')('test_probe')
                    return unittest.TestSuite([self._tests[0], unplanned]).run(result)
            suite = SubstitutedSuite([affected, other])
        elif kind == 'unfinished_inventory':
            class UnfinishedSuite(unittest.TestSuite):
                def run(self, result, debug=False):
                    return unittest.TestSuite([self._tests[0]]).run(result)
            suite = UnfinishedSuite([affected, other])
        elif kind == 'unattributed_error':
            class GlobalErrorSuite(unittest.TestSuite):
                def run(self, result, debug=False):
                    result = super().run(result, debug)
                    try:
                        raise RuntimeError('intentional global runner error')
                    except RuntimeError:
                        result.addError(unittest.suite._ErrorHolder('unknown global fixture'), sys.exc_info())
                    return result
            suite = GlobalErrorSuite([affected, other])
        elif kind == 'duplicate_inventory':
            suite = unittest.TestSuite([affected, type(affected)('test_probe'), other])

        rubric = {'test_groups': {
            'affected_tests': {'prefix': type(affected).__module__ + '.FaultProbe.', 'minimum': 1},
            'other_tests': {'prefix': f'{__name__}.OtherProbe.', 'minimum': 1},
        }, 'gates': [
            {'id': 'regression', 'category': 'engineering', 'scope': 'complete local inventory',
             'required_checks': ['all_tests', 'test_inventory_complete', 'source_unchanged_during_run']},
            {'id': 'affected', 'category': 'engineering', 'scope': 'affected component',
             'required_checks': ['affected_tests']},
            {'id': 'other', 'category': 'engineering', 'scope': 'unaffected component',
             'required_checks': ['other_tests']},
        ]}
        experiment = {'expectation_mismatches': [], 'rows': [{}] * 60,
                      'summaries': {name: {'planned_cases': 20}
                                    for name in ('adaptive', 'fixed_cpu', 'fixed_gpu')},
                      'model_calls': 0, 'workload_actions': 0, 'authorizes_execution': False}
        with tempfile.TemporaryDirectory(prefix='sdavl-outcome-probe-') as directory:
            root = Path(directory)
            (root / 'contracts').mkdir()
            (root / 'contracts/engineering-rubric.json').write_text(json.dumps(rubric))
            for name in ('availability', 'capability-record', 'task-request'):
                (root / f'contracts/{name}.schema.json').write_text('{}')
            with (patch.object(validation, 'ROOT', root),
                  patch.dict(sys.modules, modules),
                  patch.object(validation, 'snapshot', return_value={'synthetic': 'stable'}),
                  patch.object(validation, 'selector_tdd_observation', return_value=None),
                  patch.object(validation, 'selector_legacy_exception_observation', return_value=None),
                  patch.object(validation, 'schema_matches', return_value=True),
                  patch.object(unittest.defaultTestLoader, 'discover', return_value=suite),
                  patch.object(document_experiment, 'run', return_value=experiment),
                  patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, 'synthetic', ''))):
                report = validation.collect(root / 'fresh-report')
            log = (root / 'fresh-report/tests.txt').read_text()
        return report, {row['id']: row for row in report['rows']}, affected.id(), log

    def test_normal_success_and_passing_subtests_remain_green(self):
        for kind in ('success', 'subtest_success'):
            with self.subTest(kind=kind):
                report, rows, parent, _ = self.collect_probe(kind)
                self.assertEqual('GREEN', report['categories']['engineering'])
                self.assertIs(True, report['test_outcomes'][parent])
                self.assertTrue(rows['regression']['observations']['test_inventory_complete'])
                self.assertFalse(report['authorizes_execution'])

    def test_actual_failed_child_marks_parent_component_and_global_red(self):
        report, rows, parent, log = self.collect_probe('subtest_failure')
        self.assertIn('intentional child failure', log)
        self.assertIs(False, report['test_outcomes'][parent])
        self.assertEqual('RED', rows['affected']['color'])
        self.assertIs(False, rows['regression']['observations']['all_tests'])
        self.assertEqual('RED', report['categories']['engineering'])
        self.assertEqual('GREEN', rows['other']['color'])

    def test_actual_errored_child_marks_parent_component_and_global_red(self):
        report, rows, parent, _ = self.collect_probe('subtest_error')
        self.assertIs(False, report['test_outcomes'][parent])
        self.assertEqual('RED', rows['affected']['color'])
        self.assertIs(False, rows['regression']['observations']['all_tests'])

    def test_skipped_child_is_not_a_passing_parent_or_component(self):
        report, rows, parent, _ = self.collect_probe('subtest_skip')
        self.assertIsNone(report['test_outcomes'][parent])
        self.assertEqual('AMBER', rows['affected']['color'])
        self.assertIsNot(True, rows['regression']['observations']['all_tests'])
        self.assertNotEqual('GREEN', report['categories']['engineering'])

    def test_parent_failures_and_errors_remain_red(self):
        for kind in ('failure', 'error', 'unexpected_success'):
            with self.subTest(kind=kind):
                report, rows, parent, _ = self.collect_probe(kind)
                self.assertIs(False, report['test_outcomes'][parent])
                self.assertEqual('RED', rows['affected']['color'])
                self.assertIs(False, rows['regression']['observations']['all_tests'])

    def test_skips_and_expected_failures_never_pass(self):
        for kind in ('skip', 'expected_failure'):
            with self.subTest(kind=kind):
                report, rows, parent, _ = self.collect_probe(kind)
                self.assertIsNone(report['test_outcomes'][parent])
                self.assertEqual('AMBER', rows['affected']['color'])
                self.assertIsNot(True, rows['regression']['observations']['all_tests'])

    def test_fixture_errors_are_attributed_to_affected_class_ancestors(self):
        for kind in ('setup_class_error', 'teardown_class_error', 'setup_module_error', 'teardown_module_error'):
            with self.subTest(kind=kind):
                report, rows, parent, _ = self.collect_probe(kind)
                self.assertIs(False, report['test_outcomes'][parent])
                self.assertEqual('RED', rows['affected']['color'])
                self.assertIs(False, rows['regression']['observations']['all_tests'])
                self.assertEqual('RED', report['categories']['engineering'])
                self.assertEqual('GREEN', rows['other']['color'])

    def test_passing_child_without_parent_completion_cannot_pass(self):
        report, rows, parent, _ = self.collect_probe('missing_parent_terminal')
        self.assertIsNone(report['test_outcomes'][parent])
        self.assertEqual('AMBER', rows['affected']['color'])
        self.assertIsNot(True, rows['regression']['observations']['all_tests'])
        self.assertNotEqual('GREEN', report['categories']['engineering'])

    def test_unattributed_result_error_vetoes_global_and_component_success(self):
        report, rows, _, _ = self.collect_probe('unattributed_error')
        self.assertIs(False, rows['regression']['observations']['all_tests'])
        self.assertEqual('RED', rows['affected']['color'])
        self.assertEqual('RED', rows['other']['color'])
        self.assertEqual('RED', report['categories']['engineering'])

    def test_same_count_substituted_inventory_cannot_satisfy_exact_plan(self):
        report, rows, _, _ = self.collect_probe('substituted_inventory')
        self.assertIs(False, rows['regression']['observations']['test_inventory_complete'])
        self.assertIsNot(True, rows['regression']['observations']['all_tests'])
        self.assertNotEqual('GREEN', rows['other']['color'])
        self.assertEqual('RED', report['categories']['engineering'])

    def test_unfinished_or_duplicated_inventory_never_passes(self):
        for kind in ('unfinished_inventory', 'duplicate_inventory'):
            with self.subTest(kind=kind):
                report, rows, _, _ = self.collect_probe(kind)
                self.assertIs(False, rows['regression']['observations']['test_inventory_complete'])
                self.assertIsNot(True, rows['regression']['observations']['all_tests'])
                self.assertEqual('RED', report['categories']['engineering'])


if __name__ == '__main__':
    unittest.main()
