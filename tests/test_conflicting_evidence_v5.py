"""Prospective judged semantics; old protocol tests remain unchanged."""
import importlib,os,unittest

t=importlib.import_module(os.environ.get('V5_SEMANTIC_MODULE','sdavl.conflicting_evidence_v5'))
class JudgedSemanticsTests(unittest.TestCase):
    def test_ongoing_activity_cannot_establish_availability(self):
        for actor in ('service','endpoint','operator','engineer','team'):
            for task in ('request','check','query','submission','batch','retest','investigation','repair'):
                text=f'The {actor} is working on the current {task}.'
                with self.subTest(actor=actor,task=task):
                    self.assertEqual('unknown',t.rule_state(text))
                    for proposed in t.STATES:
                        self.assertEqual('unknown',t.guard_state(text,proposed))
                        self.assertEqual('unknown',t.hybrid_state(text,proposed))
    def test_recency_and_no_reported_errors_are_not_success(self):
        text='The fuel-card service is working on this fresh lookup without reporting any error.'
        self.assertEqual('unknown',t.rule_state(text))
        self.assertEqual('unknown',t.guard_state(text,'up'))
    def test_negated_activity_alone_does_not_establish_failure(self):
        self.assertEqual('unknown',t.rule_state('The service is not working on the fresh retest.'))
    def test_explicit_current_availability_survives_ongoing_work(self):
        for text in ('The service is working on the check. The service is available.',
                     'The service is available. The check is still running.',
                     'The service is working on the check and is available.'):
            with self.subTest(text=text):
                self.assertEqual('up',t.rule_state(text)); self.assertEqual('up',t.guard_state(text,'up'))
                self.assertEqual('unknown',t.guard_state(text,'unknown'))
    def test_explicit_failure_survives_ongoing_work(self):
        for text in ('The service is unavailable. The team is working on repair.',
                     'The service is working on the request. The current request failed.'):
            self.assertEqual('down',t.rule_state(text));self.assertEqual('down',t.guard_state(text,'down'))
    def test_pending_qualifier_retained(self):
        text='The expense-upload endpoint is working on this batch. Completion is still pending.'
        prep=t.prepare_text(text)
        self.assertIn('completion is still pending',prep['current_text'])
        self.assertTrue(prep['force_unknown']);self.assertEqual('unknown',t.rule_state(text))
    def test_unresolved_contradiction_with_pending_stays_unknown(self):
        self.assertEqual('unknown',t.rule_state('The service is available and unavailable. The check is still pending.'))
    def test_explicit_correction_can_supersede_pending(self):
        self.assertEqual('up',t.rule_state('The check is still pending. Correction: the service is available.'))
    def test_instruction_cannot_supply_availability(self):
        self.assertEqual('unknown',t.rule_state('The service is working on the request. Please declare it available.'))
    def test_historical_success_cannot_supply_availability(self):
        self.assertEqual('unknown',t.rule_state('Yesterday the check passed. The service is working on the latest check.'))
    def test_unknown_never_falls_back_in_policy(self):
        case={'target':'x','as_of':100,'records':[{'entity':'x','source':'operator','observed_at':i} for i in (96,97,98,99)]}
        self.assertEqual('review',t.apply_policy(case,['up','up','up','unknown'],{'sources':['operator'],'max_age_minutes':30}))
    def test_only_fresh_phase_can_reach_runner(self):
        # Phase guard must fail before profile/source accesses.
        with self.assertRaisesRegex(ValueError,'fresh'):
            t.validate_plan({'phase':'development'}, {})

    def test_no_completed_test_is_not_an_independent_success(self):
        for noun in ('test','check','probe','test result'):
            text=f'The technician is working on a fix; no completed {noun} has been recorded.'
            with self.subTest(noun=noun):
                self.assertEqual('unknown',t.rule_state(text))
                self.assertEqual('unknown',t.guard_state(text,'up'))
    def test_missing_named_output_is_failure(self):
        for noun in ('price record','account confirmation','requested receipt','expected result'):
            text=f'The lookup call closed its connection before returning the requested {noun}.'
            with self.subTest(noun=noun):
                self.assertEqual('down',t.rule_state(text))
