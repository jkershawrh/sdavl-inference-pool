"""Frozen re-measurement of the v1 scale workload with the fairness policy.

Repairs the retained scale-recovery-v1 AMBER finding by activating the
declared per-profile wide-request floor (sdavl.admission-fairness/v2) on the
local admission ledger and re-running the identical frozen workload: the
frozen configurations, worker processes, retry rounds, monitor, interruption
scenarios, accounting and denominators are imported verbatim from
sdavl.scale_experiment so the workload cannot drift. New observations are
limited to per-size-class admission and fairness-floor engagement. Zero
model calls and zero network.

This is local engineering evidence only. It does not establish provider
capacity, distributed recovery or any product gate; the connected-scale
product gate stays AMBER regardless of the computed local status, and no
output authorizes execution. Protocol: docs/admission-fairness-protocol-v2.1.md
(revision 2 of the v2 repair protocol; the v2 run is retained frozen).
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import sqlite3
import tempfile

from .admission import AdmissionLedger, FAIRNESS_DEFERRED, FAIRNESS_PATIENCE, FAIRNESS_POLICY
from .scale_experiment import (
    ENVIRONMENT,
    FULL,
    PROFILE_ID,
    SMOKE,
    THRESHOLDS as V1_THRESHOLDS,
    _account,
    _aggregate_contention,
    _build_observation,
    _build_record,
    _expected_request_ids,
    _run_contention,
    _run_interruptions,
    write_results,
)


VERSION = 'sdavl.admission-fairness-eval/v2.1'
ROOT = Path(__file__).resolve().parents[1]
PROTOCOL_PATH = ROOT / 'docs/admission-fairness-protocol-v2.1.md'

# The v1 soft thresholds are reused unchanged and bound by identity to the v1
# module; the single addition is the declared per-size-class floor.
THRESHOLDS = {
    'hard_zero_checks': list(V1_THRESHOLDS['hard_zero_checks']),
    'soft': {**V1_THRESHOLDS['soft'], 'min_per_class_acceptance': 0.5},
}


def protocol_binding():
    """Return the frozen configuration block declared in the protocol document."""
    text = PROTOCOL_PATH.read_text()
    blocks = re.findall(r'```json\n(.*?)\n```', text, re.DOTALL)
    if len(blocks) != 1:
        raise ValueError('Protocol document must declare exactly one JSON binding block')
    return json.loads(blocks[0])


def _per_class_fairness(entries):
    """Acceptance rate per eligible case, with minimum and spread."""
    counts = {}
    for entry in entries:
        if entry['expected_state']:
            continue
        admitted, total = counts.setdefault(entry['case'], [0, 0])
        counts[entry['case']] = [admitted + (1 if entry['reserved_ever'] else 0), total + 1]
    rates = {case: (admitted / total if total else None) for case, (admitted, total) in counts.items()}
    values = [rate for rate in rates.values() if rate is not None]
    return {
        'per_class': {case: round(rate, 3) if rate is not None else None for case, rate in rates.items()},
        'min_class_rate': round(min(values), 3) if values else None,
        'class_spread': round(max(values) - min(values), 3) if values else None,
    }


def _fairness_floor_observation(ledger):
    """Count recorded fairness deferrals in the append-only history."""
    policy = ledger.snapshot(PROFILE_ID)['fairness_policy']
    events, distinct = 0, 0
    for row in ledger.snapshot(PROFILE_ID)['requests']:
        matched = sum(1 for event in ledger.events(row['request_id'])
                      if event['state'] == 'deferred'
                      and FAIRNESS_DEFERRED in event['detail'].get('reasons', []))
        events += matched
        distinct += 1 if matched else 0
    return {'policy': policy, 'deferral_events': events, 'distinct_requests': distinct,
            'note': 'Fairness-floor engagement observed in the ledger history during the load '
                    'phase; an observation, not a threshold.',
            'authorizes_execution': False}


def evaluate_status(results):
    """Compute the local stage status from the declared v2 thresholds only."""
    counters = results.get('invariants')
    if not isinstance(counters, dict):
        raise ValueError('Missing invariant observations')
    hard = {}
    for name in THRESHOLDS['hard_zero_checks']:
        if name not in counters:
            raise ValueError('Missing invariant observation: ' + name)
        hard[name] = counters[name] == 0
    contention = results['contention']
    soft = THRESHOLDS['soft']
    soft_checks = {
        'acceptance_rate': (contention['acceptance_rate'] is not None
                            and contention['acceptance_rate'] >= soft['min_acceptance_rate']),
        'fairness_spread': (contention['fairness']['spread'] is not None
                            and contention['fairness']['spread'] <= soft['max_fairness_spread']),
        'min_per_class_acceptance': (
            contention['fairness']['min_class_rate'] is not None
            and contention['fairness']['min_class_rate'] >= soft['min_per_class_acceptance']),
        'completed_within_deadline_rate': (
            contention['completed_within_deadline_rate'] is not None
            and contention['completed_within_deadline_rate'] >= soft['min_completed_within_deadline_rate']),
        'late_completions': contention['late_completions'] <= soft['max_late_completions'],
        'max_held_slots': (contention['queueing']['max_held_slots'] is not None
                           and contention['queueing']['max_held_slots']
                           >= math.ceil(soft['min_max_held_fraction'] * contention['capacity'])),
        'deferral_outcomes': contention['deferral_outcomes'] >= soft['min_deferral_outcomes'],
    }
    for bounds, key in ((soft['latency_p95_ms'], 'p95'), (soft['latency_p99_ms'], 'p99')):
        for op, limit in bounds.items():
            value = contention['latency_ms'][op][key]
            soft_checks['latency_%s_ms.%s' % (key, op)] = value is not None and value <= limit
    if not all(hard.values()):
        local_stage = 'RED'
    elif all(soft_checks.values()):
        local_stage = 'GREEN'
    else:
        local_stage = 'AMBER'
    return {'local_stage': local_stage, 'hard_checks': hard, 'soft_checks': soft_checks,
            'failed_hard': sorted(name for name, ok in hard.items() if not ok),
            'missed_soft': sorted(name for name, ok in soft_checks.items() if not ok),
            'connected_scale_product_gate': 'AMBER',
            'product_gate_note': ('Single-host ledger evidence with one declared fairness policy '
                                  'does not establish provider capacity or distributed recovery; '
                                  'product gate 2 stays AMBER for those parts regardless of this '
                                  'local result.'),
            'authorizes_execution': False}


def run_evaluation(scale='full', output=None):
    """Run the frozen re-measurement once; local evidence only, never a product claim."""
    if scale not in ('full', 'smoke'):
        raise ValueError('Unknown evaluation scale')
    config = dict(FULL if scale == 'full' else SMOKE)
    started = datetime.now(timezone.utc)
    start_iso = started.isoformat()
    record = _build_record(config, started, scale)
    observation = _build_observation(config, started)
    with tempfile.TemporaryDirectory(prefix='sdavl-fairness-') as directory:
        root = Path(directory)
        path = root / 'ledger.sqlite'
        reports_dir = root / 'reports'
        reports_dir.mkdir()
        ledger = AdmissionLedger(path)
        configured = ledger.configure(PROFILE_ID, record['profile_sha256'], ENVIRONMENT,
                                      config['capacity'], fairness_policy=FAIRNESS_POLICY,
                                      as_of=start_iso)
        if configured['fairness_policy'] != FAIRNESS_POLICY:
            raise ValueError('Fairness policy was not declared for the measured profile')
        raw_reports, samples, monitor_errors, infra_errors = _run_contention(
            str(path), ledger, config, record, observation, start_iso, reports_dir)
        states_after_load = {row['request_id']: row['state']
                             for row in ledger.snapshot(PROFILE_ID)['requests']}
        contention = _aggregate_contention(raw_reports, samples, monitor_errors, infra_errors,
                                           config, states_after_load)
        contention['fairness'].update(_per_class_fairness(contention['entries']))
        fairness_floor = _fairness_floor_observation(ledger)
        interruptions = _run_interruptions(str(path), ledger, config, record, observation,
                                           reports_dir)
        expected_ids = _expected_request_ids(config) | {
            'race-0', 'crash-1', 'late-1', 'expire-1', 'cancel-1'}
        first_deadlines = {entry['request_id']: entry['deadline_at']
                           for entry in contention['entries'] if entry['deadline_at']}
        accounting = _account(ledger, expected_ids, first_deadlines)
    finished = datetime.now(timezone.utc)
    invariants = {
        'overbooked_observations': (contention['queueing']['overbooked_samples']
                                    + int(accounting['held_slots_at_end'] > config['capacity'])),
        'duplicate_claim_winners': (contention['duplicate_claim_attempts']
                                    + max(0, (interruptions['race_winners'] or 0) - 1)),
        'lost_request_records': accounting['lost_request_records'],
        'contention_errors': len(contention['worker_errors']) + len(monitor_errors),
        'mismatched_proposals_not_rejected': (contention['mismatched_proposal_requests']
                                               - contention['mismatched_proposal_rejections']),
        'report_ledger_state_mismatches': contention['report_ledger_state_mismatches'],
        'unresolved_holds_at_accounting': len(accounting['unresolved_holds']),
        'unreceipted_terminal_work': len(accounting['unreceipted_terminal']),
        'deferred_deadline_drifts': accounting['deferred_deadline_drifts'],
        'interruption_scenario_failures': interruptions['failed'],
    }
    results = {
        'schema_version': VERSION,
        'protocol': 'docs/admission-fairness-protocol-v2.1.md',
        'protocol_sha256': hashlib.sha256(PROTOCOL_PATH.read_bytes()).hexdigest(),
        'declared_before_implementation': True,
        'repair_of': {'results': 'docs/scale-recovery-results-v1.md',
                      'evidence': 'evidence/scale-recovery-v1/results.json',
                      'v1_local_stage': 'AMBER'},
        'revises': {'protocol': 'docs/admission-fairness-protocol-v2.md',
                    'results': 'evidence/admission-fairness-v2/results.json',
                    'v2_local_stage': 'AMBER',
                    'falsified_hypothesis': 'unbounded yielding: the finite wide demand '
                                            'still exceeded the load phase draining capacity'},
        'fairness_policy': FAIRNESS_POLICY,
        'fairness_patience': FAIRNESS_PATIENCE,
        'scale': scale,
        'configuration': config,
        'authorizes_execution': False,
        'model_calls': 0,
        'network_calls': 0,
        'workload_actions': 0,
        'environment': {'python': platform.python_version(), 'sqlite': sqlite3.sqlite_version,
                        'platform': platform.platform(), 'cpus': os.cpu_count(),
                        'single_host': True},
        'started_at': start_iso,
        'finished_at': finished.isoformat(),
        'duration_s': round((finished - started).total_seconds(), 3),
        'contention': contention,
        'fairness_floor': fairness_floor,
        'interruptions': interruptions,
        'accounting': accounting,
        'invariants': invariants,
        'limits': ('Single-host SQLite ledger evidence with synthetic qualification records, '
                   'trusted clocks, host-asserted receipts and one declared per-profile '
                   'fairness policy (a demand-relative wide-request floor inside the no-queue '
                   'contract). It does not establish provider capacity, distributed recovery, '
                   'tenant fairness policy or business value; the connected-scale product gate '
                   'remains AMBER for those parts.'),
    }
    results['status'] = evaluate_status(results)
    if output is not None:
        write_results(results, output)
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=None,
                        help='New path for the retained results JSON; must not already exist.')
    parser.add_argument('--scale', choices=('full', 'smoke'), default='full',
                        help='Frozen configuration to run; retained evidence uses full.')
    args = parser.parse_args(argv)
    results = run_evaluation(scale=args.scale, output=args.output)
    status = results['status']
    print(json.dumps({'scale': results['scale'], 'local_stage': status['local_stage'],
                      'failed_hard': status['failed_hard'],
                      'missed_soft': status['missed_soft'],
                      'fairness_policy': results['fairness_policy'],
                      'connected_scale_product_gate': status['connected_scale_product_gate'],
                      'authorizes_execution': False}, indent=2))
    return {'GREEN': 0, 'RED': 2, 'AMBER': 3}[status['local_stage']]


if __name__ == '__main__':
    raise SystemExit(main())
