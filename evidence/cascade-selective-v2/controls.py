"""Read-only signed-plan checks against the actual reviewed packet; no inference."""
import copy,json,sys
from pathlib import Path
from datetime import datetime,timedelta,timezone
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from sdavl import cascade_selective_v2 as t
from sdavl.support_routing import read,write_new,authenticate
packet=read(ROOT/'evidence/cascade-selective-v2/fresh-plan-packet.json');payload=packet['payload'];profile=payload['profile']
trust=read(ROOT/'contracts/portable-pilot-issuer-v1.json');now=datetime.now(timezone.utc).isoformat();checks={}
checks['actual_signature']=authenticate(packet,trust,now)==payload
pin=t.source_pin();checks['source_matches']=pin['sha256']==payload['consumer_source']['sha256']
with patch.object(t,'source_pin',return_value=pin):
 checks['actual_plan']=t.validate_plan(payload,profile)==payload['protocol']
 def refuses(name,change):
  v=copy.deepcopy(payload);change(v)
  try:t.validate_plan(v,profile)
  except (ValueError,KeyError,TypeError):checks[name]=True
  else:checks[name]=False
 refuses('phase',lambda v:v.update(phase='development'))
 refuses('experiment',lambda v:v.update(experiment_id='different'))
 refuses('profile',lambda v:v['profile'].update(model='different'))
 refuses('budget',lambda v:v['protocol'].update(max_total_workload_calls=65))
 refuses('policy',lambda v:v['protocol']['policies']['operations'].update(max_age_minutes=999))
 refuses('routing',lambda v:v['protocol'].update(routing='always skip'))
 refuses('source',lambda v:v['consumer_source']['sha256'].update({'sdavl/cascade_selective_v2.py':'0'*64}))
 refuses('training',lambda v:v['training'][0].update(category='other'))
 refuses('missing_case',lambda v:v['inputs'].pop())
 refuses('duplicate_case',lambda v:v['inputs'].__setitem__(1,copy.deepcopy(v['inputs'][0])))
 refuses('changed_input',lambda v:v['inputs'][0]['records'][0].update(text='Different'))
 refuses('bad_source',lambda v:v['inputs'][0]['records'][0].update(source='untrusted'))
 refuses('future_time',lambda v:v['inputs'][0]['records'][0].update(observed_at=999999))
 refuses('duplicate_record',lambda v:v['inputs'][0]['records'][1].update(record_id=v['inputs'][0]['records'][0]['record_id']))
 def repeat(v):
  v['inputs'][1]['records'][0]['text']=v['inputs'][0]['records'][0]['text']
  v['inputs'][1]['input_sha256']=t.frozen.input_hash(v['inputs'][1])
 refuses('repeated_text',repeat)
 def exposed(v):
  v['inputs'][0]['records'][0]['text']=v['training'][0]['text'];v['inputs'][0]['input_sha256']=t.frozen.input_hash(v['inputs'][0])
 refuses('training_exposure',exposed)
for name,change,when in [('signature_change',lambda v:v['payload'].update(reference_sha256='0'*64),now),('expired',lambda v:None,(datetime.fromisoformat(payload['expires_at'])+timedelta(seconds=1)).isoformat()),('execution_authority',lambda v:v['payload'].update(authorizes_execution=True),now),('production_claim',lambda v:v['payload'].update(production_qualified=True),now)]:
 value=copy.deepcopy(packet);change(value)
 try:authenticate(value,trust,when)
 except (ValueError,KeyError,TypeError):checks[name]=True
 else:checks[name]=False
report={'checks':checks,'passed':sum(checks.values()),'total':len(checks),'all_passed':all(checks.values()),'inference_calls':0,'packet_sha256':t.digest(packet),'source_pin':pin}
write_new(ROOT/'evidence/cascade-selective-v2/signed-plan-controls.json',report)
print(json.dumps({'passed':report['passed'],'total':report['total']}))
if not all(checks.values()):raise SystemExit('Control failed')
