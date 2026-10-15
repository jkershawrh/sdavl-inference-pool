import copy
import json
from pathlib import Path
import tempfile
import unittest

import sdavl.validation as v


class LegacyExceptionTests(unittest.TestCase):
    def setUp(self):
        self.rubric = json.loads((v.ROOT/'contracts/engineering-rubric.json').read_text())
        self.history = next(g for g in self.rubric['gates'] if g['id']=='prior-tdd-provenance')
        self.history['legacy_exception'] = 'original-selector-before-tdd-request'

    def test_approval_is_bound_and_contrary_history_is_unchanged(self):
        self.assertIs(True, v.selector_legacy_exception_observation())
        self.assertIs(False, v.selector_tdd_observation())

    def test_missing_or_altered_approval_is_unknown(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'decision.json'
            self.assertIsNone(v.selector_legacy_exception_observation(path))
            path.write_text('{}')
            self.assertIsNone(v.selector_legacy_exception_observation(path))

    def test_exception_retains_red_row_but_does_not_waive_product(self):
        report=v.build_matrix(self.rubric, {'selector_legacy_exception_valid':True,
            'prior_selector_red_green_retained':False})
        row=next(r for r in report['rows'] if r['id']=='prior-tdd-provenance')
        self.assertEqual('RED',row['color'])
        self.assertFalse(row['required_for_overall'])
        self.assertEqual('approved_legacy_exception',row['disposition'])
        self.assertEqual('AMBER',report['overall'])
        self.assertEqual('RED',report['overall_including_excepted_history'])
        self.assertEqual('AMBER',report['categories']['product'])
        self.assertFalse(report['authorizes_execution'])
        failed=v.build_matrix(self.rubric, {'selector_legacy_exception_valid':True,
            'prior_selector_red_green_retained':False,'fresh_independent_quality_passed':False})
        self.assertEqual('RED',failed['overall'])

    def test_missing_nonboolean_or_failed_approval_never_exempts_history(self):
        for value in (None,False,1,'approved'):
            report=v.build_matrix(self.rubric, {'selector_legacy_exception_valid':value,
                'prior_selector_red_green_retained':False})
            row=next(r for r in report['rows'] if r['id']=='prior-tdd-provenance')
            self.assertTrue(row['required_for_overall'])
            self.assertEqual('RED',report['overall'])

    def test_exception_cannot_be_applied_to_another_gate_or_changed_history_check(self):
        for target in ('product','changed-history'):
            rubric=copy.deepcopy(self.rubric)
            if target=='product':
                rubric['gates'][-1]['legacy_exception']='original-selector-before-tdd-request'
            else:
                next(g for g in rubric['gates'] if g['id']=='prior-tdd-provenance')['required_checks']=['other']
            with self.assertRaises(ValueError):
                v.build_matrix(rubric, {'selector_legacy_exception_valid':True})

    def test_changed_history_prevents_exception_validation(self):
        from unittest.mock import patch
        with patch.object(v,'selector_tdd_observation',return_value=None):
            self.assertIsNone(v.selector_legacy_exception_observation())
