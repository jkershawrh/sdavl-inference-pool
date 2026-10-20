"""Offline replay of frozen baseline, routing and interpretation artifacts; no API calls."""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from sdavl import cascade_selective_v2 as t
from sdavl.support_routing import read,write_new,digest
obs=ROOT/'evidence/cascade-selective-v2/fresh-observations';packet=read(obs/'packet.json');p=packet['payload']
assert t.source_pin()['sha256']==p['consumer_source']['sha256']
engine=t.frozen.Baselines(p['training'],t.BASE_PROTOCOL)
checks={'cv_exact':digest(engine.cv_report)==p['training_cv_sha256']}
raw_correct={a:0 for a in p['protocol']['arms']};records=0
for case in p['inputs']:
 identity=case['case_id'];row=read(obs/(identity+'.json'));pred,examples,ns=engine.predict(case,t.BASE_PROTOCOL)
 for name,value in pred.items():
  checks[identity+':'+name]=all(value[k]==row['baselines'][name][k] for k in ('states','routes'));records+=4
 checks[identity+':examples']=examples==row['retrieved_training_examples']
 checks[identity+':selection']=t.select(case,pred)==row['selection']
 checks[identity+':simple_gate']=t.simple_gate(case,pred)==row['simple_gate']
 body=t.frozen.request_body(p['profile'],t.BASE_PROTOCOL,case,examples)
 for arm,entry in row['arms'].items():
  request=read(obs/(identity+'-'+arm+'-request.json'))
  checks[identity+':request:'+arm]=request['request_body']==(body if entry['calls'] else None)
  result=entry['result']
  if result['status']=='completed':
   if result.get('origin')=='deterministic':
    checks[identity+':state:'+arm]=result['states']==row['selection']['states']
   else:
    states=t.frozen.decode(result['raw_content']);processed=t.frozen.process_model({'status':'completed','states':states},case)
    checks[identity+':state:'+arm]=all(processed[k]==result[k] for k in ('states','raw_states','preparation'))
   checks[identity+':routes:'+arm]=result['routes']==t.frozen.routes(case,result['states'],t.BASE_PROTOCOL)
report={'checks':checks,'all_passed':all(checks.values()),'passed':sum(checks.values()),'total':len(checks),'baseline_record_predictions':records,'inference_calls':0,'packet_sha256':digest(packet)}
write_new(ROOT/'evidence/cascade-selective-v2/offline-replay.json',report)
print(json.dumps({k:v for k,v in report.items() if k!='checks'}))
if not all(checks.values()):raise SystemExit('Replay failure')
