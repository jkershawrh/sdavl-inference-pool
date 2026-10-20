"""Optional bounded Cascade experiment. Interpretation has no execution authority."""
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import subprocess
import time
from uuid import NAMESPACE_URL, uuid5

from . import cascade_evidence_v2 as frozen
from .support_routing import authenticate, digest, file_sha, read, write_new
from cascade_compression.cascade.pipeline import CascadePipeline
from cascade_compression.cascade.protocol import CascadeDecision, Outcome, Signal

ROOT = Path(__file__).resolve().parents[1]
BASE_PROTOCOL = read(ROOT / 'contracts/cascade-selective-v2.json')
SOURCE = sorted(set(frozen.SOURCE + [
    'sdavl/__init__.py', 'sdavl/cascade_selective_v2.py', 'contracts/cascade-selective-v2.json',
    'vendor/cascade_compression/__init__.py', 'vendor/cascade_compression/cascade/__init__.py',
    'vendor/cascade_compression/cascade/pipeline.py', 'vendor/cascade_compression/cascade/protocol.py',
    'vendor/provenance.json', 'vendor/CASCADE_LICENSE'] +
    [str(p.relative_to(ROOT)) for p in (ROOT/'vendor/cascade_compression').rglob('*.py')]))


def source_pin():
    hashes = {}
    for name in SOURCE:
        if (ROOT/name).read_bytes() != subprocess.check_output(['git','show','HEAD:'+name],cwd=ROOT):
            raise ValueError('Uncommitted source: '+name)
        hashes[name] = file_sha(ROOT/name)
    return {'revision':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'sha256':hashes}


def terminal_evidence(record):
    """Separate narrow grammar on original evidence; no shared semantic filter."""
    import re
    entity=re.escape(record['entity'])
    subject=rf"(?:the )?(?:(?:current|latest) )?{entity} "
    assertion=re.fullmatch(subject+r"(?:service|endpoint) is (?:currently )?(available|unavailable|healthy|unhealthy|operational|offline|up|down)\.?",record['text'].strip(),re.I)
    if assertion:
        return {'state':'up' if assertion.group(1).casefold() in {'available','healthy','operational','up'} else 'down','kind':'explicit_availability','text':record['text']}
    terminal=re.fullmatch(subject+r"(?:request|check|query|probe|operation) (succeeded|failed|timed out|completed successfully|was rejected|was refused|was denied)\.?",record['text'].strip(),re.I)
    if terminal:
        return {'state':'up' if terminal.group(1).casefold() in {'succeeded','completed successfully'} else 'down','kind':'terminal_outcome','text':record['text']}
    return None


def simple_gate(case, predictions):
    proofs=[terminal_evidence(r) for r in case['records']]
    values=[p['state'] if p else 'unknown' for p in proofs]
    agreed=(set(predictions)==set(BASE_PROTOCOL['baselines']) and
            all(p.get('states')==values for p in predictions.values()))
    skip=len(proofs)==4 and all(proofs) and agreed
    return {'escalate':not skip,'states':values,'terminal_evidence':proofs,
            'reason':'terminal_evidence_and_agreement' if skip else 'no_terminal_proof_or_disagreement'}


class FrozenGateAgent:
    name = 'terminal-evidence-gate-v2'
    stage = 2

    def process(self, signals):
        return [CascadeDecision(signal_id=s.signal_id,agent_name=self.name,
                outcome=Outcome.ESCALATE if s.content['gate']['escalate'] else Outcome.CLASSIFY,
                evidence=s.content['gate']['reason'],metadata={'states':s.content['gate'].get('states')})
                for s in signals]


def select(case, predictions, pipeline=None):
    gate = simple_gate(case,predictions)
    signal = Signal(signal_id=uuid5(NAMESPACE_URL,'cascade-selective-v2/'+case['case_id']),
                    signal_type='advisory-interpretation',severity='info',content={'gate':gate})
    try:
        result = (pipeline or CascadePipeline([FrozenGateAgent()])).run([signal])
        audit = {name:getattr(result,name) for name in
                 ('total_signals','classified_count','escalated_count','dropped_count','suppressed_count','deduped_count')}
        audit['remaining'] = [str(s.signal_id) for s in result.remaining]
        audit['decisions'] = [{'signal_id':str(d.signal_id),'agent':d.agent_name,'outcome':d.outcome.value,
                               'states':d.metadata.get('states')} for d in result.decisions]
        valid = (not gate['escalate'] and not result.remaining and result.total_signals == 1
                 and result.classified_count == 1 and result.escalated_count == 0
                 and result.dropped_count == result.suppressed_count == result.deduped_count == 0
                 and len(result.decisions) == 1 and result.decisions[0].signal_id == signal.signal_id
                 and result.decisions[0].agent_name == FrozenGateAgent.name
                 and result.decisions[0].outcome == Outcome.CLASSIFY
                 and result.decisions[0].metadata.get('states') == gate['states'])
        return dict(gate,escalate=not valid,pipeline=audit,
                    reason=gate['reason'] if valid or gate['escalate'] else 'pipeline_fail_open')
    except Exception:
        return dict(gate,escalate=True,reason='pipeline_error',pipeline={'error':True})


def execute_one(case, selection, invoke, protocol):
    result = invoke() if selection['escalate'] else {'status':'completed','states':selection['states'],'origin':'deterministic'}
    result = dict(result)
    if result['status'] == 'completed':
        result['routes'] = frozen.routes(case,result['states'],protocol)
    return result


def validate_plan(payload, profile):
    protocol = read(ROOT/'contracts/cascade-selective-v2.json')
    if (payload['phase'] != 'fresh' or payload['experiment_id'] != protocol['experiment_id']
            or payload['protocol'] != protocol or payload['profile'] != profile
            or payload['consumer_source']['sha256'] != source_pin()['sha256']
            or payload['training'] != read(ROOT/'data/cascade-selective-v2/development.json')):
        raise ValueError('Plan binding mismatch')
    cases = payload['inputs']
    if len(cases) != protocol['planned_cases'] or len({c['case_id'] for c in cases}) != len(cases):
        raise ValueError('Incomplete denominator')
    seen = {' '.join(r['text'].casefold().split()) for r in payload['training']}
    for case in cases:
        frozen.validate_case(case)
        for r in case['records']:
            text = ' '.join(r['text'].casefold().split())
            if text in seen:
                raise ValueError('Duplicate or exposed input')
            seen.add(text)
    return protocol


def run(packet, profile, output):
    trust = read(ROOT/'contracts/portable-pilot-issuer-v1.json')
    now = datetime.now(timezone.utc).isoformat()
    payload = authenticate(packet,trust,now)
    protocol = validate_plan(payload,profile)
    pin = source_pin()
    engine = frozen.Baselines(payload['training'],BASE_PROTOCOL)
    if digest(engine.cv_report) != payload['training_cv_sha256']:
        raise ValueError('Baseline selection drift')
    output = Path(output);output.mkdir(parents=True,exist_ok=False)
    claims = ROOT/'runs/cascade-selective-v2-claims';claims.mkdir(parents=True,exist_ok=True)
    claim = {'experiment_id':protocol['experiment_id'],'packet_sha256':digest(packet),'started_at':now,
             'max_total_workload_calls':64,'retries':0,'source_pin':pin}
    write_new(claims/'fresh.json',claim)
    write_new(output/'claim.json',claim);write_new(output/'packet.json',packet)
    write_new(output/'training-cv.json',engine.cv_report)
    rows=[];stop=None;total_calls=0;experiment_start=time.monotonic_ns()
    for index,case in enumerate(payload['inputs']):
        case_start=time.monotonic_ns()
        baseline_start=time.monotonic_ns()
        predictions,examples,retrieval_ns=engine.predict(case,BASE_PROTOCOL)
        baseline_ns=time.monotonic_ns()-baseline_start-retrieval_ns
        gate_start=time.monotonic_ns();selection=select(case,predictions)
        gate_ns=time.monotonic_ns()-gate_start
        body_start=time.monotonic_ns();body=frozen.request_body(profile,BASE_PROTOCOL,case,examples)
        body_ns=time.monotonic_ns()-body_start
        row={'case_id':case['case_id'],'input_sha256':case['input_sha256'],
             'baselines':predictions,'retrieved_training_examples':examples,'selection':selection,
             'simple_gate':simple_gate(case,predictions),'baseline_ns':baseline_ns,
             'retrieval_ns':retrieval_ns,'gate_ns':gate_ns,'body_ns':body_ns,'arms':{}}
        order=['cascade','always_llm'] if index%2==0 else ['always_llm','cascade']
        row['arm_order']=order
        for arm in order:
            start=time.monotonic_ns()
            if any(file_sha(ROOT/n)!=h for n,h in pin['sha256'].items()):
                raise ValueError('Source drift; claim consumed')
            authenticate(packet,trust,datetime.now(timezone.utc).isoformat())
            chosen=selection if arm=='cascade' else {'escalate':True}
            calls=int(chosen['escalate'] and stop is None)
            if total_calls+calls>protocol['max_total_workload_calls']:
                raise ValueError('Budget exhausted')
            write_new(output/(case['case_id']+'-'+arm+'-request.json'),{
                'request_body':body if calls else None,'request_sha256':digest(body) if calls else None,
                'attempt':calls,'started_at':datetime.now(timezone.utc).isoformat(),
                'reason':'model' if calls else 'stopped' if chosen['escalate'] else 'fast_path'})
            total_calls+=calls
            try:
                def invoke():
                    if not calls:
                        return {'status':'unrun','reason':stop}
                    return frozen.process_model(frozen.complete(profile,body),case)
                result=execute_one(case,chosen,invoke,BASE_PROTOCOL)
            except frozen.MechanicalFailure as error:
                stop=str(error);result={'status':'mechanical_error','reason':stop}
            elapsed=time.monotonic_ns()-start
            # Eager retrieval and body construction also run on fast paths.
            # Charge that work; do not report hypothetical lazy-path latency.
            elapsed+=(baseline_ns+gate_ns if arm=='cascade' else 0)+retrieval_ns+body_ns
            row['arms'][arm]={'result':result,'calls':calls,'latency_ns':elapsed,
                              'skipped_by_gate':not chosen['escalate']}
        row['case_wall_ns']=time.monotonic_ns()-case_start
        write_new(output/(case['case_id']+'.json'),row);rows.append(row)
        print(__import__('json').dumps({'case_id':case['case_id'],'escalated':selection['escalate'],
              'statuses':{k:v['result']['status'] for k,v in row['arms'].items()}}),flush=True)
    summary={'packet_sha256':digest(packet),'source_pin':pin,
             'source_unchanged':all(file_sha(ROOT/n)==h for n,h in pin['sha256'].items()),
             'model_calls':total_calls,'stop_reason':stop,'retries':0,'training_cv_ms':engine.cv_ms,
             'baseline_fit_ms':engine.fit_ms,'observed_cases':len(rows),
             'experiment_wall_ns':time.monotonic_ns()-experiment_start,
             'artifact_sha256':{p.name:file_sha(p) for p in output.iterdir() if p.is_file()},
             'production_qualified':False,'authorizes_execution':False,'workload_actions':0}
    write_new(output/'summary.json',summary)
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('packet','connection','output'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--enable-inference',action='store_true');a=p.parse_args()
    if not a.enable_inference:p.error('Explicit inference enablement required')
    connection=read(a.connection)
    profile={k:connection[k] for k in ('id','api_base','model','system_fingerprint')}
    profile.update(max_tokens=128,timeout_seconds=30)
    os.environ['WORKFLOW_API_BASE']=profile['api_base']
    os.environ['WORKFLOW_KEY_FILE']=connection['api_key_file']
    frozen.portable_transport.credentials(profile)
    run(read(a.packet),profile,a.output)
