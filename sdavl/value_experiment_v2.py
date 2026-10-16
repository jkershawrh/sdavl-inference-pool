"""Gate 3 offline re-measurement (v2): evidence-ranked selection ordering
versus the retained v1 policy and the same baselines under capacity pressure.

Preregistered repair of the retained v1 business-value finding
(docs/business-value-protocol-v2.md, committed before these tests,
implementation or measurement existed): the frozen cheap-first preference
order — not evidence-gated selection — lost accepted-within-deadline tasks
to a strong-first deterministic ladder at every pressure level and breached
the reviewer-effort and unresolved-rate thresholds. This harness re-measures
on the SAME frozen seeded workload (sdavl/value_workload.py, master seed
20261016) with the versioned selection policy 'evidence-ranked-v2' (least
evidenced p95 headroom against the remaining deadline first, preference_rank
as tiebreaker) as the candidate arm, the frozen v1 policy as a retained
reference arm, and the unchanged fixed and ladder baselines.

The workload, gates, verifier and v1 policy are unchanged; the v1
measurement stays frozen in evidence/business-value-v1/ and is bound by
check R1 (the reference arm must reproduce it exactly). Zero model calls,
zero network requests, zero workload actions; nothing here authorizes
execution. The measurement is honest whatever it shows: RED, AMBER and
GREEN are all valid outcomes of the frozen v2 thresholds.
"""
import argparse
import hashlib
import json
from pathlib import Path

from . import value_experiment as base
from . import value_workload as generator
from .value_experiment import _accepted, _effort_rate, _unresolved_rate


ROOT = Path(__file__).resolve().parents[1]
SELECTION_POLICY = 'evidence-ranked-v2'
CANDIDATE = 'adaptive_v2'
REFERENCE = 'adaptive_v1'
BASELINE_ARMS = ('fixed_cpu', 'fixed_gpu', 'ladder')
ARMS = ((CANDIDATE, {'selection_policy': SELECTION_POLICY}),
        (REFERENCE, None),
        ('fixed_cpu', 'cpu-basic'), ('fixed_gpu', 'gpu-private'),
        ('ladder', generator.LADDER_ORDER))
THRESHOLDS = {'benefit_floor_relative': 1.0, 'harm_margin_planned': 0.05,
              'effort_margin': 0.05, 'unresolved_margin': 0.05, 'overhead_factor': 3}
PRIMARY_LEVEL = 'high'
RETAINED_V1_REPORT = ROOT / 'evidence/business-value-v1/value-run-v1.json'
SOURCES = ('sdavl/capability_selection.py', 'sdavl/value_workload.py',
           'sdavl/value_experiment.py', 'sdavl/value_experiment_v2.py',
           'docs/business-value-protocol-v2.md')
BENEFIT_CHECKS = ('T1a', 'T1b', 'T1c')
HARM_CHECKS = ('R1', 'T2', 'T3', 'T4', 'T5', 'T6')


def _strip_wall(summary):
    return {key: value for key, value in summary.items() if key != 'wall_ms'}


def _strongest(arms):
    """Strongest baseline by accepted tasks at this level (first on ties)."""
    name, best = None, None
    for candidate in BASELINE_ARMS:
        summary = arms.get(candidate)
        if summary is not None and (best is None or _accepted(summary) > best):
            name, best = candidate, _accepted(summary)
    return name, best


def evaluate_thresholds(levels, retained=None):
    """Apply the frozen v2 thresholds (R1, T1a-c, T2-T6) to per-level arm
    summaries and compute the stage status exactly as declared in the
    protocol."""
    checks, reasons = [], []

    def add(check_id, description, passed, detail):
        checks.append({'id': check_id, 'description': description, 'passed': passed,
                       'detail': detail})

    if retained is None:
        add('R1', 'the v1-reference arm reproduces the retained v1 measurement at every level',
            None, {'retained_report': str(RETAINED_V1_REPORT),
                   'note': 'retained v1 report unavailable; binding not verified'})
    else:
        compared, mismatched = [], []
        for level_id, arms in sorted(levels.items()):
            reference, retained_adaptive = arms.get(REFERENCE), None
            try:
                retained_adaptive = retained['levels'].get(level_id, {}).get('adaptive')
            except (AttributeError, KeyError, TypeError):
                retained_adaptive = None
            if reference is None or retained_adaptive is None:
                continue
            compared.append(level_id)
            if _strip_wall(reference) != _strip_wall(retained_adaptive):
                mismatched.append(level_id)
        verified = bool(compared) and not mismatched
        add('R1', 'the v1-reference arm reproduces the retained v1 measurement at every level',
            verified if compared else None,
            {'levels_compared': compared, 'mismatched_levels': mismatched})
        if compared and mismatched:
            reasons.append('R1 v1 binding failed at: ' + ', '.join(mismatched))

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
        denominators_close, {'arms': sorted({arm for arms in levels.values() for arm in arms})})

    primary = levels.get(PRIMARY_LEVEL, {})
    candidate_primary = primary.get(CANDIDATE)
    strongest_name, strongest_accepted = _strongest(primary)
    if candidate_primary is None or strongest_name is None:
        add('T1a', 'candidate accepts at least the strongest baseline at the primary level',
            None, {'primary_level': PRIMARY_LEVEL, 'evaluated': False})
        add('T2', 'candidate accepts at least the strongest baseline minus 5% of planned at the primary level',
            None, {'primary_level': PRIMARY_LEVEL, 'evaluated': False})
        reasons.append('primary level %s was not evaluated; benefit and harm floors unevaluated'
                       % PRIMARY_LEVEL)
    else:
        planned = candidate_primary['planned_tasks']
        candidate_accepted = _accepted(candidate_primary)
        floor = THRESHOLDS['benefit_floor_relative'] * strongest_accepted
        t1a = candidate_accepted >= floor
        add('T1a', 'candidate accepts at least the strongest baseline at the primary level',
            t1a, {'candidate_accepted': candidate_accepted, 'strongest_baseline': strongest_name,
                  'strongest_accepted': strongest_accepted, 'floor': floor})
        if not t1a:
            reasons.append('T1a primary benefit not met at %s: candidate %d vs strongest baseline '
                           '%s %d' % (PRIMARY_LEVEL, candidate_accepted, strongest_name,
                                      strongest_accepted))
        harm_floor = strongest_accepted - THRESHOLDS['harm_margin_planned'] * planned
        t2 = candidate_accepted >= harm_floor
        add('T2', 'candidate accepts at least the strongest baseline minus 5% of planned at the primary level',
            t2, {'candidate_accepted': candidate_accepted, 'strongest_baseline': strongest_name,
                 'strongest_accepted': strongest_accepted, 'harm_floor': harm_floor})
        if not t2:
            reasons.append('T2 harm floor breached at %s: candidate %d fell more than 5%% of '
                           'planned below %s %d' % (PRIMARY_LEVEL, candidate_accepted,
                                                    strongest_name, strongest_accepted))

    level_wise, repair_delta = [], []
    for level_id, arms in sorted(levels.items()):
        candidate, reference = arms.get(CANDIDATE), arms.get(REFERENCE)
        strongest_name, strongest_accepted = _strongest(arms)
        if candidate is not None and strongest_name is not None:
            level_wise.append((level_id, _accepted(candidate), strongest_name, strongest_accepted))
        if candidate is not None and reference is not None:
            repair_delta.append((level_id, _accepted(candidate), _accepted(reference)))
    t1b = None if not level_wise else all(row[1] >= row[3] for row in level_wise)
    add('T1b', 'candidate accepts at least the strongest baseline at every level',
        t1b, {'levels': [{'level': row[0], 'candidate_accepted': row[1],
                          'strongest_baseline': row[2], 'strongest_accepted': row[3]}
                         for row in level_wise]})
    t1c = None if not repair_delta else all(row[1] > row[2] for row in repair_delta)
    add('T1c', 'candidate strictly exceeds the retained v1 policy at every level',
        t1c, {'levels': [{'level': row[0], 'candidate_accepted': row[1],
                          'reference_accepted': row[2]} for row in repair_delta]})
    for row in level_wise:
        if row[1] < row[3]:
            reasons.append('T1b level-wise loss at %s: candidate %d vs %s %d'
                           % (row[0], row[1], row[2], row[3]))
    for row in repair_delta:
        if row[1] <= row[2]:
            reasons.append('T1c repair delta not strict at %s: candidate %d vs reference %d'
                           % (row[0], row[1], row[2]))

    effort_detail, worst_effort = {'levels': {}}, None
    unresolved_detail, worst_unresolved = {'levels': {}}, None
    overhead_detail, worst_overhead = {'levels': {}}, None
    for level_id, arms in sorted(levels.items()):
        candidate = arms.get(CANDIDATE)
        baselines = [arms[name] for name in BASELINE_ARMS if name in arms]
        if candidate is None or not baselines:
            continue
        strongest_name, _ = _strongest(arms)
        if strongest_name is not None:
            strongest = arms[strongest_name]
            gap = _effort_rate(candidate) - _effort_rate(strongest)
            effort_detail['levels'][level_id] = {
                'strongest_baseline': strongest_name,
                'candidate_rate': _effort_rate(candidate),
                'strongest_rate': _effort_rate(strongest), 'gap': gap,
                'baseline_rates': {name: _effort_rate(arms[name]) for name in BASELINE_ARMS
                                   if name in arms}}
            if worst_effort is None or gap > worst_effort[2]:
                worst_effort = (level_id, strongest_name, gap)
        for name in BASELINE_ARMS:
            if name not in arms:
                continue
            gap = _unresolved_rate(candidate) - _unresolved_rate(arms[name])
            unresolved_detail['levels'][level_id] = {
                **unresolved_detail['levels'].get(level_id, {}),
                'candidate_rate': _unresolved_rate(candidate),
                'baseline_rates': {name: _unresolved_rate(arms[name])
                                   for name in BASELINE_ARMS if name in arms}}
            if worst_unresolved is None or gap > worst_unresolved[2]:
                worst_unresolved = (level_id, name, gap)
        floor = min(summary['select_calls'] for summary in baselines)
        excess = candidate['select_calls'] - THRESHOLDS['overhead_factor'] * floor
        overhead_detail['levels'][level_id] = {'candidate_select_calls': candidate['select_calls'],
                                               'leanest_baseline_floor': floor, 'excess': excess}
        if worst_overhead is None or excess > worst_overhead[2]:
            worst_overhead = (level_id, floor, excess, candidate['select_calls'])
    add('T4', 'candidate reviewer-effort rate never exceeds the strongest baseline rate by more than 0.05',
        worst_effort is None or worst_effort[2] <= THRESHOLDS['effort_margin'],
        {'worst_gap': worst_effort, **effort_detail})
    add('T5', 'candidate unresolved rate never exceeds any baseline rate by more than 0.05',
        worst_unresolved is None or worst_unresolved[2] <= THRESHOLDS['unresolved_margin'],
        {'worst_gap': worst_unresolved, **unresolved_detail})
    add('T6', 'candidate selection calls never exceed 3x the leanest baseline',
        worst_overhead is None or worst_overhead[2] <= 0,
        {'worst_excess': worst_overhead, **overhead_detail})
    if worst_effort is not None and worst_effort[2] > THRESHOLDS['effort_margin']:
        reasons.append('T4 reviewer-effort breach at %s vs %s: %+.3f' % worst_effort)
    if worst_unresolved is not None and worst_unresolved[2] > THRESHOLDS['unresolved_margin']:
        reasons.append('T5 unresolved breach at %s vs %s: %+.3f' % worst_unresolved)
    if worst_overhead is not None and worst_overhead[2] > 0:
        reasons.append('T6 orchestration overhead breach at %s: %d calls vs 3x%d'
                       % (worst_overhead[0], worst_overhead[3], worst_overhead[1]))

    by_id = {check['id']: check for check in checks}
    red = any(by_id[check_id]['passed'] is False for check_id in HARM_CHECKS if check_id in by_id)
    green = (not red
             and all(by_id[check_id]['passed'] is True for check_id in BENEFIT_CHECKS
                     if check_id in by_id)
             and by_id.get('R1', {}).get('passed') is True
             and denominators_close)
    status = 'RED' if red else 'GREEN' if green else 'AMBER'
    if not reasons:
        reasons.append('all frozen v2 thresholds met at every evaluated level')
    return {'checks': checks, 'status': status, 'reasons': reasons,
            'thresholds': dict(THRESHOLDS), 'primary_level': PRIMARY_LEVEL,
            'candidate_arm': CANDIDATE, 'reference_arm': REFERENCE,
            'baseline_arms': list(BASELINE_ARMS)}


def load_retained_v1(path=RETAINED_V1_REPORT):
    """Read the retained v1 measurement for the R1 binding, if present."""
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


def run(seed=generator.MASTER_SEED, levels=None, retained_path=RETAINED_V1_REPORT):
    """Run every v2 arm on every requested level of the same frozen workload
    and evaluate the frozen v2 thresholds. Returns the complete report."""
    workload = generator.generate(seed)
    policies = dict(ARMS)
    level_summaries, rows = {}, []
    for level in workload['levels']:
        if levels is not None and level['id'] not in levels:
            continue
        level_summaries[level['id']] = {}
        for arm, _ in ARMS:
            result = base.run_arm(workload, level, arm, policies=policies)
            level_summaries[level['id']][arm] = result['summary']
            rows.extend(result['rows'])
    evaluation = evaluate_thresholds(level_summaries, load_retained_v1(retained_path))
    return {
        'experiment': 'business-value/v2',
        'origin': 'authored_synthetic_development',
        'scope': ('Offline capacity-pressure comparison of the v2 evidence-ranked selection '
                  'ordering against the retained v1 policy and fixed/deterministic baselines on '
                  'the same authored synthetic workload; no model, value, scale or live-capacity '
                  'qualification. Authored defect rates determine quality differences between '
                  'pools by construction, and the v2 ordering was designed with knowledge of the '
                  'v1 result and that authored world.'),
        'protocol': 'docs/business-value-protocol-v2.md',
        'selection_policy': SELECTION_POLICY,
        'model_calls': 0, 'workload_actions': 0, 'authorizes_execution': False,
        'master_seed': seed, 'primary_level': PRIMARY_LEVEL,
        'arms': [arm for arm, _ in ARMS],
        'candidate_arm': CANDIDATE, 'reference_arm': REFERENCE,
        'baseline_arms': list(BASELINE_ARMS),
        'retained_v1_report': str(RETAINED_V1_REPORT),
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
                'selection_policy': report['selection_policy'],
                'checks': {check['id']: check['passed'] for check in report['evaluation']['checks']},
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
