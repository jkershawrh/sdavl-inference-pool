"""Test-first checks for the frozen single-host scale-and-recovery evaluation.

Written before sdavl/scale_experiment.py existed; the retained initial
missing-module failure is in evidence/scale-recovery-v1/red.txt. The smoke
configuration validates harness mechanics; the retained evidence run uses
the frozen full configuration from docs/scale-recovery-protocol-v1.md.
"""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from sdavl import scale_experiment

ROOT = Path(__file__).resolve().parents[1]
_CACHE = {}


def smoke_results():
    if 'smoke' not in _CACHE:
        _CACHE['smoke'] = scale_experiment.run_evaluation(scale='smoke')
    return _CACHE['smoke']


class ProtocolBindingTests(unittest.TestCase):
    def test_protocol_declares_frozen_scope_and_honest_single_host_limits(self):
        text = (ROOT / 'docs/scale-recovery-protocol-v1.md').read_text()
        for phrase in ('Declared before implementation', 'single-host',
                       'does not establish provider capacity',
                       'does not establish distributed recovery', 'AMBER'):
            self.assertIn(phrase, text)

    def test_module_configuration_is_the_declared_protocol_block(self):
        binding = scale_experiment.protocol_binding()
        self.assertEqual(binding['full'], scale_experiment.FULL)
        self.assertEqual(binding['smoke'], scale_experiment.SMOKE)
        self.assertEqual(binding['thresholds'], scale_experiment.THRESHOLDS)


class SmokeEvaluationTests(unittest.TestCase):
    def test_hard_invariants_hold_under_multi_process_contention(self):
        results = smoke_results()
        for name, value in results['invariants'].items():
            self.assertEqual(0, value, name)
        self.assertTrue(all(results['status']['hard_checks'].values()))
        self.assertNotEqual('RED', results['status']['local_stage'])

    def test_every_declared_metric_is_measured_and_complete(self):
        results = smoke_results()
        contention = results['contention']
        self.assertEqual(contention['workers'], scale_experiment.SMOKE['workers'])
        self.assertEqual(contention['requests_submitted'], 4 * 3)
        self.assertEqual(contention['eligible_requests'], 4 * 2)
        for op in ('reserve', 'begin_dispatch', 'finish', 'reserve_to_claim'):
            stats = contention['latency_ms'][op]
            self.assertGreaterEqual(stats['n'], 1, op)
            for key in ('p50', 'p95', 'p99', 'max'):
                self.assertIsInstance(stats[key], float, '%s.%s' % (op, key))
        self.assertEqual(len(contention['fairness']['per_requester']), 4)
        self.assertGreaterEqual(contention['queueing']['max_held_slots'], 1)
        self.assertGreaterEqual(contention['queueing']['sample_count'], 1)
        # Scheduling can serialize this short smoke run. Zero is a complete
        # observation; the unchanged evaluation threshold keeps it AMBER.
        self.assertIsInstance(contention['deferral_outcomes'], int)
        self.assertGreaterEqual(contention['deferral_outcomes'], 0)
        self.assertEqual(contention['deferral_outcomes'], sum(
            entry['deferred_outcomes'] for entry in contention['entries']))
        self.assertEqual(sum(contention['final_states'].values()),
                         contention['requests_submitted'])
        self.assertEqual(contention['mismatched_proposal_rejections'],
                         contention['mismatched_proposal_requests'])

    def test_results_never_claim_execution_authority_or_live_calls(self):
        results = smoke_results()
        self.assertFalse(results['authorizes_execution'])
        self.assertFalse(results['status']['authorizes_execution'])
        self.assertEqual(0, results['model_calls'])
        self.assertEqual(0, results['network_calls'])
        self.assertEqual(0, results['workload_actions'])
        for scenario in results['interruptions']['scenarios']:
            self.assertFalse(scenario['authorizes_execution'])

    def test_interruption_scenarios_recover_uncertain_work(self):
        scenarios = {s['id']: s for s in smoke_results()['interruptions']['scenarios']}
        self.assertEqual(8, len(scenarios))
        for scenario in scenarios.values():
            self.assertTrue(scenario['passed'], scenario)
        crash = scenarios['crash-mid-dispatch']['observed']
        self.assertEqual('dispatching', crash['state_after_restart'])
        self.assertFalse(crash['claim_after_restart'])
        self.assertGreaterEqual(crash['held_slots_during_uncertainty'], 1)
        unknown = scenarios['timeout-expiry-to-unknown']['observed']
        self.assertEqual('unknown', unknown['state_after_recover'])
        self.assertFalse(unknown['claim_after_recover'])
        self.assertGreaterEqual(unknown['held_slots_during_unknown'], 1)
        receipt = scenarios['terminal-receipt-after-crash']['observed']
        self.assertEqual('failed', receipt['final_state'])
        self.assertTrue(receipt['idempotent_replay_matches'])
        self.assertTrue(receipt['conflicting_receipt_refused'])
        late = scenarios['late-completion-after-deadline']['observed']
        self.assertEqual('completed', late['final_state'])
        self.assertFalse(late['deadline_met'])
        expired = scenarios['expired-reservation-retry-stability']['observed']
        self.assertEqual('expired', expired['retry_state'])
        self.assertEqual(expired['deadline_at_first'], expired['deadline_at_retry'])
        cancel = scenarios['cancellation-mid-dispatch']['observed']
        self.assertTrue(cancel['cancellation_requested_during_dispatch'])
        self.assertTrue(cancel['released_by_receipt'])
        race = scenarios['claim-race-across-processes']['observed']
        self.assertEqual(1, race['winners'])
        reopen = scenarios['reopen-preserves-state-and-history']['observed']
        self.assertTrue(reopen['states_match'])
        self.assertTrue(reopen['event_counts_match'])
        self.assertTrue(reopen['clock_usable_after_reopen'])


class StatusComputationTests(unittest.TestCase):
    def test_any_hard_invariant_failure_is_red(self):
        results = copy.deepcopy(smoke_results())
        results['invariants']['overbooked_observations'] = 1
        status = scale_experiment.evaluate_status(results)
        self.assertEqual('RED', status['local_stage'])
        self.assertIn('overbooked_observations', status['failed_hard'])

    def test_soft_threshold_miss_without_invariant_failure_is_amber(self):
        results = copy.deepcopy(smoke_results())
        results['contention']['fairness']['spread'] = 1.0
        status = scale_experiment.evaluate_status(results)
        self.assertEqual('AMBER', status['local_stage'])
        self.assertIn('fairness_spread', status['missed_soft'])
        self.assertTrue(all(status['hard_checks'].values()))

    def test_no_observed_deferrals_remain_amber(self):
        results = copy.deepcopy(smoke_results())
        results['contention']['deferral_outcomes'] = 0
        status = scale_experiment.evaluate_status(results)
        self.assertEqual('AMBER', status['local_stage'])
        self.assertIn('deferral_outcomes', status['missed_soft'])
        self.assertTrue(all(status['hard_checks'].values()))

    def test_local_green_never_promotes_the_connected_scale_product_gate(self):
        results = copy.deepcopy(smoke_results())
        results['contention']['acceptance_rate'] = 1.0
        results['contention']['fairness']['spread'] = 0.0
        results['contention']['completed_within_deadline_rate'] = 1.0
        results['contention']['late_completions'] = 0
        # This tests status computation using an explicitly qualifying fixture,
        # not whether the host happened to produce contention in the smoke run.
        results['contention']['deferral_outcomes'] = scale_experiment.THRESHOLDS['soft']['min_deferral_outcomes']
        results['contention']['queueing']['max_held_slots'] = results['contention']['capacity']
        for stats in results['contention']['latency_ms'].values():
            stats['p95'] = 0.0
            stats['p99'] = 0.0
        status = scale_experiment.evaluate_status(results)
        self.assertEqual('GREEN', status['local_stage'])
        self.assertEqual('AMBER', status['connected_scale_product_gate'])
        self.assertFalse(status['authorizes_execution'])


class ResultRetentionTests(unittest.TestCase):
    def test_results_are_written_once_and_round_trip(self):
        results = smoke_results()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'results.json'
            scale_experiment.write_results(results, path)
            self.assertEqual(results, json.loads(path.read_text()))
            with self.assertRaises(FileExistsError):
                scale_experiment.write_results(results, path)


if __name__ == '__main__':
    unittest.main()
