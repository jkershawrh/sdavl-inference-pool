"""Reproduce the CI test-only scheduling assumption without changing scale measurements."""
import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tests'))
import test_scale_experiment as tests

if __name__ == '__main__':
    observed = copy.deepcopy(tests.smoke_results())
    observed['contention']['deferral_outcomes'] = 0
    for entry in observed['contention']['entries']:
        entry['deferred_outcomes'] = 0
    tests._CACHE['smoke'] = observed
    suite = unittest.TestSuite([
        tests.SmokeEvaluationTests('test_every_declared_metric_is_measured_and_complete'),
        tests.StatusComputationTests('test_local_green_never_promotes_the_connected_scale_product_gate')])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(not result.wasSuccessful())
