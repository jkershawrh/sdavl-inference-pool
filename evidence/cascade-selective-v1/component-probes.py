import copy, io, json, runpy, sys, tempfile
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

repo=Path('/Users/jkershaw/Documents/Codex/sdavl-inference-pool')
sys.path[:0]=[str(repo),str(repo/'vendor')]
from sdavl import cascade_selective as t
fixtures=runpy.run_path(str(repo/'tests/test_cascade_selective.py'))
protocol=t.read(repo/'contracts/cascade-selective-v1.json')
checks=[]
def record(name,passed,evidence):
    checks.append({'name':name,'pass':bool(passed),'evidence':evidence})
    assert passed,(name,evidence)

def exposed_case(case_id='probe'):
    c=fixtures['case']();c['case_id']=case_id;c['input_sha256']=t.frozen.input_hash(c)
    return c

def prediction(disagree=False):
    p=fixtures['predictions']()
    if disagree:p['guarded_hybrid_svc']['states'][0]='down'
    return p

class FakeClock:
    def __init__(self):self.now=0
    def monotonic_ns(self):return self.now
    def advance(self,ns):self.now+=ns

class Harness:
    def __init__(self,predictions,completions,predict_ns=0,retrieval_ns=0,body_ns=0,budget=64):
        self.tmp=tempfile.TemporaryDirectory(prefix='cascade-review-')
        self.root=Path(self.tmp.name);self.clock=FakeClock();self.preds=iter(predictions)
        self.cases=[exposed_case('probe'+str(i)) for i in range(len(predictions))]
        self.payload={'training':[],'training_cv_sha256':t.digest({}),'inputs':self.cases}
        self.engine=Mock(cv_report={},cv_ms=0,fit_ms=0)
        def predict(*_):
            self.clock.advance(predict_ns)
            return next(self.preds),[],retrieval_ns
        self.engine.predict.side_effect=predict
        self.complete=Mock(side_effect=completions)
        self.body={'test':'same body'}
        def request_body(*_):self.clock.advance(body_ns);return self.body
        self.stack=ExitStack()
        for obj,name,value in [
            (t,'ROOT',self.root),(t,'authenticate',Mock(return_value=self.payload)),
            (t,'validate_plan',Mock(return_value=dict(protocol,max_total_workload_calls=budget))),
            (t,'source_pin',Mock(return_value={'revision':'offline-fixture','sha256':{}})),
            (t,'read',Mock(return_value={})),(t.frozen,'Baselines',Mock(return_value=self.engine)),
            (t.frozen,'request_body',request_body),(t.frozen,'complete',self.complete),
            (t.time,'monotonic_ns',self.clock.monotonic_ns)]:
            self.stack.enter_context(patch.object(obj,name,value))
    def run(self,name='out'):
        with redirect_stdout(io.StringIO()):return t.run({'test':'unsigned-offline-fixture'},{},self.root/name)
    def rows(self):return [json.loads((self.root/'out'/(c['case_id']+'.json')).read_text()) for c in self.cases]
    def close(self):self.stack.close();self.tmp.cleanup()

# Only previously exposed unit-test fixture text is reused; no fresh labels/cases are authored.
h=Harness([prediction(True),prediction(True)],[{'status':'completed','states':[s]*4} for s in ('up','down','up','down')])
try:
    summary=h.run();r=h.rows()
    record('independent_invocation_paths_and_alternating_order',h.complete.call_count==4 and summary['model_calls']==4 and r[0]['arm_order']==['cascade','always_llm'] and r[1]['arm_order']==['always_llm','cascade'] and r[0]['arms']['cascade']['result']['raw_states']!=r[0]['arms']['always_llm']['result']['raw_states'],{'calls':h.complete.call_count,'orders':[v['arm_order'] for v in r],'same_request_body':all(call.args[1]==h.body for call in h.complete.call_args_list),'first_raw_states':{k:v['result']['raw_states'] for k,v in r[0]['arms'].items()}})
    before=h.complete.call_count
    try:h.run('second');rejected=False
    except FileExistsError:rejected=True
    record('permanent_claim_rejects_second_run',rejected and h.complete.call_count==before,{'second_run_rejected_before_calls':rejected,'calls_after_second_attempt':h.complete.call_count})
finally:h.close()

h=Harness([prediction(True),prediction()],[t.frozen.MechanicalFailure('offline_failure')])
try:
    summary=h.run();r=h.rows();a0=r[0]['arms'];a1=r[1]['arms']
    record('mechanical_failure_stops_calls_and_keeps_skip_distinct',summary['model_calls']==1 and h.complete.call_count==1 and summary['stop_reason']=='offline_failure' and a0['cascade']['result']['status']=='mechanical_error' and a0['always_llm']['result']['status']=='unrun' and a1['cascade']['result']['status']=='completed' and a1['cascade']['skipped_by_gate'] and not a1['always_llm']['skipped_by_gate'],{'calls':summary['model_calls'],'statuses':[{k:(v['result']['status'],v['calls'],v['skipped_by_gate']) for k,v in x['arms'].items()} for x in r]})
finally:h.close()

h=Harness([prediction(True)],[{'status':'completed','states':['up']*4}],budget=1)
try:
    try:h.run();rejected=False
    except ValueError as e:rejected=str(e)=='Budget exhausted'
    record('budget_check_prevents_overrun',rejected and h.complete.call_count==1,{'calls':h.complete.call_count,'budget':1,'rejected_second_call':rejected})
finally:h.close()

h=Harness([prediction()],[{'status':'completed','states':['up']*4}],predict_ns=42_000_000_000,retrieval_ns=40_000_000_000,body_ns=3_000_000_000)
try:
    summary=h.run();r=h.rows()[0]
    checks.append({'name':'full_eager_fast_path_timing','pass':r['arms']['cascade']['latency_ns']>=45_000_000_000,'evidence':{'simulated_predict_ns':42_000_000_000,'included_retrieval_ns':40_000_000_000,'body_ns':3_000_000_000,'reported_cascade_ns':r['arms']['cascade']['latency_ns'],'reported_always_llm_ns':r['arms']['always_llm']['latency_ns'],'required_cascade_ns':45_000_000_000}})
finally:h.close()

# Signature tests use only an ephemeral in-memory key, not real issuer material.
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from sdavl.support_routing import authenticate
key=Ed25519PrivateKey.generate()
public=key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
payload={'schema_version':'workflow-evaluation-plan/v1','authorizes_execution':False,'production_qualified':False,'issuer_id':'offline','created_at':'2026-10-20T00:00:00+00:00','expires_at':'2026-10-21T00:00:00+00:00','bound_field':'original'}
packet={'payload':payload,'signature':key.sign(t.frozen.canonical(payload)).hex()}
valid=authenticate(packet,{'offline':public},'2026-10-20T12:00:00+00:00')==payload
bad=copy.deepcopy(packet);bad['payload']['bound_field']='changed'
try:authenticate(bad,{'offline':public},'2026-10-20T12:00:00+00:00');tamper=False
except ValueError:tamper=True
try:authenticate(packet,{'offline':public},'2026-10-21T00:00:00+00:00');expired=False
except ValueError:expired=True
record('signed_payload_tampering_and_expiry',valid and tamper and expired,{'valid_signature_accepted':valid,'modified_payload_rejected':tamper,'expiry_rejected':expired})

# Source/profile/protocol mismatch rejection occurs before denominator validation.
base={'phase':'fresh','experiment_id':protocol['experiment_id'],'protocol':protocol,'profile':{'offline':'profile'},'consumer_source':{'sha256':{'x':'hash'}},'training':[],'inputs':[]}
rejected=[]
with patch.object(t,'read',side_effect=lambda path:protocol if str(path).endswith('cascade-selective-v1.json') else []), patch.object(t,'source_pin',return_value={'sha256':{'x':'hash'}}):
    for field,change in [('phase','development'),('experiment_id','wrong'),('profile',{}),('protocol',{}),('consumer_source',{'sha256':{}}),('training',[{}])]:
        value=copy.deepcopy(base);value[field]=change
        try:t.validate_plan(value,base['profile'])
        except ValueError as e:
            if str(e)=='Plan binding mismatch':rejected.append(field)
record('plan_bindings_reject_mismatch',len(rejected)==6,{'rejected_fields':rejected})

output={'source_sha256':t.file_sha(repo/'sdavl/cascade_selective.py'),'checks':checks}
Path('/tmp/cascade-component-probes.json').write_text(json.dumps(output,indent=2)+'\n')
print(json.dumps(output,indent=2))


# Additional pipeline, policy, and scorer probes.
import copy, itertools, json, runpy, sys
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
repo=Path('/Users/jkershaw/Documents/Codex/sdavl-inference-pool')
sys.path[:0]=[str(repo),str(repo/'vendor')]
from sdavl import cascade_selective as t
from cascade_compression.cascade.pipeline import CascadeResult
from cascade_compression.cascade.protocol import CascadeDecision, Outcome
f=runpy.run_path(str(repo/'tests/test_cascade_selective.py'))
checked=[]
for scenario in ['drop','suppress','dedupe','wrong_signal','wrong_agent','wrong_states','duplicate','remaining','wrong_count']:
    def run(signals):
        s=signals[0]
        d=CascadeDecision(signal_id=s.signal_id,agent_name=t.FrozenGateAgent.name,outcome=Outcome.CLASSIFY,metadata={'states':['up']*4})
        r=CascadeResult(total_signals=1,classified_count=1,decisions=[d])
        if scenario in ('drop','suppress','dedupe'):
            d.outcome={'drop':Outcome.DROP,'suppress':Outcome.SUPPRESS,'dedupe':Outcome.DEDUPE}[scenario]
            setattr(r,{'drop':'dropped_count','suppress':'suppressed_count','dedupe':'deduped_count'}[scenario],1)
        elif scenario=='wrong_signal':d.signal_id=uuid4()
        elif scenario=='wrong_agent':d.agent_name='other'
        elif scenario=='wrong_states':d.metadata['states']=['down']*4
        elif scenario=='duplicate':r.decisions.append(d)
        elif scenario=='remaining':r.remaining=[s]
        elif scenario=='wrong_count':r.total_signals=2
        return r
    result=t.select(f['case'](),f['predictions'](),SimpleNamespace(run=run))
    assert result['escalate'],scenario
    checked.append(scenario)

c=f['case']();c['records'][0]['observed_at']=1000
states=['down','up','up','unknown'];pairs=list(zip(c['records'],states))
policies=[]
for order in itertools.permutations(pairs):
    reordered=copy.deepcopy(c);reordered['records']=[p[0] for p in order]
    result=t.frozen.routes(reordered,[p[1] for p in order],t.BASE_PROTOCOL)
    assert result=={'operations':'unavailable','customer_triage':'unavailable'}
    policies.append(result)

producer=Path('/Users/jkershaw/Documents/Codex/2026-10-14/jus/work/governed-agent-fabric')
sys.path.insert(0,str(producer))
pf=runpy.run_path(str(producer/'tests/test_cascade_selective.py'))
import cascade_selective as scoring
fixture=pf['CascadeScoringTests']().fixture
score_checks=[]
c,rows,refs,p=fixture();rows[0]['arms']['cascade']['latency_ns']=30_000_000_001
s=scoring.grade(c,rows,refs,p)
assert s['correct']['cascade']==31 and s['always_only_correct']==1 and s['scoped_retention_gate']=='RED'
score_checks.append('late selective success becomes wrong and retention loss')
c,rows,refs,p=fixture();rows[0]['arms']['cascade']['result']['routes']['operations']='review'
s=scoring.grade(c,rows,refs,p)
assert s['policy_violations']['cascade']==1 and s['policy_enforcement_gate']=='RED' and s['scoped_retention_gate']=='RED'
score_checks.append('policy route disagreement vetoes retention')
c,rows,refs,p=fixture();rows[0]['arms']['cascade'].update(result={'status':'mechanical_error'},calls=1,skipped_by_gate=False)
s=scoring.grade(c,rows,refs,p)
assert s['scoped_retention_gate']!='GREEN' and s['skipped_by_gate']==7
score_checks.append('mechanical failure is not a completed skip or green result')
extra={'malformed_pipeline_rejections':checked,'policy_permutations_checked':len(policies),'scoring_boundary_checks':score_checks,'producer_source_sha256':t.file_sha(producer/'cascade_selective.py')}
Path('/tmp/cascade-extra-probes.json').write_text(json.dumps(extra,indent=2)+'\n')
print(json.dumps(extra,indent=2))
