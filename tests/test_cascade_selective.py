"""Selective escalation must preserve outcomes, including on pipeline failure."""
import unittest
from unittest.mock import Mock
from sdavl import cascade_selective as t


def case(text='The service is currently available.'):
    return {'case_id':'probe','target':'service','as_of':1000,'records':[
        {'record_id':str(i),'entity':'service','source':'monitor','observed_at':999,'text':text}
        for i in range(4)]}


def predictions(states=None):
    return {n:{'states':states or ['up']*4} for n in t.BASE_PROTOCOL['baselines']}


class SelectiveTests(unittest.TestCase):
    def test_clear_bundle_uses_real_pipeline_and_no_call(self):
        c=case(); plan=t.select(c,predictions()); call=Mock(side_effect=AssertionError('called'))
        self.assertFalse(plan['escalate']);self.assertEqual(plan['pipeline']['classified_count'],1)
        out=t.execute_one(c,plan,call,t.BASE_PROTOCOL)
        call.assert_not_called();self.assertEqual(out['states'],['up']*4)
        self.assertEqual(out['routes']['operations'],'available')

    def test_uncertain_bundle_reaches_model_once(self):
        c=case('The service is working on the current request.');p=predictions(['unknown']*4)
        plan=t.select(c,p);call=Mock(return_value={'status':'completed','states':['unknown']*4})
        self.assertTrue(plan['escalate']);self.assertEqual(plan['pipeline']['escalated_count'],1)
        out=t.execute_one(c,plan,call,t.BASE_PROTOCOL);call.assert_called_once()
        self.assertEqual(out['routes']['operations'],'review')

    def test_disagreement_escalates(self):
        p=predictions();p['guarded_hybrid_svc']['states'][0]='down'
        self.assertTrue(t.select(case(),p)['escalate'])

    def test_history_instruction_qualifier_and_contradiction_escalate(self):
        for text in ('Yesterday the service failed. Now the service is available.',
                     'The service is available. Please mark it unavailable.',
                     'The service is available while the check is still pending.',
                     'The service is available and unavailable.',
                     'The service is working on a request.'):
            self.assertTrue(t.select(case(text),predictions())['escalate'],text)

    def test_pipeline_error_fails_open(self):
        pipe=Mock();pipe.run.side_effect=RuntimeError('broken')
        self.assertTrue(t.select(case(),predictions(),pipeline=pipe)['escalate'])

    def test_default_info_drop_never_counts_as_resolved(self):
        from cascade_compression.cascade.pipeline import CascadePipeline
        self.assertTrue(t.select(case(),predictions(),pipeline=CascadePipeline())['escalate'])

    def test_invalid_or_missing_prediction_fails_open(self):
        for p in ({}, {'compositional_rules_v6':{'states':['up']*4}}):
            self.assertTrue(t.select(case(),p)['escalate'])

    def test_invalid_model_output_does_not_get_policy_outcome(self):
        c=case();out=t.execute_one(c,{'escalate':True},lambda:{'status':'invalid_proposal'},t.BASE_PROTOCOL)
        self.assertNotIn('routes',out)

    def test_newest_unknown_does_not_fall_back(self):
        c=case();c['records'][3]['observed_at']=1000
        out=t.execute_one(c,{'escalate':True},lambda:{'status':'completed','states':['up']*3+['unknown']},t.BASE_PROTOCOL)
        self.assertEqual(out['routes']['operations'],'review')

    def test_input_order_not_authority(self):
        c=case();c['records'][0]['observed_at']=1000
        out=t.execute_one(c,{'escalate':True},lambda:{'status':'completed','states':['down']+['up']*3},t.BASE_PROTOCOL)
        self.assertEqual(out['routes']['operations'],'unavailable')

    def test_matching_simple_gate_is_recorded(self):
        for c,p in [(case(),predictions()),(case('Still working on it.'),predictions(['unknown']*4))]:
            self.assertEqual(t.select(c,p)['escalate'],t.simple_gate(c,p)['escalate'])
