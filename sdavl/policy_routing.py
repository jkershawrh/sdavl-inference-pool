"""Optional bounded policy-routing research adapter; no workload actions."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import time

from .support_routing import (Baselines, authenticate, canonical, digest, file_sha,
                              loads, read, write_new)
from . import portable_transport

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ['sdavl/policy_routing.py', 'sdavl/support_routing.py', 'sdavl/portable_transport.py',
          'requirements.txt', 'requirements-support-routing.txt',
          'contracts/policy-routing-v1.json', 'contracts/portable-pilot-issuer-v1.json']


class MechanicalFailure(ValueError):
    """Stop subsequent dispatch after a transport or envelope failure."""


def source_pin():
    hashes = {}
    for name in SOURCE:
        raw = (ROOT / name).read_bytes()
        if raw != subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=ROOT):
            raise ValueError('Consumer source must be committed: ' + name)
        hashes[name] = hashlib.sha256(raw).hexdigest()
    return {'revision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(), 'sha256': hashes}


def validate_facts(facts):
    if (type(facts) is not dict or set(facts) != {'case_age_days', 'priority_customer'}
            or type(facts['case_age_days']) is not int or not 0 <= facts['case_age_days'] <= 30
            or type(facts['priority_customer']) is not bool):
        raise ValueError('Invalid structured case facts')


def apply_policy(intent, facts, rules):
    validate_facts(facts)
    if not isinstance(rules, list) or not rules:
        raise ValueError('No active policy rules')
    ids = set()
    for rule in rules:
        if (set(rule) != {'id', 'when', 'queue'} or not isinstance(rule['when'], dict)
                or not set(rule['when']) <= {'intent', 'priority_customer', 'min_case_age_days'}
                or not rule['when'] or rule['id'] in ids):
            raise ValueError('Invalid policy rule')
        ids.add(rule['id'])
    if intent == 'review':
        return {'queue': 'review', 'rule_id': 'unresolved'}
    for rule in rules:
        when = rule['when']
        if ('intent' in when and when['intent'] != intent
                or 'priority_customer' in when and when['priority_customer'] is not facts['priority_customer']
                or 'min_case_age_days' in when and facts['case_age_days'] < when['min_case_age_days']):
            continue
        return {'queue': rule['queue'], 'rule_id': rule['id']}
    return {'queue': 'review', 'rule_id': 'unresolved'}


def input_digest(case):
    return digest({k: case[k] for k in ('message_id', 'text', 'facts', 'policy_version')})


def request_body(profile, protocol, case, examples):
    rules = protocol['policies'][case['policy_version']]['rules']
    queues = sorted({r['queue'] for r in rules} | {'review'})
    ids = [r['id'] for r in rules] + ['unresolved']
    return {'model': profile['model'], 'temperature': 0, 'seed': 0, 'stream': False,
            'max_tokens': profile['max_tokens'],
            'messages': [{'role': 'system', 'content': protocol['system_message'] + '\nCategory definitions: ' + json.dumps(protocol['labels'])},
                         {'role': 'user', 'content': json.dumps({'customer_message': case['text'], 'facts': case['facts'],
                          'active_policy': {'version': case['policy_version'], 'semantics': protocol['policy_semantics'], 'rules': rules},
                          'labeled_training_examples': examples}, ensure_ascii=False)}],
            'response_format': {'type': 'json_schema', 'json_schema': {'name': 'policy_routing', 'strict': True,
                'schema': {'type': 'object', 'additionalProperties': False, 'required': ['queue', 'rule_id'],
                           'properties': {'queue': {'type': 'string', 'enum': queues}, 'rule_id': {'type': 'string', 'enum': ids}}}}}}


def decode_answer(raw, rules):
    answer = loads(raw)
    allowed = {(r['queue'], r['id']) for r in rules} | {('review', 'unresolved')}
    if (type(answer) is not dict or set(answer) != {'queue', 'rule_id'}
            or type(answer['queue']) is not str or type(answer['rule_id']) is not str
            or (answer['queue'], answer['rule_id']) not in allowed):
        raise ValueError('Invalid queue and rule proposal')
    return answer


def complete(profile, protocol, case, body):
    try:
        response = portable_transport.request(profile, '/chat/completions', body)
    except Exception as error:
        raise MechanicalFailure('transport_' + type(error).__name__) from None
    if response.get('model') != profile['model'] or response.get('system_fingerprint') != profile['system_fingerprint']:
        raise MechanicalFailure('reported_identity_changed')
    choices, usage = response.get('choices'), response.get('usage', {})
    if (not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict)
            or type(choices[0].get('index')) is not int or choices[0]['index'] != 0
            or choices[0].get('finish_reason') != 'stop'):
        raise MechanicalFailure('incomplete_response')
    if (not isinstance(usage, dict)
            or any(type(usage.get(k)) is not int or usage[k] < 0 for k in ('prompt_tokens', 'completion_tokens', 'total_tokens'))
            or usage['completion_tokens'] > profile['max_tokens'] or usage['total_tokens'] != usage['prompt_tokens'] + usage['completion_tokens']):
        raise MechanicalFailure('unverified_token_budget')
    if not isinstance(choices[0].get('message'), dict):
        raise MechanicalFailure('invalid_message_envelope')
    raw = choices[0]['message'].get('content')
    result = {'usage': usage, 'reported_model': response['model'], 'reported_system_fingerprint': response['system_fingerprint'], 'raw_content': raw}
    try:
        result.update(status='completed', answer=decode_answer(raw, protocol['policies'][case['policy_version']]['rules']))
    except (TypeError, ValueError, KeyError):
        result.update(status='invalid_proposal')
    return result


def validate_plan(payload, profile):
    protocol = read(ROOT / 'contracts/policy-routing-v1.json')
    if (payload['experiment_id'] != protocol['experiment_id'] or payload['protocol'] != protocol
            or payload['profile'] != profile or payload['consumer_source']['sha256'] != source_pin()['sha256']):
        raise ValueError('Research scope, protocol, profile or source mismatch')
    inputs, training = payload['inputs'], payload['training']
    if len(inputs) != protocol['planned_cases'] or len({x['case_id'] for x in inputs}) != len(inputs):
        raise ValueError('Incomplete or duplicate inputs')
    for row in training:
        if set(row) != {'text', 'category'} or type(row['text']) is not str or row['category'] not in protocol['labels']:
            raise ValueError('Invalid training example')
    normalized = lambda text: ' '.join(text.casefold().split())
    train_texts = {normalized(x['text']) for x in training}
    groups = {}
    for case in inputs:
        if (set(case) != {'case_id', 'message_id', 'text', 'facts', 'policy_version', 'input_sha256'}
                or case['policy_version'] not in protocol['policies'] or type(case['text']) is not str
                or not 0 < len(case['text']) <= 4096 or normalized(case['text']) in train_texts
                or case['message_id'] != 'banking-' + hashlib.sha256(case['text'].encode()).hexdigest()[:20]
                or case['input_sha256'] != input_digest(case) or case['case_id'] != 'policy-' + input_digest(case)[:24]):
            raise ValueError('Invalid context binding, reference leakage or training overlap')
        validate_facts(case['facts'])
        groups.setdefault(case['message_id'], []).append(case)
    if len(groups) != protocol['planned_messages']:
        raise ValueError('Wrong independent-message denominator')
    for cases in groups.values():
        if (len(cases) != 2 or {c['policy_version'] for c in cases} != set(protocol['policies'])
                or len({digest({'text': c['text'], 'facts': c['facts']}) for c in cases}) != 1):
            raise ValueError('Invalid paired policy contexts')
    return protocol


def run(packet, profile, output):
    trust = read(ROOT / 'contracts/portable-pilot-issuer-v1.json')
    now = datetime.now(timezone.utc).isoformat()
    payload = authenticate(packet, trust, now)
    protocol = validate_plan(payload, profile)
    pin = source_pin()
    engine = Baselines(payload['training'])
    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    claims = ROOT / 'runs/policy-routing-claims'; claims.mkdir(parents=True, exist_ok=True)
    claim = {'experiment_id': protocol['experiment_id'], 'packet_sha256': digest(packet), 'started_at': now, 'source_pin': pin, 'max_model_calls': protocol['planned_cases'], 'retries': 0}
    write_new(claims / (protocol['experiment_id'] + '.json'), claim)
    write_new(output / 'claim.json', claim); write_new(output / 'packet.json', packet)
    rows, stop = [], None
    for case in payload['inputs']:
        if any(file_sha(ROOT / n) != h for n, h in pin['sha256'].items()):
            raise ValueError('Source drift; attempt consumed')
        authenticate(packet, trust, datetime.now(timezone.utc).isoformat())
        predictions, examples = engine.predict(case['text'])
        baselines = {}
        for name, prediction in predictions.items():
            start = time.monotonic_ns()
            answer = apply_policy(prediction['queue'], case['facts'], protocol['policies'][case['policy_version']]['rules'])
            baselines[name] = {'intent': prediction['queue'], 'answer': answer, 'latency_ns': prediction['latency_ns'] + time.monotonic_ns() - start}
        body = request_body(profile, protocol, case, examples)
        write_new(output / (case['case_id'] + '-intent.json'), {'case_id': case['case_id'], 'input_sha256': case['input_sha256'], 'request_body': body,
                  'request_sha256': digest(body), 'started_at': datetime.now(timezone.utc).isoformat(), 'attempt': 0 if stop else 1})
        started = time.monotonic_ns(); calls = int(stop is None)
        if stop:
            model = {'status': 'unrun', 'reason': stop}
        else:
            try:
                model = complete(profile, protocol, case, body)
            except MechanicalFailure as error:
                stop = str(error); model = {'status': 'mechanical_error', 'reason': stop}
        elapsed = math.ceil((time.monotonic_ns() - started) / 1_000_000) if calls else 0
        row = {'case_id': case['case_id'], 'message_id': case['message_id'], 'policy_version': case['policy_version'], 'input_sha256': case['input_sha256'],
               'model': model, 'model_calls': calls, 'inference_latency_ms': elapsed,
               'retrieval_ns': predictions['word_char_tfidf_nearest_neighbor']['latency_ns'],
               'latency_ms': elapsed + math.ceil(predictions['word_char_tfidf_nearest_neighbor']['latency_ns'] / 1_000_000) if calls else 0,
               'baselines': baselines, 'retrieved_training_examples': examples, 'finished_at': datetime.now(timezone.utc).isoformat(),
               'production_qualified': False, 'authorizes_execution': False, 'workload_actions': 0}
        write_new(output / (case['case_id'] + '.json'), row); rows.append(row)
        print(json.dumps({'case_id': case['case_id'], 'status': model['status'], 'latency_ms': row['latency_ms']}), flush=True)
    import numpy, scipy, sklearn
    summary = {'schema_version': 'policy-routing-observations/v1', 'packet_sha256': digest(packet), 'source_pin': pin,
               'source_unchanged': all(file_sha(ROOT / n) == h for n, h in pin['sha256'].items()),
               'planned_cases': protocol['planned_cases'], 'observed_cases': len(rows), 'model_calls': sum(r['model_calls'] for r in rows),
               'unrun_cases': sum(r['model']['status'] == 'unrun' for r in rows), 'stop_reason': stop, 'retries': 0, 'baseline_fit_ms': engine.fit_ms,
               'libraries': {'scikit-learn': sklearn.__version__, 'numpy': numpy.__version__, 'scipy': scipy.__version__},
               'artifact_sha256': {p.name: file_sha(p) for p in output.iterdir() if p.is_file()},
               'truth_scope': 'Proposal shape and input bindings only; correctness is scored later against separate policy-derived references.',
               'production_qualified': False, 'authorizes_execution': False, 'workload_actions': 0}
    write_new(output / 'summary.json', summary)
    return summary


def policy_grid(protocol):
    return [{'intent': intent, 'facts': {'case_age_days': age, 'priority_customer': priority}, 'policy_version': version,
             'answer': apply_policy(intent, {'case_age_days': age, 'priority_customer': priority}, policy['rules'])}
            for version, policy in protocol['policies'].items() for intent in protocol['labels'] for age in range(31) for priority in (False, True)]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('mode', choices=('pin', 'grid', 'run'))
    parser.add_argument('--output', type=Path, required=True); parser.add_argument('--packet', type=Path); parser.add_argument('--connection', type=Path); parser.add_argument('--enable-inference', action='store_true')
    args = parser.parse_args()
    if args.mode == 'pin': write_new(args.output, source_pin())
    elif args.mode == 'grid': write_new(args.output, {'source_pin': source_pin(), 'rows': policy_grid(read(ROOT / 'contracts/policy-routing-v1.json')), 'inference_calls': 0})
    else:
        if not args.enable_inference or not args.packet or not args.connection: parser.error('Explicit packet, private connection and inference enablement required')
        connection = read(args.connection); protocol = read(ROOT / 'contracts/policy-routing-v1.json')
        profile = {k: connection[k] for k in ('id', 'api_base', 'model', 'system_fingerprint')}; profile.update(max_tokens=protocol['model_max_tokens'], timeout_seconds=protocol['model_timeout_seconds'])
        os.environ['WORKFLOW_API_BASE'] = profile['api_base']; os.environ['WORKFLOW_KEY_FILE'] = connection['api_key_file']; portable_transport.credentials(profile)
        run(read(args.packet), profile, args.output)
