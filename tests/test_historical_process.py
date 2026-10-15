import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import sdavl.validation as validation


class HistoricalProcessTests(unittest.TestCase):
    def test_recovered_contrary_history_is_false_not_unknown_or_passed(self):
        self.assertIs(False, validation.selector_tdd_observation())

    def test_missing_or_changed_audit_cannot_claim_verified_history(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'audit.json'
            self.assertIsNone(validation.selector_tdd_observation(path))
            path.write_text('{}')
            self.assertIsNone(validation.selector_tdd_observation(path))
            record = json.loads(validation.SELECTOR_HISTORY_PATH.read_text())
            record['prior_selector_red_green_retained'] = True
            path.write_text(json.dumps(record))
            self.assertIsNone(validation.selector_tdd_observation(path))

    def test_a_changed_pin_is_not_a_route_to_retroactive_green(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'audit.json'
            record = json.loads(validation.SELECTOR_HISTORY_PATH.read_text())
            record['prior_selector_red_green_retained'] = True
            record['conclusion'] = 'test_first'
            path.write_text(json.dumps(record))
            with patch.object(validation, 'SELECTOR_HISTORY_SHA256', hashlib.sha256(path.read_bytes()).hexdigest()):
                self.assertIsNone(validation.selector_tdd_observation(path))

    def test_process_failure_leaves_engineering_scope_distinct(self):
        rubric = {'gates': [
            {'id': 'software', 'category': 'engineering', 'methods': ['CBT'],
             'scope': 'current regression checks', 'required_checks': ['tests']},
            {'id': 'historical', 'category': 'process', 'methods': ['TDD'],
             'scope': 'original selector test-before-implementation history',
             'required_checks': ['prior_selector_red_green_retained']}]}
        report = validation.build_matrix(rubric, {'tests': True,
            'prior_selector_red_green_retained': validation.selector_tdd_observation()})
        self.assertEqual('GREEN', report['categories']['engineering'])
        self.assertEqual('RED', report['categories']['process'])
        self.assertEqual('RED', report['overall'])
        self.assertFalse(report['authorizes_execution'])
