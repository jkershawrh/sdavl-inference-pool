"""Storage boundary regressions found during review of the first implementation."""
from pathlib import Path
import sqlite3
import tempfile
import unittest

from sdavl.admission import AdmissionLedger
from test_admission import NOW, inputs


class AdmissionStorageTests(unittest.TestCase):
    def test_oversized_integer_request_is_retained_as_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = AdmissionLedger(Path(directory) / 'ledger.sqlite')
            ledger.configure('worker', 'b' * 64, 'test', 3, as_of=NOW)
            request, record, proposal = inputs(slots=10 ** 50)
            proposal.update(status='selected', selected_profile='worker',
                            selected_profile_sha256='b' * 64, record_id=record['record_id'])
            result = ledger.reserve(request, record, proposal, as_of=NOW)
            self.assertEqual('rejected', result['state'])
            self.assertEqual(10 ** 50, result['slots'])
            self.assertIn('request_exceeds_budget', result['reasons'])
            self.assertEqual(1, len(ledger.snapshot('worker')['requests']))
            self.assertEqual(0, ledger.snapshot('worker')['held_slots'])

    def test_missing_version_metadata_is_explicitly_refused_without_repair(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'ledger.sqlite'
            AdmissionLedger(path)
            with sqlite3.connect(path) as db:
                db.execute("DELETE FROM metadata WHERE key='version'")
            before = path.read_bytes()
            with self.assertRaisesRegex(ValueError, 'database version'):
                AdmissionLedger(path)
            self.assertEqual(before, path.read_bytes())
