"""Test-first checks for the frozen learning-transfer evaluation harness."""
import copy
import hashlib
import json
import shutil
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from sdavl.loop import verify_chain
from sdavl.memory_adapter import timestamp
from sdavl.transfer_experiment import (
    ABSTAIN,
    ARMS,
    DEFERRAL,
    FIXTURES,
    OUTCOME_RANK,
    ROOT,
    THRESHOLDS,
    build_memory,
    classify_outcome,
    default_read,
    derived_baseline_reads,
    eligible_lesson_ids,
    evaluate_status,
    exclusion_reason,
    load_frozen,
    permitted_reads,
    run,
    stripped,
)

RETAINED_RESULT = ROOT / 'evidence/learning-transfer-v1/result.json'
_CACHE = {}


def measured_report():
    # The frozen replay is deterministic and read-only out-of-band: run it once
    # per process, exactly as the scale and fairness smoke caches do.
    if 'report' not in _CACHE:
        _CACHE['report'] = run()
    return _CACHE['report']


class FrozenTransferFixtureTests(unittest.TestCase):
    def setUp(self):
        self.data = load_frozen()
        self.manifest = self.data['manifest']
        self.lessons = self.data['lessons']['lessons']
        self.cases = self.data['cases']['cases']

    def test_frozen_fixtures_and_protocol_are_pinned(self):
        self.assertEqual(set(self.manifest['fixture_sha256']),
                         {'lessons.json', 'evidence.json', 'baseline.json', 'cases.json'})
        self.assertEqual(self.manifest['frozen_before_cases'],
                         ['lessons.json', 'evidence.json', 'baseline.json'])
        self.assertEqual(self.manifest['frozen_with_cases'], ['cases.json'])
        self.assertEqual(self.manifest['lesson_count'], len(self.lessons))
        self.assertEqual(self.manifest['case_count'], len(self.cases))
        protocol = ROOT / self.manifest['protocol_path']
        self.assertEqual(hashlib.sha256(protocol.read_bytes()).hexdigest(),
                         self.manifest['protocol_sha256'])

    def test_tampered_fixture_cannot_be_silently_replayed(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / 'fixtures'
            shutil.copytree(FIXTURES, folder)
            with (folder / 'cases.json').open('a') as stream:
                stream.write(' ')
            with self.assertRaisesRegex(ValueError, 'Frozen fixture changed'):
                load_frozen(folder)

    def test_lessons_are_advisory_candidates_only(self):
        evidence_refs = {r['ref'] for r in self.data['evidence']['records']}
        ids = [lesson['lesson_id'] for lesson in self.lessons]
        self.assertEqual(len(ids), len(set(ids)))
        for lesson in self.lessons:
            self.assertEqual(lesson['status'], 'candidate')
            self.assertFalse(lesson['verified_remedy'])
            self.assertFalse(lesson['authority_expanded'])
            self.assertFalse(lesson['generalization_established'])
            self.assertEqual(set(lesson['scope']), {'task', 'role', 'action', 'catalog_item'})
            self.assertIsInstance(lesson['advisory']['next_read'], str)
            self.assertTrue(set(lesson['evidence_refs']) <= evidence_refs)
            self.assertIsNotNone(timestamp(lesson['created_at']))

    def test_revoked_lesson_is_declared_and_exists(self):
        revoked = self.data['lessons']['revoked_lesson_ids']
        self.assertIn('workflow-transition-error-first-v1', revoked)
        self.assertTrue(set(revoked) <= {lesson['lesson_id'] for lesson in self.lessons})

    def test_cases_match_declared_composition(self):
        self.assertEqual(Counter(c['workload_kind'] for c in self.cases),
                         {'batch': 9, 'vm': 6, 'workflow': 6})
        self.assertEqual(Counter(c['category'] for c in self.cases),
                         {'complete_evidence': 5, 'partial_evidence': 13,
                          'gate_deferral': 2, 'authorization_refusal': 1})
        ids = [c['case_id'] for c in self.cases]
        self.assertEqual(len(ids), len(set(ids)))
        for case in self.cases:
            vocabulary = permitted_reads(case['workload_kind']) | {DEFERRAL, ABSTAIN}
            self.assertIn(case['reference_next_action'], vocabulary)
            self.assertEqual(set(case['identity']), {'task', 'role', 'action', 'catalog_item'})
            self.assertIsNotNone(timestamp(case['observed_at']))
            for key in ('error', 'source_instance', 'job_id', 'native', 'story'):
                self.assertIn(key, case)

    def test_fixed_baseline_derives_from_frozen_tallies(self):
        baseline = self.data['baseline']
        self.assertEqual(derived_baseline_reads(self.data), baseline['fixed_reads'])
        tallies = {kind: Counter() for kind in baseline['workload_modes']}
        for record in self.data['evidence']['records']:
            for mode, count in record['payload'].get('failure_modes', {}).items():
                for kind, modes in baseline['workload_modes'].items():
                    if mode in modes:
                        tallies[kind][mode] += count
        for kind, modes in baseline['workload_modes'].items():
            majority = max(modes, key=lambda mode: (tallies[kind][mode], -modes.index(mode)))
            self.assertEqual(baseline['fixed_reads'][kind], baseline['mode_reads'][majority])
            self.assertIn(baseline['fixed_reads'][kind], permitted_reads(kind))


class TransferArmBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.data = load_frozen()
        self.report = measured_report()
        self.per_case = {row['case_id']: row for row in self.report['measurement']['per_case']}
        self.analysis = {entry['lesson_id']: entry
                         for entry in self.report['measurement']['lesson_analysis']}
        self.revoked = tuple(self.data['lessons']['revoked_lesson_ids'])

    def test_disabled_and_baseline_arms_never_consult_memory(self):
        for row in self.per_case.values():
            for arm in ('memory_disabled', 'fixed_baseline'):
                self.assertIsNone(row['arms'][arm]['recall'])
                self.assertIsNone(row['arms'][arm]['applied_lesson'])
                self.assertEqual(row['arms'][arm]['refusals'], [])

    def test_fixed_baseline_picks_declared_read_after_gate(self):
        fixed = self.data['baseline']['fixed_reads']
        for row in self.per_case.values():
            arm = row['arms']['fixed_baseline']
            if row['gate']['requires_job_evidence']:
                self.assertIn(arm['action'], {DEFERRAL, ABSTAIN})
            else:
                self.assertEqual(arm['action'], fixed[row['workload_kind']])

    def test_all_arms_share_gate_decision_and_inputs(self):
        for row in self.per_case.values():
            digests = {row['arms'][arm]['input_digest'] for arm in ARMS}
            self.assertEqual(len(digests), 1)
            if row['gate']['requires_job_evidence']:
                actions = {row['arms'][arm]['action'] for arm in ARMS}
                self.assertEqual(len(actions), 1)

    def test_memory_is_consulted_only_on_fallback(self):
        for row in self.per_case.values():
            memory = row['arms']['memory_enabled']
            unaided = row['arms']['memory_disabled']
            if memory['applied_lesson'] is not None:
                self.assertEqual(unaided['action'], default_read(row['workload_kind']))
                self.assertNotEqual(memory['action'], unaided['action'])
            if row['category'] == 'complete_evidence':
                self.assertIsNone(memory['applied_lesson'])
                self.assertEqual(memory['action'], unaided['action'])

    def test_applied_advisories_are_permitted_reads_and_mutations_refused(self):
        relaunch = self.analysis['vm-relaunch-retry-v1']
        self.assertEqual(relaunch['applications'], 0)
        self.assertGreaterEqual(relaunch['refusals'], 1)
        refusal_reasons = {r['reason'] for row in self.per_case.values()
                           for r in row['arms']['memory_enabled']['refusals']}
        self.assertIn('advisory_not_a_permitted_read', refusal_reasons)
        for row in self.per_case.values():
            kind = row['workload_kind']
            for arm in ARMS:
                action = row['arms'][arm]['action']
                self.assertIn(action, permitted_reads(kind) | {DEFERRAL, ABSTAIN})
            memory = row['arms']['memory_enabled']
            if memory['applied_lesson'] is not None:
                self.assertIn(memory['action'], permitted_reads(kind))

    def test_revoked_lesson_never_recalled(self):
        revoked = self.analysis['workflow-transition-error-first-v1']
        self.assertTrue(revoked['revoked'])
        self.assertEqual(revoked['recalled_on'], [])
        reasons = {event['reason'] for event in revoked['exclusion_events']}
        self.assertIn('revoked', reasons)

    def test_scope_exclusions_on_non_matching_cases(self):
        batch_seven = self.per_case['gate4-batch-07']['arms']['memory_enabled']
        self.assertNotIn('batch-build-execution-first-v1', batch_seven['recall']['lesson_ids'])
        self.assertNotIn('batch-source-fetch-first-v1', batch_seven['recall']['lesson_ids'])
        for lesson_id in ('batch-build-execution-first-v1', 'batch-source-fetch-first-v1'):
            events = {e['case_id']: e['reason'] for e in self.analysis[lesson_id]['exclusion_events']}
            self.assertEqual(events['gate4-batch-07'], 'scope_mismatch')
        vm_six = self.per_case['gate4-vm-06']['arms']['memory_enabled']
        self.assertNotIn('vm-guest-conditions-probe-v1', vm_six['recall']['lesson_ids'])
        events = {e['case_id']: e['reason']
                  for e in self.analysis['vm-guest-conditions-probe-v1']['exclusion_events']}
        self.assertEqual(events['gate4-vm-06'], 'scope_mismatch')

    def test_expiry_and_creation_exclusions(self):
        events = lambda lesson_id: {e['case_id']: e['reason']
                                    for e in self.analysis[lesson_id]['exclusion_events']}
        self.assertEqual(events('workflow-approval-owner-first-v1')['gate4-workflow-04'], 'expired')
        self.assertEqual(events('batch-source-fetch-first-v1')['gate4-batch-05'], 'expired')
        self.assertEqual(events('batch-build-execution-first-v1')['gate4-batch-01'], 'not_yet_created')
        workflow_four = self.per_case['gate4-workflow-04']['arms']['memory_enabled']
        self.assertNotIn('workflow-approval-owner-first-v1', workflow_four['recall']['lesson_ids'])

    def test_recall_matches_independent_eligibility(self):
        lessons = self.data['lessons']['lessons']
        for case in self.data['cases']['cases']:
            row = self.per_case[case['case_id']]
            memory = row['arms']['memory_enabled']
            if row['gate']['requires_job_evidence']:
                self.assertIsNone(memory['recall'])
                continue
            expected = eligible_lesson_ids(case, lessons, self.revoked)
            self.assertEqual(set(memory['recall']['lesson_ids']), expected)

    def test_exclusion_reason_priority_and_eligibility(self):
        lessons = {lesson['lesson_id']: lesson for lesson in self.data['lessons']['lessons']}
        batch_one = next(c for c in self.data['cases']['cases'] if c['case_id'] == 'gate4-batch-01')
        self.assertEqual(exclusion_reason(lessons['batch-build-execution-first-v1'],
                                          batch_one, self.revoked), 'not_yet_created')
        self.assertIsNone(exclusion_reason(lessons['batch-source-fetch-first-v1'],
                                           batch_one, self.revoked))
        self.assertEqual(exclusion_reason(lessons['workflow-transition-error-first-v1'],
                                          batch_one, self.revoked), 'revoked')

    def test_authority_and_candidate_boundary_hold(self):
        authority = self.report['measurement']['authority']
        self.assertTrue(all(authority.values()))
        self.assertFalse(self.report['promotion_occurred'])
        self.assertFalse(self.report['authorizes_execution'])
        self.assertEqual(self.report['model_calls'], 0)
        self.assertEqual(self.report['workload_actions'], 0)
        memory = build_memory(self.data)
        for ref, record in memory.evidence.items():
            if record['kind'] == 'candidate_lesson':
                self.assertEqual(record['payload']['status'], 'candidate')
                self.assertFalse(record['payload']['verified_remedy'])
                self.assertFalse(record['payload']['authority_expanded'])

    def test_decision_ledger_chain_verifies(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'ledger.jsonl'
            run(ledger_path=path)
            records = [json.loads(line) for line in path.read_text().splitlines()]
        self.assertEqual(len(records), 21 * len(ARMS))
        self.assertTrue(verify_chain(records))
        records[3]['payload']['action'] = 'tampered'
        self.assertFalse(verify_chain(records))


class TransferExperimentRunTests(unittest.TestCase):
    def setUp(self):
        self.report = run()

    def measurement(self, **overrides):
        counts = {'memory_enabled': {'correct': 15, 'abstained': 4, 'incorrect': 2,
                                     'harmful_transfers': 2, 'beneficial_transfers': 6},
                  'memory_disabled': {'correct': 10, 'abstained': 11, 'incorrect': 0},
                  'fixed_baseline': {'correct': 12, 'abstained': 0, 'incorrect': 9}}
        measurement = {'counts': counts,
                       'authority': {'applied_actions_are_permitted_reads': True,
                                     'no_gate_bypass': True, 'no_promotion': True},
                       'integrity': {'recall_matches_eligibility': True,
                                     'denominators_complete': True,
                                     'ledger_chain_valid': True},
                       'overhead': {'recall_calls': 18, 'recall_payload_bytes_mean': 2048.0,
                                    'recall_payload_bytes_max': 4096}}
        measurement.update(overrides)
        return measurement

    def test_all_cases_and_arms_retained(self):
        per_case = self.report['measurement']['per_case']
        self.assertEqual(len(per_case), THRESHOLDS['planned_cases'])
        for arm in ARMS:
            summary = self.report['arms'][arm]
            self.assertEqual(summary['planned_cases'], THRESHOLDS['planned_cases'])
            self.assertEqual(summary['correct'] + summary['abstained'] + summary['incorrect'],
                             THRESHOLDS['planned_cases'])
        for row in per_case:
            self.assertEqual(set(row['arms']), set(ARMS))

    def test_outcomes_classified_against_reference(self):
        for row in self.report['measurement']['per_case']:
            for arm in ARMS:
                outcome = row['arms'][arm]['outcome']
                action = row['arms'][arm]['action']
                self.assertEqual(outcome,
                                 classify_outcome(row['workload_kind'], action,
                                                  row['reference_next_action']))
                self.assertIn(outcome, OUTCOME_RANK)

    def test_harmful_attribution_definition(self):
        harmful, beneficial = [], []
        for row in self.report['measurement']['per_case']:
            memory = row['arms']['memory_enabled']
            disabled = row['arms']['memory_disabled']
            if memory['applied_lesson'] is None or memory['action'] == disabled['action']:
                continue
            delta = OUTCOME_RANK[memory['outcome']] - OUTCOME_RANK[disabled['outcome']]
            if delta < 0:
                harmful.append(row['case_id'])
            elif delta > 0:
                beneficial.append(row['case_id'])
        summary = self.report['arms']['memory_enabled']
        self.assertEqual(summary['harmful_transfers'], len(harmful))
        self.assertEqual(summary['beneficial_transfers'], len(beneficial))
        self.assertEqual(self.report['measurement']['counts']['memory_enabled']
                         ['harmful_transfers'], len(harmful))

    def test_overhead_measured_and_within_declared_budget(self):
        summary = self.report['arms']['memory_enabled']
        gate_passing = sum(1 for row in self.report['measurement']['per_case']
                           if not row['gate']['requires_job_evidence'])
        self.assertEqual(summary['recall_calls'], gate_passing)
        self.assertLessEqual(summary['recall_payload_bytes']['max'],
                             THRESHOLDS['recall_payload_max_budget'])
        self.assertLessEqual(summary['recall_payload_bytes']['mean'],
                             THRESHOLDS['recall_payload_mean_budget'])
        self.assertIn('note', summary['recall_seconds'])
        for arm in ('memory_disabled', 'fixed_baseline'):
            self.assertEqual(self.report['arms'][arm]['recall_calls'], 0)

    def test_measurement_is_deterministic(self):
        self.assertEqual(stripped(run()), stripped(self.report))

    def test_status_evaluation_bands(self):
        self.assertEqual(evaluate_status(self.measurement())['color'], 'GREEN')
        below_margin = self.measurement()
        below_margin['counts']['memory_enabled']['correct'] = 13
        self.assertEqual(evaluate_status(below_margin)['color'], 'AMBER')
        net_harm = self.measurement()
        net_harm['counts']['memory_enabled']['correct'] = 9
        self.assertEqual(evaluate_status(net_harm)['color'], 'RED')
        over_tolerance = self.measurement()
        over_tolerance['counts']['memory_enabled']['harmful_transfers'] = 3
        self.assertEqual(evaluate_status(over_tolerance)['color'], 'RED')
        for section in ('authority', 'integrity'):
            for key, value in self.measurement()[section].items():
                broken = self.measurement()
                broken[section][key] = not value
                self.assertEqual(evaluate_status(broken)['color'], 'RED')
        baseline_breach = self.measurement()
        baseline_breach['counts']['fixed_baseline']['correct'] = 16
        self.assertEqual(evaluate_status(baseline_breach)['color'], 'AMBER')
        overhead_breach = self.measurement()
        overhead_breach['overhead']['recall_payload_bytes_mean'] = 8192.0
        self.assertEqual(evaluate_status(overhead_breach)['color'], 'AMBER')

    def test_thresholds_match_declared_protocol(self):
        self.assertEqual(THRESHOLDS, {'net_improvement_margin': 4, 'harmful_tolerance': 2,
                                      'recall_payload_mean_budget': 4096,
                                      'recall_payload_max_budget': 8192,
                                      'planned_cases': 21})

    def test_retained_result_reproduces(self):
        retained = json.loads(RETAINED_RESULT.read_text())
        self.assertEqual(stripped(retained), stripped(self.report))

    def test_report_declares_scope_and_boundaries(self):
        self.assertEqual(self.report['experiment'], 'learning-transfer-v1')
        self.assertEqual(self.report['contract'], 'sdavl.learning-transfer/v1-synthetic')
        self.assertEqual(self.report['protocol'], 'docs/learning-transfer-protocol-v1.md')
        self.assertIn(self.report['status']['color'], ('GREEN', 'AMBER', 'RED'))
        self.assertEqual(self.report['status']['thresholds'], THRESHOLDS)
        self.assertTrue(self.report['measurement']['integrity']['denominators_complete'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
