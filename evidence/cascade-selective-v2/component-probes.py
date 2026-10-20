"""Independent, network-free review probes. No fresh evaluation cases are read.
Uses exposed unit-test text plus explicitly labeled review-only contrasts.
Never modifies implementation, retained v1 history, claims or repository artifacts.
"""
import copy, hashlib, inspect, io, itertools, json, runpy, subprocess, sys, tempfile
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4
F=Path('/Users/jkershaw/Documents/Codex/2026-10-14/jus/work/governed-agent-fabric')
C=Path('/Users/jkershaw/Documents/Codex/sdavl-inference-pool')
OUT=Path('/tmp/cascade-v2-component-review')
sys.path[:0]=[str(C),str(C/'vendor'),str(F)]
from sdavl import cascade_selective_v2 as t
from sdavl import cascade_interpretation_v2 as sem
from sdavl import conflicting_evidence_v6 as prior
import ast
producer_source=next(ast.literal_eval(n.value) for n in ast.parse((F/"cascade_selective_v2.py").read_text()).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="SOURCE" for t in n.targets))
from cascade_compression.cascade.pipeline import CascadeResult
from cascade_compression.cascade.protocol import CascadeDecision,Outcome
protocol=t.BASE_PROTOCOL
checks=[]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def pins():
    return {name:{'root':str(root),'paths_sha256':{p:sha(root/p) for p in sorted(set(paths))}}
        for name,root,paths in [('producer',F,producer_source+['docs/cascade-selective-protocol-v2.md','tests/test_cascade_selective_v2.py']),('consumer',C,t.SOURCE+['docs/cascade-selective-protocol-v2.md','tests/test_cascade_selective_v2.py'])]}
start_pins=pins()
def record(name,ok,evidence):checks.append({'name':name,'pass':bool(ok),'evidence':evidence})
def exposed_case(case_id='component'):
    c={'case_id':case_id,'target':'atlas','as_of':1000,'records':[
        {'record_id':str(i),'entity':'atlas','source':'monitor','observed_at':999,'text':'The atlas service is currently available.'} for i in range(4)]}
    c['input_sha256']=t.frozen.input_hash(c);return c

def prediction(disagree=False):
    c=exposed_case();p={name:{'states':['up']*4,'routes':t.frozen.routes(c,['up']*4,protocol),'latency_ns':0} for name in protocol['baselines']}
    if disagree:p['guarded_hybrid_svc']['states'][0]='down'
    return p

# Review-only semantic boundary contrasts; these are not fresh evaluation bundles.
contrasts=[
 ('negated_availability','The service is not yet available.','down'),
 ('accepted_pending_result','The requested operation was accepted, but the final result is pending.','unknown'),
 ('accepted_into_queue','The atlas request was accepted into the queue.','unknown'),
 ('command_word_identifier','The mark-service service is currently available.','up'),
 ('command_word_identifier_failure','The ignore-service check failed.','down'),
 ('state_word_identifier','The unavailable-service service is currently available.','up'),
]
for name,text,expected in contrasts:
    prep=sem.prepare_text(text);observed=sem.rule_state(text)
    record(name,observed==expected,{'text':text,'expected':expected,'observed':observed,'preparation':prep,'hybrid_up_proposal':sem.hybrid_state(text,'up')})

with patch.object(sem,'prepare_text',side_effect=AssertionError('shared interpreter touched')), patch.object(t.frozen,'prepare_text',side_effect=AssertionError('shared adapter touched')):
    r=t.simple_gate(exposed_case(),prediction())
record('terminal_gate_independent_of_shared_preparation',not r['escalate'] and all(x['state']=='up' for x in r['terminal_evidence']),r)
rejected=[]
for text in ['The atlas request is working its way through the queue; no output has been verified.',
             'The atlas request is accepted for processing.',
             'The other service is currently available.',
             'The atlas service is available while checking the request.',
             'The atlas service is available. An unresolved report says otherwise.',
             'If the atlas service is currently available, continue.',
             'The atlas service might be available.']:
    c=exposed_case();c['records'][0]['text']=text
    if t.simple_gate(c,prediction())['escalate']:rejected.append(text)
record('shared_agreement_never_substitutes_for_terminal_proof',len(rejected)==7,{'refused_texts':rejected})
record('baseline_disagreement_escalates',t.simple_gate(exposed_case(),prediction(True))['escalate'],{})

rejected=[]
for scenario in ['drop','suppress','dedupe','wrong_signal','wrong_agent','wrong_states','duplicate','remaining','wrong_count','raise']:
    def run(signals):
        if scenario=='raise':raise RuntimeError('offline pipeline fault')
        s=signals[0];d=CascadeDecision(signal_id=s.signal_id,agent_name=t.FrozenGateAgent.name,outcome=Outcome.CLASSIFY,metadata={'states':['up']*4})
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
    if t.select(exposed_case(),prediction(),SimpleNamespace(run=run))['escalate']:rejected.append(scenario)
record('pipeline_faults_never_admit_skip',len(rejected)==10,{'rejected_scenarios':rejected})

class Clock:
    def __init__(self):self.now=0
    def monotonic_ns(self):return self.now
    def advance(self,n):self.now+=n
class Harness:
    def __init__(self,predictions,completions,predict_ns=0,retrieval_ns=0,body_ns=0,budget=64,cv_hash=None):
        self.tmp=tempfile.TemporaryDirectory(prefix='cascade-v2-offline-');self.root=Path(self.tmp.name);self.clock=Clock();self.preds=iter(predictions)
        self.cases=[exposed_case('component'+str(i)) for i in range(len(predictions))]
        self.payload={'training':[],'training_cv_sha256':cv_hash or t.digest({}),'inputs':self.cases}
        self.engine=Mock(cv_report={},cv_ms=0,fit_ms=0)
        def predict(*_):self.clock.advance(predict_ns);return next(self.preds),[],retrieval_ns
        self.engine.predict.side_effect=predict
        self.complete=Mock(side_effect=completions);self.body={'offline_fixture':'shared body, independent calls'}
        def request_body(*_):self.clock.advance(body_ns);return self.body
        self.stack=ExitStack()
        for obj,name,value in [(t,'ROOT',self.root),(t,'authenticate',Mock(return_value=self.payload)),
            (t,'validate_plan',Mock(return_value=dict(protocol,max_total_workload_calls=budget))),
            (t,'source_pin',Mock(return_value={'revision':'offline-only','sha256':{}})),
            (t,'read',Mock(return_value={})),(t.frozen,'Baselines',Mock(return_value=self.engine)),
            (t.frozen,'request_body',request_body),(t.frozen,'complete',self.complete),
            (t.time,'monotonic_ns',self.clock.monotonic_ns),
            (t.frozen.portable_transport,'request',Mock(side_effect=AssertionError('NETWORK FORBIDDEN')))]:
            self.stack.enter_context(patch.object(obj,name,value))
    def run(self,name='out'):
        with redirect_stdout(io.StringIO()):return t.run({'offline_fixture':True},{},self.root/name)
    def rows(self):return [json.loads((self.root/'out'/(c['case_id']+'.json')).read_text()) for c in self.cases]
    def close(self):self.stack.close();self.tmp.cleanup()

h=Harness([prediction(True),prediction(True)],[{'status':'completed','states':[s]*4} for s in ('up','down','up','down')])
try:
    summary=h.run();rows=h.rows()
    independent=rows[0]['arms']['cascade']['result']['raw_states']!=rows[0]['arms']['always_llm']['result']['raw_states']
    orders=[r['arm_order'] for r in rows];same_body=all(c.args[1]==h.body for c in h.complete.call_args_list)
    record('independent_arms_alternating_order_exact_call_cost',h.complete.call_count==4 and summary['model_calls']==4 and independent and same_body and orders==[['cascade','always_llm'],['always_llm','cascade']],{'calls':h.complete.call_count,'orders':orders,'same_body':same_body,'distinct_raw_outputs':independent})
    before=h.complete.call_count
    try:h.run('second');blocked=False
    except FileExistsError:blocked=True
    record('permanent_one_run_claim',blocked and h.complete.call_count==before,{'second_attempt_blocked_before_calls':blocked})
finally:h.close()

h=Harness([prediction(True),prediction()],[t.frozen.MechanicalFailure('offline_fault')])
try:
    summary=h.run();rows=h.rows()
    states=[{k:[v['result']['status'],v['calls'],v['skipped_by_gate']] for k,v in r['arms'].items()} for r in rows]
    record('mechanical_failure_stops_later_calls_retains_denominator',summary['model_calls']==1 and h.complete.call_count==1 and summary['observed_cases']==2 and summary['stop_reason']=='offline_fault' and states[0]['always_llm']==['unrun',0,False] and states[1]['cascade']==['completed',0,True],{'states':states,'actual_calls':summary['model_calls']})
finally:h.close()

h=Harness([prediction(True)],[{'status':'completed','states':['up']*4}],budget=1)
try:
    try:h.run();blocked=False
    except ValueError as e:blocked=str(e)=='Budget exhausted'
    record('budget_prevents_second_call',blocked and h.complete.call_count==1,{'calls':h.complete.call_count,'budget':1})
finally:h.close()

h=Harness([prediction()],[{'status':'completed','states':['up']*4}],predict_ns=42_000_000_000,retrieval_ns=40_000_000_000,body_ns=3_000_000_000)
try:
    summary=h.run();r=h.rows()[0]
    record('eager_work_and_body_charged_on_fast_path',r['arms']['cascade']['latency_ns']>=45_000_000_000 and r['arms']['always_llm']['latency_ns']>=43_000_000_000,{'cascade_ns':r['arms']['cascade']['latency_ns'],'always_llm_ns':r['arms']['always_llm']['latency_ns'],'measured_skip_calls':r['arms']['cascade']['calls'],'total_research_calls':summary['model_calls']})
finally:h.close()

h=Harness([prediction()],[{'status':'completed','states':['up']*4}],cv_hash='not_the_cv_digest')
try:
    try:h.run();blocked=False
    except ValueError as e:blocked=str(e)=='Baseline selection drift'
    record('recomputed_cv_binding_rejected_before_calls',blocked and h.complete.call_count==0,{'blocked':blocked,'calls':h.complete.call_count})
finally:h.close()

# Only ephemeral in-memory signing key; no credentials or issuer private key read.
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from sdavl.support_routing import authenticate,canonical
key=Ed25519PrivateKey.generate();public=key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
payload={'schema_version':'workflow-evaluation-plan/v1','authorizes_execution':False,'production_qualified':False,'issuer_id':'offline','created_at':'2026-10-20T00:00:00+00:00','expires_at':'2026-10-21T00:00:00+00:00','consumer_source':{'sha256':{'p':'hash'}},'training':[], 'protocol':protocol,'development_gate':{'example':0}}
packet={'payload':payload,'signature':key.sign(canonical(payload)).hex()}
valid=authenticate(packet,{'offline':public},'2026-10-20T12:00:00+00:00')==payload
refused=[]
for field in ['consumer_source','training','protocol','development_gate']:
    bad=copy.deepcopy(packet);bad['payload'][field]='tampered'
    try:authenticate(bad,{'offline':public},'2026-10-20T12:00:00+00:00')
    except ValueError:refused.append(field)
try:authenticate(packet,{'offline':public},'2026-10-21T00:00:00+00:00');expired=False
except ValueError:expired=True
record('signature_binds_source_training_protocol_development_and_expiry',valid and len(refused)==4 and expired,{'tamper_rejected':refused,'expired_rejected':expired})
base={'phase':'fresh','experiment_id':protocol['experiment_id'],'protocol':protocol,'profile':{'offline':'profile'},'consumer_source':{'sha256':{'x':'hash'}},'training':[],'inputs':[]}
rejected=[]
with patch.object(t,'read',side_effect=lambda path:protocol if str(path).endswith('cascade-selective-v2.json') else []),patch.object(t,'source_pin',return_value={'sha256':{'x':'hash'}}):
    for field,value in [('phase','development'),('experiment_id','wrong'),('protocol',{}),('profile',{}),('consumer_source',{'sha256':{}}),('training',[{}])]:
        changed=copy.deepcopy(base);changed[field]=value
        try:t.validate_plan(changed,base['profile'])
        except ValueError as e:
            if str(e)=='Plan binding mismatch':rejected.append(field)
record('consumer_plan_admission_binds_source_training_protocol_profile',len(rejected)==6,{'rejected_fields':rejected})

# Policy identity and existing deterministic semantics, independent of source interpreter.
policy_ok=t.frozen.apply_policy is prior.apply_policy and t.frozen.routes is prior.routes
v1_module=C/'sdavl/conflicting_evidence_v6.py'
policy_unchanged=v1_module.read_bytes()==subprocess.check_output(['git','show','HEAD:sdavl/conflicting_evidence_v6.py'],cwd=C)
permutations=[];c=exposed_case();c['records'][0]['observed_at']=1000;pairs=list(zip(c['records'],['down','up','up','unknown']))
for order in itertools.permutations(pairs):
    cc=copy.deepcopy(c);cc['records']=[r for r,s in order]
    permutations.append(t.frozen.routes(cc,[s for r,s in order],protocol)=={'operations':'unavailable','customer_triage':'unavailable'})
c=exposed_case();c['records'][3]['observed_at']=1000
new_unknown=t.frozen.routes(c,['up','up','up','unknown'],protocol)=={'operations':'review','customer_triage':'review'}
record('deterministic_policy_unchanged_order_independent_newest_unknown',policy_ok and policy_unchanged and all(permutations) and new_unknown,{'imports_same_function_object':policy_ok,'v6_policy_file_matches_HEAD':policy_unchanged,'permutations':len(permutations),'newest_unknown_review':new_unknown})

checks.extend(json.loads(subprocess.check_output([str(F/'work/review-venv/bin/python'),str(OUT/'producer-probes.py')],text=True)))

end_pins=pins()
report={'reviewer_identity':'/root/cascade_v2_component_review (independent spawned reviewer)','scope':'Offline component review; no API calls, future fresh cases, implementation edits, v1 edits, ARF edits or public OSS edits. Component contrasts are not evaluation cases.','full_frozen_source_pins':start_pins,'source_unchanged_during_probes':start_pins==end_pins,'checks':checks,'passed':sum(c['pass'] for c in checks),'failed':sum(not c['pass'] for c in checks),'script_sha256':sha(Path(__file__))}
name=sys.argv[1] if len(sys.argv)>1 else 'component-output.json'
(OUT/name).write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'output':str(OUT/name),'passed':report['passed'],'failed':report['failed'],'source_unchanged':report['source_unchanged_during_probes'],'failed_checks':[c['name'] for c in checks if not c['pass']]}))
