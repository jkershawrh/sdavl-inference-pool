"""Optional three-way clause request adapter and offline reference verifier.

No producer imports, inference, qualification export or execution authority.
"""
import hashlib
import json
import re

from .capability_selection import TaskRequest


RUBRIC = 'three-way-clause-exact-reference/v1'
TASKS = {
    'Governing Law': 'document.clause-classification.governing-law/v1',
    'Notice Period To Terminate Renewal': 'document.clause-classification.renewal-notice/v1',
}
DECISIONS = {'relevant', 'irrelevant', 'needs_review'}
SHA256 = re.compile(r'^[0-9a-f]{64}$')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    ensure_ascii=False).encode('utf-8')).hexdigest()


def request_for(case):
    data = case['input']
    if (not isinstance(data, dict) or set(data) != {'category', 'excerpt'}
            or not isinstance(data['category'], str) or data['category'] not in TASKS
            or not isinstance(data['excerpt'], str) or not 1 <= len(data['excerpt']) <= 1800):
        raise ValueError('Unsupported clause input')
    return TaskRequest(request_id=case['id'], subject_sha256=digest(data),
        task_kind=TASKS[data['category']], rubric_revision=RUBRIC,
        environment=case['environment'], sensitivity=case['sensitivity'],
        input_unit='characters', input_size=len(data['excerpt']),
        requested_concurrency=case['requested_concurrency'],
        deadline_ms=case['deadline_ms']).model_dump()


def valid_decision(value):
    return isinstance(value, str) and value in DECISIONS


def verify_answer(case, request, selection, answer, reference, *, reference_sha256):
    """Check a response against separately pinned local reference evidence.

    The host supplies trusted reference bindings and selector observations.
    Agreement is not semantic validation or authentication of the producer.
    """
    def result(reasons, decision=None):
        accepted = not reasons
        review = accepted and decision == 'needs_review'
        return {'accepted': accepted, 'accepted_completion': accepted and not review,
                'correct_review_request': review, 'reasons': reasons,
                'reference_based': True, 'authorizes_execution': False}

    try:
        expected_request = request_for(case)
    except (KeyError, TypeError, ValueError):
        return result(['invalid_case'])
    try:
        TaskRequest.model_validate(request)
    except (TypeError, ValueError):
        return result(['invalid_request'])
    if not isinstance(request, dict) or request != expected_request:
        return result(['request_binding_mismatch'])
    if not isinstance(selection, dict) or selection.get('status') != 'selected':
        return result(['no_selected_profile'])
    profile = selection.get('selected_profile_sha256')
    if (selection.get('request_id') != request['request_id']
            or selection.get('subject_sha256') != request['subject_sha256']
            or not isinstance(profile, str) or not SHA256.fullmatch(profile)):
        return result(['selection_binding_mismatch'])

    keys = {'request_id', 'subject_sha256', 'task_kind', 'rubric_revision', 'decision'}
    if (not isinstance(reference, dict) or set(reference) != keys
            or not valid_decision(reference.get('decision'))
            or any(reference[k] != request[k] for k in keys - {'decision'})
            or not isinstance(reference_sha256, str) or not SHA256.fullmatch(reference_sha256)
            or digest(reference) != reference_sha256):
        return result(['reference_binding_missing_or_changed'])
    if not isinstance(answer, dict) or set(answer) != {
            'request_id', 'subject_sha256', 'profile_sha256', 'result', 'elapsed_ms'}:
        return result(['invalid_answer_shape'])
    reasons = []
    if (answer['request_id'] != request['request_id']
            or answer['subject_sha256'] != request['subject_sha256']
            or answer['profile_sha256'] != profile):
        reasons.append('answer_binding_mismatch')
    if type(answer['elapsed_ms']) is not int or not 0 <= answer['elapsed_ms'] <= request['deadline_ms']:
        reasons.append('deadline_not_met')
    output = answer['result']
    if (not isinstance(output, dict) or set(output) != {'decision'}
            or not valid_decision(output.get('decision'))):
        return result(reasons + ['invalid_decision_shape'])
    if output['decision'] != reference['decision']:
        reasons.append('decision_incorrect')
    return result(reasons, output['decision'])
