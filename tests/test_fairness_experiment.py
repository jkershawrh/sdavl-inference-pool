"""Test-first checks for the frozen fairness re-measurement harness.

Written before sdavl/fairness_experiment.py existed; the retained initial
missing-module failure is in evidence/admission-fairness-v2/red.txt. The
harness reuses the v1 scale-recovery machinery verbatim and adds only the
declared fairness policy at configure time plus per-size-class and
floor-engagement observations. The v1 AMBER evidence stays retained and
unchanged; the v2 thresholds are declared in
docs/admission-fairness-protocol-v2.md before the retained run.
"""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from sdavl import fairness_experiment, scale_experiment
from sdavl.admission import FAIRNESS_POLICY

ROOT = Path(__file__).resolve().parents[1]
V1_RESULTS = ROOT / 'evidence/scale-recovery-v1/results.json'
_CACHE = {}


def smoke_results():
    if 'smoke' not in _CACHE:
        _CACHE['smoke'] = fairness_experiment.run_evaluation(scale='smoke')
    return _CACHE['smoke']


class ProtocolBindingTests(unittest.TestCase):
    def test_protocol_declares_the_same_frozen_workload_and_v2_thresholds(self):
        text = (ROOT / 'docs/admission-fairness-protocol-v2.1.md').read_text()
        for phrase in ('Declared before implementation', 'sdavl.admission-fairness-eval/v2.1',
                       'revision 2 of the v2 repair protocol', 'One run',
                       'identical to scale-recovery-v1'):
            self.assertIn(phrase, text)
        binding = fairness_experiment.protocol_binding()
        self.assertEqual('sdavl.admission-fairness-protocol/v2.1', binding['schema_version'])
        self.assertEqual(fairness_experiment.FAIRNESS_POLICY, binding['fairness_policy'])
        self.assertEqual(fairness_experiment.FAIRNESS_PATIENCE, binding['fairness_patience'])
        self.assertEqual(scale_experiment.FULL, binding['full'])
        self.assertEqual(scale_experiment.SMOKE, binding['smoke'])
        self.assertEqual(fairness_experiment.THRESHOLDS, binding['thresholds'])

    def test_v2_thresholds_are_the_v1_bounds_plus_the_declared_class_floor(self):
        self.assertEqual(scale_experiment.THRESHOLDS['hard_zero_checks'],
                         fairness_experiment.THRESHOLDS['hard_zero_checks'])
        for name, value in scale_experiment.THRESHOLDS['soft'].items():
            self.assertEqual(value, fairness_experiment.THRESHOLDS['soft'][name])
        self.assertEqual(0.5, fairness_experiment.THRESHOLDS['soft']['min_per_class_acceptance'])


class SmokeEvaluationTests(unittest.TestCase):
    def test_hard_invariants_hold_under_multi_process_contention_with_policy(self):
        results = smoke_results()
        for name, value in results['invariants'].items():
            self.assertEqual(0, value, name)
        self.assertTrue(all(results['status']['hard_checks'].values()))
        self.assertNotEqual('RED', results['status']['local_stage'])

    def test_policy_is_active_and_the_floor_engages_under_load(self):
        results = smoke_results()
        self.assertEqual(FAIRNESS_POLICY, results['fairness_floor']['policy'])
        self.assertGreaterEqual(results['fairness_floor']['deferral_events'], 1)
        self.assertGreaterEqual(results['fairness_floor']['distinct_requests'], 1)
        fairness = results['contention']['fairness']
        self.assertTrue(fairness['per_class'])
        for rate in fairness['per_class'].values():
            self.assertIsInstance(rate, float)
        self.assertIsInstance(fairness['min_class_rate'], float)
        self.assertIsInstance(fairness['class_spread'], float)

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
        self.assertGreaterEqual(contention['deferral_outcomes'], 1)
        self.assertEqual(sum(contention['final_states'].values()),
                         contention['requests_submitted'])
        self.assertEqual(contention['mismatched_proposal_rejections'],
                         contention['mismatched_proposal_requests'])
        for scenario in results['interruptions']['scenarios']:
            self.assertTrue(scenario['passed'], scenario)
            self.assertFalse(scenario['authorizes_execution'])

    def test_results_never_claim_execution_authority_or_live_calls(self):
        results = smoke_results()
        self.assertFalse(results['authorizes_execution'])
        self.assertFalse(results['status']['authorizes_execution'])
        self.assertEqual(0, results['model_calls'])
        self.assertEqual(0, results['network_calls'])
        self.assertEqual(0, results['workload_actions'])


class StatusComputationTests(unittest.TestCase):
    def test_any_hard_invariant_failure_is_red(self):
        results = copy.deepcopy(smoke_results())
        results['invariants']['overbooked_observations'] = 1
        status = fairness_experiment.evaluate_status(results)
        self.assertEqual('RED', status['local_stage'])
        self.assertIn('overbooked_observations', status['failed_hard'])
        self.assertEqual('AMBER', status['connected_scale_product_gate'])

    def test_per_class_soft_threshold_miss_is_amber(self):
        results = copy.deepcopy(smoke_results())
        results['contention']['fairness']['min_class_rate'] = 0.4
        status = fairness_experiment.evaluate_status(results)
        self.assertEqual('AMBER', status['local_stage'])
        self.assertIn('min_per_class_acceptance', status['missed_soft'])
        self.assertTrue(all(status['hard_checks'].values()))

    def test_local_green_never_promotes_the_connected_scale_product_gate(self):
        results = copy.deepcopy(smoke_results())
        results['contention']['acceptance_rate'] = 1.0
        results['contention']['fairness']['spread'] = 0.0
        results['contention']['fairness']['min_class_rate'] = 1.0
        results['contention']['completed_within_deadline_rate'] = 1.0
        results['contention']['late_completions'] = 0
        results['contention']['queueing']['max_held_slots'] = results['contention']['capacity']
        for stats in results['contention']['latency_ms'].values():
            stats['p95'] = 0.0
            stats['p99'] = 0.0
        status = fairness_experiment.evaluate_status(results)
        self.assertEqual('GREEN', status['local_stage'])
        self.assertEqual('AMBER', status['connected_scale_product_gate'])
        self.assertFalse(status['authorizes_execution'])


class BaselineAndRetentionTests(unittest.TestCase):
    def test_v1_amber_baseline_remains_retained_and_unchanged(self):
        retained = json.loads(V1_RESULTS.read_text())
        self.assertEqual('sdavl.scale-recovery-eval/v1', retained['schema_version'])
        self.assertEqual('AMBER', retained['status']['local_stage'])
        self.assertEqual(sorted(['acceptance_rate', 'fairness_spread']),
                         sorted(retained['status']['missed_soft']))
        self.assertTrue(all(retained['status']['hard_checks'].values()))
        self.assertEqual(0.7833333333333333, retained['contention']['acceptance_rate'])
        self.assertEqual(0.6, retained['contention']['fairness']['spread'])

    def test_falsified_v2_run_remains_retained_with_its_frozen_protocol(self):
        retained = json.loads((ROOT / 'evidence/admission-fairness-v2/results.json').read_text())
        self.assertEqual('sdavl.admission-fairness-eval/v2', retained['schema_version'])
        self.assertEqual('sdavl.admission-fairness/v2', retained['fairness_policy'])
        self.assertEqual('AMBER', retained['status']['local_stage'])
        self.assertEqual(sorted(['acceptance_rate', 'completed_within_deadline_rate',
                                 'fairness_spread', 'min_per_class_acceptance']),
                         sorted(retained['status']['missed_soft']))
        self.assertTrue(all(retained['status']['hard_checks'].values()))
        protocol = hashlib.sha256(
            (ROOT / 'docs/admission-fairness-protocol-v2.md').read_bytes()).hexdigest()
        self.assertEqual(protocol, retained['protocol_sha256'])

    def test_results_are_written_once_and_round_trip(self):
        results = smoke_results()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'results.json'
            fairness_experiment.write_results(results, path)
            self.assertEqual(results, json.loads(path.read_text()))
            with self.assertRaises(FileExistsError):
                fairness_experiment.write_results(results, path)


if __name__ == '__main__':
    unittest.main()
