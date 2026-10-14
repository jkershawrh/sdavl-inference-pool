import copy
import tempfile
import unittest
from pathlib import Path

from sdavl.validation import build_matrix, check_tests, grade_checks, new_run_directory


class MatrixRules(unittest.TestCase):
    def setUp(self):
        self.rubric = {'gates': [
            {'id': 'software', 'category': 'engineering', 'methods': ['CBT'],
             'scope': 'local synthetic tests', 'required_checks': ['tests']},
            {'id': 'quality', 'category': 'product', 'methods': ['EDD'],
             'scope': 'independent live workload', 'required_checks': ['live_quality']},
        ]}

    def test_complete_scope_is_green(self):
        self.assertEqual('GREEN', grade_checks(['a', 'b'], {'a': True, 'b': True}))

    def test_missing_empty_skipped_and_non_boolean_never_pass(self):
        self.assertEqual('AMBER', grade_checks([], {}))
        for value in (None, 1, 'passed', [], {}):
            with self.subTest(value=value):
                self.assertEqual('AMBER', grade_checks(['a'], {'a': value}))
        self.assertEqual('AMBER', grade_checks(['a', 'b'], {'a': True}))

    def test_failure_vetoes_missing_or_successful_checks(self):
        self.assertEqual('RED', grade_checks(['a', 'b', 'c'], {'a': True, 'b': False}))

    def test_synthetic_green_does_not_promote_product_or_authority(self):
        result = build_matrix(self.rubric, {'tests': True})
        self.assertEqual('GREEN', result['categories']['engineering'])
        self.assertEqual('AMBER', result['categories']['product'])
        self.assertEqual('AMBER', result['overall'])
        self.assertFalse(result['authorizes_execution'])

    def test_red_product_is_retained_even_when_engineering_passes(self):
        result = build_matrix(self.rubric, {'tests': True, 'live_quality': False})
        self.assertEqual('GREEN', result['categories']['engineering'])
        self.assertEqual('RED', result['overall'])

    def test_duplicate_empty_and_unknown_category_gates_are_rejected(self):
        for mutation in ('duplicate', 'empty', 'category'):
            rubric = copy.deepcopy(self.rubric)
            if mutation == 'duplicate':
                rubric['gates'].append(rubric['gates'][0])
            elif mutation == 'empty':
                rubric['gates'][0]['required_checks'] = []
            else:
                rubric['gates'][0]['category'] = 'everything'
            with self.assertRaises(ValueError):
                build_matrix(rubric, {'tests': True})

    def test_empty_rubric_cannot_pass(self):
        with self.assertRaises(ValueError):
            build_matrix({'gates': []}, {})

    def test_component_needs_every_required_test_without_skips(self):
        self.assertTrue(check_tests({'T.a', 'T.b'}, {'T.a': True, 'T.b': True}, 2))
        self.assertIsNone(check_tests(set(), {}, 1))
        self.assertIsNone(check_tests({'T.a'}, {'T.a': True}, 2))
        self.assertIsNone(check_tests({'T.a', 'T.b'}, {'T.a': True, 'T.b': None}, 2))
        self.assertFalse(check_tests({'T.a', 'T.b'}, {'T.a': True, 'T.b': False}, 2))

    def test_existing_evidence_directory_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as parent:
            target = Path(parent) / 'run'
            new_run_directory(target)
            proof = target / 'proof.txt'
            proof.write_text('retained')
            with self.assertRaises(FileExistsError):
                new_run_directory(target)
            self.assertEqual('retained', proof.read_text())


if __name__ == '__main__':
    unittest.main()
