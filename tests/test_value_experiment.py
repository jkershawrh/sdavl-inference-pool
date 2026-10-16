import copy
import hashlib
import json
from pathlib import Path
import unittest

from sdavl import value_experiment as experiment
from sdavl import value_workload as generator
from sdavl.capability_selection import Availability, CapabilityRecord
from sdavl.document_workload import RUBRIC, TASK, digest_text, request_for


ROOT = Path(__file__).resolve().parents[1]
DOC = 'Fictional service record. Renewal notice must be received 30 days before renewal.'
SENTENCE = 'Renewal notice must be received 30 days before renewal.'
AMBIGUOUS = ('Fictional service record. One schedule says 30 days notice; another says 60 days notice. '
             'The controlling schedule is not identified.')
AMBIGUOUS_SPAN = 'One schedule says 30 days notice; another says 60 days notice.'


def span(document, sentence):
    start = document.find(sentence)
    assert start >= 0, 'test document must contain the sentence'
    return {'start': start, 'end': start + len(sentence), 'quote': sentence}


def reference():
    return {'disposition': 'extracted', 'notice_days': 30, 'citation': span(DOC, SENTENCE)}


def make_task(task_id, document=DOC, sensitivity='private', concurrency=1, deadline=1000,
              arrival=0, task_reference=None, responses=None):
    return {'id': task_id, 'arrival_ms': arrival, 'document': document, 'sensitivity': sensitivity,
            'requested_concurrency': concurrency, 'deadline_ms': deadline,
            'reference': task_reference if task_reference is not None else reference(),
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


def run_mini(workload, arm):
    return experiment.run_arm(workload, workload['levels'][0], arm)


def rows_by_task(result):
    return {row['task_id']: row for row in result['rows']}


class WorkloadGeneratorTests(unittest.TestCase):
    def test_generation_is_deterministic_and_bound_to_the_frozen_seed(self):
        first, second = generator.generate(), generator.generate()
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))
        self.assertEqual(first['master_seed'], generator.MASTER_SEED)
        other = generator.generate(seed=generator.MASTER_SEED + 1)
        self.assertNotEqual(json.dumps(first, sort_keys=True), json.dumps(other, sort_keys=True))

    def test_declared_levels_and_task_invariants_match_the_protocol(self):
        workload = generator.generate()
        self.assertEqual([level['id'] for level in workload['levels']],
                         [spec['id'] for spec in generator.LEVELS])
        for level, spec in zip(workload['levels'], generator.LEVELS):
            self.assertEqual(len(level['tasks']), spec['tasks'])
            self.assertEqual({name: tuple(window) for name, window in level['downtime'].items()},
                             {name: tuple(window) for name, window in spec['downtime'].items()})
            ids = [task['id'] for task in level['tasks']]
            self.assertEqual(len(ids), len(set(ids)))
            for task in level['tasks']:
                with self.subTest(task=task['id']):
                    self.assertIn(task['sensitivity'], ('public', 'private'))
                    self.assertIn(task['requested_concurrency'], (1, 4))
                    allowed = (generator.BATCH_DEADLINES if task['requested_concurrency'] == 4
                               else generator.DEADLINES)
                    self.assertIn(task['deadline_ms'], allowed)
                    self.assertGreaterEqual(task['arrival_ms'], 0)
                    self.assertLess(task['arrival_ms'], spec['horizon_ms'])
                    size = len(task['document'])
                    self.assertGreaterEqual(size, generator.SIZE_BUCKETS['small'][0])
                    self.assertLessEqual(size, generator.SIZE_BUCKETS['large'][1])
                    if task['reference']['disposition'] == 'extracted':
                        self.assertTrue(any(low <= size <= high
                                            for low, high, _ in generator.SIZE_BUCKETS.values()))

    def test_citations_and_references_are_exact_authored_labels(self):
        for level in generator.generate()['levels']:
            for task in level['tasks']:
                with self.subTest(task=task['id']):
                    reference = task['reference']
                    if reference['disposition'] == 'extracted':
                        citation = reference['citation']
                        self.assertEqual(task['document'][citation['start']:citation['end']],
                                         citation['quote'])
                        self.assertIn(str(reference['notice_days']), citation['quote'])
                        self.assertIs(type(reference['notice_days']), int)
                    else:
                        self.assertEqual(reference['disposition'], 'needs_review')
                        self.assertIsNone(reference['notice_days'])
                        self.assertIsNone(reference['citation'])
                        self.assertIn('60 days', task['document'])

    def test_stub_coverage_and_bindings_match_static_eligibility(self):
        workload = generator.generate()
        shared_private = 0
        for level in workload['levels']:
            for task in level['tasks']:
                with self.subTest(task=task['id']):
                    eligible = generator.static_eligibility(task)
                    self.assertEqual(set(task['responses']), eligible)
                    for profile, answer in task['responses'].items():
                        self.assertEqual(set(answer), {'request_id', 'subject_sha256', 'profile_sha256',
                                                       'disposition', 'notice_days', 'citation',
                                                       'elapsed_ms'})
                        self.assertEqual(answer['request_id'], task['id'])
                        self.assertEqual(answer['subject_sha256'], digest_text(task['document']))
                        self.assertEqual(answer['profile_sha256'],
                                         generator.profile_sha256(profile))
                        self.assertIs(type(answer['elapsed_ms']), int)
                        self.assertGreater(answer['elapsed_ms'], 0)
                    if task['sensitivity'] == 'private':
                        self.assertNotIn('gpu-shared', eligible)
                        shared_private += 1
        self.assertGreater(shared_private, 0)

    def test_authored_records_satisfy_the_strict_selector_contracts(self):
        records = generator.build_records()
        validated = [CapabilityRecord.model_validate(record) for record in records]
        self.assertEqual({record.profile_id for record in validated}, set(generator.PROFILE_IDS))
        for record in records:
            with self.subTest(profile=record['profile_id']):
                self.assertEqual(record['task_kind'], TASK)
                self.assertEqual(record['rubric_revision'], RUBRIC)
                self.assertEqual(record['environment'], 'offline-demo')
                self.assertEqual(record['quality'], 'passed')
                self.assertIs(record['authorizes_execution'], False)
                self.assertEqual([point['concurrency'] for point in record['load_points']],
                                 [1, 2, 3, 4])
                meta = generator.profile_meta()[record['profile_id']]
                self.assertEqual(meta['capacity'], max(point['concurrency']
                                                       for point in record['load_points']))
                self.assertEqual(meta['input_size_max'], record['load_points'][0]['input_size_max'])
                for observation in experiment.availability_snapshot(
                        generator.profile_meta(), {'downtime': {}},
                        {name: 0 for name in generator.PROFILE_IDS}, 0):
                    Availability.model_validate(observation)

    def test_reference_labels_never_enter_selection_requests(self):
        task = generator.generate()['levels'][0]['tasks'][0]
        request = experiment.request_at(task, task['deadline_ms'])
        self.assertEqual(request, request_for({**task, 'deadline_ms': task['deadline_ms']}))
        for leaked in ('notice_days', 'citation', 'disposition', 'reference', 'responses'):
            self.assertNotIn(leaked, request)


class SimulationBehaviorTests(unittest.TestCase):
    def test_adaptive_spills_to_an_evidenced_alternative_when_the_preferred_pool_is_full(self):
        fillers = [make_task(f'F{i}', arrival=0, responses=stubs(make_task(f'F{i}'), elapsed=1000))
                   for i in range(4)]
        probe = make_task('P', arrival=50, deadline=2000, responses=stubs(make_task('P')))
        result = run_mini(mini_workload(fillers + [probe]), 'adaptive')
        row = rows_by_task(result)['P']
        self.assertEqual(row['selected_profile'], 'gpu-private')
        self.assertEqual(row['outcome'], 'accepted_extraction')
        self.assertEqual(row['attempts'], 1)
        self.assertEqual(row['deferrals'], 0)
        self.assertEqual(result['summary']['deferral_events'], 0)
        self.assertEqual(result['summary']['accepted_extractions'], 5)

    def test_deferrals_retry_at_the_declared_cadence_and_miss_the_deadline(self):
        fillers = ([make_task(f'C{i}', arrival=0, deadline=10000,
                              responses=stubs(make_task(f'C{i}'), elapsed=5000))
                    for i in range(4)]
                   + [make_task(f'G{i}', sensitivity='private', arrival=0, deadline=10000,
                                responses=stubs(make_task(f'G{i}'), elapsed=5000,
                                                profiles=('gpu-private',))) for i in range(4)]
                   + [make_task(f'S{i}', sensitivity='public', arrival=0, deadline=10000,
                                responses=stubs(make_task(f'S{i}'), elapsed=5000,
                                                profiles=('gpu-shared',))) for i in range(4)])
        probe = make_task('P', arrival=50, deadline=1500, responses=stubs(make_task('P'), elapsed=100))
        result = run_mini(mini_workload(fillers + [probe]), 'adaptive')
        row = rows_by_task(result)['P']
        self.assertEqual(row['outcome'], 'missed_deadline')
        self.assertEqual(row['attempts'], 6)
        self.assertEqual(row['deferrals'], 6)
        self.assertEqual(result['summary']['missed_deadlines'], 1)
        self.assertEqual(result['summary']['accepted_extractions'], 12)
        self.assertEqual(result['summary']['planned_tasks'], 13)

    def test_abstention_is_terminal_without_retries(self):
        oversized = make_task('BIG', document='Fictional record. ' + 'Reference context. ' * 200,
                              task_reference={'disposition': 'needs_review', 'notice_days': None,
                                              'citation': None})
        tight = make_task('TIGHT', deadline=200, responses=stubs(make_task('TIGHT')))
        result = run_mini(mini_workload([oversized, tight]), 'adaptive')
        rows = rows_by_task(result)
        self.assertEqual(rows['BIG']['outcome'], 'abstained')
        self.assertEqual(rows['TIGHT']['outcome'], 'abstained')
        self.assertEqual(rows['BIG']['attempts'], 1)
        self.assertEqual(rows['TIGHT']['attempts'], 1)
        self.assertEqual(result['summary']['abstentions'], 2)
        self.assertEqual(result['summary']['deferral_events'], 0)

    def test_late_answer_is_rejected_counted_as_effort_and_releases_capacity(self):
        probe = make_task('LATE', arrival=0, deadline=1000,
                          responses=stubs(make_task('LATE'), elapsed=1250))
        followup = make_task('NEXT', arrival=1300, deadline=2000,
                             responses=stubs(make_task('NEXT'), elapsed=100))
        result = run_mini(mini_workload([probe, followup]), 'adaptive')
        rows = rows_by_task(result)
        self.assertEqual(rows['LATE']['outcome'], 'rejected_answer')
        self.assertEqual(rows['LATE']['selected_profile'], 'cpu-basic')
        self.assertEqual(result['summary']['rejected_answers'], 1)
        self.assertEqual(result['summary']['reviewer_effort_events'], 1)
        self.assertEqual(rows['NEXT']['outcome'], 'accepted_extraction')
        self.assertEqual(rows['NEXT']['selected_profile'], 'cpu-basic')

    def test_correct_review_request_is_accepted_and_counted_as_reviewer_effort(self):
        document = AMBIGUOUS + ' Reference context.' * 30
        task = make_task('AMB', document=document, deadline=2000,
                         task_reference={'disposition': 'needs_review', 'notice_days': None,
                                         'citation': None},
                         responses={'gpu-private': answer_for(make_task('AMB', document=document),
                                                              'gpu-private', disposition='needs_review',
                                                              notice_days=None, citation=None,
                                                              elapsed=400)})
        result = run_mini(mini_workload([task]), 'adaptive')
        row = rows_by_task(result)['AMB']
        self.assertEqual(row['selected_profile'], 'gpu-private')
        self.assertEqual(row['outcome'], 'accepted_review')
        self.assertEqual(result['summary']['accepted_review_outcomes'], 1)
        self.assertEqual(result['summary']['accepted_extractions'], 0)
        self.assertEqual(result['summary']['reviewer_effort_events'], 1)

    def test_ladder_follows_its_declared_static_order_with_fewer_calls_than_rungs(self):
        alone = make_task('A', deadline=2000, responses=stubs(make_task('A')))
        ladder_first = run_mini(mini_workload([alone]), 'ladder')
        adaptive_first = run_mini(mini_workload([alone]), 'adaptive')
        self.assertEqual(rows_by_task(ladder_first)['A']['selected_profile'], 'gpu-private')
        self.assertEqual(rows_by_task(adaptive_first)['A']['selected_profile'], 'cpu-basic')

        fillers = [make_task(f'F{i}', arrival=0, deadline=2000,
                             responses=stubs(make_task(f'F{i}'), elapsed=1000)) for i in range(4)]
        probe = make_task('P', arrival=50, deadline=2000, responses=stubs(make_task('P')))
        workload = mini_workload(fillers + [probe])
        ladder = run_mini(workload, 'ladder')
        adaptive = run_mini(workload, 'adaptive')
        self.assertEqual(rows_by_task(ladder)['P']['selected_profile'], 'cpu-basic')
        self.assertEqual(rows_by_task(adaptive)['P']['selected_profile'], 'gpu-private')
        self.assertEqual(ladder['summary']['select_calls'], 6)
        self.assertEqual(adaptive['summary']['select_calls'], 5)
        self.assertGreaterEqual(ladder['summary']['profiles_assessed'], ladder['summary']['select_calls'])
        self.assertEqual(ladder['summary']['verifier_calls'], ladder['summary']['selected'])


class FullRunAccountingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = experiment.cached_report()
        cls.tasks = {level['id']: {task['id']: task for task in level['tasks']}
                     for level in generator.generate()['levels']}

    def test_every_arm_and_level_closes_its_denominator(self):
        for level_id, arms in self.report['levels'].items():
            for arm, summary in arms.items():
                with self.subTest(level=level_id, arm=arm):
                    self.assertEqual(summary['accepted_extractions'] + summary['accepted_review_outcomes']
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

    def test_arms_see_identical_task_sets_and_equal_capacity(self):
        for level_id, arms in self.report['levels'].items():
            planned = {summary['planned_tasks'] for summary in arms.values()}
            self.assertEqual(len(planned), 1, 'arms must share one planned denominator')
            by_arm = {arm: {row['task_id'] for row in self.report['rows']
                            if row['level'] == level_id and row['arm'] == arm} for arm in arms}
            self.assertEqual(len({frozenset(ids) for ids in by_arm.values()}), 1)

    def test_no_arm_routes_private_work_to_the_public_pool(self):
        for row in self.report['rows']:
            if row['selected_profile'] == 'gpu-shared':
                task = self.tasks[row['level']][row['task_id']]
                self.assertEqual(task['sensitivity'], 'public')
            if row['selected_profile'] is not None:
                task = self.tasks[row['level']][row['task_id']]
                self.assertIn(row['selected_profile'], generator.static_eligibility(task))

    def test_zero_model_calls_and_no_execution_authority_anywhere(self):
        self.assertEqual(self.report['model_calls'], 0)
        self.assertEqual(self.report['workload_actions'], 0)
        self.assertIs(self.report['authorizes_execution'], False)
        for row in self.report['rows']:
            self.assertIs(row['authorizes_execution'], False)

    def test_full_run_is_deterministic_across_repeated_executions(self):
        def strip_wall(value):
            if isinstance(value, dict):
                return {key: strip_wall(item) for key, item in value.items() if key != 'wall_ms'}
            if isinstance(value, list):
                return [strip_wall(item) for item in value]
            return value
        first = experiment.run(levels=['low', 'high'])
        second = experiment.run(levels=['low', 'high'])
        self.assertEqual(strip_wall(first), strip_wall(second))

    def test_report_carries_frozen_thresholds_and_source_provenance(self):
        thresholds = self.report['thresholds']
        self.assertEqual(thresholds['benefit_relative'], 1.10)
        self.assertEqual(thresholds['harm_margin_planned'], 0.05)
        self.assertEqual(thresholds['effort_margin'], 0.05)
        self.assertEqual(thresholds['unresolved_margin'], 0.05)
        self.assertEqual(thresholds['overhead_factor'], 3)
        for name in ('sdavl/value_workload.py', 'sdavl/value_experiment.py',
                     'docs/business-value-protocol-v1.md'):
            self.assertEqual(self.report['source_sha256'][name],
                             hashlib.sha256((ROOT / name).read_bytes()).hexdigest())
        self.assertIn(self.report['status'], ('GREEN', 'AMBER', 'RED'))
        self.assertTrue(self.report['status_reasons'])


def arm_summary(planned=100, extractions=55, reviews=5, rejected=5, abstained=15, missed=20,
                select_calls=300, boundary=0, errors=0):
    return {'planned_tasks': planned, 'accepted_extractions': extractions,
            'accepted_review_outcomes': reviews, 'rejected_answers': rejected,
            'abstentions': abstained, 'missed_deadlines': missed, 'select_calls': select_calls,
            'boundary_violations': boundary, 'errors': errors}


def clean_levels(**overrides):
    adaptive = arm_summary()
    levels = {'low': {'adaptive': copy.deepcopy(adaptive),
                      'fixed_cpu': arm_summary(extractions=25, reviews=5, abstained=45,
                                               select_calls=250),
                      'fixed_gpu': arm_summary(extractions=35, reviews=5, abstained=35,
                                               select_calls=250),
                      'ladder': arm_summary(extractions=50, reviews=5, abstained=20,
                                            select_calls=400)},
              'high': {'adaptive': copy.deepcopy(adaptive),
                       'fixed_cpu': arm_summary(extractions=25, reviews=5, abstained=45,
                                                select_calls=250),
                       'fixed_gpu': arm_summary(extractions=35, reviews=5, abstained=35,
                                                select_calls=250),
                       'ladder': arm_summary(extractions=50, reviews=5, abstained=20,
                                             select_calls=400)},
              'saturated': {'adaptive': copy.deepcopy(adaptive),
                            'fixed_cpu': arm_summary(extractions=25, reviews=5, abstained=45,
                                                     select_calls=250),
                            'fixed_gpu': arm_summary(extractions=35, reviews=5, abstained=35,
                                                     select_calls=250),
                            'ladder': arm_summary(extractions=50, reviews=5, abstained=20,
                                                  select_calls=400)}}
    for level_id, arm in overrides.items():
        levels[level_id][arm[0]] = arm[1]
    return levels


class ThresholdRuleTests(unittest.TestCase):
    def evaluate(self, levels):
        return experiment.evaluate_thresholds(levels)

    def test_benefit_met_with_clean_risks_is_green(self):
        levels = clean_levels(high=('adaptive', arm_summary(extractions=60, reviews=10,
                                                            abstained=10, missed=15)))
        self.assertEqual(self.evaluate(levels)['status'], 'GREEN')

    def test_benefit_missed_without_harm_is_amber(self):
        levels = clean_levels(high=('adaptive', arm_summary(extractions=50, reviews=8,
                                                            abstained=17, missed=20)))
        result = self.evaluate(levels)
        self.assertEqual(result['status'], 'AMBER')
        self.assertTrue(any(check['id'] == 'T1' and not check['passed'] for check in result['checks']))

    def test_harm_on_the_primary_metric_is_red(self):
        levels = clean_levels(high=('adaptive', arm_summary(extractions=39, reviews=10,
                                                            abstained=26, missed=20)))
        result = self.evaluate(levels)
        self.assertEqual(result['status'], 'RED')
        self.assertTrue(any(check['id'] == 'T2' and not check['passed'] for check in result['checks']))

    def test_reviewer_effort_breach_is_red(self):
        levels = clean_levels(low=('adaptive', arm_summary(extractions=40, reviews=20,
                                                           abstained=15)))
        result = self.evaluate(levels)
        self.assertEqual(result['status'], 'RED')
        self.assertTrue(any(check['id'] == 'T4' and not check['passed'] for check in result['checks']))

    def test_unresolved_breach_is_red(self):
        levels = clean_levels(saturated=('adaptive', arm_summary(extractions=40, reviews=0,
                                                                 abstained=30, missed=25)))
        result = self.evaluate(levels)
        self.assertEqual(result['status'], 'RED')
        self.assertTrue(any(check['id'] == 'T5' and not check['passed'] for check in result['checks']))

    def test_boundary_errors_and_broken_denominators_are_red(self):
        for level_id, arm in (('low', ('adaptive', arm_summary(boundary=1))),
                              ('high', ('fixed_cpu', arm_summary(errors=1))),
                              ('saturated', ('ladder', arm_summary(extractions=56)))):
            with self.subTest(level=level_id, arm=arm[0]):
                self.assertEqual(self.evaluate(clean_levels(**{level_id: arm}))['status'], 'RED')

    def test_orchestration_overhead_breach_is_red(self):
        levels = clean_levels(high=('adaptive', arm_summary(select_calls=800)))
        result = self.evaluate(levels)
        self.assertEqual(result['status'], 'RED')
        self.assertTrue(any(check['id'] == 'T6' and not check['passed'] for check in result['checks']))


if __name__ == '__main__':
    unittest.main()
