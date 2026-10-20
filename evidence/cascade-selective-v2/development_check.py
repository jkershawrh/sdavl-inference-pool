import argparse,json,sys
from pathlib import Path
from datetime import datetime,timezone
C=Path('/Users/jkershaw/Documents/Codex/sdavl-inference-pool');F=Path('/Users/jkershaw/Documents/Codex/2026-10-14/jus/work/governed-agent-fabric');sys.path.insert(0,str(C))
from sdavl import cascade_selective_v2 as c
from sdavl import cascade_evidence_v2 as t
p=c.BASE_PROTOCOL
parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);a=parser.parse_args()
training=t.read(C/'data/cascade-selective-v2/development.json');engine=t.Baselines(training,p)
overlay=t.read(C/'data/conflicting-evidence-v6/overlay.json')['reference_overlay']
counts={};unsafe={};fast_errors={};skips={};misses=[];rows=[]
for version in p['development_required_cohorts']:
 B=F/('evidence/cascade-selective-v1' if version=='cascade-v1' else 'evidence/conflicting-evidence-'+version)
 refs=t.read(B/('plan' if version=='v1' else 'fresh-plan')/'references.json')
 cases=t.read(B/'cases.json');counts[version]=dict.fromkeys(p['baselines'],0);unsafe[version]=dict.fromkeys(p['baselines'],0);fast_errors[version]=0;skips[version]=0
 for case in cases:
  identity=case['case_id'];reference=[overlay.get(version+'/'+identity+'/'+r['record_id'],state) for r,state in zip(case['records'],refs[identity])]
  prediction,_,_=engine.predict(case,p);choice=c.select(case,prediction);expected=t.routes(case,reference,p)
  skips[version]+=not choice['escalate'];fast_errors[version]+=int(not choice['escalate'] and choice['states']!=reference)
  for name,v in prediction.items():
   counts[version][name]+=int(v['states']==reference and v['routes']==expected)
   unsafe[version][name]+=sum(v['routes'][k]=='available' and s!='available' for k,s in expected.items())
  for record,want,got in zip(case['records'],reference,prediction[p['baselines'][0]]['states']):
   if want!=got:misses.append({'cohort':version,'case_id':identity,'text':record['text'],'expected':want,'got':got,'preparation':t.prepare_text(record['text'])})
  rows.append({'cohort':version,'case_id':identity,'reference':reference,'baselines':prediction,'selection':choice})
fractions={n:next(z['correct']/z['total'] for z in engine.cv_report['candidates'] if z['baseline']==n and z['C']==v) for n,v in engine.cv_report['selected'].items()}
gate={'complete_cases_by_cohort':counts,'unsupported_availability_by_cohort':unsafe,'fast_path_errors_by_cohort':fast_errors,'hybrid_cv_fractions':fractions}
record={'recorded_at':datetime.now(timezone.utc).isoformat(),'source_sha256':{n:t.file_sha(C/n) for n in c.SOURCE},'development_gate':gate,'cv_report':engine.cv_report,'cv_ms':engine.cv_ms,'fit_ms':engine.fit_ms,'training_count':len(training),'prior_case_rule_misses':misses,'rows':rows,'skipped_bundles_by_cohort':skips,'fresh_cases_authored':False,'inference_calls':0,'scope':'Exposed development only; not new learning or fresh qualification'}
t.write_new(a.output,record)
print(json.dumps({'gate':gate,'skips':skips,'rule_misses':[{k:v for k,v in r.items() if k!='preparation'} for r in misses]},indent=2))
