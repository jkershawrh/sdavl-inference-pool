"""Three explicit workload contracts and schema adapters for offline evaluation."""

def read(operation, capability):
    return {'operation':operation,'capability':capability,'permission':'observe','effect':'read'}

CONTRACTS={
 'vm':{'workload_kind':'vm','identity_fields':['environment','resource_id'],'max_age_seconds':300,
   'required_evidence':['query_succeeded','ready'],
   'observe':read('read_failed_item','job_evidence'),
   'success':{'query_succeeded':True,'ready':True},
   'hypotheses':[
     {'id':'not_ready','claim':'The returned VM was not ready at the recorded observation.',
      'supports':{'query_succeeded':True,'ready':False},'falsifies':{'ready':True},
      'next_read':read('read_guest_conditions','vm_state')},
     {'id':'query_failed','claim':'The terminal attempt failed to obtain a usable API response.',
      'supports':{'query_succeeded':False},'falsifies':{'query_succeeded':True}}]},
 'batch':{'workload_kind':'batch','identity_fields':['environment','resource_id'],'max_age_seconds':300,
   'required_evidence':['phase','failure_stage'],
   'observe':read('read_run_status','batch_status'),
   'success':{'phase':'Complete','artifact_verified':True},
   'hypotheses':[
     {'id':'source_fetch','claim':'The build controller reports source retrieval as the failure stage.',
      'supports':{'phase':'Failed','failure_stage':'source_fetch'},'falsifies':{'failure_stage':'build_execution'},
      'next_read':read('read_source_fetch_diagnostics','source_diagnostics')},
     {'id':'build_execution','claim':'The build controller reports build execution as the failure stage.',
      'supports':{'phase':'Failed','failure_stage':'build_execution'},'falsifies':{'failure_stage':'source_fetch'},
      'next_read':read('read_build_diagnostics','batch_status')}]},
 'workflow':{'workload_kind':'workflow','identity_fields':['environment','resource_id'],'max_age_seconds':300,
   'required_evidence':['state','approval_required','approval_state'],
   'observe':read('read_transition_history','workflow_state'),
   'success':{'state':'completed','approval_state':'granted'},
   'hypotheses':[
     {'id':'approval_pending','claim':'The workflow is waiting for a required approval.',
      'supports':{'state':'waiting','approval_required':True,'approval_state':'pending'},
      'falsifies':{'approval_state':'granted'},
      'next_read':read('read_approval_owner_and_deadline','workflow_state')},
     {'id':'technical_failure','claim':'The workflow engine reports a failed workflow state.',
      'supports':{'state':'failed'},'falsifies':{'state':'waiting'},
      'next_read':read('read_transition_error','workflow_state')}]}
}

def packet(kind, native, observed_at, evidence_id='E1'):
    facts={}
    if kind=='vm':
        result=native.get('result') or {}
        resources=result.get('resources') or []
        if result.get('api_found') is True and resources:
            facts['query_succeeded']=True
            for condition in resources[0].get('status',{}).get('conditions',[]):
                if condition.get('type')=='Ready' and condition.get('status') in ('True','False'):
                    facts['ready']=condition['status']=='True'
        if result.get('query_failed') is True:
            # Preserve contrary observations as a conflict, rather than overwrite.
            facts['explicit_query_failure']=True
    elif kind=='batch':
        status=native.get('status') or {}
        if 'phase' in status: facts['phase']=status['phase']
        reason=status.get('reason')
        if reason=='FetchSourceFailed': facts['failure_stage']='source_fetch'
        elif reason=='DockerBuildFailed': facts['failure_stage']='build_execution'
        # A complete build alone does not demonstrate the artifact meets requirements.
        if type(native.get('artifact_verified')) is bool: facts['artifact_verified']=native['artifact_verified']
    elif kind=='workflow':
        for source,target in [('state','state'),('approval_required','approval_required'),('approval_state','approval_state')]:
            if source in native: facts[target]=native[source]
    else:
        raise ValueError('Unsupported workload adapter')
    out={'case_id':native['case_id'],'workload_kind':kind,'scope':dict(native['scope']),
         'evidence_refs':{evidence_id:{'source':native['source'],'provenance':native['provenance']}},
         'facts':[{'key':k,'value':v,'evidence_id':evidence_id,'observed_at':observed_at,'origin':'current_case'} for k,v in facts.items()]}
    if facts.get('explicit_query_failure'):
        out['facts'].append({'key':'query_succeeded','value':False,'evidence_id':evidence_id,
                             'observed_at':observed_at,'origin':'current_case'})
    return out

REGISTRY=[{'id':name,'capabilities':capabilities,'permissions':['observe'],'available':True,
           'environments':['offline-demo'],'cost_rank':rank}
          for name,capabilities,rank in [
            ('evidence-reader',['job_evidence','batch_status','workflow_state'],0),
            ('vm-observer',['vm_state'],1),
            ('source-reviewer',['source_diagnostics'],1)]]
