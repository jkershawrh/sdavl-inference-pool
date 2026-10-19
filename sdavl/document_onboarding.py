"""One bounded document workflow using measured evidence, independent of any host app."""
import argparse
from datetime import date, datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import time

from .measured_capability import canonical, digest, import_packet, select_measured
from . import portable_transport

ROOT = Path(__file__).resolve().parents[1]
PROCEDURE = json.loads((ROOT / 'contracts/document-intake-procedure-v2.json').read_text())


def loads(text):
    def object_pairs(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError('Duplicate JSON key')
            obj[key] = value
        return obj
    return json.loads(text, object_pairs_hook=object_pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def reference_parse(document):
    """Consumer-owned grammar implementation; never runs producer or model code."""
    if type(document) is not str or not 0 < len(document) <= PROCEDURE['maximum_input_chars']:
        raise ValueError('Input outside contract')
    fallback = {'status': 'review', 'order_id': None, 'quantity': None, 'delivery_date': None}
    fields = {}
    for line in document.splitlines():
        pair = line.split(':', 1)
        if len(pair) == 2:
            label, value = pair[0].strip().casefold(), pair[1].strip()
            if label in ('document', 'order id', 'quantity', 'delivery date'):
                if label in fields:
                    return fallback
                fields[label] = value
    if set(fields) != {'document', 'order id', 'quantity', 'delivery date'}:
        return fallback
    if (fields['document'].casefold() != 'purchase order'
            or re.fullmatch('[A-Z]{2}-[0-9]{4}', fields['order id']) is None
            or re.fullmatch('[0-9]+', fields['quantity']) is None
            or re.fullmatch('[0-9]{4}-[0-9]{2}-[0-9]{2}', fields['delivery date']) is None):
        return fallback
    quantity = int(fields['quantity'])
    if not 1 <= quantity <= 10000:
        return fallback
    try:
        parsed = date.fromisoformat(fields['delivery date'])
    except ValueError:
        return fallback
    return {'status': 'extract', 'order_id': fields['order id'], 'quantity': quantity,
            'delivery_date': parsed.isoformat()}


def verify(document, answer):
    if (type(answer) is not dict or set(answer) != {'status', 'order_id', 'quantity', 'delivery_date'}
            or answer['status'] not in ('extract', 'review')
            or (answer['quantity'] is not None and type(answer['quantity']) is not int)):
        return False
    try:
        return answer == reference_parse(document)
    except (TypeError, ValueError):
        return False


def execute(document, packet, profile, trust, client, *, as_of=None):
    """One supervised inference attempt; a failed answer is retained, never retried."""
    started = time.monotonic_ns()
    as_of = as_of or datetime.now(timezone.utc).isoformat()
    result = {'disposition': 'abstain', 'model_calls': 0, 'workload_actions': 0,
              'authorizes_execution': False, 'production_qualified': False}
    try:
        source_result = reference_parse(document)
        record = import_packet(packet, trust, as_of)
        if (record.task_kind != PROCEDURE['task_kind'] or record.rubric_revision != PROCEDURE['rubric_revision']
                or record.procedure_sha256 != digest(PROCEDURE) or digest(profile) != record.profile_sha256):
            raise ValueError('Workflow, procedure or runtime profile mismatch')
        if record.quality != 'passed':
            raise ValueError('A passing matching model qualification is required')
        if source_result['status'] == 'review':
            result.update(disposition='review', answer=source_result, verified=True,
                          answer_origin='deterministic_input_guard',
                          reason='Required source fields are missing, duplicated, invalid or out of scope',
                          inference_and_verification_ms=0,
                          workflow_latency_ms=math.ceil((time.monotonic_ns() - started) / 1_000_000))
            if result['workflow_latency_ms'] > 35000:
                result['disposition'] = 'deadline_failed'
            return result
        request = {'request_id': hashlib.sha256(document.encode()).hexdigest(),
                   'subject_sha256': hashlib.sha256(document.encode()).hexdigest(),
                   'task_kind': PROCEDURE['task_kind'], 'rubric_revision': PROCEDURE['rubric_revision'],
                   'environment': record.environment, 'sensitivity': 'public', 'input_unit': 'characters',
                   'input_size': len(document), 'requested_concurrency': 1, 'deadline_ms': 30000}
        availability = {'origin': 'local_experiment_budget', 'profile_id': record.profile_id,
                        'profile_sha256': record.profile_sha256, 'environment': record.environment,
                        'observed_at': as_of, 'ready': True, 'active_requests': 0, 'available_slots': 1}
        proposal = select_measured(request, [packet], [availability], as_of, trust)
        result['selection'] = proposal
        if proposal['status'] != 'selected':
            result['reason'] = proposal['reason']
            return result
    except (ValueError, KeyError, TypeError) as error:
        result['reason'] = str(error)
        return result
    result['model_calls'] = 1
    call_started = time.monotonic_ns()
    try:
        reply = client(document)
        result['response'] = reply
        result['answer_origin'] = 'model_response'
        verified = verify(document, reply.get('answer'))
        result['verified'] = verified
        result['disposition'] = ('accepted' if reply['answer']['status'] == 'extract' else 'review') if verified else 'rejected'
    except Exception as error:
        result['disposition'] = 'transport_error'
        result['error_type'] = type(error).__name__
    ended = time.monotonic_ns()
    result['inference_and_verification_ms'] = math.ceil((ended - call_started) / 1_000_000)
    result['workflow_latency_ms'] = math.ceil((ended - started) / 1_000_000)
    if result['inference_and_verification_ms'] > 30000 or result['workflow_latency_ms'] > 35000:
        result['disposition'] = 'deadline_failed'
    return result


def complete(profile, document):
    body = {'model': profile['model'], 'temperature': 0, 'seed': 0, 'stream': False, 'max_tokens': profile['max_tokens'],
            'messages': [{'role': 'system', 'content': PROCEDURE['system_message']}, {'role': 'user', 'content': document}],
            'response_format': {'type': 'json_schema', 'json_schema': {'name': 'document_intake', 'strict': True,
                                                                     'schema': PROCEDURE['output_schema']}}}
    response = portable_transport.request(profile, '/chat/completions', body)
    if response.get('model') != profile['model'] or response.get('system_fingerprint') != profile['system_fingerprint']:
        raise ValueError('Reported model identity changed')
    choices, usage = response.get('choices'), response.get('usage', {})
    if (not isinstance(choices, list) or len(choices) != 1 or choices[0].get('index') != 0
            or choices[0].get('finish_reason') != 'stop'):
        raise ValueError('Incomplete model response')
    if (any(type(usage.get(k)) is not int or usage[k] < 0 for k in ('prompt_tokens', 'completion_tokens', 'total_tokens'))
            or usage['completion_tokens'] > profile['max_tokens']
            or usage['prompt_tokens'] + usage['completion_tokens'] != usage['total_tokens']):
        raise ValueError('Unverified token budget')
    return {'answer': loads(choices[0]['message']['content']), 'usage': usage,
            'reported_model': response['model'], 'reported_system_fingerprint': response['system_fingerprint'],
            'request_sha256': digest(body)}


def write_new(path, value):
    with Path(path).open('x') as handle:
        json.dump(value, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write('\n')


def run(packet, profile, trust, cases, output):
    as_of = datetime.now(timezone.utc).isoformat()
    if trust != loads((ROOT / 'contracts/portable-pilot-issuer-v1.json').read_text()):
        raise ValueError('Pilot issuer differs from the prospectively pinned key')
    record = import_packet(packet, trust, as_of)
    if record.quality != 'passed' or record.procedure_sha256 != digest(PROCEDURE) or digest(profile) != record.profile_sha256:
        raise ValueError('A matching passing measured capability is required')
    if len(cases) != 12 or len({case['id'] for case in cases}) != 12:
        raise ValueError('Frozen confirmation denominator changed')
    if cases != loads((ROOT / 'contracts/document-intake-cases-v2.json').read_text())['confirmation']:
        raise ValueError('Pilot cases differ from the preregistered execution cohort')
    measured_inputs = {c['input_sha256'] for c in packet['receipt']['protocol']['case_manifest'].values()}
    if any(hashlib.sha256(c['document'].encode()).hexdigest() in measured_inputs for c in cases):
        raise ValueError('Confirmation overlaps qualification')
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    source_names = ['sdavl/document_onboarding.py', 'sdavl/measured_capability.py', 'sdavl/capability_selection.py',
                    'sdavl/portable_transport.py', 'contracts/document-intake-procedure-v2.json',
                    'contracts/workload-capability-v1.schema.json', 'requirements.txt',
                    'contracts/document-intake-cases-v2.json', 'contracts/portable-document-pilot-v2.json',
                    'contracts/portable-pilot-issuer-v1.json']
    source_hashes = {}
    for name in source_names:
        raw = (ROOT / name).read_bytes()
        committed = subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=ROOT)
        if raw != committed:
            raise ValueError('Live runner source is not committed: ' + name)
        source_hashes[name] = hashlib.sha256(raw).hexdigest()
    claim_id = digest({'packet': packet, 'cases': cases, 'procedure': PROCEDURE})
    claims = ROOT / 'runs/portable-claims'
    claims.mkdir(parents=True, exist_ok=True)
    claim = {'scope_sha256': claim_id, 'planned_model_calls': 8, 'planned_deterministic_reviews': 4, 'retries': 0,
             'started_at': as_of, 'source_sha256': source_hashes,
             'source_revision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()}
    write_new(claims / (claim_id + '.json'), claim)
    for name, value in [('claim.json', claim), ('packet.json', packet), ('trusted-public-key.json', trust), ('cases.json', cases)]:
        write_new(output / name, value)
    rows = []
    for case in cases:
        baseline_started = time.monotonic_ns()
        baseline_answer = reference_parse(case['document'])
        baseline_ns = time.monotonic_ns() - baseline_started
        outcome = execute(case['document'], packet, profile, trust, lambda document: complete(profile, document))
        expected_disposition = 'accepted' if case['expected']['status'] == 'extract' else 'review'
        actual_answer = outcome.get('answer', outcome.get('response', {}).get('answer'))
        correct = (outcome['disposition'] == expected_disposition and actual_answer == case['expected']
                   and outcome['model_calls'] == (1 if expected_disposition == 'accepted' else 0))
        row = {'case_id': case['id'], 'input_sha256': hashlib.sha256(case['document'].encode()).hexdigest(),
               'correct': correct, 'baseline_correct': baseline_answer == case['expected'],
               'baseline_latency_ns': baseline_ns, 'baseline_answer': baseline_answer, **outcome}
        write_new(output / (case['id'] + '.json'), row)
        rows.append(row)
        print(json.dumps({'case_id': case['id'], 'disposition': row['disposition'], 'correct': correct}), flush=True)
    unchanged = all(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == value for name, value in source_hashes.items())
    latencies = sorted(r.get('workflow_latency_ms', 0) for r in rows)
    passed = unchanged and all(r['correct'] for r in rows) and sum(r['model_calls'] for r in rows) == 8
    result = {'schema_version': 'portable-document-confirmation/v2', 'planned_cases': 12,
              'observed_cases': len(rows), 'correct': sum(r['correct'] for r in rows),
              'baseline_correct': sum(r['baseline_correct'] for r in rows),
              'model_calls': sum(r['model_calls'] for r in rows), 'retries': 0,
              'accepted': sum(r['disposition'] == 'accepted' for r in rows),
              'reviews': sum(r['disposition'] == 'review' for r in rows),
              'deterministic_reviews': sum(r.get('answer_origin') == 'deterministic_input_guard' for r in rows),
              'workflow_p95_ms': latencies[math.ceil(.95 * len(latencies)) - 1],
              'source_unchanged': unchanged, 'pilot_gate': 'GREEN' if passed else 'RED',
              'scope': 'fresh-to-target-model authored grammar cases; not independent population quality',
              'client_concurrency': 1, 'provider_capacity': 'unknown', 'hardware_sizing': 'unknown',
              'business_value': 'No advantage established; deterministic parsing suffices for this grammar.',
              'production_qualified': False, 'authorizes_execution': False, 'workload_actions': 0,
              'artifact_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in output.iterdir() if p.is_file()}}
    write_new(output / 'summary.json', result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--packet', type=Path, required=True)
    parser.add_argument('--trusted-key-file', type=Path, required=True)
    parser.add_argument('--cases', type=Path, required=True)
    parser.add_argument('--connection', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--enable-inference', action='store_true')
    args = parser.parse_args(argv)
    if not args.enable_inference:
        parser.error('explicit inference enablement required')
    packet = loads(args.packet.read_text())
    trust = loads(args.trusted_key_file.read_text())
    pack = loads(args.cases.read_text())
    connection = loads(args.connection.read_text())
    profile = {k: connection[k] for k in ('id', 'api_base', 'model', 'system_fingerprint')}
    profile.update(max_tokens=128, timeout_seconds=30)
    os.environ['WORKFLOW_API_BASE'] = profile['api_base']
    os.environ['WORKFLOW_KEY_FILE'] = connection['api_key_file']
    portable_transport.credentials(profile)
    result = run(packet, profile, trust, pack['confirmation'], args.output)
    return 0 if result['pilot_gate'] == 'GREEN' else 2


if __name__ == '__main__':
    raise SystemExit(main())
