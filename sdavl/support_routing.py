"""Explicitly enabled research-only support routing; no customer or payment actions."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import time
import warnings

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from . import portable_transport

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ['sdavl/support_routing.py', 'sdavl/portable_transport.py', 'requirements.txt',
          'requirements-support-routing.txt', 'contracts/support-routing-v1.json',
          'contracts/portable-pilot-issuer-v1.json']


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def loads(raw):
    def unique(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj: raise ValueError('Duplicate JSON key')
            obj[key] = value
        return obj
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def read(path):
    return loads(Path(path).read_text())


def write_new(path, value):
    with Path(path).open('x') as handle:
        json.dump(value, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write('\n')


def authenticate(packet, trust, as_of):
    if set(packet) != {'payload', 'signature'} or len(canonical(packet)) > 2_000_000:
        raise ValueError('Invalid evaluation packet')
    payload = packet['payload']
    if (payload['schema_version'] != 'workflow-evaluation-plan/v1'
            or payload['authorizes_execution'] is not False or payload['production_qualified'] is not False):
        raise ValueError('Only a research plan without execution authority is supported')
    try:
        public = trust[payload['issuer_id']]
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public)).verify(bytes.fromhex(packet['signature']), canonical(payload))
        now, start, end = (datetime.fromisoformat(x.replace('Z', '+00:00'))
                           for x in (as_of, payload['created_at'], payload['expires_at']))
        if any(x.tzinfo is None for x in (now, start, end)) or not start <= now < end or end - start > timedelta(days=1):
            raise ValueError('Evaluation plan is expired, future dated or too long lived')
    except (InvalidSignature, KeyError, TypeError) as error:
        raise ValueError('Evaluation issuer or signature is not trusted') from error
    return payload


def source_pin():
    hashes = {}
    for name in SOURCE:
        raw = (ROOT / name).read_bytes()
        if raw != subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=ROOT):
            raise ValueError('Consumer source must be committed: ' + name)
        hashes[name] = hashlib.sha256(raw).hexdigest()
    return {'revision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(), 'sha256': hashes}


def keyword_queue(text):
    text = text.casefold()
    rules = [
        ('Refund_not_showing_up', r'(refund|reimburse).*(not|yet|missing|where|wait)|(?:not|yet|missing|where|wait).*(refund|reimburse)'),
        ('transaction_charged_twice', r'twice|double|duplicate|two (charges|payments|transactions)'),
        ('card_payment_not_recognised', r'unrecogni[sz]|don.t recogni[sz]|didn.t (make|buy)|unknown|unauthori[sz]|fraud'),
        ('declined_card_payment', r'declin|reject|refus|denied|won.t (work|go)|cannot pay|can.t pay'),
        ('pending_card_payment', r'pending|processing|not completed|hasn.t completed|still waiting'),
        ('request_refund', r'refund|reimburse|return my money|money back|chargeback|dispute'),
    ]
    matches = [label for label, pattern in rules if re.search(pattern, text)]
    return matches[0] if matches else 'review'


class Baselines:
    def __init__(self, training):
        from sklearn.exceptions import ConvergenceWarning
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.pipeline import FeatureUnion
        from sklearn.preprocessing import normalize
        from sklearn.svm import LinearSVC
        labels_by_text = {}
        for item in training:
            norm = ' '.join(item['text'].casefold().split())
            if norm in labels_by_text and labels_by_text[norm] != item['category']:
                raise ValueError('Conflicting training labels')
            labels_by_text[norm] = item['category']
        self.training = training
        self.vectorizer = FeatureUnion([
            ('word', TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
            ('char', TfidfVectorizer(analyzer='char_wb', ngram_range=(3, 5), sublinear_tf=True)),
        ])
        started = time.monotonic_ns()
        self.matrix = normalize(self.vectorizer.fit_transform([x['text'] for x in training]))
        self.svm = LinearSVC(C=1.0, class_weight='balanced', random_state=0, max_iter=20000, dual='auto')
        with warnings.catch_warnings():
            warnings.simplefilter('error', ConvergenceWarning)
            self.svm.fit(self.matrix, [x['category'] for x in training])
        self.fit_ms = math.ceil((time.monotonic_ns() - started) / 1_000_000)

    def predict(self, text):
        from sklearn.preprocessing import normalize
        started = time.monotonic_ns()
        vector = normalize(self.vectorizer.transform([text]))
        feature_ns = time.monotonic_ns() - started
        started = time.monotonic_ns()
        label = str(self.svm.predict(vector)[0])
        svm_ns = time.monotonic_ns() - started
        started = time.monotonic_ns()
        similarities = (self.matrix @ vector.T).toarray().ravel()
        nearest = similarities.argsort(kind='stable')[::-1][:3]
        nn_ns = time.monotonic_ns() - started
        started = time.monotonic_ns()
        keyword = keyword_queue(text)
        keyword_ns = time.monotonic_ns() - started
        return {'word_char_tfidf_linear_svc': {'queue': label, 'latency_ns': feature_ns + svm_ns},
                'word_char_tfidf_nearest_neighbor': {'queue': self.training[int(nearest[0])]['category'], 'latency_ns': feature_ns + nn_ns},
                'keyword_rules': {'queue': keyword, 'latency_ns': keyword_ns}}, [self.training[int(i)] for i in nearest]


def messages(protocol, text, examples):
    return [{'role': 'system', 'content': protocol['system_message'] + '\nAllowed categories:\n' + json.dumps(protocol['labels'])},
            {'role': 'user', 'content': json.dumps({'labeled_training_examples': examples, 'customer_message': text}, ensure_ascii=False)}]


def decode_answer(raw, labels):
    answer = loads(raw)
    if type(answer) is not dict or set(answer) != {'queue'} or answer['queue'] not in set(labels) | {'review'}:
        raise ValueError('Invalid routing proposal')
    return answer['queue']


def complete(profile, protocol, text, examples):
    body = {'model': profile['model'], 'temperature': 0, 'seed': 0, 'stream': False, 'max_tokens': profile['max_tokens'],
            'messages': messages(protocol, text, examples),
            'response_format': {'type': 'json_schema', 'json_schema': {'name': 'support_routing', 'strict': True,
                'schema': {'type': 'object', 'additionalProperties': False, 'required': ['queue'],
                           'properties': {'queue': {'type': 'string', 'enum': list(protocol['labels']) + ['review']}}}}}}
    response = portable_transport.request(profile, '/chat/completions', body)
    choices, usage = response.get('choices'), response.get('usage', {})
    if response.get('model') != profile['model'] or response.get('system_fingerprint') != profile['system_fingerprint']:
        raise ValueError('Reported model identity changed')
    if not isinstance(choices, list) or len(choices) != 1 or choices[0].get('index') != 0 or choices[0].get('finish_reason') != 'stop':
        raise ValueError('Incomplete model response')
    if (any(type(usage.get(k)) is not int or usage[k] < 0 for k in ('prompt_tokens', 'completion_tokens', 'total_tokens'))
            or usage['completion_tokens'] > profile['max_tokens'] or usage['prompt_tokens'] + usage['completion_tokens'] != usage['total_tokens']):
        raise ValueError('Unverified token budget')
    return {'status': 'completed', 'queue': decode_answer(choices[0]['message']['content'], protocol['labels']),
            'usage': usage, 'reported_model': response['model'], 'reported_system_fingerprint': response['system_fingerprint'],
            'request_sha256': digest(body), 'prompt': body['messages'],
            'semantic_correctness': 'unverified proposal; scored later against separate upstream references'}


def validate_plan(payload, profile):
    protocol = read(ROOT / 'contracts/support-routing-v1.json')
    if payload['protocol'] != protocol or payload['profile'] != profile or payload['experiment_id'] != protocol['experiment_id']:
        raise ValueError('Protocol or profile mismatch')
    if payload['consumer_source']['sha256'] != source_pin()['sha256']:
        raise ValueError('Consumer source differs from signed plan')
    cases, training = payload['inputs'], payload['training']
    if len(cases) != protocol['planned_cases'] or len({c['case_id'] for c in cases}) != len(cases):
        raise ValueError('Planned denominator changed')
    train_texts = {' '.join(r['text'].casefold().split()) for r in training}
    for case in cases:
        if (set(case) != {'case_id', 'text', 'input_sha256'} or not re.fullmatch(r'banking-[a-f0-9]{20}', case['case_id'])
                or type(case['text']) is not str or not 0 < len(case['text']) <= 4096
                or hashlib.sha256(case['text'].encode()).hexdigest() != case['input_sha256']
                or ' '.join(case['text'].casefold().split()) in train_texts):
            raise ValueError('Invalid input, leaked label or training overlap')
    for row in training:
        if set(row) != {'text', 'category'} or row['category'] not in protocol['labels']:
            raise ValueError('Invalid training reference')
    return protocol


def run(packet, profile, output):
    trust = read(ROOT / 'contracts/portable-pilot-issuer-v1.json')
    now = datetime.now(timezone.utc).isoformat()
    payload = authenticate(packet, trust, now)
    protocol = validate_plan(payload, profile)
    pin = source_pin()
    engine = Baselines(payload['training'])
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    claim_dir = ROOT / 'runs/support-routing-claims'
    claim_dir.mkdir(parents=True, exist_ok=True)
    claim = {'experiment_id': protocol['experiment_id'], 'packet_sha256': digest(packet), 'started_at': now,
             'planned_model_calls': protocol['planned_cases'], 'source_pin': pin, 'retries': 0}
    write_new(claim_dir / (protocol['experiment_id'] + '.json'), claim)
    write_new(output / 'claim.json', claim)
    write_new(output / 'packet.json', packet)
    rows = []
    for case in payload['inputs']:
        if any(file_sha(ROOT / name) != value for name, value in pin['sha256'].items()):
            raise ValueError('Source drift; attempt remains consumed')
        authenticate(packet, trust, datetime.now(timezone.utc).isoformat())
        baseline, examples = engine.predict(case['text'])
        write_new(output / (case['case_id'] + '-intent.json'), {'case_id': case['case_id'], 'attempt': 1,
                  'input_sha256': case['input_sha256'], 'examples_sha256': digest(examples),
                  'prompt': messages(protocol, case['text'], examples),
                  'started_at': datetime.now(timezone.utc).isoformat()})
        started = time.monotonic_ns()
        try:
            model = complete(profile, protocol, case['text'], examples)
        except Exception as error:
            model = {'status': 'error', 'error_type': type(error).__name__}
        row = {'case_id': case['case_id'], 'input_sha256': case['input_sha256'], 'model': model,
               'finished_at': datetime.now(timezone.utc).isoformat(),
               'baselines': baseline, 'retrieved_training_examples': examples, 'model_calls': 1,
               'inference_latency_ms': math.ceil((time.monotonic_ns() - started) / 1_000_000),
               'retrieval_ns': baseline['word_char_tfidf_nearest_neighbor']['latency_ns'],
               'workload_actions': 0, 'authorizes_execution': False, 'production_qualified': False}
        row['latency_ms'] = row['inference_latency_ms'] + math.ceil(row['retrieval_ns'] / 1_000_000)
        write_new(output / (case['case_id'] + '.json'), row)
        rows.append(row)
        print(json.dumps({'case_id': row['case_id'], 'status': model['status'], 'latency_ms': row['latency_ms']}), flush=True)
    import sklearn, numpy, scipy
    summary = {'schema_version': 'support-routing-observations/v1', 'packet_sha256': digest(packet),
               'source_pin': pin, 'source_unchanged': all(file_sha(ROOT / n) == v for n, v in pin['sha256'].items()),
               'planned_cases': protocol['planned_cases'], 'observed_cases': len(rows), 'model_calls': len(rows),
               'model_errors': sum(r['model']['status'] != 'completed' for r in rows), 'retries': 0,
               'baseline_fit_ms': engine.fit_ms, 'libraries': {'scikit-learn': sklearn.__version__, 'numpy': numpy.__version__, 'scipy': scipy.__version__},
               'model_workflow_p95_ms': sorted(r['latency_ms'] for r in rows)[math.ceil(.95*len(rows))-1],
               'truth_scope': 'No evaluation answers were supplied to this runner; runtime schema validity is not semantic correctness.',
               'production_qualified': False, 'authorizes_execution': False, 'workload_actions': 0,
               'artifact_sha256': {p.name: file_sha(p) for p in output.iterdir() if p.is_file()}}
    write_new(output / 'summary.json', summary)
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('pin', 'run'))
    parser.add_argument('--packet', type=Path)
    parser.add_argument('--connection', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--enable-inference', action='store_true')
    args = parser.parse_args()
    if args.mode == 'pin':
        write_new(args.output, source_pin())
    else:
        if not args.enable_inference or not args.packet or not args.connection:
            parser.error('run requires an explicit packet, private connection and inference enablement')
        connection = read(args.connection)
        protocol = read(ROOT / 'contracts/support-routing-v1.json')
        profile = {k: connection[k] for k in ('id', 'api_base', 'model', 'system_fingerprint')}
        profile.update(max_tokens=protocol['model_max_tokens'], timeout_seconds=protocol['model_timeout_seconds'])
        os.environ['WORKFLOW_API_BASE'] = profile['api_base']
        os.environ['WORKFLOW_KEY_FILE'] = connection['api_key_file']
        portable_transport.credentials(profile)
        run(read(args.packet), profile, args.output)
