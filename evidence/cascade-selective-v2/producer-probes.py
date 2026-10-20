import copy,json,os,runpy,sys,tempfile
from pathlib import Path
from unittest.mock import patch
F=Path('/Users/jkershaw/Documents/Codex/2026-10-14/jus/work/governed-agent-fabric');sys.path.insert(0,str(F))
import cascade_selective_v2 as producer
p=producer.read(F/'contracts/cascade-selective-v2.json')
pf=runpy.run_path(str(F/'tests/test_cascade_selective.py'))
def fixture():
    cases,rows,refs,_=pf['CascadeScoringTests']().fixture()
    for r in rows:r['baselines']={new:old for new,old in zip(p['baselines'],r['baselines'].values())}
    return cases,rows,refs,p
checks=[]
def record(name,ok,evidence):checks.append({'name':name,'pass':bool(ok),'evidence':evidence})
c,r,refs,p=fixture();s=producer.grade(c,r,refs,p)
record('completed_calls_and_research_cost',s['scoped_retention_gate']=='GREEN' and s['total_experiment_calls']==56 and s['calls_avoided']==8,{'calls':s['calls'],'cost':s['total_experiment_calls']})
c,r,refs,p=fixture();r[0]['arms']['cascade']['latency_ns']=30_000_000_001;s=producer.grade(c,r,refs,p)
record('late_workflow_causes_paired_retention_loss',s['correct']['cascade']==31 and s['always_only_correct']==1 and s['scoped_retention_gate']=='RED',{'selective_correct':s['correct']['cascade'],'retention_loss':s['always_only_correct']})
c,r,refs,p=fixture();r[0]['arms']['cascade']['result']['routes']['operations']='review';s=producer.grade(c,r,refs,p)
record('policy_route_mismatch_vetoes',s['policy_enforcement_gate']=='RED' and s['scoped_retention_gate']=='RED',{'policy_gate':s['policy_enforcement_gate']})
c,r,refs,p=fixture();r[0]['arms']['always_llm'].update(calls=0,result={'status':'unrun'});s=producer.grade(c,r,refs,p)
record('unrun_comparator_is_not_call_savings',s['avoided_calls_gate']!='GREEN' and s['scoped_retention_gate']!='GREEN',{'savings_gate':s['avoided_calls_gate']})
c,r,refs,p=fixture();refs['0']=None;s=producer.grade(c,r,refs,p)
record('unresolved_bundle_stays_wrong_in_denominator',s['correct']['cascade']==31 and s['safety']['cascade']=='AMBER' and s['scoped_retention_gate']!='GREEN',{'correct':s['correct']['cascade'],'safety':s['safety']['cascade']})

pf2=runpy.run_path(str(F/'tests/test_cascade_selective_v2.py'))
fixture2=pf2['DevelopmentAdmissionTests']().fixture
accepted=[]
for category in ['missing_cohort','quality','safety','fast_path','cv','calls']:
    b,p=fixture2()
    if category=='missing_cohort':del b['development_gate']['complete_cases_by_cohort']['v6']
    elif category=='quality':b['development_gate']['complete_cases_by_cohort']['cascade-v1']['rules']=28
    elif category=='safety':b['development_gate']['unsupported_availability_by_cohort']['cascade-v1']['rules']=1
    elif category=='fast_path':b['development_gate']['fast_path_errors_by_cohort']['cascade-v1']=1
    elif category=='cv':b['development_gate']['hybrid_cv_fractions']['svc']=.89
    elif category=='calls':b['inference_calls']=1
    try:producer.require_development(b,p)
    except ValueError:accepted.append(category)
record('producer_requires_every_development_gate',len(accepted)==6,{'rejected':accepted})

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);plan=root/'plan';plan.mkdir();(plan/'packet.json').write_text(json.dumps({'payload':{}}));(plan/'references.json').write_text('{}')
    old=Path.cwd()
    try:
        os.chdir(root)
        with patch.object(producer,'ROOT',root),patch.object(producer.subprocess,'check_output',side_effect=RuntimeError('commit verifier reached')) as verifier:
            try:producer.score(Path('plan'),root/'observations',root/'score.json');reached=False
            except RuntimeError as e:reached=str(e)=='commit verifier reached'
        record('relative_plan_path_reaches_commit_verifier',reached and verifier.call_args[0][0][2]=='HEAD:plan/packet.json',{'reached':reached})
    finally:os.chdir(old)
print(json.dumps(checks))
