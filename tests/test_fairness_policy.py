"""Test-first checks for the versioned admission fairness policy (v2).

Written before the policy existed in sdavl/admission.py; the retained initial
failures are in evidence/admission-fairness-v2/red.txt. The policy preserves
the v1 no-queue contract: a fairness deferral is still a deferral, never
enqueueing, and profiles configured without a declared policy keep exact v1
first-come-first-served semantics, including on reopened v1 databases.
"""
from pathlib import Path
import sqlite3
import tempfile
import unittest

from sdavl.admission import (AdmissionLedger, FAIRNESS_DEFERRED, FAIRNESS_PATIENCE,
                             FAIRNESS_POLICY)
from sdavl.capability_selection import select
from test_admission import NOW, later


ROOT = Path(__file__).resolve().parents[1]

# The v1 ledger schema, frozen here to exercise backward compatibility: a v1
# database must keep opening with exactly its v1 semantics and must not be
# able to silently adopt the v2 fairness contract.
LEGACY_DDL = (
    "CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    "CREATE TABLE profiles (profile_id TEXT PRIMARY KEY, profile_sha256 TEXT NOT NULL, "
    "environment TEXT NOT NULL, capacity INTEGER NOT NULL CHECK(capacity BETWEEN 1 AND 1024))",
    "CREATE TABLE requests (request_id TEXT PRIMARY KEY, profile_id TEXT NOT NULL, "
    "intent_sha256 TEXT NOT NULL, request_json TEXT NOT NULL, record_json TEXT NOT NULL, "
    "slots TEXT NOT NULL, deadline_us INTEGER NOT NULL, "
    "state TEXT NOT NULL CHECK(state IN ('reserved','deferred','dispatching','unknown',"
    "'rejected','expired','cancelled','completed','failed')), reasons TEXT NOT NULL, "
    "attempt_id TEXT, cancellation_requested INTEGER NOT NULL DEFAULT 0, "
    "receipt_ref TEXT, finished_us INTEGER)",
    "CREATE INDEX requests_profile ON requests(profile_id, state)",
    "CREATE TABLE events (event_id INTEGER PRIMARY KEY, request_id TEXT NOT NULL, "
    "at_us INTEGER NOT NULL, state TEXT NOT NULL, detail TEXT NOT NULL)",
)


def inputs(request_id='r', slots=1, capacity=8, profile='worker', digest='b' * 64, **changes):
    request = dict(request_id=request_id, subject_sha256='a' * 64, task_kind='normalize-record',
                   rubric_revision='normalization/v1', environment='test', sensitivity='public',
                   input_unit='items', input_size=10, requested_concurrency=slots, deadline_ms=10000)
    request.update(changes)
    record = dict(origin='synthetic_fixture', record_id='qualified-fixture', profile_id=profile,
                  profile_sha256=digest, task_kind='normalize-record', rubric_revision='normalization/v1',
                  environment='test', sensitivities=['public'], input_unit='items', observed_at=NOW,
                  expires_at=later(3600000), quality='passed', preference_rank=0,
                  load_points=[dict(concurrency=i, input_size_max=100, response_p95_ms=50)
                               for i in range(1, capacity + 1)])
    observation = dict(origin='synthetic_fixture', profile_id=profile, profile_sha256=digest,
                       environment='test', observed_at=NOW, ready=True, active_requests=0,
                       available_slots=capacity)
    proposal = select(request, [record], [observation], NOW)
    return request, record, proposal


class FairnessProtocolDeclarationTests(unittest.TestCase):
    def test_protocol_declares_the_policy_and_thresholds_before_implementation(self):
        text = (ROOT / 'docs/admission-fairness-protocol-v2.1.md').read_text()
        for phrase in ('Declared before implementation', 'sdavl.admission-fairness/v2.1',
                       'fairness_patience', 'patience', 'sdavl.local-admission/v2-fairness',
                       'fairness_wider_request_waiting', 'min_per_class_acceptance',
                       'No queue, no preemption', 'remain unestablished',
                       'does not enqueue work', 'AMBER'):
            self.assertIn(phrase, text)
        # The falsified v2 declaration stays frozen beside its retained run.
        self.assertTrue((ROOT / 'docs/admission-fairness-protocol-v2.md').is_file())


class FairnessPolicyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'fairness.sqlite'
        self.capacity = 8

    def configured(self, path=None, policy=FAIRNESS_POLICY, capacity=8):
        ledger = AdmissionLedger(path or self.path)
        ledger.configure('worker', 'b' * 64, 'test', capacity, fairness_policy=policy, as_of=NOW)
        return ledger

    def reserve(self, ledger, request_id='r', slots=1, as_of=NOW, **changes):
        request, record, proposal = inputs(request_id, slots, self.capacity, **changes)
        return ledger.reserve(request, record, proposal, as_of=as_of)

    def hold_narrow(self, ledger, count):
        for index in range(count):
            self.assertEqual('reserved', self.reserve(ledger, 'n%d' % index)['state'])

    def test_undeclared_profiles_keep_exact_v1_first_come_first_served_semantics(self):
        ledger = AdmissionLedger(self.path)
        plain = ledger.configure('worker', 'b' * 64, 'test', self.capacity, as_of=NOW)
        self.assertEqual('none', plain['fairness_policy'])
        self.assertEqual('none', ledger.snapshot('worker')['fairness_policy'])
        self.hold_narrow(ledger, 5)
        wide = self.reserve(ledger, 'wide', slots=4)
        self.assertEqual('deferred', wide['state'])
        self.assertEqual(['local_budget_full'], wide['reasons'])
        # The v1 starvation mechanism, reproduced as the control: a one-slot
        # request still takes the capacity a waiting four-slot request needs.
        self.assertEqual('reserved', self.reserve(ledger, 'n5')['state'])
        self.assertEqual(6, ledger.snapshot('worker')['held_slots'])

    def test_yielding_is_bounded_by_the_declared_patience(self):
        ledger = self.configured()
        for index in range(8):  # held 8: the budget is full
            self.assertEqual('reserved', self.reserve(ledger, 'n%d' % index)['state'])
        aged = 'aged'
        for _ in range(FAIRNESS_PATIENCE):  # ten budget-full deferrals age the request
            view = self.reserve(ledger, aged)
            self.assertEqual('deferred', view['state'])
            self.assertEqual(['local_budget_full'], view['reasons'])
        for index in range(3):  # held 5: a wide request now waits
            ledger.cancel('n%d' % index, as_of=NOW)
        self.assertEqual('deferred', self.reserve(ledger, 'wide', slots=4)['state'])
        # The aged request no longer yields; it admits although it would displace
        # the waiting four-slot request, exactly as first-come-first-served v1 would.
        admitted = self.reserve(ledger, aged)
        self.assertEqual('reserved', admitted['state'])
        # A fresh request at the same occupancy still yields to the wider waiter.
        fresh = self.reserve(ledger, 'fresh')
        self.assertEqual('deferred', fresh['state'])
        self.assertEqual([FAIRNESS_DEFERRED], fresh['reasons'])

    def test_policy_declaration_is_versioned_validated_and_persisted(self):
        ledger = AdmissionLedger(self.path)
        with self.assertRaisesRegex(ValueError, 'fairness policy'):
            ledger.configure('worker', 'b' * 64, 'test', self.capacity,
                             fairness_policy='sdavl.admission-fairness/v9', as_of=NOW)
        ledger = self.configured()
        declared = ledger.configure('worker', 'b' * 64, 'test', self.capacity,
                                    fairness_policy=FAIRNESS_POLICY, as_of=NOW)
        self.assertEqual(FAIRNESS_POLICY, declared['fairness_policy'])
        self.assertEqual(FAIRNESS_POLICY, ledger.snapshot('worker')['fairness_policy'])
        self.assertEqual(FAIRNESS_POLICY, AdmissionLedger(self.path).snapshot('worker')['fairness_policy'])

    def test_floor_defers_a_narrow_admission_that_would_displace_a_waiting_wider_request(self):
        ledger = self.configured()
        self.hold_narrow(ledger, 5)
        wide = self.reserve(ledger, 'wide', slots=4)
        self.assertEqual('deferred', wide['state'])
        self.assertEqual(['local_budget_full'], wide['reasons'])
        blocked = self.reserve(ledger, 'n5')
        self.assertEqual('deferred', blocked['state'])
        self.assertEqual([FAIRNESS_DEFERRED], blocked['reasons'])
        self.assertFalse(blocked['queued'])
        self.assertFalse(blocked['capacity_reserved'])
        self.assertFalse(blocked['authorizes_execution'])
        history = [event for event in ledger.events('n5') if event['state'] == 'deferred']
        self.assertTrue(history)
        self.assertIn(FAIRNESS_DEFERRED, history[-1]['detail']['reasons'])

    def test_floor_admits_narrow_requests_that_leave_room_for_the_widest_waiter(self):
        ledger = self.configured()
        self.hold_narrow(ledger, 5)
        self.assertEqual('deferred', self.reserve(ledger, 'wide', slots=4)['state'])
        ledger.cancel('n4', as_of=NOW)
        ledger.cancel('n3', as_of=NOW)
        keeps = self.reserve(ledger, 'n5')  # held 3 + 1 + 4 = 8: the wide request still fits
        self.assertEqual('reserved', keeps['state'])
        erodes = self.reserve(ledger, 'n6')  # held 4 + 1 + 4 > 8: would displace the waiter
        self.assertEqual('deferred', erodes['state'])
        self.assertEqual([FAIRNESS_DEFERRED], erodes['reasons'])

    def test_floor_never_blocks_equally_wide_requests(self):
        ledger = self.configured()
        self.hold_narrow(ledger, 5)
        self.assertEqual('deferred', self.reserve(ledger, 'wide1', slots=4)['state'])
        ledger.cancel('n4', as_of=NOW)
        equal = self.reserve(ledger, 'wide2', slots=4)  # 4 + 4 = 8 fits; equal width never yields
        self.assertEqual('reserved', equal['state'])
        self.assertEqual(8, ledger.snapshot('worker')['held_slots'])

    def test_full_budget_waiter_is_protected_and_still_admissible_when_capacity_frees(self):
        ledger = self.configured()
        self.assertEqual('reserved', self.reserve(ledger, 'full', slots=8)['state'])
        ledger.cancel('full', as_of=NOW)
        self.assertEqual('reserved', self.reserve(ledger, 'n0')['state'])
        self.assertEqual('deferred', self.reserve(ledger, 'again', slots=8)['state'])
        blocked = self.reserve(ledger, 'n1')  # held 1 + 1 + 8 > 8: the eight-slot waiter is protected
        self.assertEqual('deferred', blocked['state'])
        self.assertEqual([FAIRNESS_DEFERRED], blocked['reasons'])
        ledger.cancel('n0', as_of=NOW)
        self.assertEqual('reserved', self.reserve(ledger, 'retry', slots=8)['state'])

    def test_floor_ends_when_the_waiter_is_cancelled_or_expires_at_its_original_deadline(self):
        ledger = self.configured()
        self.hold_narrow(ledger, 5)
        wide = self.reserve(ledger, 'wide', slots=4, deadline_ms=500)
        self.assertEqual('deferred', wide['state'])
        self.assertEqual('deferred', self.reserve(ledger, 'n5')['state'])
        ledger.cancel('wide', as_of=NOW)
        self.assertEqual('reserved', self.reserve(ledger, 'n5')['state'])
        other = self.configured(path=Path(self.temp.name) / 'expiry.sqlite')
        self.hold_narrow(other, 5)
        expiring = other.reserve(*inputs('wide', 4, self.capacity, deadline_ms=300), as_of=NOW)
        self.assertEqual('deferred', expiring['state'])
        self.assertEqual('deferred', self.reserve(other, 'n5')['state'])
        other.recover(as_of=later(400))
        self.assertEqual('expired', other.get('wide')['state'])
        self.assertEqual(expiring['deadline_at'], other.get('wide')['deadline_at'])
        self.assertEqual('reserved', self.reserve(other, 'n5', as_of=later(400))['state'])
    def test_fairness_deferral_retains_deadline_and_explicit_retry_semantics(self):
        ledger = self.configured()
        self.hold_narrow(ledger, 5)
        self.assertEqual('deferred', self.reserve(ledger, 'wide', slots=4)['state'])
        first = self.reserve(ledger, 'n5')
        self.assertEqual([FAIRNESS_DEFERRED], first['reasons'])
        ledger.cancel('n4', as_of=NOW)
        ledger.cancel('n3', as_of=NOW)
        retried = self.reserve(ledger, 'n5', as_of=later(1000))
        self.assertEqual('reserved', retried['state'])
        self.assertEqual(first['deadline_at'], retried['deadline_at'])
        self.assertEqual(['deferred', 'reserved'], [event['state'] for event in ledger.events('n5')])

    def test_floor_is_enforced_after_reopen_without_retaining_or_queueing_work(self):
        ledger = self.configured()
        self.hold_narrow(ledger, 5)
        self.assertEqual('deferred', self.reserve(ledger, 'wide', slots=4)['state'])
        reopened = AdmissionLedger(self.path)
        self.assertEqual('deferred', self.reserve(reopened, 'n6')['state'])
        self.assertEqual(FAIRNESS_POLICY, reopened.snapshot('worker')['fairness_policy'])
        for row in reopened.snapshot('worker')['requests']:
            self.assertFalse(row['queued'])

    def test_policy_applies_per_profile_only(self):
        ledger = AdmissionLedger(self.path)
        ledger.configure('worker', 'b' * 64, 'test', self.capacity, fairness_policy=FAIRNESS_POLICY,
                         as_of=NOW)
        ledger.configure('plain', 'c' * 64, 'test', self.capacity, as_of=NOW)
        for index in range(5):
            request, record, proposal = inputs('p%d' % index, 1, self.capacity,
                                               profile='plain', digest='c' * 64)
            self.assertEqual('reserved', ledger.reserve(request, record, proposal, as_of=NOW)['state'])
        request, record, proposal = inputs('pwide', 4, self.capacity, profile='plain', digest='c' * 64)
        self.assertEqual('deferred', ledger.reserve(request, record, proposal, as_of=NOW)['state'])
        request, record, proposal = inputs('p5', 1, self.capacity, profile='plain', digest='c' * 64)
        # The undeclared profile keeps v1 semantics: no floor, no fairness reason.
        self.assertEqual('reserved', ledger.reserve(request, record, proposal, as_of=NOW)['state'])

    def test_v1_legacy_database_keeps_v1_semantics_and_cannot_enable_the_policy(self):
        path = Path(self.temp.name) / 'legacy.sqlite'
        with sqlite3.connect(path) as db:
            for statement in LEGACY_DDL:
                db.execute(statement)
            db.execute("INSERT INTO metadata VALUES ('version', 'sdavl.local-admission/v1-synthetic')")
            db.execute('PRAGMA user_version=1')
        ledger = AdmissionLedger(path)
        view = ledger.configure('worker', 'b' * 64, 'test', self.capacity, as_of=NOW)
        self.assertEqual('none', view['fairness_policy'])
        self.hold_narrow(ledger, 5)
        self.assertEqual('deferred', self.reserve(ledger, 'wide', slots=4)['state'])
        self.assertEqual('reserved', self.reserve(ledger, 'n5')['state'])  # v1 semantics on v1 data
        reserved = self.reserve(ledger, 'n6')
        self.assertEqual('sdavl.local-admission/v1-synthetic', reserved['schema_version'])
        with self.assertRaisesRegex(ValueError, 'v2'):
            ledger.configure('worker', 'b' * 64, 'test', self.capacity,
                             fairness_policy=FAIRNESS_POLICY, as_of=NOW)

    def test_unknown_database_versions_and_columns_are_refused(self):
        for kind in ('future-version', 'wrong-string', 'wrong-columns'):
            with self.subTest(kind=kind):
                path = Path(self.temp.name) / (kind + '.sqlite')
                with sqlite3.connect(path) as db:
                    for statement in LEGACY_DDL:
                        db.execute(statement)
                    if kind == 'future-version':
                        db.execute("INSERT INTO metadata VALUES ('version', "
                                   "'sdavl.local-admission/v1-synthetic')")
                        db.execute('PRAGMA user_version=3')
                    elif kind == 'wrong-string':
                        db.execute("INSERT INTO metadata VALUES ('version', "
                                   "'sdavl.local-admission/v0')")
                        db.execute('PRAGMA user_version=2')
                    else:
                        db.execute("INSERT INTO metadata VALUES ('version', "
                                   "'sdavl.local-admission/v2-fairness')")
                        db.execute('PRAGMA user_version=2')
                        db.execute('ALTER TABLE profiles ADD COLUMN extra TEXT')
                with self.assertRaises(ValueError):
                    AdmissionLedger(path)

    def test_uncertain_dispatch_stays_counted_under_the_active_policy(self):
        ledger = self.configured()
        self.assertEqual('reserved', self.reserve(ledger, 'n0')['state'])
        claim = ledger.begin_dispatch('n0', as_of=NOW)
        self.assertTrue(claim['claimed'])
        ledger.recover(as_of=later(10000))
        self.assertEqual('unknown', ledger.get('n0')['state'])
        self.assertTrue(ledger.get('n0')['capacity_reserved'])
        for index in range(1, 5):
            self.assertEqual('reserved',
                             self.reserve(ledger, 'n%d' % index, as_of=later(10000))['state'])
        self.assertEqual('deferred', self.reserve(ledger, 'wide', slots=4,
                                                  as_of=later(10000))['state'])
        blocked = self.reserve(ledger, 'n5', as_of=later(10000))  # the uncertain slot still counts
        self.assertEqual('deferred', blocked['state'])
        self.assertEqual([FAIRNESS_DEFERRED], blocked['reasons'])
        released = ledger.finish('n0', claim['attempt_id'], 'failed', 'receipt:n0', as_of=later(10001))
        self.assertEqual('failed', released['state'])
        self.assertEqual('deferred', self.reserve(ledger, 'n5', as_of=later(10002))['state'])
        ledger.cancel('wide', as_of=later(10003))
        self.assertEqual('reserved', self.reserve(ledger, 'n5', as_of=later(10004))['state'])


if __name__ == '__main__':
    unittest.main()
