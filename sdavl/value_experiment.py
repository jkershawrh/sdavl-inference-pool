"""Gate 3 offline measurement: adaptive selection versus fixed and
deterministic baselines under capacity pressure.

A deterministic discrete-event simulation over the seeded synthetic workload
from sdavl.value_workload. Selection uses the unchanged workload-neutral
selector; answers are authored stubs graded by the unchanged document
verifier. There are zero model calls, zero network requests and zero
workload actions, and nothing here authorizes execution.

The arms, denominators, frozen thresholds (T1-T6) and the stage status rule
are declared in docs/business-value-protocol-v1.md before this harness was
implemented. The measurement is honest whatever it shows: if adaptive
selection does not meet the benefit threshold, the computed status is AMBER
or RED and that result is retained.
"""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import heapq
import json
from pathlib import Path
import time

from . import value_workload as generator
from .capability_selection import select
from .document_workload import request_for, verify_answer


ROOT = Path(__file__).resolve().parents[1]
ARMS = (('adaptive', None), ('fixed_cpu', 'cpu-basic'), ('fixed_gpu', 'gpu-private'),
        ('ladder', generator.LADDER_ORDER))
BASELINE_ARMS = ('fixed_cpu', 'fixed_gpu', 'ladder')
THRESHOLDS = {'benefit_relative': 1.10, 'harm_margin_planned': 0.05, 'effort_margin': 0.05,
              'unresolved_margin': 0.05, 'overhead_factor': 3}
PRIMARY_LEVEL = 'high'
SOURCES = ('sdavl/value_workload.py', 'sdavl/value_experiment.py',
           'docs/business-value-protocol-v1.md')
_EPOCH = datetime(2000, 1, 1, tzinfo=timezone.utc)


def clock_iso(sim_ms):
    return (_EPOCH + timedelta(milliseconds=sim_ms)).isoformat().replace('+00:00', 'Z')


def request_at(task, remaining_ms):
    """Build the selection request for one attempt, carrying the remaining
    deadline budget so the unchanged verifier enforces the task's original
    deadline. Reference labels and stubs never enter the request."""
    return request_for({**task, 'deadline_ms': remaining_ms})


def availability_snapshot(meta, level, occupied, sim_ms):
    """Re-author fresh synthetic availability observations from the simulated
    pool state: in-flight work, free slots and declared downtime windows."""
    observations = []
    for profile_id in generator.PROFILE_IDS:
        window = level.get('downtime', {}).get(profile_id)
        ready = window is None or not window[0] <= sim_ms < window[1]
        in_flight = occupied[profile_id]
        observations.append({
            'origin': 'synthetic_fixture', 'profile_id': profile_id,
            'profile_sha256': generator.profile_sha256(profile_id),
            'environment': generator.ENVIRONMENT,
            'observed_at': clock_iso(sim_ms), 'ready': ready,
            'active_requests': in_flight,
            'available_slots': meta[profile_id]['capacity'] - in_flight,
        })
    return observations


def run_arm(workload, level, arm, policies=None):
    """Simulate one arm on one level. Every planned task is retained in the
    denominator; every deferral event, review-needing outcome, selection
    call, assessed profile, verifier call, slot-millisecond and error is
    counted.

    policies optionally supplies a versioned arm table (arm name to policy
    spec) for later protocols; the default keeps the frozen v1 arms and
    behavior unchanged. A dict spec names a select() selection_policy (and
    optional fixed_profile); tuple specs are sequential fixed-profile
    ladders; string specs are fixed arms; None is the full v1 candidate set."""
    policy = dict(policies if policies is not None else ARMS)[arm]
    records = workload['records']
    meta = workload['profiles']
    cadence = workload['retry_cadence_ms']
    counters = Counter()
    selected_profiles, rows, errors = {}, [], []
    pending = {profile: [] for profile in generator.PROFILE_IDS}
    occupied = {profile: 0 for profile in generator.PROFILE_IDS}
    tasks = {task['id']: task for task in level['tasks']}
    tracking = {task_id: {'attempts': 0, 'deferrals': 0} for task_id in tasks}
    counters['planned_tasks'] = len(tasks)
    heap = []
    sequence = 0

    def push(when, priority, kind, payload):
        nonlocal sequence
        sequence += 1
        heapq.heappush(heap, (when, priority, sequence, kind, payload))

    def release_slots(sim_ms):
        for profile, queue in pending.items():
            while queue and queue[0][0] <= sim_ms:
                _, slots = heapq.heappop(queue)
                occupied[profile] -= slots

    def finalize(task, outcome, profile):
        progress = tracking[task['id']]
        rows.append({'level': level['id'], 'arm': arm, 'task_id': task['id'],
                     'outcome': outcome, 'attempts': progress['attempts'],
                     'deferrals': progress['deferrals'], 'selected_profile': profile,
                     'sensitivity': task['sensitivity'],
                     'requested_concurrency': task['requested_concurrency'],
                     'arrival_ms': task['arrival_ms'], 'deadline_ms': task['deadline_ms'],
                     'authorizes_execution': False})

    def decide(request, observations, now):
        if isinstance(policy, (tuple, list)):
            statuses = []
            for profile in policy:
                result = select(request, records, observations, now, fixed_profile=profile)
                counters['select_calls'] += 1
                counters['profiles_assessed'] += len(result['assessment'])
                if result['status'] == 'selected':
                    return result
                statuses.append(result['status'])
            status = 'defer' if 'defer' in statuses else 'abstain'
            return {'status': status, 'reason': 'ladder_' + status,
                    'request_id': request['request_id'],
                    'subject_sha256': request['subject_sha256'],
                    'authorizes_execution': False, 'assessment': []}
        if isinstance(policy, dict):
            result = select(request, records, observations, now,
                            fixed_profile=policy.get('fixed_profile'),
                            selection_policy=policy.get('selection_policy', 'preference-v1'))
            counters['select_calls'] += 1
            counters['profiles_assessed'] += len(result['assessment'])
            return result
        result = select(request, records, observations, now,
                        fixed_profile=policy if isinstance(policy, str) else None)
        counters['select_calls'] += 1
        counters['profiles_assessed'] += len(result['assessment'])
        return result

    for task in level['tasks']:
        push(task['arrival_ms'], 1, 'arrive', task['id'])

    started = time.perf_counter()
    while heap:
        sim_ms, _, _, kind, payload = heapq.heappop(heap)
        release_slots(sim_ms)
        if kind == 'answer':
            task, request, selection, answer, profile = payload
            counters['verifier_calls'] += 1
            verification = verify_answer(task, request, selection, answer, task['reference'])
            if verification['accepted']:
                if verification['disposition'] == 'extracted':
                    counters['accepted_extractions'] += 1
                    finalize(task, 'accepted_extraction', profile)
                else:
                    counters['accepted_review_outcomes'] += 1
                    finalize(task, 'accepted_review', profile)
            else:
                counters['rejected_answers'] += 1
                finalize(task, 'rejected_answer', profile)
            continue
        task = tasks[payload]
        remaining = task['arrival_ms'] + task['deadline_ms'] - sim_ms
        if remaining <= 0:
            counters['missed_deadlines'] += 1
            finalize(task, 'missed_deadline', None)
            continue
        tracking[payload]['attempts'] += 1
        counters['attempts'] += 1
        try:
            request = request_at(task, remaining)
            observations = availability_snapshot(meta, level, occupied, sim_ms)
            result = decide(request, observations, clock_iso(sim_ms))
            status = result['status']
        except Exception as error:  # a harness failure is counted, never hidden
            counters['errors'] += 1
            errors.append({'task_id': payload, 'error': repr(error)})
            finalize(task, 'error', None)
            continue
        if status == 'selected':
            profile = result['selected_profile']
            answer = task['responses'].get(profile)
            if profile not in generator.static_eligibility(task) or answer is None:
                counters['boundary_violations'] += 1
                counters['errors'] += 1
                errors.append({'task_id': payload, 'error': 'selected_ineligible_profile',
                               'profile': profile})
                finalize(task, 'error', profile)
                continue
            counters['selected'] += 1
            selected_profiles[profile] = selected_profiles.get(profile, 0) + 1
            slots = task['requested_concurrency']
            occupied[profile] += slots
            heapq.heappush(pending[profile], (sim_ms + answer['elapsed_ms'], slots))
            counters['slot_ms_occupied'] += slots * answer['elapsed_ms']
            push(sim_ms + answer['elapsed_ms'], 0, 'answer',
                 (task, request, result, answer, profile))
        elif status == 'defer':
            counters['deferral_events'] += 1
            tracking[payload]['deferrals'] += 1
            push(sim_ms + cadence, 2, 'retry', payload)
        else:
            counters['abstentions'] += 1
            finalize(task, 'abstained', None)
    accepted = counters['accepted_extractions'] + counters['accepted_review_outcomes']
    summary = {
        'planned_tasks': counters['planned_tasks'], 'attempts': counters['attempts'],
        'deferral_events': counters['deferral_events'], 'select_calls': counters['select_calls'],
        'profiles_assessed': counters['profiles_assessed'],
        'verifier_calls': counters['verifier_calls'], 'selected': counters['selected'],
        'accepted_extractions': counters['accepted_extractions'],
        'accepted_review_outcomes': counters['accepted_review_outcomes'],
        'accepted_within_deadline': accepted,
        'rejected_answers': counters['rejected_answers'],
        'abstentions': counters['abstentions'], 'missed_deadlines': counters['missed_deadlines'],
        'reviewer_effort_events': counters['accepted_review_outcomes'] + counters['rejected_answers'],
        'unresolved': counters['rejected_answers'] + counters['abstentions']
                      + counters['missed_deadlines'],
        'boundary_violations': counters['boundary_violations'], 'errors': counters['errors'],
        'slot_ms_occupied': counters['slot_ms_occupied'],
        'slot_ms_per_accepted': round(counters['slot_ms_occupied'] / accepted, 3) if accepted else None,
        'selected_profiles': selected_profiles,
        'wall_ms': round((time.perf_counter() - started) * 1000, 3),
    }
    return {'summary': summary, 'rows': rows, 'errors': errors}


def _accepted(summary):
    return summary['accepted_extractions'] + summary['accepted_review_outcomes']


def _effort_rate(summary):
    planned = summary['planned_tasks']
    return (summary['accepted_review_outcomes'] + summary['rejected_answers']) / planned if planned else 0.0


def _unresolved_rate(summary):
    planned = summary['planned_tasks']
    return (summary['rejected_answers'] + summary['abstentions']
            + summary['missed_deadlines']) / planned if planned else 0.0


def evaluate_thresholds(levels):
    """Apply the frozen T1-T6 thresholds to per-level arm summaries and
    compute the stage status exactly as declared in the protocol."""
    checks, reasons = [], []

    def add(check_id, description, passed, detail):
        checks.append({'id': check_id, 'description': description, 'passed': passed,
                       'detail': detail})

    denominators_close = True
    for level_id, arms in sorted(levels.items()):
        for arm, summary in sorted(arms.items()):
            total = (summary['accepted_extractions'] + summary['accepted_review_outcomes']
                     + summary['rejected_answers'] + summary['abstentions']
                     + summary['missed_deadlines'])
            if total != summary['planned_tasks'] or summary['boundary_violations'] or summary['errors']:
                denominators_close = False
                reasons.append('%s/%s broke a denominator, boundary or error invariant' % (level_id, arm))
    add('T3', 'zero boundary violations, harness errors and closed denominators in every arm and level',
        denominators_close, {'levels': sorted(levels)})

    primary = levels.get(PRIMARY_LEVEL, {})
    adaptive_primary = primary.get('adaptive')
    strongest_name, strongest_accepted = None, None
    for name in BASELINE_ARMS:
        summary = primary.get(name)
        if summary is not None and (strongest_accepted is None or _accepted(summary) > strongest_accepted):
            strongest_name, strongest_accepted = name, _accepted(summary)
    if adaptive_primary is None or strongest_name is None:
        add('T1', 'adaptive accepts at least 1.10x the strongest baseline at the primary level',
            None, {'primary_level': PRIMARY_LEVEL, 'evaluated': False})
        add('T2', 'adaptive accepts at least the strongest baseline minus 5% of planned at the primary level',
            None, {'primary_level': PRIMARY_LEVEL, 'evaluated': False})
        reasons.append('primary level %s was not evaluated; benefit thresholds unevaluated'
                       % PRIMARY_LEVEL)
    else:
        planned = adaptive_primary['planned_tasks']
        adaptive_accepted = _accepted(adaptive_primary)
        t1 = adaptive_accepted >= THRESHOLDS['benefit_relative'] * strongest_accepted
        add('T1', 'adaptive accepts at least 1.10x the strongest baseline at the primary level',
            t1, {'adaptive_accepted': adaptive_accepted, 'strongest_baseline': strongest_name,
                 'strongest_accepted': strongest_accepted,
                 'required': THRESHOLDS['benefit_relative'] * strongest_accepted})
        t2 = adaptive_accepted >= strongest_accepted - THRESHOLDS['harm_margin_planned'] * planned
        add('T2', 'adaptive accepts at least the strongest baseline minus 5% of planned at the primary level',
            t2, {'adaptive_accepted': adaptive_accepted, 'strongest_baseline': strongest_name,
                 'strongest_accepted': strongest_accepted,
                 'harm_floor': strongest_accepted - THRESHOLDS['harm_margin_planned'] * planned})
        if not t1:
            reasons.append('T1 benefit threshold not met at %s: adaptive %d vs strongest baseline '
                           '%s %d' % (PRIMARY_LEVEL, adaptive_accepted, strongest_name,
                                      strongest_accepted))
        if not t2:
            reasons.append('T2 harm threshold breached at %s: adaptive %d fell more than 5%% of '
                           'planned below %s %d' % (PRIMARY_LEVEL, adaptive_accepted,
                                                    strongest_name, strongest_accepted))

    worst_effort, worst_unresolved, worst_overhead = None, None, None
    for level_id, arms in sorted(levels.items()):
        adaptive = arms.get('adaptive')
        baselines = [arms[name] for name in BASELINE_ARMS if name in arms]
        if adaptive is None or not baselines:
            continue
        for name, summary in sorted(arms.items()):
            if name == 'adaptive':
                continue
            gap = _effort_rate(adaptive) - _effort_rate(summary)
            if worst_effort is None or gap > worst_effort[2]:
                worst_effort = (level_id, name, gap)
            gap = _unresolved_rate(adaptive) - _unresolved_rate(summary)
            if worst_unresolved is None or gap > worst_unresolved[2]:
                worst_unresolved = (level_id, name, gap)
        floor = min(summary['select_calls'] for summary in baselines)
        excess = adaptive['select_calls'] - THRESHOLDS['overhead_factor'] * floor
        if worst_overhead is None or excess > worst_overhead[2]:
            worst_overhead = (level_id, floor, excess, adaptive['select_calls'])
    add('T4', 'adaptive reviewer-effort rate never exceeds any baseline rate by more than 0.05',
        worst_effort is None or worst_effort[2] <= THRESHOLDS['effort_margin'],
        {'worst_gap': worst_effort})
    add('T5', 'adaptive unresolved rate never exceeds any baseline rate by more than 0.05',
        worst_unresolved is None or worst_unresolved[2] <= THRESHOLDS['unresolved_margin'],
        {'worst_gap': worst_unresolved})
    add('T6', 'adaptive selection calls never exceed 3x the leanest baseline',
        worst_overhead is None or worst_overhead[2] <= 0,
        {'worst_excess': worst_overhead})
    if worst_effort is not None and worst_effort[2] > THRESHOLDS['effort_margin']:
        reasons.append('T4 reviewer-effort breach at %s vs %s: %+.3f' % worst_effort)
    if worst_unresolved is not None and worst_unresolved[2] > THRESHOLDS['unresolved_margin']:
        reasons.append('T5 unresolved breach at %s vs %s: %+.3f' % worst_unresolved)
    if worst_overhead is not None and worst_overhead[2] > 0:
        reasons.append('T6 orchestration overhead breach at %s: %d calls vs 3x%d'
                       % (worst_overhead[0], worst_overhead[3], worst_overhead[1]))

    red = any(check['passed'] is False and check['id'] != 'T1' for check in checks)
    green = (not red and any(check['id'] == 'T1' and check['passed'] is True for check in checks)
             and denominators_close)
    status = 'RED' if red else 'GREEN' if green else 'AMBER'
    if not reasons:
        reasons.append('all frozen thresholds met at every evaluated level')
    return {'checks': checks, 'status': status, 'reasons': reasons,
            'thresholds': dict(THRESHOLDS), 'primary_level': PRIMARY_LEVEL}


def run(seed=generator.MASTER_SEED, levels=None):
    """Run every arm on every requested level of the frozen workload and
    evaluate the frozen thresholds. Returns the complete retained report."""
    workload = generator.generate(seed)
    level_summaries, rows = {}, []
    for level in workload['levels']:
        if levels is not None and level['id'] not in levels:
            continue
        level_summaries[level['id']] = {}
        for arm, _ in ARMS:
            result = run_arm(workload, level, arm)
            level_summaries[level['id']][arm] = result['summary']
            rows.extend(result['rows'])
    evaluation = evaluate_thresholds(level_summaries)
    return {
        'experiment': 'business-value/v1',
        'origin': 'authored_synthetic_development',
        'scope': ('Offline capacity-pressure comparison of routing policies on an authored '
                  'synthetic workload; no model, value, scale or live-capacity qualification. '
                  'Authored defect rates determine quality differences between pools by '
                  'construction.'),
        'protocol': 'docs/business-value-protocol-v1.md',
        'model_calls': 0, 'workload_actions': 0, 'authorizes_execution': False,
        'master_seed': seed, 'primary_level': PRIMARY_LEVEL,
        'arms': [arm for arm, _ in ARMS],
        'clock': generator.CLOCK_START,
        'levels': level_summaries, 'rows': rows,
        'thresholds': dict(THRESHOLDS),
        'evaluation': evaluation,
        'status': evaluation['status'],
        'status_reasons': evaluation['reasons'],
        'source_sha256': {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                          for name in SOURCES},
    }


_FULL_REPORT = None


def cached_report():
    """Memoized full run so repeated checks in one process share one
    deterministic computation."""
    global _FULL_REPORT
    if _FULL_REPORT is None:
        _FULL_REPORT = run()
    return _FULL_REPORT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path,
                        help='Create a new JSON report; existing files are never overwritten.')
    parser.add_argument('--levels', nargs='*', default=None,
                        help='Optional subset of level ids to run.')
    args = parser.parse_args()
    report = run(levels=args.levels)
    if args.output:
        with args.output.open('x') as stream:
            json.dump(report, stream, indent=2)
            stream.write('\n')
    headline = {'status': report['status'], 'status_reasons': report['status_reasons'],
                'levels': {level_id: {arm: {
                    'planned': summary['planned_tasks'],
                    'accepted_within_deadline': summary['accepted_within_deadline'],
                    'accepted_extractions': summary['accepted_extractions'],
                    'accepted_reviews': summary['accepted_review_outcomes'],
                    'rejected_answers': summary['rejected_answers'],
                    'abstentions': summary['abstentions'],
                    'missed_deadlines': summary['missed_deadlines'],
                    'reviewer_effort_events': summary['reviewer_effort_events'],
                    'deferral_events': summary['deferral_events'],
                    'select_calls': summary['select_calls'],
                    'slot_ms_per_accepted': summary['slot_ms_per_accepted']}
                    for arm, summary in arms.items()} for level_id, arms in report['levels'].items()}}
    print(json.dumps(headline, indent=2))
    return {'GREEN': 0, 'RED': 2, 'AMBER': 3}[report['status']]


if __name__ == '__main__':
    raise SystemExit(main())
