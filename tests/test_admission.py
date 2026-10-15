"""Behavioral admission checks; real local processes, synthetic qualification."""
import copy
from datetime import datetime, timedelta, timezone
import multiprocessing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from sdavl.admission import AdmissionLedger
from sdavl.capability_selection import select


NOW = '2026-10-14T12:00:00+00:00'


def later(ms):
    return (datetime.fromisoformat(NOW) + timedelta(milliseconds=ms)).isoformat()


def inputs(request_id='r', slots=1, **changes):
    request = dict(request_id=request_id, subject_sha256='a' * 64, task_kind='normalize-record',
                   rubric_revision='normalization/v1', environment='test', sensitivity='public',
                   input_unit='items', input_size=10, requested_concurrency=slots, deadline_ms=10000)
    request.update(changes)
    record = dict(origin='synthetic_fixture', record_id='qualified-fixture', profile_id='worker',
                  profile_sha256='b' * 64, task_kind='normalize-record', rubric_revision='normalization/v1',
                  environment='test', sensitivities=['public'], input_unit='items', observed_at=NOW,
                  expires_at=later(3600000), quality='passed', preference_rank=0,
                  load_points=[dict(concurrency=i, input_size_max=100, response_p95_ms=50) for i in range(1, 5)])
    observation = dict(origin='synthetic_fixture', profile_id='worker', profile_sha256='b' * 64,
                       environment='test', observed_at=NOW, ready=True, active_requests=0, available_slots=4)
    proposal = select(request, [record], [observation], NOW)
    return request, record, proposal


def contender(path, barrier, output, index, claim):
    try:
        ledger = AdmissionLedger(path)
        barrier.wait(timeout=30)
        if claim:
            result = ledger.begin_dispatch('r', as_of=NOW)['claimed']
        else:
            result = ledger.reserve(*inputs(str(index)), as_of=NOW)['state']
        output.put(('ok', result))
    except Exception as exc:
        output.put(('error', type(exc).__name__ + ': ' + str(exc)))


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'admission.sqlite'
        self.ledger = AdmissionLedger(self.path)
        self.configure(3)

    def configure(self, capacity, digest='b' * 64):
        return self.ledger.configure('worker', digest, 'test', capacity, as_of=NOW)

    def reserve(self, request_id='r', **changes):
        return self.ledger.reserve(*inputs(request_id, **changes), as_of=NOW)

    def processes(self, claim=False):
        ctx = multiprocessing.get_context('spawn')
        barrier, output = ctx.Barrier(8), ctx.Queue()
        workers = [ctx.Process(target=contender, args=(str(self.path), barrier, output, i, claim))
                   for i in range(8)]
        try:
            for worker in workers:
                worker.start()
            results = [output.get(timeout=40) for _ in workers]
            for worker in workers:
                worker.join(timeout=10)
                self.assertEqual(0, worker.exitcode)
            self.assertTrue(all(status == 'ok' for status, _ in results), results)
            return [value for _, value in results]
        finally:
            for worker in workers:
                if worker.is_alive():
                    worker.terminate()
                if worker.pid is not None:
                    worker.join(timeout=5)
            output.close()
            output.join_thread()

    def test_reservation_is_bound_and_never_authority_or_execution(self):
        row = self.reserve()
        self.assertEqual('reserved', row['state'])
        self.assertTrue(row['capacity_reserved'])
        self.assertFalse(row['authorizes_execution'])
        self.assertFalse(row['queued'])
        self.assertFalse(row['dispatch_intent_recorded'])
        self.assertEqual(later(10000), row['deadline_at'])
        self.assertEqual(1, self.ledger.snapshot('worker')['held_slots'])

    def test_process_contention_never_overbooks_and_keeps_every_request(self):
        states = self.processes()
        self.assertEqual(3, states.count('reserved'))
        self.assertEqual(5, states.count('deferred'))
        snap = self.ledger.snapshot('worker')
        self.assertEqual(3, snap['held_slots'])
        self.assertEqual(8, len(snap['requests']))

    def test_competing_claims_have_one_winner_across_processes(self):
        self.reserve()
        self.assertEqual(1, sum(self.processes(claim=True)))
        self.assertEqual('dispatching', self.ledger.get('r')['state'])

    def test_weighted_slots_and_duplicate_reservation(self):
        self.reserve('r', slots=2)
        self.reserve('r', slots=2)
        self.assertEqual('deferred', self.reserve('s', slots=2)['state'])
        self.assertEqual('reserved', self.reserve('t')['state'])
        self.assertEqual(3, self.ledger.snapshot('worker')['held_slots'])

    def test_request_identity_cannot_be_reused_with_changed_intent(self):
        self.reserve()
        request, record, proposal = inputs(input_size=11)
        with self.assertRaisesRegex(ValueError, 'intent'):
            self.ledger.reserve(request, record, proposal, as_of=NOW)
        record['record_id'] = 'new-record'
        proposal['record_id'] = 'new-record'
        with self.assertRaisesRegex(ValueError, 'intent'):
            self.ledger.reserve(request, record, proposal, as_of=NOW)

    def test_selected_proposal_requires_exact_binding_and_false_authority(self):
        for key, value in [('status', 'defer'), ('request_id', 'other'), ('subject_sha256', 'c' * 64),
                           ('selected_profile', 'other'), ('selected_profile_sha256', 'c' * 64),
                           ('record_id', 'other'), ('authorizes_execution', True), ('capacity_reserved', True)]:
            with self.subTest(key=key):
                request, record, proposal = inputs()
                proposal[key] = value
                with self.assertRaises(ValueError):
                    self.ledger.reserve(request, record, proposal, as_of=NOW)
        self.assertEqual([], self.ledger.snapshot('worker')['requests'])

    def test_qualification_scope_quality_input_and_validity_are_rechecked(self):
        mutations = [('task_kind', 'other'), ('rubric_revision', 'other'), ('environment', 'other'),
                     ('sensitivities', ['private']), ('input_unit', 'bytes'), ('quality', 'failed'),
                     ('quality', 'unknown'), ('observed_at', later(1)), ('expires_at', later(5000))]
        for index, (key, value) in enumerate(mutations):
            with self.subTest(key=key, value=value):
                request, record, proposal = inputs(str(index))
                record[key] = value
                row = self.ledger.reserve(request, record, proposal, as_of=NOW)
                self.assertEqual('rejected', row['state'])
                self.assertTrue(row['reasons'])
        request, record, proposal = inputs('oversize', input_size=101)
        proposal['status'] = 'selected'
        proposal.update(selected_profile='worker', selected_profile_sha256='b' * 64, record_id=record['record_id'])
        self.assertEqual('rejected', self.ledger.reserve(request, record, proposal, as_of=NOW)['state'])

    def test_entire_budget_envelope_requires_exact_load_and_input_evidence(self):
        for kind in ('missing', 'input', 'latency'):
            with self.subTest(kind=kind):
                request, record, proposal = inputs(kind)
                if kind == 'missing':
                    record['load_points'] = record['load_points'][:2]
                elif kind == 'input':
                    record['load_points'][2]['input_size_max'] = 1
                else:
                    record['load_points'][2]['response_p95_ms'] = 10001
                self.assertEqual('rejected', self.ledger.reserve(request, record, proposal, as_of=NOW)['state'])
        self.assertEqual(0, self.ledger.snapshot('worker')['held_slots'])

    def test_unconfigured_or_changed_profile_and_oversized_slot_request_reject(self):
        request, record, proposal = inputs(slots=4)
        self.assertEqual('rejected', self.ledger.reserve(request, record, proposal, as_of=NOW)['state'])
        self.configure(3, 'c' * 64)
        self.assertEqual('rejected', self.reserve('new')['state'])
        request, record, proposal = inputs('missing')
        record['profile_id'] = proposal['selected_profile'] = 'missing'
        self.assertEqual('rejected', self.ledger.reserve(request, record, proposal, as_of=NOW)['state'])

    def test_explicit_deferred_retry_keeps_deadline_and_transition_history(self):
        self.reserve('full', slots=3)
        self.assertEqual('deferred', self.reserve()['state'])
        self.ledger.cancel('full', as_of=later(1000))
        row = self.ledger.reserve(*inputs(), as_of=later(1000))
        self.assertEqual('reserved', row['state'])
        self.assertEqual(later(10000), row['deadline_at'])
        self.assertEqual(['deferred', 'reserved'], [e['state'] for e in self.ledger.events('r')])

    def test_pending_cancellation_releases_once_and_cannot_be_dispatched(self):
        self.reserve()
        self.ledger.cancel('r', as_of=NOW)
        self.assertEqual('cancelled', self.ledger.cancel('r', as_of=NOW)['state'])
        self.assertFalse(self.ledger.begin_dispatch('r', as_of=NOW)['claimed'])
        self.assertEqual(0, self.ledger.snapshot('worker')['held_slots'])

    def test_dispatch_cancellation_retains_capacity_until_matching_terminal_receipt(self):
        self.reserve()
        claim = self.ledger.begin_dispatch('r', as_of=NOW)
        row = self.ledger.cancel('r', as_of=later(100))
        self.assertEqual('dispatching', row['state'])
        self.assertTrue(row['cancellation_requested'])
        self.assertEqual(1, self.ledger.snapshot('worker')['held_slots'])
        row = self.ledger.finish('r', claim['attempt_id'], 'failed', 'receipt:cancelled', as_of=later(101))
        self.assertEqual('failed', row['state'])
        self.assertEqual(0, self.ledger.snapshot('worker')['held_slots'])

    def test_restart_and_timeout_keep_uncertain_dispatch_and_forbid_reclaim(self):
        self.reserve()
        self.ledger.begin_dispatch('r', as_of=NOW)
        reopened = AdmissionLedger(self.path)
        self.assertFalse(reopened.begin_dispatch('r', as_of=later(1))['claimed'])
        reopened.recover(as_of=later(10000))
        self.assertEqual('unknown', reopened.get('r')['state'])
        self.assertEqual(1, reopened.snapshot('worker')['held_slots'])
        self.assertFalse(reopened.begin_dispatch('r', as_of=later(20000))['claimed'])
        reopened.cancel('r', as_of=later(20000))
        self.assertEqual(1, reopened.snapshot('worker')['held_slots'])

    def test_expired_reservation_and_deferral_do_not_reset_or_roll_back_expiry(self):
        self.reserve('full', slots=3)
        self.reserve()
        claim = self.ledger.begin_dispatch('full', as_of=later(10000))
        self.assertFalse(claim['claimed'])
        self.assertEqual('expired', self.ledger.get('full')['state'])
        self.assertEqual('expired', self.ledger.reserve(*inputs(), as_of=later(10000))['state'])
        self.assertEqual(0, self.ledger.snapshot('worker')['held_slots'])

    def test_dispatch_rechecks_remaining_deadline_and_releases_failed_screen(self):
        self.reserve()
        claim = self.ledger.begin_dispatch('r', as_of=later(9990))
        self.assertFalse(claim['claimed'])
        self.assertEqual('rejected', claim['admission']['state'])
        self.assertIn('deadline_not_evidenced', claim['admission']['reasons'])
        self.assertEqual(0, self.ledger.snapshot('worker')['held_slots'])

    def test_terminal_receipt_requires_attempt_and_is_idempotent_not_task_verification(self):
        self.reserve()
        with self.assertRaises(ValueError):
            self.ledger.finish('r', 'wrong', 'completed', 'receipt:1', as_of=NOW)
        claim = self.ledger.begin_dispatch('r', as_of=NOW)
        for attempt, outcome, receipt in [('wrong', 'completed', 'receipt:1'),
                                           (claim['attempt_id'], 'completed', ''),
                                           (claim['attempt_id'], 'unknown', 'receipt:1')]:
            with self.assertRaises(ValueError):
                self.ledger.finish('r', attempt, outcome, receipt, as_of=NOW)
        row = self.ledger.finish('r', claim['attempt_id'], 'completed', 'receipt:1', as_of=later(100))
        again = self.ledger.finish('r', claim['attempt_id'], 'completed', 'receipt:1', as_of=later(100))
        self.assertEqual(row, again)
        self.assertTrue(row['deadline_met'])
        self.assertFalse(row['task_verified'])
        self.assertFalse(row['authorizes_execution'])
        for outcome, receipt in [('failed', 'receipt:1'), ('completed', 'receipt:2')]:
            with self.assertRaises(ValueError):
                self.ledger.finish('r', claim['attempt_id'], outcome, receipt, as_of=later(100))
        self.assertEqual(0, self.ledger.snapshot('worker')['held_slots'])

    def test_late_terminal_receipt_releases_unknown_but_retains_missed_deadline(self):
        self.reserve()
        claim = self.ledger.begin_dispatch('r', as_of=NOW)
        self.ledger.recover(as_of=later(10000))
        row = self.ledger.finish('r', claim['attempt_id'], 'completed', 'receipt:late', as_of=later(10001))
        self.assertEqual('completed', row['state'])
        self.assertFalse(row['deadline_met'])
        self.assertFalse(row['capacity_reserved'])

    def test_reconfiguration_is_blocked_by_reserved_and_uncertain_work(self):
        self.reserve()
        self.configure(3)
        with self.assertRaises(ValueError):
            self.configure(2)
        self.ledger.begin_dispatch('r', as_of=NOW)
        self.ledger.recover(as_of=later(10000))
        with self.assertRaises(ValueError):
            self.ledger.configure('worker', 'c' * 64, 'test', 3, as_of=later(10000))

    def test_clock_regression_and_naive_time_fail_without_mutation(self):
        self.reserve()
        self.ledger.recover(as_of=later(100))
        for when in (NOW, '2026-10-14T12:00:00'):
            with self.assertRaises(ValueError):
                self.ledger.cancel('r', as_of=when)
        self.assertEqual('reserved', self.ledger.get('r')['state'])

    def test_invalid_contracts_and_budgets_are_rejected(self):
        for capacity in (True, 0, -1, 1.0, 1025):
            with self.assertRaises(ValueError):
                self.configure(capacity)
        request, record, proposal = inputs()
        request['deadline_ms'] = True
        with self.assertRaises(ValueError):
            self.ledger.reserve(request, record, proposal, as_of=NOW)
        self.assertEqual([], self.ledger.snapshot('worker')['requests'])

    def test_unknown_database_schema_is_refused_without_changing_it(self):
        for kind in ('other', 'future'):
            path = Path(self.temp.name) / (kind + '.sqlite')
            with sqlite3.connect(path) as connection:
                connection.execute('CREATE TABLE keep_me (value TEXT)')
                connection.execute("INSERT INTO keep_me VALUES ('retained')")
                if kind == 'future':
                    connection.execute('PRAGMA user_version=99')
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                AdmissionLedger(path)
            self.assertEqual(before, path.read_bytes())


if __name__ == '__main__':
    unittest.main()
