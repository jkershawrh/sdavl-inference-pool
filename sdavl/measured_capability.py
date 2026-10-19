"""Explicit measured-pilot import; synthetic contracts and authority stay separate."""
from datetime import timedelta
import hashlib
import json
import math
import re
from typing import Literal

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pydantic import Field

from .capability_selection import (Availability, CapabilityRecord, TaskRequest,
                                   SHA256, _select_validated, stamp)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False).encode('utf-8')


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


class MeasuredCapability(CapabilityRecord):
    schema_version: Literal['workload-capability/v1']
    origin: Literal['measured_authored_pilot']
    issuer_id: str = Field(min_length=1)
    receipt_sha256: str = Field(pattern=SHA256)
    protocol_sha256: str = Field(pattern=SHA256)
    procedure_sha256: str = Field(pattern=SHA256)
    status: Literal['active', 'revoked']
    production_qualified: Literal[False]


class LocalAvailability(Availability):
    """Dedicated experimental client budget; never an assertion of fleet capacity."""
    origin: Literal['local_experiment_budget']


def measurement_summary(receipt):
    """Recompute complete denominators and load points from signed receipt rows."""
    if set(receipt) != {'schema_version', 'profile', 'protocol', 'rows', 'provenance'} or receipt['schema_version'] != 'workload-measurement/v1':
        raise ValueError('Unknown measurement receipt')
    provenance = receipt['provenance']
    if (set(provenance) != {'source_id', 'source_revision', 'source_sha256', 'freeze_sha256'}
            or not isinstance(provenance['source_id'], str) or not provenance['source_id']
            or not isinstance(provenance['source_revision'], str)
            or not 0 < len(provenance['source_revision']) <= 256
            or not re.fullmatch(SHA256, provenance['freeze_sha256'])
            or not isinstance(provenance['source_sha256'], dict) or not provenance['source_sha256']
            or any(not name or not re.fullmatch(SHA256, value)
                   for name, value in provenance['source_sha256'].items())):
        raise ValueError('Missing or invalid source lineage')
    protocol, rows = receipt['protocol'], receipt['rows']
    fields = {'schema_version', 'task_kind', 'rubric_revision', 'environment', 'input_unit',
              'sensitivities', 'procedure_sha256', 'case_manifest', 'load_levels',
              'deadline_ms', 'required_correct_per_load', 'load_semantics'}
    if set(protocol) != fields or protocol['schema_version'] != 'workload-measurement-protocol/v1':
        raise ValueError('Unknown measurement protocol')
    cases, levels = protocol['case_manifest'], protocol['load_levels']
    if (not isinstance(cases, dict) or not cases or not isinstance(levels, list) or not levels
            or any(type(x) is not int or x <= 0 for x in levels) or len(set(levels)) != len(levels)
            or type(protocol['required_correct_per_load']) is not int
            or protocol['required_correct_per_load'] != len(cases)
            or type(protocol['deadline_ms']) is not int or protocol['deadline_ms'] <= 0
            or protocol['load_semantics'] != 'client_in_flight'
            or any(len(cases) % level for level in levels)):
        raise ValueError('Exact planned denominator and complete correctness required')
    for item in cases.values():
        if (set(item) != {'input_sha256', 'reference_sha256', 'input_size'}
                or type(item['input_size']) is not int or item['input_size'] <= 0
                or any(not isinstance(item[k], str) or not re.fullmatch(SHA256, item[k])
                       for k in ('input_sha256', 'reference_sha256'))):
            raise ValueError('Invalid case binding')
    planned = {(level, case) for level in levels for case in cases}
    observed = set()
    batches = {}
    correct = True
    row_fields = {'case_id', 'concurrency', 'input_sha256', 'reference_sha256', 'latency_ms',
                  'accepted', 'status', 'model_calls', 'output_sha256',
                  'batch_id', 'started_ns', 'ended_ns'}
    if not isinstance(rows, list):
        raise ValueError('Missing measurements')
    for row in rows:
        if set(row) != row_fields:
            raise ValueError('Unexpected measurement fields')
        pair = row['concurrency'], row['case_id']
        if pair not in planned or pair in observed or type(row['concurrency']) is not int:
            raise ValueError('Unplanned or duplicate measurement')
        observed.add(pair)
        case = cases[row['case_id']]
        if any(row[k] != case[k] for k in ('input_sha256', 'reference_sha256')):
            raise ValueError('Measurement input/reference binding changed')
        if (type(row['latency_ms']) is not int or row['latency_ms'] <= 0
                or type(row['accepted']) is not bool or type(row['model_calls']) is not int
                or row['model_calls'] != 1 or row['status'] not in {'completed', 'error'}
                or not re.fullmatch(SHA256, row['output_sha256'])):
            raise ValueError('Invalid measurement observation')
        if (type(row['started_ns']) is not int or type(row['ended_ns']) is not int
                or not 0 <= row['started_ns'] < row['ended_ns']
                or row['latency_ms'] != math.ceil((row['ended_ns'] - row['started_ns']) / 1_000_000)
                or not isinstance(row['batch_id'], str) or not row['batch_id']):
            raise ValueError('Invalid measured timing')
        batches.setdefault((row['concurrency'], row['batch_id']), []).append(row)
        correct &= row['accepted'] and row['status'] == 'completed' and row['latency_ms'] <= protocol['deadline_ms']
    if observed != planned:
        raise ValueError('Incomplete planned measurements')
    for (level, _), batch in batches.items():
        if len(batch) != level or max(r['started_ns'] for r in batch) >= min(r['ended_ns'] for r in batch):
            raise ValueError('Declared client concurrency lacks measured overlap')
    points = []
    for level in sorted(levels):
        durations = sorted(row['latency_ms'] for row in rows if row['concurrency'] == level)
        points.append({'concurrency': level, 'input_size_max': max(x['input_size'] for x in cases.values()),
                       'response_p95_ms': durations[math.ceil(0.95 * len(durations)) - 1]})
    return 'passed' if correct else 'failed', points


def import_packet(packet, trusted_keys, as_of, revoked_records=()):
    """Authenticate a locally pinned issuer and check the entire measurement binding."""
    try:
        if set(packet) != {'record', 'receipt', 'signature'} or len(canonical(packet)) > 2_000_000:
            raise ValueError('Unexpected or oversized packet')
        raw = packet['record']
        if raw.get('authorizes_execution') is not False or raw.get('production_qualified') is not False:
            raise ValueError('Authority and production qualification are outside this contract')
        record = MeasuredCapability.model_validate(raw)
        public = trusted_keys.get(record.issuer_id)
        if not public:
            raise ValueError('Issuer key is not independently pinned')
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public)).verify(
            bytes.fromhex(packet['signature']), canonical(raw))
        if record.status != 'active' or record.record_id in revoked_records:
            raise ValueError('Record is revoked')
        now = stamp(as_of)
        if (not stamp(record.observed_at) <= now < stamp(record.expires_at)
                or stamp(record.expires_at) - stamp(record.observed_at) > timedelta(days=1)):
            raise ValueError('Record is not current or exceeds pilot validity')
        receipt = packet['receipt']
        if digest(receipt) != record.receipt_sha256 or digest(receipt['protocol']) != record.protocol_sha256:
            raise ValueError('Receipt or protocol binding changed')
        if digest(receipt['profile']) != record.profile_sha256 or receipt['profile']['id'] != record.profile_id:
            raise ValueError('Profile binding changed')
        for name in ('task_kind', 'rubric_revision', 'environment', 'input_unit', 'sensitivities', 'procedure_sha256'):
            if receipt['protocol'][name] != getattr(record, name):
                raise ValueError('Protocol scope mismatch: ' + name)
        quality, points = measurement_summary(receipt)
        if quality != record.quality or points != [p.model_dump() for p in record.load_points]:
            raise ValueError('Record does not match complete measurements')
        return record
    except (InvalidSignature, KeyError, TypeError, OverflowError) as exc:
        raise ValueError('Invalid or unauthenticated measurement packet') from exc


def select_measured(request, packets, observations, as_of, trusted_keys, revoked_records=(),
                    fixed_profile=None, selection_policy='preference-v1'):
    request = TaskRequest.model_validate(request)
    records = [import_packet(p, trusted_keys, as_of, revoked_records) for p in packets]
    availability = [LocalAvailability.model_validate(o) for o in observations]
    return _select_validated(request, records, availability, as_of, fixed_profile,
                             selection_policy, origin='measured_authored_pilot')
