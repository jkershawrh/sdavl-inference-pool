"""Run all frozen fictional cases against adaptive and fixed selection policies."""
import argparse
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path

from .capability_selection import select
from .document_workload import request_for, verify_answer


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'fixtures/document-review'
ARMS = {'adaptive': None, 'fixed_cpu': 'cpu-basic', 'fixed_gpu': 'gpu-private'}


def load_frozen(directory=FIXTURES):
    directory = Path(directory)
    manifest = json.loads((directory / 'manifest.json').read_text())
    expected_files = {'base.json', 'cases.json', 'references.json', 'responses.json', 'expected.json'}
    if set(manifest['fixture_sha256']) != expected_files:
        raise ValueError('Fixture manifest has unexpected files')
    for name, expected in manifest['fixture_sha256'].items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != expected:
            raise ValueError('Frozen fixture changed: ' + name)
    if hashlib.sha256((ROOT / 'docs/document-experiment-protocol.md').read_bytes()).hexdigest() != manifest['protocol_sha256']:
        raise ValueError('Frozen protocol changed')
    data = {name[:-5]: json.loads((directory / name).read_text()) for name in expected_files}
    ids = [case['id'] for case in data['cases']]
    if len(ids) != len(set(ids)) or len(ids) != manifest['case_count']:
        raise ValueError('Missing or duplicate cases')
    for key in ('references', 'responses', 'expected'):
        if set(data[key]) != set(ids):
            raise ValueError('Case denominator mismatch: ' + key)
    data['manifest'] = manifest
    return data


def scenario(base, case):
    records, availability = copy.deepcopy(base['records']), copy.deepcopy(base['availability'])
    known = {record['profile_id'] for record in records}
    if not set(case['record_changes']).issubset(known) or not set(case['availability_changes']).issubset(known):
        raise ValueError('Unknown scenario profile')
    if not set(case['omit_availability']).issubset(known):
        raise ValueError('Unknown omitted profile')
    for record in records:
        record.update(case['record_changes'].get(record['profile_id'], {}))
    for observation in availability:
        observation.update(case['availability_changes'].get(observation['profile_id'], {}))
    availability = [s for s in availability if s['profile_id'] not in case['omit_availability']]
    return records, availability


def run(directory=FIXTURES):
    data = load_frozen(directory)
    rows, summaries, mismatches = [], {}, []
    for arm, fixed in ARMS.items():
        counts = Counter({key: 0 for key in ('selected', 'defer', 'abstain', 'accepted_extractions',
                                            'accepted_review_outcomes', 'rejected_answers')})
        profiles = Counter()
        for case in data['cases']:
            records, availability = scenario(data['base'], case)
            request = request_for(case)
            result = select(request, records, availability, data['base']['as_of'], fixed)
            counts[result['status']] += 1
            verification = None
            if result['status'] == 'selected':
                profile = result['selected_profile']
                profiles[profile] += 1
                verification = verify_answer(case, request, result, data['responses'][case['id']][profile],
                                             data['references'][case['id']])
                outcome = ('accepted_extractions' if verification['disposition'] == 'extracted'
                           else 'accepted_review_outcomes') if verification['accepted'] else 'rejected_answers'
                counts[outcome] += 1
            if arm == 'adaptive':
                actual = {'status': result['status'], 'selected_profile': result['selected_profile'],
                          'verification_accepted': verification['accepted'] if verification else None}
                if actual != data['expected'][case['id']]:
                    mismatches.append({'case_id': case['id'], 'expected': data['expected'][case['id']], 'actual': actual})
            rows.append({'arm': arm, 'case_id': case['id'], 'description': case['description'],
                         'selection': result, 'verification': verification,
                         'next_step': ('review_answer' if verification and not verification['accepted']
                                       else 'human_review' if verification and verification['disposition'] == 'needs_review'
                                       else 'none' if verification else result['reason'])})
        summaries[arm] = {'planned_cases': len(data['cases']), **dict(counts), 'selected_profiles': dict(profiles)}
    sources = ['sdavl/capability_selection.py', 'sdavl/document_workload.py', 'sdavl/document_experiment.py']
    return {'experiment': data['manifest']['experiment'], 'origin': data['manifest']['origin'],
            'scope': 'Offline routing and verifier behavior on authored scenarios; no model, value or scale qualification.',
            'model_calls': 0, 'workload_actions': 0, 'automatic_retries': 0, 'authorizes_execution': False,
            'clock': data['base']['as_of'], 'frozen_manifest': data['manifest'],
            'source_sha256': {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in sources},
            'summaries': summaries, 'expectation_mismatches': mismatches, 'rows': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='Create a new JSON report; existing files are never overwritten.')
    args = parser.parse_args()
    report = run()
    if args.output:
        with args.output.open('x') as stream:
            json.dump(report, stream, indent=2)
            stream.write('\n')
    print(json.dumps({'scope': report['scope'], 'summaries': report['summaries'],
                      'expectation_mismatches': report['expectation_mismatches']}, indent=2))
    return 1 if report['expectation_mismatches'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
