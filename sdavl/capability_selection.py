"""Workload-neutral, proposal-only selection using synthetic development records.

No document rules, model transport, queue, capacity reservation or authority issuer.
This draft consumer is not an implemented Fabric export or production admission gate.
"""
from datetime import datetime
from typing import List, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator


VERSION = 'capability-record/v0alpha1-synthetic'
SHA256 = r'^[0-9a-f]{64}$'
# Versioned orderings among eligible records; gates, assessments and
# defer/abstain semantics are identical for every policy. 'preference-v1'
# is the frozen default (lowest declared preference rank first).
# 'evidence-ranked-v2' (docs/business-value-protocol-v2.md) prefers the
# least evidenced p95 headroom against the request's deadline, with
# preference_rank and profile_id as tiebreakers.
SELECTION_POLICIES = ('preference-v1', 'evidence-ranked-v2')


def evidence_headroom(record, request, observation):
    """Remaining deadline budget minus the evidenced response p95 at the
    exact total load (active + requested) — the same load point the
    admission rule uses under fresh capacity. Only meaningful for records
    already eligible under that rule; smaller headroom marks a deeper
    evidenced service tier that still fits the budget."""
    total = observation.active_requests + request.requested_concurrency
    point = next(p for p in record.load_points if p.concurrency == total)
    return request.deadline_ms - point.response_p95_ms


def stamp(value):
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError('Timezone-qualified time required') from exc
    if result.tzinfo is None:
        raise ValueError('Timezone-qualified time required')
    return result


class Contract(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)


class LoadPoint(Contract):
    concurrency: StrictInt = Field(gt=0)
    input_size_max: StrictInt = Field(gt=0)
    response_p95_ms: StrictInt = Field(gt=0)


class CapabilityRecord(Contract):
    schema_version: Literal['capability-record/v0alpha1-synthetic'] = VERSION
    origin: Literal['synthetic_fixture']
    record_id: str = Field(min_length=1)
    profile_id: str = Field(min_length=1)
    profile_sha256: str = Field(pattern=SHA256)
    task_kind: str = Field(min_length=1)
    rubric_revision: str = Field(min_length=1)
    environment: str = Field(min_length=1)
    sensitivities: List[Literal['public', 'private']] = Field(min_length=1)
    input_unit: Literal['characters', 'tokens', 'bytes', 'items']
    observed_at: str
    expires_at: str
    quality: Literal['passed', 'failed', 'unknown']
    load_points: List[LoadPoint]
    preference_rank: StrictInt = Field(ge=0)
    authorizes_execution: Literal[False] = False

    @model_validator(mode='after')
    def validate_bounds(self):
        if stamp(self.expires_at) <= stamp(self.observed_at):
            raise ValueError('Qualification interval is empty')
        levels = [point.concurrency for point in self.load_points]
        if len(levels) != len(set(levels)):
            raise ValueError('Conflicting load points')
        if len(self.sensitivities) != len(set(self.sensitivities)):
            raise ValueError('Duplicate sensitivity scope')
        return self


class TaskRequest(Contract):
    request_id: str = Field(min_length=1)
    subject_sha256: str = Field(pattern=SHA256)
    task_kind: str = Field(min_length=1)
    rubric_revision: str = Field(min_length=1)
    environment: str = Field(min_length=1)
    sensitivity: Literal['public', 'private']
    input_unit: Literal['characters', 'tokens', 'bytes', 'items']
    input_size: StrictInt = Field(gt=0)
    requested_concurrency: StrictInt = Field(gt=0)
    deadline_ms: StrictInt = Field(gt=0)


class Availability(Contract):
    origin: Literal['synthetic_fixture']
    profile_id: str = Field(min_length=1)
    profile_sha256: str = Field(pattern=SHA256)
    environment: str = Field(min_length=1)
    observed_at: str
    ready: bool
    active_requests: StrictInt = Field(ge=0)
    available_slots: StrictInt = Field(ge=0)

    @model_validator(mode='after')
    def validate_time(self):
        stamp(self.observed_at)
        return self


def qualification_reasons(record, request, now, observation=None, capacity_reasons=()):
    reasons = []
    for key in ('task_kind', 'rubric_revision', 'environment', 'input_unit'):
        if getattr(record, key) != getattr(request, key):
            reasons.append(key + '_mismatch')
    if request.sensitivity not in record.sensitivities:
        reasons.append('sensitivity_not_allowed')
    if not stamp(record.observed_at) <= now < stamp(record.expires_at):
        reasons.append('qualification_not_current')
    if record.quality != 'passed':
        reasons.append('quality_' + record.quality)
    # When no dispatch is possible, test whether any evidenced point could fit
    # this request after capacity refresh. Only fresh, available capacity permits
    # a proposed selection, and that selection must match the actual total load.
    if observation is not None and not capacity_reasons:
        total = observation.active_requests + request.requested_concurrency
        points = [p for p in record.load_points if p.concurrency == total]
    else:
        points = [p for p in record.load_points if p.concurrency >= request.requested_concurrency]
    if not points:
        reasons.append('load_not_evidenced')
    else:
        points = [p for p in points if request.input_size <= p.input_size_max]
        if not points:
            reasons.append('input_exceeds_evidence')
        elif not any(p.response_p95_ms <= request.deadline_ms for p in points):
            reasons.append('deadline_not_evidenced')
    return reasons


def availability_reasons(record, request, observation, now):
    if observation is None:
        return ['availability_missing']
    reasons = []
    if observation.profile_sha256 != record.profile_sha256 or observation.environment != record.environment:
        reasons.append('availability_binding_mismatch')
    if not 0 <= (now - stamp(observation.observed_at)).total_seconds() <= 30:
        reasons.append('availability_not_current')
    if not observation.ready:
        reasons.append('profile_unavailable')
    if observation.available_slots < request.requested_concurrency:
        reasons.append('capacity_unavailable')
    return reasons


def select(request, records, observations, as_of, fixed_profile=None,
           selection_policy='preference-v1'):
    """Return a synthetic proposed selection, defer or abstain; never execute.

    selection_policy versions only the ordering among eligible records:
    'preference-v1' (default, unchanged frozen behavior) picks the lowest
    preference_rank; 'evidence-ranked-v2' picks the least evidenced p95
    headroom against the request's deadline, tie-broken by preference_rank
    (cost preference is retained for evidence ties) and then profile_id.
    The capability-record contract and preference_rank semantics are
    unchanged; an unknown policy is rejected before any decision."""
    if selection_policy not in SELECTION_POLICIES:
        raise ValueError('Unknown selection policy: ' + str(selection_policy))
    request = TaskRequest.model_validate(request)
    records = [CapabilityRecord.model_validate(r) for r in records]
    observations = [Availability.model_validate(s) for s in observations]
    return _select_validated(request, records, observations, as_of, fixed_profile,
                             selection_policy, origin='synthetic_experiment')


def _select_validated(request, records, observations, as_of, fixed_profile=None,
                      selection_policy='preference-v1', *, origin):
    """Shared rules after a version-specific boundary has validated all inputs."""
    if selection_policy not in SELECTION_POLICIES:
        raise ValueError('Unknown selection policy: ' + str(selection_policy))
    now = stamp(as_of)
    for values, key in ((records, 'record_id'), (records, 'profile_id'), (observations, 'profile_id')):
        ids = [getattr(value, key) for value in values]
        if len(ids) != len(set(ids)):
            raise ValueError('Duplicate or conflicting ' + key)
    available = {s.profile_id: s for s in observations}
    candidates = [r for r in records if fixed_profile is None or r.profile_id == fixed_profile]
    assessed, eligible = [], []
    for record in candidates:
        observation = available.get(record.profile_id)
        capacity = availability_reasons(record, request, observation, now)
        qualification = qualification_reasons(record, request, now, observation, capacity)
        assessed.append({'profile_id': record.profile_id,
                         'qualification_reasons': qualification, 'availability_reasons': capacity})
        if not qualification and not capacity:
            eligible.append(record)
    base = {'request_id': request.request_id, 'subject_sha256': request.subject_sha256,
            'origin': origin, 'authorizes_execution': False,
            'profile_executed': False, 'capacity_reserved': False, 'queued': False,
            'assessment': assessed, 'selected_profile': None, 'selected_profile_sha256': None,
            'selection_policy': selection_policy}
    if eligible:
        if selection_policy == 'evidence-ranked-v2':
            chosen = min(eligible, key=lambda r: (evidence_headroom(r, request, available[r.profile_id]),
                                                  r.preference_rank, r.profile_id))
            reason = 'least_evidenced_p95_headroom_among_eligible'
        else:
            chosen = min(eligible, key=lambda r: (r.preference_rank, r.profile_id))
            reason = 'lowest_preference_rank_among_eligible'
        return {**base, 'status': 'selected', 'selected_profile': chosen.profile_id,
                'selected_profile_sha256': chosen.profile_sha256, 'record_id': chosen.record_id,
                'reason': reason}
    if any(not row['qualification_reasons'] for row in assessed):
        return {**base, 'status': 'defer', 'reason': 'fresh_available_capacity_required'}
    return {**base, 'status': 'abstain', 'reason': 'matching_qualification_required'}
