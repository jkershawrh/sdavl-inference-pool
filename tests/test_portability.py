import copy
import json
import unittest
from pathlib import Path
from sdavl.portability import decide
from sdavl.workloads import CONTRACTS,REGISTRY,packet

DATA=json.loads((Path(__file__).resolve().parents[1]/'fixtures/workloads.json').read_text())
NOW=DATA['observed_at']
CASES={c['kind']:c['native'] for c in DATA['cases']}

class PortableContracts(unittest.TestCase):
    def decision(self,kind,value=None,permissions=None,registry=None):
        return decide(CONTRACTS[kind],value or packet(kind,CASES[kind],NOW),
                      REGISTRY if registry is None else registry,
                      ['observe'] if permissions is None else permissions,NOW)

    def test_three_adapters_use_one_core_with_distinct_operations(self):
        self.assertEqual(self.decision('vm')['operation'],'read_guest_conditions')
        self.assertEqual(self.decision('batch')['operation'],'read_source_fetch_diagnostics')
        self.assertEqual(self.decision('workflow')['operation'],'read_approval_owner_and_deadline')
        for kind in CASES:
            self.assertFalse(self.decision(kind)['remediation_verified'])

    def test_generic_summaries_require_evidence(self):
        for kind in CASES:
            p=packet(kind,CASES[kind],NOW);p['facts']=[]
            r=self.decision(kind,p)
            self.assertTrue(r['missing_evidence'])
            self.assertEqual(r['operation'],CONTRACTS[kind]['observe']['operation'])

    def test_historical_memory_cannot_satisfy_current_evidence(self):
        p=packet('vm',CASES['vm'],NOW)
        for fact in p['facts']:fact['origin']='historical_memory'
        r=self.decision('vm',p)
        self.assertTrue(r['missing_evidence'])
        self.assertTrue(all(h['status']=='inconclusive' for h in r['hypotheses']))

    def test_false_is_not_missing(self):
        r=self.decision('vm')
        self.assertEqual(r['missing_evidence'],[])
        self.assertEqual(r['hypotheses'][0]['status'],'supported')
        self.assertEqual(r['hypotheses'][1]['status'],'contradicted')

    def test_missing_fact_cannot_falsify(self):
        p=packet('vm',CASES['vm'],NOW);p['facts']=[]
        self.assertTrue(all(h['status']=='inconclusive' for h in self.decision('vm',p)['hypotheses']))

    def test_failed_collection_is_not_an_empty_healthy_result(self):
        native=copy.deepcopy(CASES['vm']);native['result']={'query_failed':True}
        r=self.decision('vm',packet('vm',native,NOW))
        self.assertFalse(r['success_observed'])
        self.assertIn('ready',r['missing_evidence'])

    def test_current_conflicting_facts_force_evidence_collection(self):
        native=copy.deepcopy(CASES['vm']);native['result']['query_failed']=True
        r=self.decision('vm',packet('vm',native,NOW))
        self.assertIn('query_succeeded',r['conflicting_facts'])
        self.assertEqual(r['operation'],'read_failed_item')

    def test_stale_future_and_unresolved_citations_rejected(self):
        for change in [{'observed_at':'1999-01-01T00:00:00Z'},
                       {'observed_at':'2001-01-01T00:00:00Z'},{'evidence_id':'missing'}]:
            p=packet('vm',CASES['vm'],NOW)
            for f in p['facts']:f.update(change)
            self.assertTrue(self.decision('vm',p)['missing_evidence'])

    def test_permissions_and_profile_availability_gate_routing(self):
        self.assertEqual(self.decision('vm',permissions=[])['status'],'blocked')
        self.assertEqual(self.decision('vm',registry=[])['status'],'blocked')

    def test_identity_and_adapter_mismatch_block(self):
        p=packet('vm',CASES['vm'],NOW);p['scope'].pop('resource_id')
        self.assertEqual(self.decision('vm',p)['status'],'blocked')
        p=packet('workflow',CASES['workflow'],NOW)
        self.assertEqual(self.decision('vm',p)['status'],'blocked')

    def test_success_requires_workload_specific_postconditions(self):
        native=copy.deepcopy(CASES['batch']);native['status']={'phase':'Complete'}
        self.assertFalse(self.decision('batch',packet('batch',native,NOW))['success_observed'])
        native['artifact_verified']=True
        result=self.decision('batch',packet('batch',native,NOW))
        self.assertTrue(result['success_observed'])
        self.assertFalse(result['remediation_verified'])

    def test_approval_wait_does_not_become_authority_to_approve(self):
        result=self.decision('workflow')
        self.assertEqual(result['effect'],'read')
        self.assertFalse(result['mutation_allowed'])
        self.assertEqual(result['hypotheses'][0]['status'],'supported')

    def test_conflicting_collection_cannot_claim_success(self):
        native=copy.deepcopy(CASES['vm'])
        native['result']['resources'][0]['status']['conditions'][0]['status']='True'
        native['result']['query_failed']=True
        result=self.decision('vm',packet('vm',native,NOW))
        self.assertFalse(result['success_observed'])
        self.assertEqual(result['operation'],'read_failed_item')

if __name__=='__main__':
    unittest.main()
