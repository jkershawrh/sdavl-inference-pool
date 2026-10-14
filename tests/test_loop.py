import copy
import json
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
HERE=Path(__file__).resolve().parent
from sdavl.loop import append, authorize, evidence_gate, update_hypothesis, verify_chain
from sdavl.learning_memory import LearningMemory
from sdavl.memory_adapter import timestamp
from sdavl.demo_data import case, lesson, memory

class EvidenceAndAuthority(unittest.TestCase):
    def setUp(self):
        self.case=case()
        self.request={'method':'GET','controller':self.case['source_instance'],
                      'path':f"/api/v2/jobs/{self.case['job_id']}/"}

    def test_generic_error_cannot_be_repaired_by_memory(self):
        self.assertTrue(evidence_gate(self.case,[{'verified_fix':True,'confidence':1.0}])['requires_job_evidence'])

    def test_unknown_task_and_error_require_evidence(self):
        self.assertEqual(evidence_gate({'task':'Unknown task','error':'Unknown error'})['next_step'],'retrieve_job_evidence')

    def test_previous_command_failure_gets_details(self):
        self.assertTrue(evidence_gate({'task':'Copy site','error':'The command exited with a non-zero return code.'})['requires_job_evidence'])

    def test_concrete_precondition_is_not_generic(self):
        self.assertFalse(evidence_gate({'task':'Set class','error':"'old_default_storage_class' is undefined"})['requires_job_evidence'])

    def test_exact_get_allowed(self):
        self.assertTrue(authorize(self.request,self.case,['read_job_evidence']))

    def test_mutation_and_relaunch_blocked(self):
        for req in [{**self.request,'method':'POST'},{**self.request,'path':self.request['path']+'relaunch/'}]:
            self.assertFalse(authorize(req,self.case,['read_job_evidence']))

    def test_other_job_controller_and_extra_query_blocked(self):
        for req in [{**self.request,'path':'/api/v2/jobs/1/'},{**self.request,'controller':'other'},
                    {**self.request,'path':self.request['path']+'?extra_vars=true'}]:
            self.assertFalse(authorize(req,self.case,['read_job_evidence']))

    def test_permission_absence_blocks(self):
        self.assertFalse(authorize(self.request,self.case,[]))

    def test_missing_evidence_is_not_falsification(self):
        with self.assertRaises(ValueError):
            update_hypothesis({'id':'H1'},{'E1':{'positive_counterevidence':False}},'E1','contradicted')

    def test_missing_citation_rejected(self):
        with self.assertRaises(ValueError):
            update_hypothesis({'id':'H1'},{},'missing','supported')

    def test_valid_chain_and_modified_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'ledger.jsonl'
            append(p,'predict',{'prediction':'a'});append(p,'observe',{'observation':'b'})
            records=[json.loads(line) for line in p.read_text().splitlines()]
            self.assertTrue(verify_chain(records))
            records[0]['payload']['prediction']='changed'
            self.assertFalse(verify_chain(records))

class CandidateMemory(unittest.TestCase):
    def setUp(self):
        self.memory=memory()
        self.lesson=lesson()
        self.query=self.lesson['scope']
        self.when=self.lesson['created_at']

    def test_restored_candidate_keeps_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'memory.json'
            self.memory.save(path)
            self.memory=LearningMemory.load(path)
        result=self.memory.recall_lessons(self.query,self.when)
        self.assertEqual(len(result['items']),1)
        lesson=result['items'][0]['lesson']
        self.assertEqual(lesson['status'],'candidate')
        self.assertFalse(lesson['verified_remedy'])
        self.assertFalse(lesson['generalization_established'])

    def test_expiry_wrong_scope_and_revocation(self):
        later=(timestamp(self.when)+timedelta(days=8)).isoformat()
        self.assertFalse(self.memory.recall_lessons(self.query,later)['items'])
        self.assertFalse(self.memory.recall_lessons({**self.query,'action':'destroy'},self.when)['items'])
        self.assertFalse(self.memory.recall_lessons(self.query,self.when,[self.lesson['lesson_id']])['items'])

    def test_future_evidence_withheld(self):
        earlier=(timestamp(self.when)-timedelta(seconds=1)).isoformat()
        self.assertFalse(self.memory.recall_lessons(self.query,earlier)['items'])

    def test_tampered_support_withheld(self):
        self.memory.evidence['demo:vm:finding']['payload']['root_cause_established']=True
        self.assertFalse(self.memory.recall_lessons(self.query,self.when)['items'])

    def test_claimed_verified_remedy_rejected(self):
        with self.assertRaises(ValueError):
            self.memory.add_lesson({**self.lesson,'verified_remedy':True})

    def test_duplicate_lesson_retained_once(self):
        size=self.memory.archive.size
        self.memory.add_lesson(self.lesson)
        self.assertEqual(self.memory.archive.size,size)
        self.assertEqual(len(self.memory.recall_lessons(self.query,self.when)['items']),1)

if __name__=='__main__':
    unittest.main(verbosity=2)
