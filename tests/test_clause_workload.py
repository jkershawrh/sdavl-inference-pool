import copy
import hashlib
import json
import unittest

from sdavl import clause_workload as clause
from sdavl.capability_selection import select
from sdavl.document_experiment import load_frozen, scenario
from sdavl.validation import snapshot


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


class ClauseAdapterTests(unittest.TestCase):
    def setUp(self):
        self.case = {'id': 'authored-clause-1', 'input': {'category': 'Governing Law',
            'excerpt': 'This agreement is governed by the laws of Texas.'},
            'environment': 'offline-demo', 'sensitivity': 'public',
            'requested_concurrency': 1, 'deadline_ms': 1000}
        self.request = clause.request_for(self.case)
        self.selection = {'status': 'selected', 'request_id': self.case['id'],
            'subject_sha256': self.request['subject_sha256'], 'selected_profile_sha256': 'a' * 64,
            'authorizes_execution': False}
        self.answer = {'request_id': self.case['id'], 'subject_sha256': self.request['subject_sha256'],
            'profile_sha256': 'a' * 64, 'result': {'decision': 'relevant'}, 'elapsed_ms': 100}
        self.reference = {k: self.request[k] for k in ('request_id', 'subject_sha256', 'task_kind', 'rubric_revision')}
        self.reference['decision'] = 'relevant'
        self.reference_sha256 = digest(self.reference)

    def verify(self, **changes):
        values = dict(case=self.case, request=self.request, selection=self.selection,
                      answer=self.answer, reference=self.reference, reference_sha256=self.reference_sha256)
        values.update(changes)
        return clause.verify_answer(**values)

    def test_category_and_exact_excerpt_are_bound_without_reference_leakage(self):
        self.assertEqual(digest(self.case['input']), self.request['subject_sha256'])
        self.assertEqual(len(self.case['input']['excerpt']), self.request['input_size'])
        changed = copy.deepcopy(self.case)
        changed.update(reference={'decision': 'irrelevant'}, expected={'profile': 'other'})
        self.assertEqual(self.request, clause.request_for(changed))
        changed['input']['category'] = 'Notice Period To Terminate Renewal'
        other = clause.request_for(changed)
        self.assertNotEqual(self.request['task_kind'], other['task_kind'])
        self.assertNotEqual(self.request['subject_sha256'], other['subject_sha256'])
        self.assertNotIn('excerpt', self.request)
        self.assertNotIn('reference', self.request)

    def test_invalid_input_scope_and_budgets_are_refused(self):
        for field, value in [('category', 'unknown'), ('excerpt', ''), ('excerpt', True),
                             ('excerpt', 'a' * 1801), ('decision', 'relevant')]:
            changed = copy.deepcopy(self.case)
            changed['input'][field] = value
            with self.assertRaises((ValueError, TypeError)): clause.request_for(changed)
        for field, value in [('deadline_ms', True), ('requested_concurrency', 0),
                             ('environment', ''), ('sensitivity', 'unknown')]:
            with self.assertRaises((ValueError, TypeError)): clause.request_for({**self.case, field: value})
        missing = copy.deepcopy(self.case)
        missing.pop('environment')
        with self.assertRaises((ValueError, KeyError)): clause.request_for(missing)

    def test_existing_selector_requires_exact_task_and_rubric(self):
        data = load_frozen()
        records, availability = scenario(data['base'], data['cases'][1])
        self.assertEqual('abstain', select(self.request, records, availability, data['base']['as_of'])['status'])
        for record in records:
            record.update(task_kind=self.request['task_kind'], rubric_revision=clause.RUBRIC)
        result = select(self.request, records, availability, data['base']['as_of'])
        self.assertEqual('selected', result['status'])
        self.assertFalse(result['authorizes_execution'])
        for record in records: record['rubric_revision'] = 'public-clause-adopted-review-v1'
        self.assertEqual('abstain', select(self.request, records, availability, data['base']['as_of'])['status'])

    def test_correct_automatic_decisions_are_separate_from_correct_review(self):
        for decision in ('relevant', 'irrelevant', 'needs_review'):
            answer = {**self.answer, 'result': {'decision': decision}}
            reference = {**self.reference, 'decision': decision}
            result = self.verify(answer=answer, reference=reference, reference_sha256=digest(reference))
            self.assertTrue(result['accepted'])
            self.assertEqual(decision != 'needs_review', result['accepted_completion'])
            self.assertEqual(decision == 'needs_review', result['correct_review_request'])
            self.assertFalse(result['authorizes_execution'])

    def test_incorrect_malformed_or_unnecessary_review_is_rejected(self):
        for output in ({'decision': 'irrelevant'}, {'decision': 'needs_review'}, {'decision': True},
                       {'decision': 'relevant', 'extra': 'ignore'}, {'decision': 'unknown'}, None):
            result = self.verify(answer={**self.answer, 'result': output})
            self.assertFalse(result['accepted'])
            self.assertFalse(result['accepted_completion'])
            self.assertFalse(result['correct_review_request'])
        for answer in (None, {}, {**self.answer, 'reference': self.reference}):
            result = self.verify(answer=answer)
            self.assertFalse(result['accepted'])
            self.assertFalse(result['authorizes_execution'])

    def test_request_selection_profile_and_subject_substitution_are_rejected(self):
        for field, value in [('request_id', 'other'), ('subject_sha256', 'b' * 64),
                             ('profile_sha256', 'b' * 64)]:
            self.assertFalse(self.verify(answer={**self.answer, field: value})['accepted'])
        for field, value in [('task_kind', 'notice-extraction'), ('rubric_revision', 'other'),
                             ('deadline_ms', 2000), ('input_size', 1)]:
            self.assertFalse(self.verify(request={**self.request, field: value})['accepted'])
        changed = copy.deepcopy(self.case)
        changed['input']['excerpt'] += ' '
        self.assertFalse(self.verify(case=changed)['accepted'])
        for field, value in [('status', 'defer'), ('request_id', 'other'),
                             ('subject_sha256', 'b' * 64), ('selected_profile_sha256', None)]:
            self.assertFalse(self.verify(selection={**self.selection, field: value})['accepted'])

    def test_deadline_is_strict_and_boolean_time_is_not_a_duration(self):
        self.assertTrue(self.verify(answer={**self.answer, 'elapsed_ms': 1000})['accepted'])
        for elapsed in (True, 0.5, -1, 1001, '100', None):
            self.assertFalse(self.verify(answer={**self.answer, 'elapsed_ms': elapsed})['accepted'])

    def test_boolean_request_budget_cannot_equal_an_integer_binding(self):
        self.assertFalse(self.verify(request={**self.request, 'requested_concurrency': True})['accepted'])

    def test_reference_digest_and_full_task_binding_are_required(self):
        changed = {**self.reference, 'decision': 'irrelevant'}
        self.assertFalse(self.verify(reference=changed, answer={**self.answer, 'result': {'decision': 'irrelevant'}})['accepted'])
        for field, value in [('request_id', 'other'), ('subject_sha256', 'b' * 64),
                             ('task_kind', 'other'), ('rubric_revision', 'other'), ('decision', True)]:
            changed = {**self.reference, field: value}
            self.assertFalse(self.verify(reference=changed, reference_sha256=digest(changed))['accepted'])
        for reference in (None, {}, {**self.reference, 'extra': True}):
            self.assertFalse(self.verify(reference=reference)['accepted'])
        self.assertFalse(self.verify(reference_sha256=None)['accepted'])

    def test_protocol_is_bound_in_validation_snapshot(self):
        name = 'docs/clause-adapter-protocol-v1.md'
        self.assertIn(name, snapshot())


if __name__ == '__main__':
    unittest.main()
