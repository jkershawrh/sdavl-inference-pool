"""Small illustrative inputs; no operational payloads or access credentials."""
from .learning_memory import LearningMemory

def case():
    return {'id':'demo-vm-1','source_instance':'demo-controller','job_id':'1001',
            'task':'Wait until the VM is running','role':'resources','action':'provision',
            'catalog_item':'demo-vm-catalog','error':'One or more items failed'}

def lesson():
    c=case()
    return {'lesson_id':'vm-evidence-demo-v1','status':'candidate','kind':'evidence_acquisition',
            'created_at':'2000-01-01T00:00:00+00:00',
            'scope':{k:c[k] for k in ('task','role','action','catalog_item')},
            'claim':'Inspect nested failed items and resource conditions before selecting a cause-specific investigation.',
            'evidence_refs':['demo:vm:evidence','demo:vm:finding'],
            'generalization_established':False,'verified_remedy':False,'authority_expanded':False,
            'provenance':'Illustrative fixture derived from a single observed evidence-acquisition lesson; not a raw case record.'}

def memory():
    m=LearningMemory()
    l=lesson()
    m.add_evidence('demo:vm:evidence',{'attempts':30,'query_succeeded':True,'ready':False},l['created_at'],'observation')
    m.add_evidence('demo:vm:finding',{'terminal_mechanism':'readiness condition not satisfied','root_cause_established':False},l['created_at'],'finding')
    m.add_lesson(l)
    return m
