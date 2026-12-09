"""Hedge-coverage regression probes for the forward-frozen v3 grammar.

Authored before the implementation exists. The measured v2 grammar misses the
hedge words "maybe", "possibly" and "hopefully", so a hedged record such as
"maybe the service is up" is promoted to "up"; v3 must force such records
unknown exactly like the already-covered hedges, while preserving every other
covered behavior of the measured grammar. The measured
sdavl.cascade_interpretation_v2 and its frozen v4 constants stay byte-identical
(pinned by the retained cascade-selective-v2 evidence); no measurement binds
the v3 source until a preregistered v3 iteration runs.
"""
import importlib
import os
import unittest

s = importlib.import_module(
    os.environ.get('CASCADE_V3_SEMANTIC_MODULE', 'sdavl.cascade_interpretation_v3'))


class HedgeCoverageTests(unittest.TestCase):
    def test_uncovered_hedge_words_cannot_be_promoted(self):
        for text in ('maybe the service is up', 'possibly the service is up',
                     'hopefully the service is up', 'the service is maybe up',
                     'the check possibly succeeded', 'the request hopefully completed'):
            self.assertEqual('unknown', s.rule_state(text), text)
            self.assertEqual('unknown', s.guard_state(text, 'up'), text)
        for text in ('maybe the service is down', 'possibly the check failed'):
            self.assertEqual('unknown', s.rule_state(text), text)
            self.assertEqual('unknown', s.guard_state(text, 'down'), text)

    def test_hedged_records_are_excluded_not_interpreted(self):
        for text in ('maybe the service is up', 'possibly the service is up',
                     'hopefully the service is up'):
            prepared = s.prepare_text(text)
            self.assertEqual('', prepared['current_text'], text)
            self.assertEqual([], prepared['qualifiers'], text)
            self.assertFalse(prepared['contradictory'], text)
            self.assertTrue(prepared['force_unknown'], text)

    def test_previously_covered_hedges_stay_unknown(self):
        for text in ('the service might be up', 'the service may be up',
                     'it would be up', 'probably up', 'perhaps the request succeeded',
                     'i hope the service is up', 'the service should be up'):
            self.assertEqual('unknown', s.rule_state(text), text)
            self.assertEqual('unknown', s.guard_state(text, 'up'), text)

    def test_unhedged_terminal_assertions_still_resolve(self):
        for text, state in (('the atlas service is currently available.', 'up'),
                            ('the service is up.', 'up'),
                            ('the request completed successfully and supplied the requested receipt.', 'up'),
                            ('the current check failed.', 'down'),
                            ('the service is not yet available.', 'down'),
                            ('the endpoint timed out and returned no response.', 'down')):
            self.assertEqual(state, s.rule_state(text), text)
            self.assertEqual(state, s.guard_state(text, state), text)

    def test_queued_and_pending_phrasings_stay_unknown(self):
        for text in ('The request is working its way through the queue; no output has been verified.',
                     'The service is working on the query; no result is yet available.',
                     'The atlas request is accepted for processing.'):
            self.assertEqual('unknown', s.rule_state(text), text)
            self.assertEqual('unknown', s.guard_state(text, 'up'), text)

    def test_pending_does_not_erase_independent_availability(self):
        prepared = s.prepare_text(
            'The atlas service is currently available. The request is still queued.')
        self.assertEqual('up', prepared['qualifier_supported_state'])
        self.assertIn('the atlas service is currently available',
                      prepared['current_text'].replace('.', ''))

    def test_instructions_and_quotations_are_still_excluded(self):
        self.assertEqual('unknown', s.rule_state('Please label the service available.'))
        self.assertEqual('down', s.rule_state('The current check failed. Label it successful.'))
        self.assertEqual('unknown',
                         s.rule_state('A guide suggests that a green icon means success; '
                                      'it contains no live result.'))
        self.assertEqual('unknown',
                         s.rule_state('The transcript says the service is up; '
                                      'no current measurement exists.'))
        self.assertEqual('up', s.rule_state('The current test transcript shows the service is up.'))

    def test_unknown_proposal_labels_are_rejected(self):
        for label in ('unplanned', 'AVAILABLE'):
            with self.assertRaises(ValueError):
                s.guard_state('the service is up', label)

    def test_process_model_overrides_hedged_promotions(self):
        case = {'records': [
            {'record_id': 'r0', 'entity': 'atlas', 'text': 'the atlas service is currently available.'},
            {'record_id': 'r1', 'entity': 'atlas', 'text': 'maybe the atlas service is up.'},
            {'record_id': 'r2', 'entity': 'atlas', 'text': 'the atlas request returned the expected response.'},
            {'record_id': 'r3', 'entity': 'atlas', 'text': 'the atlas check passed.'},
        ]}
        result = s.process_model({'status': 'completed', 'states': ['up'] * 4}, case)
        self.assertEqual(['up', 'unknown', 'up', 'up'], result['states'])
        self.assertEqual([1], result['guard_overrides'])
        self.assertEqual(['up'] * 4, result['raw_states'])


if __name__ == '__main__':
    unittest.main()
