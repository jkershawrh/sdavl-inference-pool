import copy
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from pydantic import ValidationError

from sdavl.capability_selection import select
from sdavl.document_experiment import FIXTURES, load_frozen, run, scenario
from sdavl.document_workload import request_for, verify_answer


class CapabilitySelectionTests(unittest.TestCase):
    def setUp(self):
        self.data = load_frozen()
        self.case = copy.deepcopy(self.data['cases'][1])
        self.request = request_for(self.case)
        self.records, self.availability = scenario(self.data['base'], self.case)
        self.now = self.data['base']['as_of']

    def choose(self, fixed=None):
        return select(self.request, self.records, self.availability, self.now, fixed)

    def test_independent_non_document_task_uses_unchanged_selector(self):
        self.request.update(task_kind='records.normalize', rubric_revision='typed-records/v2',
                            subject_sha256=hashlib.sha256(b'fictional records').hexdigest(),
                            input_unit='items', input_size=4)
        for record in self.records:
            record.update(task_kind='records.normalize', rubric_revision='typed-records/v2', input_unit='items')
        result = self.choose()
        self.assertEqual(result['status'], 'selected')
        self.assertEqual(result['selected_profile'], 'cpu-basic')
        self.assertFalse(result['authorizes_execution'])

    def test_task_rubric_environment_and_units_are_exact_boundaries(self):
        for key, value in [('task_kind', 'different-task'), ('rubric_revision', 'v99'),
                           ('environment', 'production'), ('input_unit', 'tokens')]:
            with self.subTest(key=key):
                changed = {**self.request, key: value}
                result = select(changed, self.records, self.availability, self.now)
                self.assertEqual(result['status'], 'abstain')

    def test_public_pool_cannot_receive_private_work(self):
        self.availability[0]['available_slots'] = 0
        self.availability[1]['ready'] = False
        result = self.choose()
        self.assertEqual(result['status'], 'defer')
        shared = next(r for r in result['assessment'] if r['profile_id'] == 'gpu-shared')
        self.assertIn('sensitivity_not_allowed', shared['qualification_reasons'])

    def test_fixed_arm_uses_same_boundaries(self):
        self.availability[0]['available_slots'] = 0
        self.assertEqual(self.choose('cpu-basic')['status'], 'defer')
        self.assertEqual(self.choose()['selected_profile'], 'gpu-private')
        self.assertEqual(self.choose('gpu-shared')['status'], 'abstain')

    def test_missing_load_evidence_is_not_zero_latency_or_unlimited_capacity(self):
        for record in self.records:
            record['load_points'] = []
        self.assertEqual(self.choose()['status'], 'abstain')

    def test_unmeasured_intermediate_concurrency_is_not_interpolated(self):
        self.request['requested_concurrency'] = 2
        self.assertEqual(self.choose()['status'], 'abstain')

    def test_actual_slots_must_cover_requested_concurrency(self):
        self.request['requested_concurrency'] = 4
        for observation in self.availability:
            observation['available_slots'] = 3
        result = self.choose()
        self.assertEqual(result['status'], 'defer')
        self.assertFalse(result['queued'])
        self.assertFalse(result['capacity_reserved'])

    def test_existing_load_is_included_in_the_evidenced_concurrency_point(self):
        for observation in self.availability:
            observation.update(active_requests=1, available_slots=3)
        self.assertEqual(self.choose()['status'], 'abstain')  # total 2 is untested
        for observation in self.availability:
            observation.update(active_requests=3, available_slots=1)
        self.assertEqual(self.choose()['selected_profile'], 'cpu-basic')  # total 4
        self.request['deadline_ms'] = 300
        self.assertEqual(self.choose()['status'], 'abstain')  # load-4 latency applies

    def test_missing_active_load_is_not_assumed_idle(self):
        self.availability[0].pop('active_requests')
        with self.assertRaises(ValidationError):
            self.choose()

    def test_unknown_and_failed_quality_cannot_route(self):
        for state in ('unknown', 'failed'):
            for record in self.records:
                record['quality'] = state
            self.assertEqual(self.choose()['status'], 'abstain')

    def test_expired_and_future_qualification_cannot_route(self):
        for now in ('1999-12-31T23:59:59Z', '2000-01-02T00:00:00Z'):
            self.assertEqual(select(self.request, self.records, self.availability, now)['status'], 'abstain')

    def test_stale_future_missing_and_wrong_configuration_availability(self):
        for replacement in ('1999-12-31T23:59:59Z', '2000-01-02T00:00:00Z'):
            observations = copy.deepcopy(self.availability)
            for observation in observations:
                observation['observed_at'] = replacement
            self.assertEqual(select(self.request, self.records, observations, self.now)['status'], 'defer')
        self.assertEqual(select(self.request, self.records, [], self.now)['status'], 'defer')
        for observation in self.availability:
            observation['profile_sha256'] = '0' * 64
        self.assertEqual(self.choose()['status'], 'defer')

    def test_duplicate_observation_or_record_fails_instead_of_selecting_one(self):
        with self.assertRaises(ValueError):
            select(self.request, self.records + [copy.deepcopy(self.records[0])], self.availability, self.now)
        with self.assertRaises(ValueError):
            select(self.request, self.records, self.availability + [copy.deepcopy(self.availability[0])], self.now)

    def test_boolean_sizes_negative_slots_naive_times_and_extra_fields_rejected(self):
        for key, value in [('input_size', True), ('requested_concurrency', 0), ('deadline_ms', -1), ('answer', 'leak')]:
            with self.assertRaises(ValidationError):
                select({**self.request, key: value}, self.records, self.availability, self.now)
        self.availability[0]['available_slots'] = -1
        with self.assertRaises(ValidationError):
            self.choose()
        self.availability[0]['available_slots'] = 4
        self.availability[0]['observed_at'] = '2000-01-01T00:01:00'
        with self.assertRaises(ValueError):
            self.choose()

    def test_qualification_is_explicitly_synthetic_and_cannot_grant_authority(self):
        self.records[0]['origin'] = 'fabric_production'
        with self.assertRaises(ValidationError):
            self.choose()
        self.records[0]['origin'] = 'synthetic_fixture'
        self.records[0]['authorizes_execution'] = True
        with self.assertRaises(ValidationError):
            self.choose()

    def test_input_and_deadline_limits_are_selection_constraints(self):
        self.request['input_size'] = 1000
        self.assertEqual(self.choose()['selected_profile'], 'gpu-private')
        self.request['deadline_ms'] = 100
        self.assertEqual(self.choose()['status'], 'abstain')

    def test_reference_and_expected_answers_do_not_enter_selection(self):
        before = request_for(self.case)
        self.case.update(reference={'notice_days': 99}, expected={'selected_profile': 'gpu-private'})
        self.assertEqual(request_for(self.case), before)
        self.assertNotIn('notice_days', json.dumps(before))

    def test_order_does_not_change_choice(self):
        before = self.choose()
        self.records.reverse()
        self.availability.reverse()
        self.assertEqual(self.choose()['selected_profile'], before['selected_profile'])


class DocumentVerificationTests(unittest.TestCase):
    def setUp(self):
        self.data = load_frozen()
        self.case = self.data['cases'][0]
        self.request = request_for(self.case)
        records, availability = scenario(self.data['base'], self.case)
        self.selection = select(self.request, records, availability, self.data['base']['as_of'])
        self.answer = copy.deepcopy(self.data['responses'][self.case['id']]['cpu-basic'])
        self.reference = self.data['references'][self.case['id']]

    def verify(self):
        return verify_answer(self.case, self.request, self.selection, self.answer, self.reference)

    def test_exact_value_and_source_span_accepted(self):
        self.assertTrue(self.verify()['accepted'])

    def test_wrong_value_bool_or_missing_citation_rejected(self):
        for value in (99, True, '14'):
            self.answer['notice_days'] = value
            self.assertFalse(self.verify()['accepted'])
        self.answer['notice_days'] = self.reference['notice_days']
        self.answer['citation'] = None
        self.assertFalse(self.verify()['accepted'])

    def test_wrong_source_span_cannot_pass_even_with_correct_value(self):
        self.answer['citation']['start'] += 1
        self.assertIn('citation_incorrect', self.verify()['reasons'])

    def test_wrong_document_profile_request_and_selection_binding_rejected(self):
        original = copy.deepcopy(self.answer)
        for key in ('subject_sha256', 'profile_sha256', 'request_id'):
            self.answer = {**original, key: '0' * 64}
            self.assertIn('answer_binding_mismatch', self.verify()['reasons'])
        self.answer = original
        self.selection['request_id'] = 'other'
        self.assertIn('answer_binding_mismatch', self.verify()['reasons'])

    def test_late_answer_cannot_be_counted_as_success(self):
        self.answer['elapsed_ms'] = self.request['deadline_ms'] + 1
        self.assertIn('deadline_not_met', self.verify()['reasons'])

    def test_missing_and_extra_fields_rejected(self):
        self.answer['unexpected'] = 'value'
        self.assertFalse(self.verify()['accepted'])
        self.answer.pop('unexpected')
        self.answer.pop('citation')
        self.assertFalse(self.verify()['accepted'])


class FrozenExperimentTests(unittest.TestCase):
    def test_every_planned_case_retained_and_expectations_match(self):
        result = run()
        self.assertEqual(result['expectation_mismatches'], [])
        self.assertEqual(len(result['rows']), 60)
        self.assertEqual(result['model_calls'], 0)
        for summary in result['summaries'].values():
            self.assertEqual(summary['planned_cases'], 20)
            self.assertEqual(summary['selected'] + summary['defer'] + summary['abstain'], 20)
            self.assertEqual(summary['accepted_extractions'] + summary['accepted_review_outcomes']
                             + summary['rejected_answers'], summary['selected'])

    def test_fixed_gpu_successes_and_adaptive_failures_remain_visible(self):
        result = run()
        rows = {(r['arm'], r['case_id']): r for r in result['rows']}
        for case_id in ('D15', 'D16', 'D20'):
            self.assertFalse(rows['adaptive', case_id]['verification']['accepted'])
            self.assertTrue(rows['fixed_gpu', case_id]['verification']['accepted'])
        self.assertEqual(rows['fixed_gpu', 'D16']['next_step'], 'human_review')
        self.assertEqual(rows['adaptive', 'D16']['next_step'], 'review_answer')

    def test_tampered_fixture_cannot_be_silently_replayed(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / 'fixtures'
            shutil.copytree(FIXTURES, folder)
            with (folder / 'expected.json').open('a') as stream:
                stream.write(' ')
            with self.assertRaisesRegex(ValueError, 'Frozen fixture changed'):
                load_frozen(folder)


if __name__ == '__main__':
    unittest.main()
