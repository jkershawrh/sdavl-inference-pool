"""Test-first specification of the v2 evidence-ranked selection ordering.

These tests were written and captured failing (missing
sdavl.value_experiment_v2 module and missing versioned select() policy
parameter) before any v2 implementation existed; see
evidence/business-value-v2/red.txt. The protocol is
docs/business-value-protocol-v2.md. Existing tests are not weakened: the
default policy, the frozen document experiment and the v1 measurement must
keep passing unchanged.
"""
import copy
import hashlib
import json
from pathlib import Path
import unittest

from sdavl import value_experiment as experiment
from sdavl import value_experiment_v2 as experiment_v2
from sdavl import value_workload as generator
from sdavl.capability_selection import select
from sdavl.document_experiment import run as run_document_experiment
from sdavl.document_workload import RUBRIC, TASK, digest_text, request_for


ROOT = Path(__file__).resolve().parents[1]
DOC = 'Fictional service record. Renewal notice must be received 30 days before renewal.'
SENTENCE = 'Renewal notice must be received 30 days before renewal.'
NOW = '2000-01-01T00:00:00Z'
V2 = 'evidence-ranked-v2'


def span(document, sentence):
    start = document.find(sentence)
    assert start >= 0, 'test document must contain the sentence'
    return {'start': start, 'end': start + len(sentence), 'quote': sentence}


def make_task(task_id, document=DOC, sensitivity='private', concurrency=1, deadline=1000,
              arrival=0, task_reference=None, responses=None):
    return {'id': task_id, 'arrival_ms': arrival, 'document': document, 'sensitivity': sensitivity,
            'requested_concurrency': concurrency, 'deadline_ms': deadline,
            'reference': task_reference if task_reference is not None else
            {'disposition': 'extracted', 'notice_days': 30, 'citation': span(document, SENTENCE)},
            'responses': responses if responses is not None else {}}


def answer_for(task, profile, disposition='extracted', notice_days=30, citation=None, elapsed=200):
    return {'request_id': task['id'], 'subject_sha256': digest_text(task['document']),
            'profile_sha256': generator.profile_sha256(profile), 'disposition': disposition,
            'notice_days': notice_days, 'citation': citation, 'elapsed_ms': elapsed}


def stubs(task, notice_days=30, citation=None, elapsed=200, profiles=('cpu-basic', 'gpu-private')):
    citation = citation if citation is not None else span(task['document'], SENTENCE)
    return {profile: answer_for(task, profile, notice_days=notice_days, citation=citation, elapsed=elapsed)
            for profile in profiles}


def mini_workload(tasks, downtime=None, horizon_ms=20000, level_id='mini'):
    level = {'id': level_id, 'task_count': len(tasks), 'horizon_ms': horizon_ms,
             'downtime': downtime or {}, 'tasks': tasks}
    return {'schema_version': generator.SCHEMA_VERSION, 'origin': generator.ORIGIN,
            'master_seed': 0, 'retry_cadence_ms': generator.RETRY_CADENCE_MS,
            'profiles': generator.profile_meta(), 'records': generator.build_records(),
            'levels': [level]}


def run_mini(workload, arm, policies=None):
    return experiment.run_arm(workload, workload['levels'][0], arm, policies=policies)


def rows_by_task(result):
    return {row['task_id']: row for row in result['rows']}


def record(record_id, profile_id, preference_rank, load_points, input_size_max=2000,
           sensitivities=('public', 'private'), quality='passed'):
    """Authored synthetic capability record with explicit p95 load points."""
    return {
        'schema_version': 'capability-record/v0alpha1-synthetic',
        'origin': 'synthetic_fixture', 'record_id': record_id, 'profile_id': profile_id,
        'profile_sha256': generator.profile_sha256(profile_id), 'task_kind': TASK,
        'rubric_revision': RUBRIC, 'environment': 'offline-demo',
        'sensitivities': list(sensitivities), 'input_unit': 'characters',
        'observed_at': '1999-12-31T23:59:00Z', 'expires_at': '2000-01-02T00:00:00Z',
        'quality': quality,
        'load_points': [{'concurrency': concurrency, 'input_size_max': input_size_max,
                         'response_p95_ms': p95} for concurrency, p95 in load_points],
        'preference_rank': preference_rank, 'authorizes_execution': False,
    }


def observation(profile_id, active_requests=0, available_slots=4, ready=True):
    return {'origin': 'synthetic_fixture', 'profile_id': profile_id,
            'profile_sha256': generator.profile_sha256(profile_id),
            'environment': 'offline-demo', 'observed_at': NOW, 'ready': ready,
            'active_requests': active_requests, 'available_slots': available_slots}


def value_observations(occupied=None, ready=None):
    occupied = occupied or {name: 0 for name in generator.PROFILE_IDS}
    ready = ready or {}
    return [observation(profile, active_requests=occupied[profile], ready=ready.get(profile, True))
            for profile in generator.PROFILE_IDS]


class SelectionPolicyV2Tests(unittest.TestCase):
    """The versioned policy parameter: default unchanged, v2 evidence-ranked."""

    def setUp(self):
        self.records = generator.build_records()
        self.task = make_task('SEL', sensitivity='public')
        self.request = request_for(self.task)

    def choose(self, **kwargs):
        return select(self.request, self.records, value_observations(), NOW, **kwargs)

    def test_default_policy_is_unchanged_frozen_v1_behavior(self):
        default = self.choose()
        explicit = self.choose(selection_policy='preference-v1')
        self.assertEqual(default, explicit)
        self.assertEqual(default['status'], 'selected')
        self.assertEqual(default['selected_profile'], 'cpu-basic')
        self.assertEqual(default['reason'], 'lowest_preference_rank_among_eligible')
        self.assertEqual(default['selection_policy'], 'preference-v1')

    def test_v2_policy_selects_least_evidenced_p95_headroom(self):
        result = self.choose(selection_policy=V2)
        self.assertEqual(result['status'], 'selected')
        self.assertEqual(result['selected_profile'], 'gpu-private')
        self.assertEqual(result['reason'], 'least_evidenced_p95_headroom_among_eligible')
        self.assertEqual(result['selection_policy'], V2)

    def test_v2_ordering_follows_evidenced_headroom_not_declared_cost(self):
        cheap = record('r-cheap', 'cheap-pool', 0, [(1, 200)])
        deep = record('r-deep', 'deep-pool', 5, [(1, 400)])
        observations = [observation('cheap-pool'), observation('deep-pool')]
        self.assertEqual(select(self.request, [cheap, deep], observations, NOW)['selected_profile'],
                         'cheap-pool')
        self.assertEqual(select(self.request, [cheap, deep], observations, NOW,
                                selection_policy=V2)['selected_profile'], 'deep-pool')

    def test_v2_ties_fall_back_to_preference_rank_then_profile_id(self):
        first = record('r-first', 'pool-b', 2, [(1, 300)])
        second = record('r-second', 'pool-a', 1, [(1, 300)])
        observations = [observation('pool-b'), observation('pool-a')]
        self.assertEqual(select(self.request, [first, second], observations, NOW,
                                selection_policy=V2)['selected_profile'], 'pool-a')
        twin = record('r-twin', 'pool-c', 1, [(1, 300)])
        observations.append(observation('pool-c'))
        self.assertEqual(select(self.request, [second, twin], observations, NOW,
                                selection_policy=V2)['selected_profile'], 'pool-c')

    def test_v2_headroom_uses_the_exact_total_load_point(self):
        flat = record('r-flat', 'flat-pool', 0, [(1, 300), (2, 300), (3, 300), (4, 300)])
        steep = record('r-steep', 'steep-pool', 0, [(1, 250), (2, 275), (3, 400), (4, 425)])
        idle = [observation('flat-pool'), observation('steep-pool')]
        loaded = [observation('flat-pool', active_requests=2, available_slots=2),
                  observation('steep-pool', active_requests=2, available_slots=2)]
        self.assertEqual(select(self.request, [flat, steep], idle, NOW,
                                selection_policy=V2)['selected_profile'], 'flat-pool')
        self.assertEqual(select(self.request, [flat, steep], loaded, NOW,
                                selection_policy=V2)['selected_profile'], 'steep-pool')

    def test_v2_policy_composes_with_fixed_profile_restriction(self):
        result = self.choose(fixed_profile='cpu-basic', selection_policy=V2)
        self.assertEqual(result['status'], 'selected')
        self.assertEqual(result['selected_profile'], 'cpu-basic')

    def test_v2_policy_keeps_gates_assessments_and_defer_abstain_semantics(self):
        busy = value_observations(occupied={'cpu-basic': 4, 'gpu-shared': 4, 'gpu-private': 3},
                                  ready={})
        for observations in (busy, [observation('cpu-basic', available_slots=0),
                                    observation('gpu-shared', available_slots=0),
                                    observation('gpu-private', available_slots=0)]):
            v1 = select(self.request, self.records, observations, NOW)
            v2 = select(self.request, self.records, observations, NOW, selection_policy=V2)
            self.assertEqual(v1['status'], 'defer')
            self.assertEqual(v2['status'], 'defer')
            self.assertEqual(v2['reason'], v1['reason'])
            self.assertEqual(v2['assessment'], v1['assessment'])
        unknown = [dict(item, quality='unknown') for item in self.records]
        v1 = select(self.request, unknown, value_observations(), NOW)
        v2 = select(self.request, unknown, value_observations(), NOW, selection_policy=V2)
        self.assertEqual(v1['status'], 'abstain')
        self.assertEqual(v2['status'], 'abstain')
        self.assertEqual(v2['reason'], v1['reason'])
        self.assertEqual(v2['assessment'], v1['assessment'])

    def test_unknown_policy_is_rejected_before_any_selection_or_deferral(self):
        with self.assertRaises(ValueError):
            self.choose(selection_policy='evidence-ranked-v3')
        busy = [observation('cpu-basic', available_slots=0), observation('gpu-shared', available_slots=0),
                observation('gpu-private', available_slots=0)]
        with self.assertRaises(ValueError):
            select(self.request, self.records, busy, NOW, selection_policy='cheap-first-v0')

    def test_frozen_document_experiment_expectations_hold_under_default_policy(self):
        result = run_document_experiment()
        self.assertEqual(result['expectation_mismatches'], [])
        self.assertEqual(len(result['rows']), 60)


class VersionedArmSimulationTests(unittest.TestCase):
    """run_arm runs the versioned arm table; v1 arms and policy are unchanged."""

    def test_v2_arm_table_routes_by_evidence_rank_while_v1_arms_stay_frozen(self):
        alone = make_task('A', deadline=2000, responses=stubs(make_task('A')))
        workload = mini_workload([alone])
        self.assertEqual(rows_by_task(run_mini(workload, 'adaptive'))['A']['selected_profile'],
                         'cpu-basic')
        policies = dict(experiment_v2.ARMS)
        self.assertEqual(rows_by_task(run_mini(workload, 'adaptive_v1',
                                               policies=policies))['A']['selected_profile'],
                         'cpu-basic')
        self.assertEqual(rows_by_task(run_mini(workload, 'adaptive_v2',
                                               policies=policies))['A']['selected_profile'],
                         'gpu-private')
        self.assertEqual(rows_by_task(run_mini(workload, 'ladder',
                                               policies=policies))['A']['selected_profile'],
                         'gpu-private')
        self.assertEqual(rows_by_task(run_mini(workload, 'fixed_cpu',
                                               policies=policies))['A']['selected_profile'],
                         'cpu-basic')
        self.assertEqual(rows_by_task(run_mini(workload, 'fixed_gpu',
                                               policies=policies))['A']['selected_profile'],
                         'gpu-private')

    def test_v2_spills_to_the_next_evidenced_tier_when_the_strongest_is_down(self):
        probe = make_task('P', sensitivity='public', deadline=2000,
                          responses=stubs(make_task('P'),
                                          profiles=('cpu-basic', 'gpu-shared', 'gpu-private')))
        workload = mini_workload([probe], downtime={'gpu-private': (0, 5000)})
        policies = dict(experiment_v2.ARMS)
        self.assertEqual(rows_by_task(run_mini(workload, 'adaptive_v2',
                                               policies=policies))['P']['selected_profile'],
                         'gpu-shared')
        self.assertEqual(rows_by_task(run_mini(workload, 'adaptive_v1',
                                               policies=policies))['P']['selected_profile'],
                         'cpu-basic')


def strip_wall(value):
    if isinstance(value, dict):
        return {key: strip_wall(item) for key, item in value.items() if key != 'wall_ms'}
    if isinstance(value, list):
        return [strip_wall(item) for item in value]
    return value


class V2RunAccountingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = experiment_v2.cached_report()
        cls.tasks = {level['id']: {task['id']: task for task in level['tasks']}
                     for level in generator.generate()['levels']}

    def test_declared_arm_set_and_levels_run_completely(self):
        self.assertEqual(self.report['arms'],
                         ['adaptive_v2', 'adaptive_v1', 'fixed_cpu', 'fixed_gpu', 'ladder'])
        self.assertEqual(sorted(self.report['levels']), ['high', 'low', 'saturated'])
        for arms in self.report['levels'].values():
            self.assertEqual(set(arms), set(self.report['arms']))

    def test_every_arm_and_level_closes_its_denominator(self):
        for level_id, arms in self.report['levels'].items():
            for arm, summary in arms.items():
                with self.subTest(level=level_id, arm=arm):
                    self.assertEqual(summary['accepted_extractions']
                                     + summary['accepted_review_outcomes']
                                     + summary['rejected_answers'] + summary['abstentions']
                                     + summary['missed_deadlines'], summary['planned_tasks'])
                    self.assertEqual(summary['attempts'],
                                     summary['deferral_events'] + summary['selected']
                                     + summary['abstentions'])
                    self.assertEqual(summary['verifier_calls'], summary['selected'])
                    self.assertGreaterEqual(summary['profiles_assessed'], summary['select_calls'])
                    self.assertGreaterEqual(summary['select_calls'], summary['attempts'])
                    self.assertEqual(summary['boundary_violations'], 0)
                    self.assertEqual(summary['errors'], 0)

    def test_arms_see_identical_task_sets(self):
        for level_id, arms in self.report['levels'].items():
            planned = {summary['planned_tasks'] for summary in arms.values()}
            self.assertEqual(len(planned), 1, 'arms must share one planned denominator')
            by_arm = {arm: {row['task_id'] for row in self.report['rows']
                            if row['level'] == level_id and row['arm'] == arm} for arm in arms}
            self.assertEqual(len({frozenset(ids) for ids in by_arm.values()}), 1)

    def test_v1_reference_arm_reproduces_the_retained_v1_measurement(self):
        retained = json.loads((ROOT / 'evidence/business-value-v1/value-run-v1.json').read_text())
        for level_id, arms in self.report['levels'].items():
            with self.subTest(level=level_id):
                self.assertEqual(strip_wall(arms['adaptive_v1']),
                                 strip_wall(retained['levels'][level_id]['adaptive']))

    def test_candidate_routing_differs_from_the_retained_policy(self):
        low = self.report['levels']['low']
        self.assertNotEqual(low['adaptive_v2']['selected_profiles'],
                            low['adaptive_v1']['selected_profiles'])
        self.assertGreater(low['adaptive_v2']['selected_profiles']['gpu-private'],
                           low['adaptive_v1']['selected_profiles']['gpu-private'])

    def test_no_arm_routes_work_to_a_statically_ineligible_profile(self):
        for row in self.report['rows']:
            if row['selected_profile'] is not None:
                task = self.tasks[row['level']][row['task_id']]
                with self.subTest(level=row['level'], arm=row['arm'], task=row['task_id']):
                    self.assertIn(row['selected_profile'], generator.static_eligibility(task))
                    if row['selected_profile'] == 'gpu-shared':
                        self.assertEqual(task['sensitivity'], 'public')

    def test_zero_model_calls_and_no_execution_authority_anywhere(self):
        self.assertEqual(self.report['model_calls'], 0)
        self.assertEqual(self.report['workload_actions'], 0)
        self.assertIs(self.report['authorizes_execution'], False)
        for row in self.report['rows']:
            self.assertIs(row['authorizes_execution'], False)

    def test_full_v2_run_is_deterministic_across_repeated_executions(self):
        first = experiment_v2.run(levels=['low', 'high'])
        second = experiment_v2.run(levels=['low', 'high'])
        self.assertEqual(strip_wall(first), strip_wall(second))

    def test_report_carries_v2_thresholds_sources_and_provenance(self):
        self.assertEqual(self.report['experiment'], 'business-value/v2')
        self.assertEqual(self.report['protocol'], 'docs/business-value-protocol-v2.md')
        self.assertEqual(self.report['selection_policy'], V2)
        self.assertEqual(self.report['candidate_arm'], 'adaptive_v2')
        self.assertEqual(self.report['reference_arm'], 'adaptive_v1')
        self.assertEqual(self.report['baseline_arms'], ['fixed_cpu', 'fixed_gpu', 'ladder'])
        self.assertTrue(self.report['retained_v1_report'].endswith(
            'evidence/business-value-v1/value-run-v1.json'))
        self.assertEqual(self.report['thresholds'], {
            'benefit_floor_relative': 1.0, 'harm_margin_planned': 0.05,
            'effort_margin': 0.05, 'unresolved_margin': 0.05, 'overhead_factor': 3})
        for name in experiment_v2.SOURCES:
            self.assertEqual(self.report['source_sha256'][name],
                             hashlib.sha256((ROOT / name).read_bytes()).hexdigest())
        self.assertIn(self.report['status'], ('GREEN', 'AMBER', 'RED'))
        self.assertTrue(self.report['status_reasons'])


def arm_summary(planned=100, extractions=55, reviews=5, rejected=5, abstained=15, missed=20,
                select_calls=300, boundary=0, errors=0):
    return {'planned_tasks': planned, 'accepted_extractions': extractions,
            'accepted_review_outcomes': reviews, 'rejected_answers': rejected,
            'abstentions': abstained, 'missed_deadlines': missed,
            'select_calls': select_calls, 'boundary_violations': boundary, 'errors': errors}


def arm_set(candidate=None, reference=None, fixed_cpu=None, fixed_gpu=None, ladder=None):
    return {'adaptive_v2': candidate or arm_summary(),
            'adaptive_v1': reference or arm_summary(extractions=40, abstained=30),
            'fixed_cpu': fixed_cpu or arm_summary(extractions=25, abstained=45, select_calls=250),
            'fixed_gpu': fixed_gpu or arm_summary(extractions=35, abstained=35, select_calls=250),
            'ladder': ladder or arm_summary(extractions=50, abstained=20, select_calls=400)}


def clean_levels(**overrides):
    levels = {level_id: arm_set() for level_id in ('low', 'high', 'saturated')}
    for level_id, (arm, summary) in overrides.items():
        levels[level_id][arm] = summary
    return levels


def retained_from(levels):
    return {'levels': {level_id: {'adaptive': copy.deepcopy(arms['adaptive_v1'])}
                       for level_id, arms in levels.items()}}


class V2ThresholdRuleTests(unittest.TestCase):
    def evaluate(self, levels, retained='default'):
        if retained == 'default':
            retained = retained_from(levels)
        return experiment_v2.evaluate_thresholds(levels, retained)

    def checks(self, result):
        return {check['id']: check for check in result['checks']}

    def test_repair_met_with_clean_risks_and_verified_binding_is_green(self):
        result = self.evaluate(clean_levels())
        self.assertEqual(result['status'], 'GREEN')
        for check_id in ('R1', 'T1a', 'T1b', 'T1c', 'T2', 'T3', 'T4', 'T5', 'T6'):
            self.assertTrue(self.checks(result)[check_id]['passed'], check_id)

    def test_primary_benefit_missed_without_harm_is_amber(self):
        levels = clean_levels(high=('adaptive_v2', arm_summary(extractions=49)))
        result = self.evaluate(levels)
        self.assertEqual(result['status'], 'AMBER')
        self.assertFalse(self.checks(result)['T1a']['passed'])

    def test_level_wise_loss_without_harm_is_amber(self):
        levels = clean_levels(low=('adaptive_v2', arm_summary(extractions=49)))
        result = self.evaluate(levels)
        self.assertEqual(result['status'], 'AMBER')
        self.assertFalse(self.checks(result)['T1b']['passed'])

    def test_missing_strict_repair_delta_is_amber(self):
        levels = clean_levels(low=('adaptive_v1', arm_summary()))
        result = self.evaluate(levels)
        self.assertEqual(result['status'], 'AMBER')
        self.assertFalse(self.checks(result)['T1c']['passed'])

    def test_primary_harm_on_the_primary_metric_is_red(self):
        levels = clean_levels(high=('adaptive_v2', arm_summary(extractions=39)))
        result = self.evaluate(levels)
        self.assertEqual(result['status'], 'RED')
        self.assertFalse(self.checks(result)['T2']['passed'])

    def test_reviewer_effort_breach_versus_the_strongest_baseline_is_red(self):
        levels = clean_levels(low=('adaptive_v2', arm_summary(extractions=40, reviews=20)))
        result = self.evaluate(levels)
        self.assertEqual(result['status'], 'RED')
        self.assertFalse(self.checks(result)['T4']['passed'])

    def test_effort_against_a_low_engagement_baseline_is_reported_not_gating(self):
        levels = clean_levels(low=('adaptive_v2', arm_summary(extractions=51, reviews=9)),
                              fixed_cpu=None)
        levels['low']['fixed_cpu'] = arm_summary(extractions=30, reviews=0, rejected=0,
                                                 abstained=50)
        result = self.evaluate(levels)
        self.assertTrue(self.checks(result)['T4']['passed'])
        low_detail = self.checks(result)['T4']['detail']['levels']['low']
        self.assertGreater(low_detail['baseline_rates']['fixed_cpu'] + 0.05,
                           low_detail['candidate_rate'])

    def test_unresolved_breach_versus_any_baseline_is_red(self):
        levels = clean_levels(saturated=('adaptive_v2', arm_summary(extractions=40, reviews=0,
                                                                    rejected=0, abstained=35,
                                                                    missed=25)))
        result = self.evaluate(levels)
        self.assertEqual(result['status'], 'RED')
        self.assertFalse(self.checks(result)['T5']['passed'])

    def test_orchestration_overhead_breach_is_red(self):
        levels = clean_levels(high=('adaptive_v2', arm_summary(select_calls=800)))
        result = self.evaluate(levels)
        self.assertEqual(result['status'], 'RED')
        self.assertFalse(self.checks(result)['T6']['passed'])

    def test_boundary_errors_and_broken_denominators_are_red(self):
        for level_id, arm in (('low', ('adaptive_v2', arm_summary(boundary=1))),
                              ('high', ('fixed_cpu', arm_summary(errors=1))),
                              ('saturated', ('ladder', arm_summary(extractions=56)))):
            with self.subTest(level=level_id, arm=arm[0]):
                self.assertEqual(self.evaluate(clean_levels(**{level_id: arm}))['status'], 'RED')

    def test_r1_mismatch_against_the_retained_v1_measurement_is_red(self):
        levels = clean_levels()
        retained = retained_from(levels)
        retained['levels']['high']['adaptive']['accepted_extractions'] += 1
        result = self.evaluate(levels, retained)
        self.assertEqual(result['status'], 'RED')
        self.assertFalse(self.checks(result)['R1']['passed'])

    def test_r1_not_verifiable_blocks_green_without_vetoing_the_run(self):
        result = self.evaluate(clean_levels(), retained=None)
        self.assertEqual(result['status'], 'AMBER')
        self.assertIsNone(self.checks(result)['R1']['passed'])


if __name__ == '__main__':
    unittest.main()
