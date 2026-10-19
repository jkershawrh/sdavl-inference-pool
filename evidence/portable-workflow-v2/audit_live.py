"""Post-run audit of retained v2 evidence; makes no network or model calls.

Run from the consumer root with its Python environment and PYTHONPATH=.
The optional as-of time replays admission only; it never renews qualification.
"""
import argparse
import copy
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
import subprocess

from sdavl.document_onboarding import execute, reference_parse
from sdavl.measured_capability import digest, import_packet, select_measured


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(producer, consumer, as_of):
    checks = []

    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(name)

    qdir = producer / 'evidence/portable-workflow-v2/qualification'
    edir = consumer / 'evidence/portable-workflow-v2/execution'
    freeze = read(producer / 'evidence/portable-workflow-v2/freeze.json')
    packet, summary = read(qdir / 'packet.json'), read(qdir / 'summary.json')
    execution = read(edir / 'summary.json')
    trust = read(consumer / 'contracts/portable-pilot-issuer-v1.json')
    profile = packet['receipt']['profile']
    record = import_packet(packet, trust, as_of)
    check('real packet authenticates against prospectively pinned issuer', record.quality == 'passed')
    check('consumer retained exact producer packet', read(edir / 'packet.json') == packet)
    check('consumer retained pinned trust', read(edir / 'trusted-public-key.json') == trust)
    unsigned_freeze = {k: v for k, v in freeze.items() if k != 'freeze_sha256'}
    check('freeze content hash', digest(unsigned_freeze) == freeze['freeze_sha256'])
    check('receipt binds frozen source and protocol',
          packet['receipt']['protocol'] == freeze['protocol']
          and packet['receipt']['provenance']['freeze_sha256'] == freeze['freeze_sha256']
          and packet['receipt']['provenance']['source_revision'] == freeze['source_revision']
          and packet['receipt']['provenance']['source_sha256'] == freeze['source_sha256'])
    consumer_claim = read(edir / 'claim.json')
    for label, root, revision, hashes in (
        ('producer', producer, freeze['source_revision'], freeze['source_sha256']),
        ('consumer', consumer, consumer_claim['source_revision'], consumer_claim['source_sha256']),
    ):
        for name, expected in hashes.items():
            committed = subprocess.check_output(['git', 'show', revision + ':' + name], cwd=root)
            check(label + ' source binding: ' + name,
                  sha(root / name) == expected == hashlib.sha256(committed).hexdigest())
    for name in ('document-intake-cases-v2.json', 'document-intake-procedure-v2.json',
                 'portable-document-pilot-v2.json', 'portable-pilot-issuer-v1.json',
                 'workload-capability-v1.schema.json'):
        check('independent contract copies match: ' + name,
              (producer / 'contracts' / name).read_bytes() == (consumer / 'contracts' / name).read_bytes())
    for label, directory, result in (('qualification', qdir, summary), ('execution', edir, execution)):
        for name, expected in result['artifact_sha256'].items():
            check(label + ' artifact: ' + name, sha(directory / name) == expected)
    cases = freeze['cases']
    qcases = {c['id']: c for c in cases['qualification']}
    fcases = {c['id']: c for c in cases['confirmation']}
    check('12 separate execution inputs', len(fcases) == 12 and
          not {c['document'] for c in qcases.values()} & {c['document'] for c in fcases.values()})
    check('retained execution cases match preregistration', read(edir / 'cases.json') == cases['confirmation'])
    rows = packet['receipt']['rows']
    check('all 24 planned attempts retained', len(rows) == 24 and
          {(r['concurrency'], r['case_id']) for r in rows} == {(n, c) for n in (1, 2) for c in qcases})
    for row in rows:
        case = qcases[row['case_id']]
        saved = read(qdir / ('load-' + str(row['concurrency']) + '-' + row['case_id'] + '.json'))
        response = saved['response']
        check('measured source and output: ' + str(row['concurrency']) + '/' + row['case_id'],
              saved['measurement'] == row and digest(response) == row['output_sha256']
              and response['answer'] == case['expected']
              and row['input_sha256'] == hashlib.sha256(case['document'].encode()).hexdigest()
              and row['reference_sha256'] == digest(case['expected'])
              and response['reported_model'] == profile['model']
              and response['reported_system_fingerprint'] == profile['system_fingerprint'])
    baseline = read(qdir / 'baseline.json')
    check('qualification baseline independently matches all references', len(baseline) == 12 and
          all(r['answer'] == qcases[r['case_id']]['expected'] and r['correct'] for r in baseline))
    executions = [read(edir / (identity + '.json')) for identity in fcases]
    for row in executions:
        case = fcases[row['case_id']]
        expected_disposition = 'accepted' if case['expected']['status'] == 'extract' else 'review'
        answer = row.get('answer', row.get('response', {}).get('answer'))
        model_expected = expected_disposition == 'accepted'
        check('execution and independent baseline: ' + row['case_id'],
              row['input_sha256'] == hashlib.sha256(case['document'].encode()).hexdigest()
              and answer == case['expected'] == row['baseline_answer']
              and row['disposition'] == expected_disposition and row['correct'] and row['verified']
              and row['model_calls'] == int(model_expected) and row['workload_actions'] == 0
              and row['answer_origin'] == ('model_response' if model_expected else 'deterministic_input_guard')
              and ('response' in row) == model_expected
              and row['authorizes_execution'] is False and row['production_qualified'] is False
              and row['inference_and_verification_ms'] <= 30000 and row['workflow_latency_ms'] <= 35000)
    check('summary matches retained execution', execution['correct'] == 12
          and execution['accepted'] == 8 and execution['reviews'] == 4
          and execution['model_calls'] == 8 and execution['retries'] == 0
          and execution['deterministic_reviews'] == 4
          and execution['pilot_gate'] == 'GREEN'
          and execution['workflow_p95_ms'] == sorted(r['workflow_latency_ms'] for r in executions)[11])

    controls = []

    def refused(name, candidate=packet, keys=trust, now=as_of, revoked=()):
        try:
            import_packet(candidate, keys, now, revoked)
        except ValueError:
            controls.append({'control': name, 'passed': True, 'model_calls': 0})
        else:
            raise AssertionError('admitted negative control: ' + name)

    for field in ('record', 'receipt', 'signature'):
        candidate = copy.deepcopy(packet)
        if field == 'record':
            candidate[field]['quality'] = 'failed'
        elif field == 'receipt':
            candidate[field]['rows'].pop()
        else:
            candidate[field] = '00' * 64
        refused('tampered ' + field, candidate=candidate)
    refused('unknown issuer', keys={})
    refused('expired record', now=record.expires_at)
    refused('revoked record', revoked=(record.record_id,))
    document = cases['confirmation'][0]['document']
    request = {'request_id': 'offline-control', 'subject_sha256': hashlib.sha256(document.encode()).hexdigest(),
               'task_kind': record.task_kind, 'rubric_revision': record.rubric_revision,
               'environment': record.environment, 'sensitivity': 'public', 'input_unit': 'characters',
               'input_size': len(document), 'requested_concurrency': 1, 'deadline_ms': 30000}
    budget = {'origin': 'local_experiment_budget', 'profile_id': record.profile_id,
              'profile_sha256': record.profile_sha256, 'environment': record.environment,
              'observed_at': as_of, 'ready': True, 'active_requests': 0, 'available_slots': 1}
    for name, changed in (('wrong task', {'task_kind': 'unmeasured-workflow'}),
                          ('unsupported concurrency', {'requested_concurrency': 3}),
                          ('input beyond measured bound', {'input_size': max(p.input_size_max for p in record.load_points) + 1})):
        result = select_measured(dict(request, **changed), [packet], [budget], as_of, trust)
        check(name + ' abstains', result['status'] == 'abstain')
        controls.append({'control': name, 'passed': True, 'model_calls': 0, 'outcome': result})
    stale = dict(budget, observed_at=(datetime.fromisoformat(as_of) - timedelta(minutes=2)).isoformat())
    result = select_measured(request, [packet], [stale], as_of, trust)
    check('stale local budget defers', result['status'] == 'defer')
    controls.append({'control': 'stale local budget', 'passed': True, 'model_calls': 0, 'outcome': result})

    def no_call(_):
        raise AssertionError('invalid input reached client')

    for name, invalid in (('missing input', None), ('empty input', ''), ('oversized input', 'x' * 2049)):
        result = execute(invalid, packet, profile, trust, no_call, as_of=as_of)
        check(name + ' rejected before client', result['model_calls'] == 0 and result['disposition'] == 'abstain')
        controls.append({'control': name, 'passed': True, 'model_calls': 0, 'outcome': result})
    fake = dict(cases['confirmation'][0]['expected'], quantity=9999)
    result = execute(document, packet, profile, trust, lambda _: {'answer': fake}, as_of=as_of)
    check('fabricated answer rejected', result['disposition'] == 'rejected')
    controls.append({'control': 'fabricated answer', 'passed': True, 'model_calls': 0,
                     'client': 'offline injected answer; one simulated client invocation'})
    duplicate = document + 'Quantity: 100\n'
    result = execute(duplicate, packet, profile, trust, no_call, as_of=as_of)
    check('duplicate field retained for review', result['disposition'] == 'review' and result['model_calls'] == 0)
    controls.append({'control': 'duplicate field', 'passed': True, 'model_calls': 0,
                     'client': 'no client invocation; deterministic input review'})
    return {'schema_version': 'portable-workflow-postrun-audit/v2', 'audited_as_of': as_of,
            'scope': 'post-run artifact audit and offline negative controls; not new independent labels',
            'all_passed': True, 'checks': checks, 'negative_controls': controls,
            'negative_controls_passed': len(controls), 'audit_model_calls': 0,
            'qualification_correct': 24, 'qualification_unique_cases': 12,
            'execution_correct': 12, 'total_real_model_calls': 32, 'retries': 0,
            'baseline_correct': 24, 'baseline_unique_cases': 24,
            'producer_source_revision': freeze['source_revision'],
            'consumer_source_revision': consumer_claim['source_revision'],
            'freeze_sha256': freeze['freeze_sha256'],
            'packet_sha256': sha(qdir / 'packet.json'),
            'qualification_summary_sha256': sha(qdir / 'summary.json'),
            'execution_summary_sha256': sha(edir / 'summary.json')}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--producer', type=Path, required=True)
    parser.add_argument('--consumer', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--as-of', help='Historical admission replay; never use to dispatch')
    args = parser.parse_args()
    result = audit(args.producer, args.consumer, args.as_of or datetime.now(timezone.utc).isoformat())
    result['audit_source_sha256'] = sha(Path(__file__))
    with args.output.open('x') as handle:
        json.dump(result, handle, indent=2)
        handle.write('\n')
    print(json.dumps({k: v for k, v in result.items() if k not in ('checks', 'negative_controls')}, indent=2))
