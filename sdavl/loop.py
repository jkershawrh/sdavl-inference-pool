"""Small read-only SDAVL contract. No workload executor or production writer."""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def now():
    return datetime.now(timezone.utc).isoformat()

def save_new(path, value):
    with Path(path).open('x') as f:
        f.write(json.dumps(value, indent=2, ensure_ascii=False)+'\n')

def evidence_gate(event, memory=()):
    # Historical memory is deliberately excluded from current-evidence sufficiency.
    task = str(event.get('task') or '').strip().lower()
    error = str(event.get('error') or '').strip().lower().rstrip('.')
    reasons = []
    if task in ('', 'unknown task'):
        reasons.append('missing_task')
    if error in ('', 'unknown error'):
        reasons.append('missing_error')
    if error in ('one or more items failed', 'items failed', 'the command exited with a non-zero return code', 'non-zero return code'):
        reasons.append('generic_failure_wrapper')
    if error in ('job terminated due to timeout', 'timed out', 'timeout'):
        reasons.append('timeout_without_underlying_result')
    return {'requires_job_evidence': bool(reasons), 'reasons': reasons,
            'next_step': 'retrieve_job_evidence' if reasons else 'continue_evidence_classification',
            'diagnosis_established': False, 'mutation_allowed': False}

def authorize(request, case, permissions):
    if 'read_job_evidence' not in permissions:
        return False
    job = str(case.get('job_id', ''))
    if not job.isdecimal() or not case.get('source_instance'):
        return False
    allowed = {f'/api/v2/jobs/{job}/',
               f'/api/v2/jobs/{job}/job_events/?failed=true&page_size=20&order_by=counter'}
    return (request.get('method') == 'GET' and request.get('controller') == case['source_instance']
            and request.get('path') in allowed and set(request) == {'method', 'controller', 'path'})

def append(path, kind, payload):
    path = Path(path)
    records = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
    if records and not verify_chain(records):
        raise ValueError('Existing record chain is invalid')
    record = {'sequence': len(records)+1, 'recorded_at': now(), 'kind': kind,
              'previous_hash': records[-1]['hash'] if records else None, 'payload': payload}
    record['hash'] = digest(record)
    with path.open('a') as f:
        f.write(json.dumps(record, ensure_ascii=False)+'\n')
    return record

def verify_chain(records):
    prior = None
    for i, record in enumerate(records, 1):
        body = {k: v for k, v in record.items() if k != 'hash'}
        if record.get('sequence') != i or record.get('previous_hash') != prior or digest(body) != record.get('hash'):
            return False
        prior = record['hash']
    return True

def update_hypothesis(hypothesis, evidence, evidence_id, verdict):
    """Apply an explicit reviewed interpretation, preserving scope and uncertainty."""
    if verdict not in ('supported', 'contradicted', 'inconclusive'):
        raise ValueError('Invalid hypothesis verdict')
    if evidence_id not in evidence:
        raise ValueError('Unresolvable evidence citation')
    if verdict == 'contradicted' and not evidence[evidence_id].get('positive_counterevidence'):
        raise ValueError('Missing evidence alone cannot contradict a hypothesis')
    return {**hypothesis, 'status': verdict, 'evidence_ids': [evidence_id],
            'remediation_verified': False, 'authority_expanded': False}
