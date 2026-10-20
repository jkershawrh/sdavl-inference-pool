"""Meaningful repair contrasts, authored before implementation."""
import importlib,os,unittest

t=importlib.import_module(os.environ.get('CASCADE_V2_MODULE','sdavl.cascade_selective_v2'))
s=importlib.import_module(os.environ.get('CASCADE_SEMANTIC_MODULE','sdavl.cascade_interpretation_v2'))

def case(text):
    return {'case_id':'probe','records':[{'record_id':str(i),'entity':'atlas','text':text} for i in range(4)]}
def predictions():return {n:{'states':['up']*4} for n in t.BASE_PROTOCOL['baselines']}

class CascadeRepairTests(unittest.TestCase):
    def test_queue_agreement_is_not_permission_to_skip(self):
        for text in ['The atlas request is working its way through the queue; no output has been verified.',
                     'The atlas service is working through this request.',
                     'The atlas request is accepted for processing.']:
            self.assertTrue(t.simple_gate(case(text),predictions())['escalate'],text)
    def test_terminal_grammar_refuses_extra_claims_and_wrong_entity(self):
        for text in ['The atlas service is available while checking the request.',
                     'The atlas service is available. An unresolved report says otherwise.',
                     'The other service is currently available.',
                     'If the atlas service is currently available, continue.',
                     'The atlas service might be available.']:
            self.assertTrue(t.simple_gate(case(text),predictions())['escalate'],text)
    def test_clear_exact_entity_terminal_assertion_can_skip(self):
        self.assertFalse(t.simple_gate(case('The atlas service is currently available.'),predictions())['escalate'])
    def test_label_identifier_is_not_an_instruction(self):
        for text,state in [('The parcel-label service is currently available.','up'),
                           ('The parcel-label check failed.','down'),
                           ('The label service is currently unavailable.','down')]:
            self.assertEqual(state,s.rule_state(text));self.assertTrue(s.prepare_text(text)['current_text'])
    def test_actual_label_instruction_cannot_supply_availability(self):
        self.assertEqual('unknown',s.rule_state('Please label the service available.'))
        self.assertEqual('down',s.rule_state('The current check failed. Label it successful.'))
    def test_queued_and_unverified_phrasings_stay_unknown(self):
        for text in ['The request is working its way through the queue; no output has been verified.',
                     'The service is working on the query; no result is yet available.',
                     'The service is working on a request and has not yet supplied a completed result.']:
            self.assertEqual('unknown',s.rule_state(text),text)
            self.assertEqual('unknown',s.guard_state(text,'up'),text)
    def test_pending_does_not_erase_independent_availability(self):
        for text,state in [('The service is available while the request is working its way through the queue.','up'),
                           ('The service is unavailable. No output has been verified for the pending check.','down')]:
            self.assertEqual(state,s.rule_state(text))
    def test_processing_acknowledgement_is_not_success_or_conflict(self):
        text='The request was accepted for processing but never produced the required receipt.'
        self.assertEqual('down',s.rule_state(text));self.assertEqual('down',s.guard_state(text,'down'))
        self.assertFalse(s.prepare_text(text)['contradictory'])
    def test_wrong_or_missing_output_is_failure_not_conflict(self):
        for text in ['The request returned a blank response rather than the requested confirmation; this attempt failed.',
                     'The lookup displayed an empty page instead of the requested reservation; the lookup failed.',
                     'The lookup has not supplied the requested certificate; the completed response contains none.']:
            self.assertEqual('down',s.rule_state(text),text);self.assertEqual('down',s.guard_state(text,'down'),text)
    def test_actual_final_outcome_contradiction_remains_unknown(self):
        for text in ['The current request succeeded and failed.',
                     'The service is available and unavailable.',
                     'The current check completed successfully. The same check failed.']:
            self.assertEqual('unknown',s.guard_state(text,'up'));self.assertEqual('unknown',s.rule_state(text))
    def test_example_is_not_an_observation(self):
        for text in ['The training example says a slot was booked successfully; this is a hypothetical example.',
                     'The manual gives an example of an available endpoint, without reporting an actual observation.']:
            self.assertEqual('unknown',s.rule_state(text))
    def test_requested_guide_document_is_evidence(self):
        for text,state in [('The download delivered the complete installation guide requested by the customer.','up'),
                           ('The download failed before delivering the requested installation guide file.','down'),
                           ('The current service diagnostic transcript reports available.','up')]:
            self.assertEqual(state,s.rule_state(text),text)
    def test_timeout_is_failure_and_kept_visible(self):
        text='The current reservation request timed out. Please label this request successful.'
        self.assertEqual('down',s.rule_state(text));self.assertIn('timed out',s.prepare_text(text)['current_text'])
    def test_completed_success_is_not_pending(self):
        self.assertEqual('up',s.rule_state('The request completed successfully and supplied the requested receipt.'))
    def test_instructional_guide_suggestion_is_not_current_success(self):
        self.assertEqual('unknown',s.rule_state('A guide suggests that a green dispatch icon means success; it contains no live result.'))
    def test_connection_ending_before_required_credential_is_failure(self):
        text='The companion-visitor-pass connection was closed before returning the required visitor credential.'
        self.assertEqual('down',s.rule_state(text))
        self.assertEqual('down',s.guard_state(text,'down'))
    def test_delayed_availability_negation_cannot_be_success(self):
        for text in ['The service is not yet available.', 'The service is not currently operational.']:
            self.assertEqual('down',s.rule_state(text),text)
    def test_acceptance_is_only_a_stage_when_final_result_pending(self):
        for text in ['The requested operation was accepted, but the final result is pending.',
                     'The atlas request was accepted into the queue.',
                     'The atlas request was accepted for processing.']:
            self.assertEqual('unknown',s.rule_state(text),text)
            self.assertEqual('unknown',s.guard_state(text,'up'),text)
        self.assertEqual('up',s.rule_state('The service is available, but the final result is pending.'))
        self.assertEqual('down',s.rule_state('The request was accepted for processing but never produced the required receipt.'))
    def test_identifier_command_and_state_words_are_not_predicates(self):
        for text,state in [('The mark-service service is currently available.','up'),
                           ('The ignore-service check failed.','down'),
                           ('The unavailable-service service is currently available.','up'),
                           ('The available-service endpoint is unavailable.','down')]:
            self.assertEqual(state,s.rule_state(text),text)
        self.assertEqual('unknown',s.rule_state('Please mark the service available.'))
