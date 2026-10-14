"""Isolated extension: Cascade-ranked candidate lessons, bounded by evidence and scope."""
import copy
from datetime import timedelta
from .memory_adapter import StarGateMemory, timestamp
from cascade_compression.cascade.protocol import Signal

class LearningMemory(StarGateMemory):
    def add_lesson(self, lesson):
        if (lesson.get('status')!='candidate' or lesson.get('verified_remedy') is not False
                or lesson.get('authority_expanded') is not False):
            raise ValueError('Only advisory candidate lessons can enter this pilot')
        if not all(ref in self.evidence for ref in lesson['evidence_refs']):
            raise ValueError('Lesson evidence must be retained first')
        payload=copy.deepcopy(lesson)
        payload['expires_at']=(timestamp(lesson['created_at'])+timedelta(days=7)).isoformat()
        payload['bound_evidence']=[{'ref':ref,'revision':self.evidence[ref]['revision']} for ref in lesson['evidence_refs']]
        self.add_context('lesson:'+lesson['lesson_id'],payload,lesson['created_at'],
                         'candidate_lesson',lesson['claim'],lesson['scope'])

    def recall_lessons(self, request, as_of, revoked=()):
        when=timestamp(as_of)
        if when is None:
            raise ValueError('Timezone-qualified recall time required')
        signal=Signal(signal_type='stargate.candidate_lesson',severity='medium',
                      content={'message':request.get('task','')},labels=request)
        output={'items':[],'authority':'advisory_only','verified_remedies':0,'mutation_allowed':False,
                'probe_scope':'Candidate recall mechanism; does not establish future diagnostic utility.'}
        candidates=self.recall_engine.recall(signal,self.archive,top_k=self.archive.size,min_score=0.0,reinforce=False)
        for candidate in candidates:
            m=candidate.memory
            if m.signal.signal_type!='stargate.candidate_lesson':
                continue
            for link in self.links.get(str(m.memory_id),[]):
                record=self.evidence_for(link['ref'],link['revision'])
                if not record:
                    continue
                lesson=record['payload']
                if lesson['lesson_id'] in revoked or lesson.get('status')!='candidate':
                    continue
                if not timestamp(lesson['created_at']) <= when < timestamp(lesson['expires_at']):
                    continue
                if not all(request.get(k)==v for k,v in lesson['scope'].items()):
                    continue
                if not all(self.evidence_for(e['ref'],e['revision']) for e in lesson['bound_evidence']):
                    continue
                output['items'].append({'lesson':copy.deepcopy(lesson),'memory_id':str(m.memory_id),
                                        'ranking_score':candidate.score,'strength_is_confidence':False})
                if len(output['items'])>=3:
                    return output
        return output
