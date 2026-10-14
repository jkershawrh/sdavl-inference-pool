"""Workload-independent evidence assessment and read-capability selection.

This module contains no workload names, endpoint conventions, or model calls.
Contract definitions are trusted configuration; event text and memories are data.
"""
from datetime import datetime

def timestamp(value):
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return parsed if parsed.tzinfo else None
    except (ValueError, TypeError, AttributeError):
        return None

def current_facts(packet, as_of, max_age_seconds):
    facts = {}
    rejected = []
    conflicts = set()
    when = timestamp(as_of)
    if when is None or max_age_seconds < 0:
        raise ValueError('Invalid evidence time boundary')
    for item in packet.get('facts', []):
        key = item.get('key')
        observed = timestamp(item.get('observed_at'))
        ref = item.get('evidence_id')
        if (not key or item.get('origin') != 'current_case' or ref not in packet.get('evidence_refs', {})
                or observed is None or not 0 <= (when-observed).total_seconds() <= max_age_seconds):
            rejected.append(key)
            continue
        value = item.get('value')
        if key in facts and (type(facts[key]['value']) is not type(value) or facts[key]['value'] != value):
            conflicts.add(key)
        facts[key] = item
    for key in conflicts:
        facts.pop(key, None)
    return facts, rejected, sorted(conflicts)

def matches(predicates, facts):
    # An absent fact never satisfies a falsifier; booleans do not equal integers.
    return bool(predicates) and all(key in facts and type(facts[key]['value']) is type(value)
                                   and facts[key]['value'] == value for key, value in predicates.items())

def hypotheses(contract, facts):
    result = []
    for h in contract['hypotheses']:
        supported = matches(h['supports'], facts)
        contradicted = matches(h['falsifies'], facts)
        status = 'inconclusive' if supported == contradicted else 'supported' if supported else 'contradicted'
        used = h['supports'] if status == 'supported' else h['falsifies'] if status == 'contradicted' else {}
        result.append({'id': h['id'], 'claim': h['claim'], 'status': status,
                       'evidence_ids': sorted({facts[k]['evidence_id'] for k in used}),
                       'conflicting_predicates': supported and contradicted})
    return result

def select_capability(action, registry, permissions, scope):
    if action.get('effect') != 'read' or action['permission'] not in permissions:
        return {'status': 'blocked', 'reason': 'read_permission_missing_or_effect_disallowed'}
    eligible = [p for p in registry if p.get('available') is True
                and action['capability'] in p.get('capabilities', [])
                and action['permission'] in p.get('permissions', [])
                and scope.get('environment') in p.get('environments', [])]
    if not eligible:
        return {'status': 'blocked', 'reason': 'no_eligible_capability'}
    chosen = min(eligible, key=lambda p: (p['cost_rank'], p['id']))
    return {'status': 'ready', 'operation': action['operation'], 'capability': action['capability'],
            'profile': chosen['id'], 'effect': 'read', 'scope': dict(scope),
            'profile_executed': False, 'mutation_allowed': False}

def decide(contract, packet, registry, permissions, as_of):
    if packet.get('workload_kind') != contract['workload_kind']:
        return {'status': 'blocked', 'reason': 'adapter_contract_mismatch', 'mutation_allowed': False}
    scope = packet.get('scope') or {}
    if not all(scope.get(k) for k in contract['identity_fields']):
        return {'status': 'blocked', 'reason': 'incomplete_identity', 'mutation_allowed': False}
    facts, rejected, conflicts = current_facts(packet, as_of, contract['max_age_seconds'])
    missing = sorted(set(contract['required_evidence']) - set(facts))
    assessed = hypotheses(contract, facts)
    selected = contract['observe']
    if not missing and not conflicts:
        for h, outcome in zip(contract['hypotheses'], assessed):
            if outcome['status'] == 'supported' and h.get('next_read'):
                selected = h['next_read']
                break
    decision = select_capability(selected, registry, permissions, scope)
    return {**decision, 'case_id': packet['case_id'], 'workload_kind': contract['workload_kind'],
            'missing_evidence': missing, 'rejected_facts': rejected, 'conflicting_facts': conflicts,
            'hypotheses': assessed, 'success_observed': not conflicts and matches(contract['success'], facts),
            'remediation_verified': False, 'candidate_learning_only': True}
