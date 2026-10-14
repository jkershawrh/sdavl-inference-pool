"""Fictional document adapter and reference-based offline answer verifier."""
import hashlib

from .capability_selection import TaskRequest


TASK = 'document.notice-period-extraction'
RUBRIC = 'explicit-days-and-exact-citation/v1'


def digest_text(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def request_for(case):
    # Reference labels and stub answers never enter the selection request.
    return TaskRequest(request_id=case['id'], subject_sha256=digest_text(case['document']),
                       task_kind=TASK, rubric_revision=RUBRIC, environment='offline-demo',
                       sensitivity=case['sensitivity'], input_unit='characters',
                       input_size=len(case['document']),
                       requested_concurrency=case['requested_concurrency'],
                       deadline_ms=case['deadline_ms']).model_dump()


def verify_answer(case, request, selection, answer, reference):
    """Grade an authored response against a frozen label and exact source span.

    Labels are trusted development inputs. No legal interpretation or source
    authentication is claimed. Passing this verifier cannot authorize an action.
    """
    reasons = []
    expected_keys = {'request_id', 'subject_sha256', 'profile_sha256', 'disposition',
                     'notice_days', 'citation', 'elapsed_ms'}
    if not isinstance(answer, dict) or set(answer) != expected_keys:
        return {'accepted': False, 'reasons': ['invalid_answer_shape']}
    if selection['status'] != 'selected':
        return {'accepted': False, 'reasons': ['no_selected_profile']}
    if (answer['request_id'] != request['request_id']
            or case['id'] != request['request_id']
            or selection['request_id'] != request['request_id']
            or selection['subject_sha256'] != request['subject_sha256']
            or answer['subject_sha256'] != request['subject_sha256']
            or request['subject_sha256'] != digest_text(case['document'])
            or answer['profile_sha256'] != selection['selected_profile_sha256']):
        reasons.append('answer_binding_mismatch')
    if type(answer['elapsed_ms']) is not int or not 0 <= answer['elapsed_ms'] <= request['deadline_ms']:
        reasons.append('deadline_not_met')
    if answer['disposition'] != reference['disposition']:
        reasons.append('disposition_incorrect')
    if answer['disposition'] == 'needs_review':
        if answer['notice_days'] is not None or answer['citation'] is not None:
            reasons.append('review_must_not_claim_extraction')
    elif answer['disposition'] == 'extracted':
        if type(answer['notice_days']) is not int or answer['notice_days'] != reference['notice_days']:
            reasons.append('value_incorrect')
        citation = answer['citation']
        if (not isinstance(citation, dict) or set(citation) != {'start', 'end', 'quote'}
                or type(citation['start']) is not int or type(citation['end']) is not int
                or not 0 <= citation['start'] < citation['end'] <= len(case['document'])
                or citation != reference['citation']
                or case['document'][citation['start']:citation['end']] != citation['quote']):
            reasons.append('citation_incorrect')
    else:
        reasons.append('invalid_disposition')
    return {'accepted': not reasons, 'reasons': reasons,
            'disposition': answer['disposition'], 'reference_based': True,
            'authorizes_execution': False}
