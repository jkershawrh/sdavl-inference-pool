"""Collector regressions: exercise real unittest events, not only grade helpers."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sdavl.validation import collect


class CollectionIntegrity(unittest.TestCase):
    def collected(self, case_type):
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(case_type)
        with tempfile.TemporaryDirectory() as root:
            with patch('sdavl.validation.unittest.defaultTestLoader.discover', return_value=suite):
                return collect(Path(root) / 'run')

    def test_failed_subtest_marks_parent_and_engineering_red(self):
        class Cases(unittest.TestCase):
            def test_boundary(self):
                with self.subTest(boundary='rejected'):
                    self.fail('intentional fault injection')
                with self.subTest(boundary='valid'):
                    self.assertTrue(True)
        report = self.collected(Cases)
        self.assertEqual('RED', report['categories']['engineering'])
        self.assertIs(report['test_outcomes'][Cases('test_boundary').id()], False)

    def test_skipped_subtest_is_unknown_not_green(self):
        class Cases(unittest.TestCase):
            def test_boundary(self):
                with self.subTest(boundary='unavailable'):
                    self.skipTest('not observed')
        report = self.collected(Cases)
        self.assertIsNone(report['test_outcomes'][Cases('test_boundary').id()])

    def test_setup_failure_never_marks_unrun_tests_passed(self):
        class Cases(unittest.TestCase):
            @classmethod
            def setUpClass(cls):
                raise RuntimeError('intentional setup failure')
            def test_never_run(self):
                pass
        report = self.collected(Cases)
        self.assertEqual('RED', report['categories']['engineering'])
        # Attributed per the Unittest outcome integrity repair
        # (docs/engineering-validation.md): a class fixture failure marks
        # its discovered descendants failed — never passed, never silently
        # unknown.
        self.assertIs(False, report['test_outcomes'][Cases('test_never_run').id()])

    def test_success_has_observed_parent_completion(self):
        class Cases(unittest.TestCase):
            def test_boundary(self):
                with self.subTest(boundary='valid'):
                    self.assertTrue(True)
        report = self.collected(Cases)
        self.assertIs(report['test_outcomes'][Cases('test_boundary').id()], True)

    def test_failure_wins_over_later_skip(self):
        class Cases(unittest.TestCase):
            def test_boundary(self):
                with self.subTest(boundary='bad'):
                    self.fail('intentional failure')
                with self.subTest(boundary='unknown'):
                    self.skipTest('not observed')
        report = self.collected(Cases)
        self.assertIs(report['test_outcomes'][Cases('test_boundary').id()], False)


if __name__ == '__main__':
    unittest.main()
