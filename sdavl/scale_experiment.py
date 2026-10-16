"""Frozen single-host scale-and-recovery evaluation of the local admission ledger.

Drives concurrent reservation traffic from real operating-system processes
against one SQLite ledger using a frozen workload mix, injects a mid-dispatch
process crash, deadline expiries, cancellation and ledger reopen, and measures
acceptance, deferral backlog, tail latency, claim races, fairness and
terminal-receipt accounting. Zero model calls and zero network.

This is local engineering evidence only. It does not establish provider
capacity, distributed recovery or any product gate; the connected-scale
product gate stays AMBER regardless of the computed local status, and no
output authorizes execution. Protocol: docs/scale-recovery-protocol-v1.md.
"""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import multiprocessing
import os
from pathlib import Path
import platform
import re
import sqlite3
import tempfile
import threading
import time

from .admission import AdmissionLedger
from .capability_selection import select


VERSION = 'sdavl.scale-recovery-eval/v1'
ROOT = Path(__file__).resolve().parents[1]
PROTOCOL_PATH = ROOT / 'docs/scale-recovery-protocol-v1.md'
PROFILE_ID = 'scale-primary'
PROFILE_SHA256 = 'a7' * 32
ENVIRONMENT = 'scale-eval'
TASK_KIND = 'mixed-load-item'
RUBRIC_REVISION = 'scale-eval/v1'
TERMINAL_STATES = ('rejected', 'expired', 'cancelled', 'completed', 'failed')
HOLDING_STATES = ('reserved', 'dispatching', 'unknown')

FULL = {
    'workers': 12,
    'capacity': 8,
    'retry_rounds': 16,
    'retry_stagger_ms': 25,
    'monitor_interval_ms': 50,
    'claim_racers': 8,
    'case_sequence': ['small', 'medium', 'large', 'urgent', 'small', 'oversize'],
    'cases': {
        'small': {'input_size': 10, 'slots': 1, 'deadline_ms': 12000, 'hold_ms': 60},
        'medium': {'input_size': 40, 'slots': 2, 'deadline_ms': 15000, 'hold_ms': 120},
        'large': {'input_size': 90, 'slots': 4, 'deadline_ms': 20000, 'hold_ms': 200},
        'urgent': {'input_size': 5, 'slots': 1, 'deadline_ms': 12000, 'hold_ms': 40},
        'oversize': {'input_size': 150, 'slots': 1, 'deadline_ms': 12000, 'hold_ms': 0,
                     'expected_state': 'rejected', 'expected_reason': 'input_exceeds_evidence'},
    },
    'load_evidence': {'input_size_max': 100, 'response_p95_ms': 100},
}

SMOKE = {
    'workers': 4,
    'capacity': 3,
    'retry_rounds': 6,
    'retry_stagger_ms': 10,
    'monitor_interval_ms': 50,
    'claim_racers': 4,
    'case_sequence': ['small', 'medium', 'oversize'],
    'cases': {
        'small': {'input_size': 10, 'slots': 1, 'deadline_ms': 6000, 'hold_ms': 20},
        'medium': {'input_size': 40, 'slots': 2, 'deadline_ms': 8000, 'hold_ms': 30},
        'oversize': {'input_size': 150, 'slots': 1, 'deadline_ms': 6000, 'hold_ms': 0,
                     'expected_state': 'rejected', 'expected_reason': 'input_exceeds_evidence'},
    },
    'load_evidence': {'input_size_max': 100, 'response_p95_ms': 100},
}

THRESHOLDS = {
    'hard_zero_checks': [
        'overbooked_observations', 'duplicate_claim_winners', 'lost_request_records',
        'contention_errors', 'mismatched_proposals_not_rejected', 'report_ledger_state_mismatches',
        'unresolved_holds_at_accounting', 'unreceipted_terminal_work', 'deferred_deadline_drifts',
        'interruption_scenario_failures'],
    'soft': {
        'min_acceptance_rate': 0.8,
        'max_fairness_spread': 0.4,
        'min_completed_within_deadline_rate': 0.75,
        'max_late_completions': 0,
        'min_max_held_fraction': 0.75,
        'min_deferral_outcomes': 1,
        'latency_p95_ms': {'reserve': 500, 'begin_dispatch': 300, 'finish': 300, 'reserve_to_claim': 750},
        'latency_p99_ms': {'reserve': 1000, 'begin_dispatch': 600, 'finish': 600, 'reserve_to_claim': 1500},
    },
}

SCENARIO_DECLARATIONS = {
    'claim-race-across-processes': (
        'One reserved request and concurrent claimer processes released on a barrier',
        'all processes call begin_dispatch simultaneously',
        'exactly one receives claimed=true and exactly one dispatch intent is recorded'),
    'crash-mid-dispatch': (
        'A spawned worker reserves a request and claims dispatch',
        'the process exits abruptly without a terminal receipt',
        'a reopened ledger still shows dispatching with the attempt recorded and capacity held, '
        'and no later caller can claim again'),
    'timeout-expiry-to-unknown': (
        'The crashed dispatch is past its deadline',
        'recover runs on the reopened ledger',
        'the request becomes unknown, still holds its slots, and claims remain refused'),
    'terminal-receipt-after-crash': (
        'The unknown request and the ledger-recorded attempt',
        'the reconciling host files the matching terminal receipt, replays it, then files a conflicting one',
        'the failed state releases capacity, the identical replay is idempotent, and the conflict is refused'),
    'late-completion-after-deadline': (
        'A dispatch whose deadline has passed',
        'recovery marks it unknown and a completed receipt then arrives',
        'the completion is retained with deadline_met=false and capacity is released'),
    'expired-reservation-retry-stability': (
        'A reserved request that passes its deadline without dispatch',
        'recovery runs and the identical intent is resubmitted',
        'it stays expired with its original deadline and holds nothing'),
    'cancellation-mid-dispatch': (
        'A claimed dispatch',
        'cancellation is requested and the matching terminal receipt is filed',
        'cancellation_requested is recorded while capacity stays held until the receipt releases it'),
    'reopen-preserves-state-and-history': (
        'A ledger with load and recovery history',
        'the database is reopened',
        'every state and event count is unchanged and the trusted clock remains usable'),
}


def protocol_binding():
    """Return the frozen configuration block declared in the protocol document."""
    text = PROTOCOL_PATH.read_text()
    blocks = re.findall(r'```json\n(.*?)\n```', text, re.DOTALL)
    if len(blocks) != 1:
        raise ValueError('Protocol document must declare exactly one JSON binding block')
    return json.loads(blocks[0])


def _describe(exc):
    return '%s: %s' % (type(exc).__name__, exc)


def _write_json(path, payload):
    with open(path, 'w') as stream:
        json.dump(payload, stream)
        stream.flush()
        os.fsync(stream.fileno())


def _build_request(request_id, input_size, slots, deadline_ms):
    return dict(request_id=request_id, subject_sha256=hashlib.sha256(request_id.encode()).hexdigest(),
                task_kind=TASK_KIND, rubric_revision=RUBRIC_REVISION, environment=ENVIRONMENT,
                sensitivity='public', input_unit='items', input_size=input_size,
                requested_concurrency=slots, deadline_ms=deadline_ms)


def _build_proposal(request, record, observation, as_of):
    proposal = select(request, [record], [observation], as_of)
    if proposal['status'] != 'selected':
        # Mismatched-proposal cases deliberately author an optimistic selected
        # binding (as tests/test_admission.py does for the same boundary) so the
        # ledger's independent re-screen must reject it under load.
        proposal = {**proposal, 'status': 'selected', 'selected_profile': record['profile_id'],
                    'selected_profile_sha256': record['profile_sha256'],
                    'record_id': record['record_id']}
    return proposal


def _build_record(config, started, scale):
    evidence = config['load_evidence']
    return dict(origin='synthetic_fixture', record_id='scale-eval-%s-c%d' % (scale, config['capacity']),
                profile_id=PROFILE_ID, profile_sha256=PROFILE_SHA256, task_kind=TASK_KIND,
                rubric_revision=RUBRIC_REVISION, environment=ENVIRONMENT, sensitivities=['public'],
                input_unit='items', observed_at=started.isoformat(),
                expires_at=(started + timedelta(hours=1)).isoformat(), quality='passed',
                load_points=[dict(concurrency=occupancy, input_size_max=evidence['input_size_max'],
                                  response_p95_ms=evidence['response_p95_ms'])
                             for occupancy in range(1, config['capacity'] + 1)],
                preference_rank=0)


def _build_observation(config, started):
    return dict(origin='synthetic_fixture', profile_id=PROFILE_ID, profile_sha256=PROFILE_SHA256,
                environment=ENVIRONMENT, observed_at=started.isoformat(), ready=True,
                active_requests=0, available_slots=config['capacity'])


def _request_id(worker_index, position, case_name):
    return 'load-w%d-r%d-%s' % (worker_index, position, case_name)


def _expected_request_ids(config):
    return {_request_id(worker, position, case_name)
            for worker in range(config['workers'])
            for position, case_name in enumerate(config['case_sequence'])}


def _worker_target(path, report_path, worker_index, config, record, observation, start_iso, barrier):
    """Run in its own OS process: submit the frozen mix, dispatch, finish, retry."""
    report = {'worker': worker_index, 'requests': [], 'errors': [], 'fatal_error': None}
    try:
        ledger = AdmissionLedger(path)
        specs = []
        for position, case_name in enumerate(config['case_sequence']):
            case = config['cases'][case_name]
            request_id = _request_id(worker_index, position, case_name)
            request = _build_request(request_id, case['input_size'], case['slots'], case['deadline_ms'])
            proposal = _build_proposal(request, record, observation, start_iso)
            entry = {'request_id': request_id, 'case': case_name, 'worker': worker_index,
                     'slots': case['slots'], 'input_size': case['input_size'],
                     'deadline_ms': case['deadline_ms'], 'deadline_at': None,
                     'expected_state': case.get('expected_state'),
                     'expected_reason': case.get('expected_reason'),
                     'states': [], 'final_state': None, 'reserved_ever': False, 'claimed': False,
                     'claim_count': 0, 'completed': False, 'deadline_met': None, 'receipt': None,
                     'reserve_calls': 0, 'deferred_outcomes': 0, 'rejected_reasons': [],
                     'latency_ms': {'reserve': [], 'begin_dispatch': [], 'finish': []},
                     'admitted_reserve_started': None, 'reserve_to_claim_ms': None,
                     'submit_started': None, 'submit_to_admission_ms': None, 'error': None}
            specs.append({'case_spec': case, 'request': request, 'proposal': proposal,
                          'entry': entry, 'last_state': None})
        report['requests'] = [spec['entry'] for spec in specs]
        barrier.wait(timeout=60)
        stagger = config['retry_stagger_ms'] / 1000.0
        for round_index in range(config['retry_rounds'] + 1):
            for spec in specs:  # admission pass: initial submission and deferral retries
                entry, last = spec['entry'], spec['last_state']
                if entry['error'] or entry['final_state'] in TERMINAL_STATES:
                    continue
                if round_index > 0 and last != 'deferred':
                    continue
                if entry['submit_started'] is None:
                    entry['submit_started'] = time.perf_counter()
                began = time.perf_counter()
                try:
                    view = ledger.reserve(spec['request'], record, spec['proposal'])
                except Exception as exc:
                    entry['error'] = _describe(exc)
                    report['errors'].append({'request_id': entry['request_id'], 'op': 'reserve',
                                             'error': entry['error']})
                    entry['latency_ms']['reserve'].append(round((time.perf_counter() - began) * 1000.0, 3))
                    continue
                ended = time.perf_counter()
                entry['latency_ms']['reserve'].append(round((ended - began) * 1000.0, 3))
                entry['reserve_calls'] += 1
                state = view['state']
                entry['states'].append(state)
                spec['last_state'] = state
                if entry['deadline_at'] is None:
                    entry['deadline_at'] = view['deadline_at']
                if state == 'reserved':
                    entry['reserved_ever'] = True
                    entry['admitted_reserve_started'] = began
                    if entry['submit_to_admission_ms'] is None:
                        entry['submit_to_admission_ms'] = round((ended - entry['submit_started']) * 1000.0, 3)
                elif state == 'deferred':
                    entry['deferred_outcomes'] += 1
                elif state in TERMINAL_STATES:
                    entry['final_state'] = state
                    if state == 'rejected':
                        entry['rejected_reasons'] = list(view['reasons'])
            for spec in specs:  # work pass: dispatch claim, synthetic hold, terminal receipt
                entry, last = spec['entry'], spec['last_state']
                if entry['error'] or last != 'reserved':
                    continue
                began = time.perf_counter()
                try:
                    claim = ledger.begin_dispatch(entry['request_id'])
                except Exception as exc:
                    entry['error'] = _describe(exc)
                    report['errors'].append({'request_id': entry['request_id'], 'op': 'begin_dispatch',
                                             'error': entry['error']})
                    entry['latency_ms']['begin_dispatch'].append(
                        round((time.perf_counter() - began) * 1000.0, 3))
                    continue
                ended = time.perf_counter()
                entry['latency_ms']['begin_dispatch'].append(round((ended - began) * 1000.0, 3))
                if claim['claimed']:
                    entry['claimed'] = True
                    entry['claim_count'] += 1
                    entry['reserved_ever'] = True
                    entry['reserve_to_claim_ms'] = round(
                        (ended - entry['admitted_reserve_started']) * 1000.0, 3)
                    time.sleep(spec['case_spec'].get('hold_ms', 0) / 1000.0)
                    began = time.perf_counter()
                    try:
                        view = ledger.finish(entry['request_id'], claim['attempt_id'], 'completed',
                                             'receipt:' + entry['request_id'])
                    except Exception as exc:
                        entry['error'] = _describe(exc)
                        report['errors'].append({'request_id': entry['request_id'], 'op': 'finish',
                                                 'error': entry['error']})
                        entry['latency_ms']['finish'].append(
                            round((time.perf_counter() - began) * 1000.0, 3))
                        continue
                    entry['latency_ms']['finish'].append(
                        round((time.perf_counter() - began) * 1000.0, 3))
                    entry['states'].append(view['state'])
                    spec['last_state'] = view['state']
                    entry['final_state'] = view['state']
                    entry['completed'] = view['state'] == 'completed'
                    entry['deadline_met'] = view['deadline_met']
                    entry['receipt'] = view['terminal_receipt_ref']
                else:
                    state = claim['admission']['state']
                    entry['states'].append(state)
                    spec['last_state'] = state
                    if state in TERMINAL_STATES:
                        entry['final_state'] = state
                        if state == 'rejected':
                            entry['rejected_reasons'] = list(claim['admission']['reasons'])
            time.sleep(stagger)
        for spec in specs:
            entry = spec['entry']
            if entry['final_state'] is None and not entry['error']:
                entry['final_state'] = spec['last_state']
    except BaseException as exc:
        report['fatal_error'] = _describe(exc)
    _write_json(Path(report_path), report)


def _monitor_target(ledger, config, stop, samples, errors, started):
    """Sample occupancy and deferred backlog while the load phase runs."""
    interval = config['monitor_interval_ms'] / 1000.0
    capacity = config['capacity']
    while not stop.is_set():
        try:
            snapshot = ledger.snapshot(PROFILE_ID)
            samples.append({'offset_s': round(time.monotonic() - started, 3),
                            'held_slots': snapshot['held_slots'],
                            'deferred': sum(1 for row in snapshot['requests']
                                            if row['state'] == 'deferred'),
                            'overbooked': int(snapshot['held_slots'] > capacity)})
        except Exception as exc:
            errors.append(_describe(exc))
        stop.wait(interval)


def _racer_target(path, report_path, request_id, as_of, barrier):
    result = {'claimed': False, 'state': None, 'error': None}
    try:
        ledger = AdmissionLedger(path)
        barrier.wait(timeout=60)
        outcome = ledger.begin_dispatch(request_id, as_of=as_of)
        result['claimed'] = bool(outcome['claimed'])
        result['state'] = outcome['admission']['state']
    except Exception as exc:
        result['error'] = _describe(exc)
    _write_json(Path(report_path), result)


def _crash_target(path, report_path, request, record, proposal, as_of):
    """Reserve, claim, report durably, then die without a terminal receipt."""
    result = {'reserved_state': None, 'claimed': False, 'attempt_id': None, 'error': None}
    try:
        ledger = AdmissionLedger(path)
        view = ledger.reserve(request, record, proposal, as_of=as_of)
        result['reserved_state'] = view['state']
        claim = ledger.begin_dispatch(request['request_id'], as_of=as_of)
        result['claimed'] = bool(claim['claimed'])
        result['attempt_id'] = claim['attempt_id']
        result['state_after_claim'] = claim['admission']['state']
    except Exception as exc:
        result['error'] = _describe(exc)
    _write_json(Path(report_path), result)
    os._exit(3)


def _percentile(values, percentile):
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(percentile / 100.0 * len(ordered)))
    return round(ordered[rank - 1], 3)


def _latency_stats(values):
    return {'n': len(values), 'p50': _percentile(values, 50), 'p95': _percentile(values, 95),
            'p99': _percentile(values, 99), 'max': round(max(values), 3) if values else None}


def _run_contention(path, ledger, config, record, observation, start_iso, reports_dir):
    context = multiprocessing.get_context('spawn')
    barrier = context.Barrier(config['workers'])
    workers = []
    for index in range(config['workers']):
        report_path = reports_dir / ('worker-%d.json' % index)
        process = context.Process(target=_worker_target,
                                  args=(str(path), str(report_path), index, config, record,
                                        observation, start_iso, barrier))
        workers.append((process, report_path, index))
    samples, monitor_errors = [], []
    stop = threading.Event()
    monitor = threading.Thread(target=_monitor_target,
                               args=(ledger, config, stop, samples, monitor_errors, time.monotonic()),
                               daemon=True)
    monitor.start()
    for process, _, _ in workers:
        process.start()
    for process, _, _ in workers:
        process.join(timeout=180)
    stop.set()
    monitor.join(timeout=10)
    infra_errors = []
    for process, report_path, index in workers:
        if process.is_alive():
            process.terminate()
            process.join(timeout=5)
            infra_errors.append({'worker': index, 'op': 'join', 'error': 'worker did not exit'})
        if process.exitcode != 0:
            infra_errors.append({'worker': index, 'op': 'exit',
                                 'error': 'exitcode %s' % process.exitcode})
        if not report_path.exists():
            infra_errors.append({'worker': index, 'op': 'report', 'error': 'missing worker report'})
    reports = []
    for process, report_path, index in workers:
        if report_path.exists():
            try:
                reports.append(json.loads(report_path.read_text()))
            except ValueError as exc:
                infra_errors.append({'worker': index, 'op': 'report', 'error': _describe(exc)})
    return reports, samples, monitor_errors, infra_errors


def _aggregate_contention(reports, samples, monitor_errors, infra_errors, config, states_after_load):
    entries, worker_errors = [], []
    for report in reports:
        entries.extend(report.get('requests', []))
        worker_errors.extend(report.get('errors', []))
        if report.get('fatal_error'):
            worker_errors.append({'worker': report.get('worker'), 'op': 'fatal',
                                  'error': report['fatal_error']})
    eligible = [entry for entry in entries if not entry['expected_state']]
    mismatched = [entry for entry in entries if entry['expected_state']]
    accepted = [entry for entry in eligible if entry['reserved_ever']]
    completed = [entry for entry in eligible if entry['final_state'] in ('completed', 'failed')]
    within = [entry for entry in completed if entry['deadline_met'] is True]
    late = [entry for entry in entries
            if entry['final_state'] in ('completed', 'failed') and entry['deadline_met'] is False]
    mismatched_rejected = [entry for entry in mismatched
                           if entry['final_state'] == entry['expected_state']
                           and entry['expected_reason'] in entry['rejected_reasons']]
    final_states = {}
    for entry in entries:
        key = entry['final_state'] or 'unresolved'
        final_states[key] = final_states.get(key, 0) + 1
    distribution_after_load = {}
    for state in states_after_load.values():
        distribution_after_load[state] = distribution_after_load.get(state, 0) + 1
    latencies = {}
    for op in ('reserve', 'begin_dispatch', 'finish'):
        latencies[op] = _latency_stats(
            [value for entry in entries for value in entry['latency_ms'][op]])
    latencies['reserve_to_claim'] = _latency_stats(
        [entry['reserve_to_claim_ms'] for entry in entries if entry['reserve_to_claim_ms'] is not None])
    latencies['submit_to_admission'] = _latency_stats(
        [entry['submit_to_admission_ms'] for entry in entries
         if entry['submit_to_admission_ms'] is not None])
    fairness = {}
    for entry in eligible:
        counts = fairness.setdefault(str(entry['worker']), [0, 0])
        counts[1] += 1
        if entry['reserved_ever']:
            counts[0] += 1
    per_requester = {worker: (counts[0] / counts[1] if counts[1] else None)
                     for worker, counts in fairness.items()}
    rates = [rate for rate in per_requester.values() if rate is not None]
    mismatch_ids = []
    for entry in entries:
        if entry['error']:
            continue
        if states_after_load.get(entry['request_id']) != entry['final_state']:
            mismatch_ids.append(entry['request_id'])
    rejection_reasons = sorted({reason for entry in eligible
                                if entry['final_state'] == 'rejected'
                                for reason in entry['rejected_reasons']})
    return {
        'workers': config['workers'],
        'capacity': config['capacity'],
        'requests_submitted': len(entries),
        'expected_submitted': config['workers'] * len(config['case_sequence']),
        'eligible_requests': len(eligible),
        'mismatched_proposal_requests': len(mismatched),
        'mismatched_proposal_rejections': len(mismatched_rejected),
        'final_states': final_states,
        'state_distribution_after_load': distribution_after_load,
        'accepted_ever': len(accepted),
        'acceptance_rate': len(accepted) / len(eligible) if eligible else None,
        'completed': len(completed),
        'completed_within_deadline': len(within),
        'completed_within_deadline_rate': len(within) / len(eligible) if eligible else None,
        'late_completions': len(late),
        'eligible_rejection_reasons': rejection_reasons,
        'deferral_outcomes': sum(entry['deferred_outcomes'] for entry in entries),
        'distinct_deferred_requests': sum(1 for entry in entries if entry['deferred_outcomes'] > 0),
        'deferred_at_end': distribution_after_load.get('deferred', 0),
        'queueing': {
            'sample_count': len(samples),
            'monitor_errors': len(monitor_errors),
            'max_held_slots': max((sample['held_slots'] for sample in samples), default=None),
            'max_deferred_backlog': max((sample['deferred'] for sample in samples), default=None),
            'overbooked_samples': sum(sample['overbooked'] for sample in samples),
            'note': 'Deferred backlog is observed unadmitted demand, not a managed queue; '
                    'the ledger never enqueues work.',
        },
        'latency_ms': latencies,
        'fairness': {'per_requester': per_requester,
                     'min_rate': round(min(rates), 3) if rates else None,
                     'max_rate': round(max(rates), 3) if rates else None,
                     'spread': round(max(rates) - min(rates), 3) if rates else None},
        'duplicate_claim_attempts': sum(max(0, entry['claim_count'] - 1) for entry in entries),
        'report_ledger_state_mismatches': len(mismatch_ids),
        'report_ledger_state_mismatch_ids': mismatch_ids,
        'worker_errors': worker_errors + infra_errors,
        'monitor_error_details': monitor_errors,
        'entries': entries,
        'authorizes_execution': False,
    }


def _run_interruptions(path, ledger, config, record, observation, reports_dir):
    context = multiprocessing.get_context('spawn')
    start = datetime.now(timezone.utc)

    def at(offset):
        return (start + timedelta(seconds=offset)).isoformat()

    def scenario_case(request_id, deadline_ms):
        request = _build_request(request_id, 10, 1, deadline_ms)
        return request, _build_proposal(request, record, observation, at(0))

    scenarios = []
    state = {}

    def record_scenario(scenario_id, passed, observed):
        given, when, then = SCENARIO_DECLARATIONS[scenario_id]
        scenarios.append({'id': scenario_id, 'given': given, 'when': when, 'then': then,
                          'passed': bool(passed), 'observed': observed,
                          'authorizes_execution': False})

    def run_scenario(scenario_id, function):
        try:
            passed, observed = function()
        except Exception as exc:
            passed, observed = False, {'error': _describe(exc)}
        record_scenario(scenario_id, passed, observed)

    def race_scenario():
        request, proposal = scenario_case('race-0', 8000)
        reserved = ledger.reserve(request, record, proposal, as_of=at(0))
        barrier = context.Barrier(config['claim_racers'])
        racers = []
        for index in range(config['claim_racers']):
            report_path = reports_dir / ('racer-%d.json' % index)
            process = context.Process(target=_racer_target,
                                      args=(str(path), str(report_path), 'race-0', at(0), barrier))
            racers.append((process, report_path))
        for process, _ in racers:
            process.start()
        for process, _ in racers:
            process.join(timeout=60)
        winners, racer_errors = 0, []
        for process, report_path in racers:
            if process.exitcode != 0:
                racer_errors.append('racer exitcode %s' % process.exitcode)
            if not report_path.exists():
                racer_errors.append('missing racer report')
                continue
            outcome = json.loads(report_path.read_text())
            if outcome['error']:
                racer_errors.append(outcome['error'])
            if outcome['claimed']:
                winners += 1
        state['race_winners'] = winners
        attempt_id = ledger.get('race-0')['attempt_id']
        receipt = ledger.finish('race-0', attempt_id, 'completed', 'receipt:race-0', as_of=at(0.5))
        held_after = ledger.snapshot(PROFILE_ID)['held_slots']
        passed = (reserved['state'] == 'reserved' and winners == 1 and not racer_errors
                  and receipt['state'] == 'completed' and held_after == 0)
        return passed, {'racers': config['claim_racers'], 'winners': winners,
                        'racer_errors': racer_errors, 'state_after_receipt': receipt['state'],
                        'held_slots_after_receipt': held_after}

    def crash_scenario():
        request, proposal = scenario_case('crash-1', 3000)
        report_path = reports_dir / 'crash.json'
        process = context.Process(target=_crash_target,
                                  args=(str(path), str(report_path), request, record, proposal, at(1)))
        process.start()
        process.join(timeout=60)
        crash = json.loads(report_path.read_text()) if report_path.exists() else {}
        reopened = AdmissionLedger(path)  # restart: reopen the ledger database
        state['reopened'] = reopened
        view = reopened.get('crash-1')
        held_during = reopened.snapshot(PROFILE_ID)['held_slots']
        reclaim = reopened.begin_dispatch('crash-1', as_of=at(1.5))
        held_after_reclaim = reopened.snapshot(PROFILE_ID)['held_slots']
        state['crash_attempt_id'] = crash.get('attempt_id') or view['attempt_id']
        passed = (process.exitcode == 3 and crash.get('claimed') is True
                  and view['state'] == 'dispatching' and view['dispatch_intent_recorded']
                  and view['capacity_reserved'] and view['attempt_id'] == crash.get('attempt_id')
                  and held_during >= 1 and not reclaim['claimed']
                  and held_after_reclaim == held_during)
        return passed, {'crash_exitcode': process.exitcode,
                        'claimed_before_crash': crash.get('claimed'),
                        'attempt_recorded': view['dispatch_intent_recorded'],
                        'state_after_restart': view['state'],
                        'claim_after_restart': bool(reclaim['claimed']),
                        'held_slots_during_uncertainty': held_during,
                        'held_slots_after_reclaim': held_after_reclaim}

    def unknown_scenario():
        reopened = state.get('reopened')
        if reopened is None:
            return False, {'precondition': 'crash scenario did not produce a reopened ledger'}
        reopened.recover(as_of=at(5))
        view = reopened.get('crash-1')
        held = reopened.snapshot(PROFILE_ID)['held_slots']
        reclaim = reopened.begin_dispatch('crash-1', as_of=at(5))
        passed = (view['state'] == 'unknown' and view['capacity_reserved']
                  and not reclaim['claimed'] and held >= 1)
        return passed, {'state_after_recover': view['state'],
                        'claim_after_recover': bool(reclaim['claimed']),
                        'held_slots_during_unknown': held}

    def receipt_scenario():
        reopened = state.get('reopened')
        attempt_id = state.get('crash_attempt_id')
        if reopened is None or attempt_id is None:
            return False, {'precondition': 'crash scenario did not record a dispatch attempt'}
        finished = reopened.finish('crash-1', attempt_id, 'failed', 'receipt:crash-terminal',
                                   as_of=at(5.1))
        replay = reopened.finish('crash-1', attempt_id, 'failed', 'receipt:crash-terminal',
                                 as_of=at(5.2))
        refused = False
        try:
            reopened.finish('crash-1', attempt_id, 'completed', 'receipt:conflicting', as_of=at(5.3))
        except ValueError:
            refused = True
        held_after = reopened.snapshot(PROFILE_ID)['held_slots']
        passed = (finished['state'] == 'failed' and finished['terminal_receipt_recorded']
                  and replay == finished and refused and held_after == 0)
        return passed, {'final_state': finished['state'],
                        'receipt_recorded': finished['terminal_receipt_recorded'],
                        'idempotent_replay_matches': replay == finished,
                        'conflicting_receipt_refused': refused,
                        'held_slots_after_receipt': held_after}

    def late_scenario():
        reopened = state.get('reopened')
        if reopened is None:
            return False, {'precondition': 'crash scenario did not produce a reopened ledger'}
        request, proposal = scenario_case('late-1', 2000)
        reserved = reopened.reserve(request, record, proposal, as_of=at(6))
        claim = reopened.begin_dispatch('late-1', as_of=at(6))
        reopened.recover(as_of=at(9))
        view = reopened.get('late-1')
        finished = reopened.finish('late-1', claim['attempt_id'], 'completed', 'receipt:late-1',
                                   as_of=at(9.5))
        held_after = reopened.snapshot(PROFILE_ID)['held_slots']
        passed = (reserved['state'] == 'reserved' and claim['claimed']
                  and view['state'] == 'unknown' and finished['state'] == 'completed'
                  and finished['deadline_met'] is False and not finished['capacity_reserved']
                  and held_after == 0)
        return passed, {'state_after_recover': view['state'], 'final_state': finished['state'],
                        'deadline_met': finished['deadline_met'],
                        'held_slots_after_receipt': held_after}

    def expired_scenario():
        reopened = state.get('reopened')
        if reopened is None:
            return False, {'precondition': 'crash scenario did not produce a reopened ledger'}
        request, proposal = scenario_case('expire-1', 1500)
        reserved = reopened.reserve(request, record, proposal, as_of=at(10))
        reopened.recover(as_of=at(12))
        view = reopened.get('expire-1')
        retry = reopened.reserve(request, record, proposal, as_of=at(12.5))
        held_after = reopened.snapshot(PROFILE_ID)['held_slots']
        passed = (reserved['state'] == 'reserved' and view['state'] == 'expired'
                  and retry['state'] == 'expired' and retry['deadline_at'] == view['deadline_at']
                  and held_after == 0)
        return passed, {'state_after_recovery': view['state'], 'retry_state': retry['state'],
                        'deadline_at_first': view['deadline_at'],
                        'deadline_at_retry': retry['deadline_at'],
                        'held_slots_after_expiry': held_after}

    def cancel_scenario():
        reopened = state.get('reopened')
        if reopened is None:
            return False, {'precondition': 'crash scenario did not produce a reopened ledger'}
        request, proposal = scenario_case('cancel-1', 3000)
        reserved = reopened.reserve(request, record, proposal, as_of=at(13))
        claim = reopened.begin_dispatch('cancel-1', as_of=at(13))
        cancelled = reopened.cancel('cancel-1', as_of=at(13.5))
        held_during = reopened.snapshot(PROFILE_ID)['held_slots']
        finished = reopened.finish('cancel-1', claim['attempt_id'], 'failed', 'receipt:cancelled',
                                   as_of=at(14))
        held_after = reopened.snapshot(PROFILE_ID)['held_slots']
        passed = (reserved['state'] == 'reserved' and claim['claimed']
                  and cancelled['state'] == 'dispatching' and cancelled['cancellation_requested']
                  and held_during >= 1 and finished['state'] == 'failed' and held_after == 0)
        return passed, {'cancellation_requested_during_dispatch': bool(cancelled['cancellation_requested']),
                        'state_during_cancellation': cancelled['state'],
                        'held_slots_during_cancellation': held_during,
                        'released_by_receipt': held_after == 0,
                        'final_state': finished['state']}

    def reopen_scenario():
        reopened = state.get('reopened')
        if reopened is None:
            return False, {'precondition': 'crash scenario did not produce a reopened ledger'}
        states_before = {row['request_id']: row['state']
                         for row in reopened.snapshot(PROFILE_ID)['requests']}
        events_before = {request_id: len(reopened.events(request_id)) for request_id in states_before}
        reopened_again = AdmissionLedger(path)
        states_after = {row['request_id']: row['state']
                        for row in reopened_again.snapshot(PROFILE_ID)['requests']}
        events_after = {request_id: len(reopened_again.events(request_id))
                        for request_id in states_after}
        clock_ok = True
        try:
            reopened_again.recover(as_of=at(15))
        except Exception:
            clock_ok = False
        passed = (states_before == states_after and events_before == events_after and clock_ok)
        return passed, {'requests_compared': len(states_before),
                        'states_match': states_before == states_after,
                        'event_counts_match': events_before == events_after,
                        'clock_usable_after_reopen': clock_ok}

    for scenario_id, function in (('claim-race-across-processes', race_scenario),
                                  ('crash-mid-dispatch', crash_scenario),
                                  ('timeout-expiry-to-unknown', unknown_scenario),
                                  ('terminal-receipt-after-crash', receipt_scenario),
                                  ('late-completion-after-deadline', late_scenario),
                                  ('expired-reservation-retry-stability', expired_scenario),
                                  ('cancellation-mid-dispatch', cancel_scenario),
                                  ('reopen-preserves-state-and-history', reopen_scenario)):
        run_scenario(scenario_id, function)
    return {'scenarios': scenarios, 'failed': sum(1 for scenario in scenarios if not scenario['passed']),
            'race_winners': state.get('race_winners'), 'authorizes_execution': False}


def _account(ledger, expected_ids, first_deadlines):
    snapshot = ledger.snapshot(PROFILE_ID)
    rows = {row['request_id']: row for row in snapshot['requests']}
    lost = sorted(set(expected_ids) ^ set(rows))
    unresolved = sorted(request_id for request_id, row in rows.items()
                        if row['state'] in HOLDING_STATES)
    unreceipted = sorted(request_id for request_id, row in rows.items()
                         if row['state'] in ('completed', 'failed')
                         and not row['terminal_receipt_recorded'])
    drifts = sorted(request_id for request_id, row in rows.items()
                    if request_id in first_deadlines
                    and row['deadline_at'] != first_deadlines[request_id])
    distribution = {}
    for row in rows.values():
        distribution[row['state']] = distribution.get(row['state'], 0) + 1
    return {'requests_total': len(rows), 'lost_request_records': len(lost), 'lost_ids': lost,
            'unresolved_holds': unresolved, 'unreceipted_terminal': unreceipted,
            'deferred_at_end': distribution.get('deferred', 0),
            'deferred_deadline_drifts': len(drifts), 'drifted_deadline_ids': drifts,
            'held_slots_at_end': snapshot['held_slots'],
            'state_distribution_at_end': distribution, 'authorizes_execution': False}


def evaluate_status(results):
    """Compute the local stage status from the declared thresholds only."""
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
            'product_gate_note': ('Single-host ledger evidence does not establish provider capacity '
                                  'or distributed recovery; product gate 2 stays AMBER for those '
                                  'parts regardless of this local result.'),
            'authorizes_execution': False}


def run_evaluation(scale='full', output=None):
    """Run the frozen evaluation once; local evidence only, never a product claim."""
    if scale not in ('full', 'smoke'):
        raise ValueError('Unknown evaluation scale')
    config = dict(FULL if scale == 'full' else SMOKE)
    started = datetime.now(timezone.utc)
    start_iso = started.isoformat()
    record = _build_record(config, started, scale)
    observation = _build_observation(config, started)
    with tempfile.TemporaryDirectory(prefix='sdavl-scale-') as directory:
        root = Path(directory)
        path = root / 'ledger.sqlite'
        reports_dir = root / 'reports'
        reports_dir.mkdir()
        ledger = AdmissionLedger(path)
        ledger.configure(PROFILE_ID, record['profile_sha256'], ENVIRONMENT, config['capacity'],
                         as_of=start_iso)
        raw_reports, samples, monitor_errors, infra_errors = _run_contention(
            str(path), ledger, config, record, observation, start_iso, reports_dir)
        states_after_load = {row['request_id']: row['state']
                             for row in ledger.snapshot(PROFILE_ID)['requests']}
        interruptions = _run_interruptions(str(path), ledger, config, record, observation,
                                           reports_dir)
        contention = _aggregate_contention(raw_reports, samples, monitor_errors, infra_errors,
                                           config, states_after_load)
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
        'protocol': 'docs/scale-recovery-protocol-v1.md',
        'protocol_sha256': hashlib.sha256(PROTOCOL_PATH.read_bytes()).hexdigest(),
        'declared_before_implementation': True,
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
        'interruptions': interruptions,
        'accounting': accounting,
        'invariants': invariants,
        'limits': ('Single-host SQLite ledger evidence with synthetic qualification records, '
                   'trusted clocks and host-asserted receipts. It does not establish provider '
                   'capacity, distributed recovery, tenant fairness policy or business value; '
                   'the connected-scale product gate remains AMBER for those parts.'),
    }
    results['status'] = evaluate_status(results)
    if output is not None:
        write_results(results, output)
    return results


def write_results(results, path):
    """Retain results once; an existing file is never overwritten."""
    path = Path(path)
    if path.exists():
        raise FileExistsError('Retained results already exist: %s' % path)
    if not path.parent.is_dir():
        raise ValueError('Parent directory must exist: %s' % path.parent)
    path.write_text(json.dumps(results, indent=2, sort_keys=True) + '\n')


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
                      'connected_scale_product_gate': status['connected_scale_product_gate'],
                      'authorizes_execution': False}, indent=2))
    return {'GREEN': 0, 'RED': 2, 'AMBER': 3}[status['local_stage']]


if __name__ == '__main__':
    raise SystemExit(main())
