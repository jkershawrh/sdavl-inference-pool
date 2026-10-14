"""Offline contract demonstration. No remote requests, model calls or workload actions."""
import copy
import json
from pathlib import Path
from .portability import decide
from .workloads import CONTRACTS, REGISTRY, packet
from .demo_data import lesson, memory

def run():
    fixture=json.loads((Path(__file__).resolve().parents[1]/'fixtures/workloads.json').read_text())
    rows=[]
    for item in fixture['cases']:
        kind,native=item['kind'],item['native']
        summary=copy.deepcopy(native)
        if kind=='vm':summary.pop('result')
        elif kind=='batch':summary['status']={'phase':native['status']['phase']}
        else:
            summary.pop('approval_required');summary.pop('approval_state')
        stages={}
        for label,value in [('summary_only',summary),('with_details',native)]:
            stages[label]=decide(CONTRACTS[kind],packet(kind,value,fixture['observed_at']),REGISTRY,['observe'],fixture['observed_at'])
        rows.append({'kind':kind,'provenance':native['provenance'],**stages})
    m=memory();l=lesson()
    return {'designation':'Offline engineering demonstration; not an accuracy or ROI benchmark.',
            'core':'Same decide function for all three contracts','cases':rows,
            'candidate_memory':m.recall_lessons(l['scope'],l['created_at']),
            'model_calls':0,'workload_actions':0,'generalized_learning_proven':False}

if __name__=='__main__':
    print(json.dumps(run(),indent=2))
