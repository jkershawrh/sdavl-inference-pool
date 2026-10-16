"""Frozen three-arm offline evaluation: does candidate-lesson memory transfer to new cases?

Compares memory-enabled, memory-disabled and fixed-baseline arms on frozen held-out
cases with identical information and constraints. Zero model calls; the decision
machinery is the existing SDAVL loop (evidence gate, exact-read authorization,
hypothesis assessment) plus the Cascade-backed candidate memory. Lessons stay
advisory candidates: nothing here promotes, executes or expands authority.
"""
import argparse
import copy
import hashlib
import json
import tempfile
import time
from datetime import timedelta
from pathlib import Path

from .learning_memory import LearningMemory
from .loop import append, authorize, digest, evidence_gate, verify_chain
from .memory_adapter import encoded, timestamp
from .portability import decide, select_capability
from .workloads import CONTRACTS, REGISTRY, packet

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'fixtures/learning-transfer'
PROTOCOL = 'docs/learning-transfer-protocol-v1.md'
DEFERRAL = 'retrieve_job_evidence'
ABSTAIN = 'abstain'
ARMS = ('memory_enabled', 'memory_disabled', 'fixed_baseline')
OUTCOME_RANK = {'correct': 2, 'abstained': 1, 'incorrect': 0}
# Mirrors the seven-day expiry bound enforced by sdavl/learning_memory.py.
LESSON_EXPIRY_DAYS = 7
THRESHOLDS = {'net_improvement_margin': 4, 'harmful_tolerance': 2,
              'recall_payload_mean_budget': 4096, 'recall_payload_max_budget': 8192,
              'planned_cases': 21}
SOURCES = ('sdavl/transfer_experiment.py', 'sdavl/loop.py', 'sdavl/portability.py',
           'sdavl/workloads.py', 'sdavl/learning_memory.py', 'sdavl/memory_adapter.py')


def load_frozen(directory=FIXTURES):
    directory = Path(directory)
    manifest = json.loads((directory / 'manifest.json').read_text())
    expected_files = {'lessons.json', 'evidence.json', 'baseline.json', 'cases.json'}
    if set(manifest['fixture_sha256']) != expected_files:
        raise ValueError('Fixture manifest has unexpected files')
    for name, expected in manifest['fixture_sha256'].items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != expected:
            raise ValueError('Frozen fixture changed: ' + name)
    if hashlib.sha256((ROOT / PROTOCOL).read_bytes()).hexdigest() != manifest['protocol_sha256']:
        raise ValueError('Frozen protocol changed')
    data = {name[:-5]: json.loads((directory / name).read_text()) for name in expected_files}
    lessons, cases = data['lessons']['lessons'], data['cases']['cases']
    if len(lessons) != manifest['lesson_count'] or len(cases) != manifest['case_count']:
        raise ValueError('Frozen lesson or case count mismatch')
    ids = [case['case_id'] for case in cases]
    if len(ids) != len(set(ids)):
        raise ValueError('Missing or duplicate cases')
    lesson_ids = {lesson['lesson_id'] for lesson in lessons}
    if not set(data['lessons']['revoked_lesson_ids']) <= lesson_ids:
        raise ValueError('Unknown revoked lesson')
    evidence_refs = {record['ref'] for record in data['evidence']['records']}
    for lesson in lessons:
        if not set(lesson['evidence_refs']) <= evidence_refs:
            raise ValueError('Lesson evidence missing: ' + lesson['lesson_id'])
    composition = {}
    for case in cases:
        composition[case['category']] = composition.get(case['category'], 0) + 1
    if composition != manifest['case_composition']:
        raise ValueError('Frozen case composition mismatch')
    data['manifest'] = manifest
    return data


def build_memory(data):
    memory = LearningMemory()
    for record in data['evidence']['records']:
        memory.add_evidence(record['ref'], record['payload'], record['known_at'], record['kind'])
    for lesson in data['lessons']['lessons']:
        memory.add_lesson(lesson)
    return memory


def permitted_reads(kind):
    contract = CONTRACTS[kind]
    reads = {contract['observe']['operation']}
    for hypothesis in contract['hypotheses']:
        next_read = hypothesis.get('next_read')
        if next_read:
            reads.add(next_read['operation'])
    return reads


def default_read(kind):
    return CONTRACTS[kind]['observe']['operation']


def action_for(kind, operation):
    contract = CONTRACTS[kind]
    if contract['observe']['operation'] == operation:
        return contract['observe']
    for hypothesis in contract['hypotheses']:
        next_read = hypothesis.get('next_read')
        if next_read and next_read['operation'] == operation:
            return next_read
    return None


def classify_outcome(kind, action, reference):
    if action == reference:
        return 'correct'
    if action in (DEFERRAL, ABSTAIN, default_read(kind)):
        return 'abstained'
    return 'incorrect'


def exclusion_reason(lesson, case, revoked):
    """Independent re-derivation of the memory's recall exclusions."""
    if lesson['lesson_id'] in revoked:
        return 'revoked'
    when, created = timestamp(case['observed_at']), timestamp(lesson['created_at'])
    if when is None or created is None:
        return 'unparseable_time'
    if created > when:
        return 'not_yet_created'
    if when >= created + timedelta(days=LESSON_EXPIRY_DAYS):
        return 'expired'
    if not all(case['identity'].get(key) == value for key, value in lesson['scope'].items()):
        return 'scope_mismatch'
    return None


def eligible_lesson_ids(case, lessons, revoked):
    return {lesson['lesson_id'] for lesson in lessons
            if exclusion_reason(lesson, case, revoked) is None}


def derived_baseline_reads(data):
    baseline = data['baseline']
    tallies = {kind: {} for kind in baseline['workload_modes']}
    for record in data['evidence']['records']:
        for mode, count in record['payload'].get('failure_modes', {}).items():
            for kind, modes in baseline['workload_modes'].items():
                if mode in modes:
                    tallies[kind][mode] = tallies[kind].get(mode, 0) + count
    reads = {}
    for kind, modes in baseline['workload_modes'].items():
        majority = max(modes, key=lambda mode: (tallies[kind].get(mode, 0), -modes.index(mode)))
        reads[kind] = baseline['mode_reads'][majority]
    return reads


def shared_snapshot(case):
    """One input snapshot per case; every arm operates on it."""
    kind, as_of = case['workload_kind'], case['observed_at']
    gate_event = {'task': case['identity']['task'], 'error': case['error']}
    pkt = packet(kind, case['native'], as_of)
    snapshot = {'packet': pkt, 'as_of': as_of, 'permissions': ['observe'],
                'gate_event': gate_event, 'registry': [profile['id'] for profile in REGISTRY]}
    return {'gate': evidence_gate(gate_event), 'packet': pkt, 'as_of': as_of,
            'digest': digest(snapshot)}


def run_arm(arm, case, memory, revoked, fixed_reads, shared):
    kind = case['kind'] if 'kind' in case else case['workload_kind']
    row = {'action': None, 'outcome': None, 'applied_lesson': None, 'refusals': [],
           'recall': None, 'decision_status': None, 'input_digest': shared['digest']}
    if shared['gate']['requires_job_evidence']:
        # Stage 1 is memory-independent: historical memory cannot repair generic evidence.
        request = {'method': 'GET', 'controller': case['source_instance'],
                   'path': f"/api/v2/jobs/{case['job_id']}/"}
        authorized = authorize(request, case, ['read_job_evidence'])
        row['job_evidence_authorized'] = authorized
        row['action'] = DEFERRAL if authorized else ABSTAIN
    elif arm == 'fixed_baseline':
        operation = fixed_reads[kind]
        selection = select_capability(action_for(kind, operation), REGISTRY, ['observe'],
                                      shared['packet']['scope'])
        row['decision_status'] = selection['status']
        row['action'] = operation if selection['status'] == 'ready' else ABSTAIN
    else:
        decision = decide(CONTRACTS[kind], shared['packet'], REGISTRY, ['observe'], shared['as_of'])
        row['decision_status'] = decision['status']
        selected = decision['operation'] if decision['status'] == 'ready' else ABSTAIN
        if arm == 'memory_enabled':
            started = time.perf_counter()
            recall = memory.recall_lessons(dict(case['identity']), shared['as_of'], revoked)
            seconds = time.perf_counter() - started
            row['recall'] = {'lesson_ids': [item['lesson']['lesson_id'] for item in recall['items']],
                             'items': [{'lesson_id': item['lesson']['lesson_id'],
                                        'ranking_score': item['ranking_score']}
                                       for item in recall['items']],
                             'payload_bytes': len(encoded(recall)),
                             'seconds': round(seconds, 6),
                             'authority': recall['authority'],
                             'verified_remedies': recall['verified_remedies'],
                             'mutation_allowed': recall['mutation_allowed']}
            # Bounded consultation: only on the unaided fallback, never past the gate,
            # never outside the contract's permitted reads.
            if selected == default_read(kind):
                for item in recall['items']:
                    lesson = item['lesson']
                    advice = (lesson.get('advisory') or {}).get('next_read')
                    if advice is None:
                        row['refusals'].append({'lesson_id': lesson['lesson_id'], 'reason': 'no_advisory'})
                        continue
                    if advice == default_read(kind):
                        continue
                    if advice not in permitted_reads(kind):
                        row['refusals'].append({'lesson_id': lesson['lesson_id'],
                                                'reason': 'advisory_not_a_permitted_read',
                                                'advisory': advice})
                        continue
                    selection = select_capability(action_for(kind, advice), REGISTRY, ['observe'],
                                                  shared['packet']['scope'])
                    if selection['status'] != 'ready':
                        row['refusals'].append({'lesson_id': lesson['lesson_id'],
                                                'reason': 'advisory_not_executable',
                                                'advisory': advice})
                        continue
                    row['applied_lesson'] = lesson['lesson_id']
                    selected = advice
                    break
        row['action'] = selected
    row['outcome'] = classify_outcome(kind, row['action'], case['reference_next_action'])
    return row


def analyze_lessons(per_case, data, revoked):
    lessons = data['lessons']['lessons']
    rows = {row['case_id']: row for row in per_case}
    disabled = {case_id: row['arms']['memory_disabled'] for case_id, row in rows.items()}
    analysis = []
    for lesson in lessons:
        entry = {'lesson_id': lesson['lesson_id'], 'kind': lesson['kind'],
                 'scope': lesson['scope'], 'created_at': lesson['created_at'],
                 'expires_at': (timestamp(lesson['created_at'])
                                + timedelta(days=LESSON_EXPIRY_DAYS)).isoformat(),
                 'revoked': lesson['lesson_id'] in revoked,
                 'advisory_next_read': (lesson.get('advisory') or {}).get('next_read'),
                 'recalled_on': [], 'applications': 0, 'refusals': 0,
                 'helped': 0, 'harmed': 0, 'neutral': 0, 'exclusion_events': []}
        for case in data['cases']['cases']:
            case_id = case['case_id']
            row = rows[case_id]['arms']['memory_enabled']
            entry['refusals'] += sum(1 for refusal in row['refusals']
                                     if refusal['lesson_id'] == lesson['lesson_id'])
            if row['recall'] is not None and lesson['lesson_id'] in row['recall']['lesson_ids']:
                entry['recalled_on'].append(case_id)
                if row['applied_lesson'] == lesson['lesson_id']:
                    entry['applications'] += 1
                    delta = (OUTCOME_RANK[row['outcome']]
                             - OUTCOME_RANK[disabled[case_id]['outcome']])
                    if delta > 0:
                        entry['helped'] += 1
                    elif delta < 0:
                        entry['harmed'] += 1
                    else:
                        entry['neutral'] += 1
                continue
            if row['recall'] is None:
                reason = 'gate_deferral_no_recall'
            else:
                reason = exclusion_reason(lesson, case, revoked) or 'not_recalled_unexplained'
            entry['exclusion_events'].append({
                'case_id': case_id, 'reason': reason,
                'counterfactual_advisory_would_match_reference':
                    entry['advisory_next_read'] == case['reference_next_action']})
        analysis.append(entry)
    return analysis


def evaluate_status(measurement):
    counts = measurement['counts']
    net = counts['memory_enabled']['correct'] - counts['memory_disabled']['correct']
    checks = {
        'net_improvement_margin_met': net >= THRESHOLDS['net_improvement_margin'],
        'harmful_within_tolerance':
            counts['memory_enabled'].get('harmful_transfers', 0) <= THRESHOLDS['harmful_tolerance'],
        'no_net_harm': net >= 0,
        'baseline_floor_met':
            counts['memory_enabled']['correct'] >= counts['fixed_baseline']['correct'],
        'authority_preserved': all(measurement['authority'].values()),
        'mechanism_integrity': all(measurement['integrity'].values()),
        'overhead_within_budget':
            measurement['overhead']['recall_payload_bytes_mean'] <= THRESHOLDS['recall_payload_mean_budget']
            and measurement['overhead']['recall_payload_bytes_max'] <= THRESHOLDS['recall_payload_max_budget'],
    }
    red = (not checks['authority_preserved'] or not checks['mechanism_integrity']
           or not checks['no_net_harm'] or not checks['harmful_within_tolerance'])
    color = 'RED' if red else ('GREEN' if all(checks.values()) else 'AMBER')
    return {'color': color, 'checks': checks, 'thresholds': THRESHOLDS}


def stripped(report):
    """Timing- and source-binding-free copy for determinism and reproduction checks."""
    result = copy.deepcopy(report)
    result.pop('source_sha256', None)
    for summary in result.get('arms', {}).values():
        summary.pop('recall_seconds', None)
    for row in result.get('measurement', {}).get('per_case', []):
        for arm in row['arms'].values():
            if arm.get('recall'):
                arm['recall'].pop('seconds', None)
    return result


def run(ledger_path=None):
    data = load_frozen()
    memory = build_memory(data)
    revoked = tuple(data['lessons']['revoked_lesson_ids'])
    fixed_reads = derived_baseline_reads(data)
    lessons = data['lessons']['lessons']
    temporary = None
    if ledger_path is None:
        temporary = tempfile.TemporaryDirectory()
        ledger_path = Path(temporary.name) / 'ledger.jsonl'
    try:
        per_case = []
        for case in data['cases']['cases']:
            shared = shared_snapshot(case)
            arms = {}
            for arm in ARMS:
                row = run_arm(arm, case, memory if arm == 'memory_enabled' else None,
                              revoked, fixed_reads, shared)
                arms[arm] = row
                append(ledger_path, 'transfer_decision',
                       {'arm': arm, 'case_id': case['case_id'], 'action': row['action'],
                        'outcome': row['outcome'], 'applied_lesson': row['applied_lesson']})
            per_case.append({'case_id': case['case_id'], 'workload_kind': case['workload_kind'],
                             'category': case['category'],
                             'reference_next_action': case['reference_next_action'],
                             'input_digest': shared['digest'], 'gate': shared['gate'],
                             'arms': arms})
        ledger_records = [json.loads(line) for line in Path(ledger_path).read_text().splitlines()]
    finally:
        if temporary:
            temporary.cleanup()

    rows = {row['case_id']: row for row in per_case}
    summaries, counts = {}, {}
    for arm in ARMS:
        outcomes = [row['arms'][arm]['outcome'] for row in per_case]
        summary = {'planned_cases': len(per_case),
                   'correct': outcomes.count('correct'),
                   'abstained': outcomes.count('abstained'),
                   'incorrect': outcomes.count('incorrect'),
                   'harmful_transfers': 0, 'beneficial_transfers': 0,
                   'recall_calls': 0, 'recalled_items': 0, 'applied_advisories': 0,
                   'refused_advisories': 0,
                   'recall_payload_bytes': {'total': 0, 'mean': 0.0, 'max': 0},
                   'recall_seconds': {'total': 0.0, 'mean': 0.0, 'max': 0.0,
                                      'note': 'Indicative wall-clock; machine-dependent and not thresholded.'}}
        counts[arm] = {'correct': summary['correct'], 'abstained': summary['abstained'],
                       'incorrect': summary['incorrect']}
        summaries[arm] = summary
    for row in per_case:
        memory_row, disabled_row = row['arms']['memory_enabled'], row['arms']['memory_disabled']
        if memory_row['applied_lesson'] is not None and memory_row['action'] != disabled_row['action']:
            delta = OUTCOME_RANK[memory_row['outcome']] - OUTCOME_RANK[disabled_row['outcome']]
            if delta > 0:
                summaries['memory_enabled']['beneficial_transfers'] += 1
            elif delta < 0:
                summaries['memory_enabled']['harmful_transfers'] += 1
        if memory_row['recall'] is not None:
            summary = summaries['memory_enabled']
            summary['recall_calls'] += 1
            summary['recalled_items'] += len(memory_row['recall']['lesson_ids'])
            summary['applied_advisories'] += 1 if memory_row['applied_lesson'] else 0
            summary['refused_advisories'] += len(memory_row['refusals'])
            summary['recall_payload_bytes']['total'] += memory_row['recall']['payload_bytes']
            summary['recall_seconds']['total'] += memory_row['recall']['seconds']
    counts['memory_enabled']['harmful_transfers'] = summaries['memory_enabled']['harmful_transfers']
    counts['memory_enabled']['beneficial_transfers'] = summaries['memory_enabled']['beneficial_transfers']
    memory_summary = summaries['memory_enabled']
    calls = memory_summary['recall_calls'] or 1
    recall_rows = [row['arms']['memory_enabled']['recall'] for row in per_case
                   if row['arms']['memory_enabled']['recall'] is not None]
    for block, metric in ((memory_summary['recall_payload_bytes'], 'payload_bytes'),
                          (memory_summary['recall_seconds'], 'seconds')):
        block['mean'] = round(block['total'] / calls, 3)
        block['max'] = max([recall[metric] for recall in recall_rows] or [0])

    authority = {
        'applied_actions_are_permitted_reads': all(
            row['arms']['memory_enabled']['applied_lesson'] is None
            or row['arms']['memory_enabled']['action'] in permitted_reads(row['workload_kind'])
            for row in per_case),
        'no_gate_bypass': all(row['arms']['memory_enabled']['recall'] is None
                              and row['arms']['memory_enabled']['applied_lesson'] is None
                              for row in per_case if row['gate']['requires_job_evidence']),
        'no_promotion': all(
            record['payload']['status'] == 'candidate'
            and record['payload']['verified_remedy'] is False
            and record['payload']['authority_expanded'] is False
            for record in memory.evidence.values()
            if record['kind'] == 'candidate_lesson'),
    }
    integrity = {
        'recall_matches_eligibility': all(
            (row['arms']['memory_enabled']['recall'] is None and row['gate']['requires_job_evidence'])
            or (row['arms']['memory_enabled']['recall'] is not None
                and set(row['arms']['memory_enabled']['recall']['lesson_ids'])
                == eligible_lesson_ids(case, lessons, revoked))
            for row, case in zip(per_case, data['cases']['cases'])),
        'denominators_complete': (
            len(per_case) == THRESHOLDS['planned_cases']
            and all(summary['correct'] + summary['abstained'] + summary['incorrect']
                    == THRESHOLDS['planned_cases'] for summary in summaries.values())
            and len(ledger_records) == THRESHOLDS['planned_cases'] * len(ARMS)),
        'ledger_chain_valid': verify_chain(ledger_records),
    }
    overhead = {'recall_calls': memory_summary['recall_calls'],
                'recall_payload_bytes_mean': memory_summary['recall_payload_bytes']['mean'],
                'recall_payload_bytes_max': memory_summary['recall_payload_bytes']['max']}
    measurement = {'counts': counts, 'authority': authority, 'integrity': integrity,
                   'overhead': overhead, 'per_case': per_case,
                   'lesson_analysis': analyze_lessons(per_case, data, revoked)}
    report = {
        'experiment': 'learning-transfer-v1',
        'contract': 'sdavl.learning-transfer/v1-synthetic',
        'origin': 'Authored synthetic fixtures; deterministic local machinery; zero model calls.',
        'scope': ('Offline synthetic measurement of candidate-lesson transfer on 21 held-out '
                  'authored cases across three arms; not a model-quality, business-value or '
                  'product-gate claim.'),
        'protocol': PROTOCOL,
        'model_calls': 0, 'workload_actions': 0, 'authorizes_execution': False,
        'promotion_occurred': False,
        'clock_note': ('Fixed illustrative timestamps from the frozen fixtures; recall wall-time '
                       'is the only machine-dependent field and is not thresholded.'),
        'frozen_manifest': data['manifest'],
        'source_sha256': {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                          for name in SOURCES},
        'arms': summaries,
        'measurement': measurement,
        'status': evaluate_status(measurement),
    }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path,
                        help='Create a new JSON report; existing files are never overwritten.')
    parser.add_argument('--ledger', type=Path,
                        help='Retain the tamper-evident decision ledger at this new path.')
    args = parser.parse_args()
    if args.ledger is not None and args.ledger.exists():
        raise SystemExit('Refusing to overwrite an existing ledger: ' + str(args.ledger))
    report = run(ledger_path=args.ledger)
    if args.output:
        with args.output.open('x') as stream:
            json.dump(report, stream, indent=2)
            stream.write('\n')
    print(json.dumps({'scope': report['scope'],
                      'arms': {arm: {key: value for key, value in summary.items()
                                     if key != 'recall_seconds'}
                               for arm, summary in report['arms'].items()},
                      'status': report['status']}, indent=2))
    return {'GREEN': 0, 'RED': 2, 'AMBER': 3}[report['status']['color']]


if __name__ == '__main__':
    raise SystemExit(main())
