"""Portable producer/consumer contract; signatures never grant execution authority."""
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from sdavl.measured_capability import import_packet, select_measured, MeasuredCapability


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def digest(value):
    return hashlib.sha256(canon(value)).hexdigest()


def fixture():
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
    profile = {'id': 'model-A', 'endpoint': 'https://example.invalid/v1', 'model': 'alias-A'}
    protocol = {'schema_version': 'workload-measurement-protocol/v1',
                'task_kind': 'arbitrary-task', 'rubric_revision': 'task/v1',
                'environment': 'local-pilot', 'input_unit': 'characters',
                'sensitivities': ['public'], 'procedure_sha256': 'a' * 64,
                'case_manifest': {'c1': {'input_sha256': 'b' * 64, 'reference_sha256': 'c' * 64, 'input_size': 20}},
                'load_levels': [1], 'load_semantics': 'client_in_flight', 'deadline_ms': 1000, 'required_correct_per_load': 1}
    rows = [{'case_id': 'c1', 'concurrency': 1, 'input_sha256': 'b' * 64,
             'reference_sha256': 'c' * 64, 'latency_ms': 10, 'accepted': True,
             'status': 'completed', 'model_calls': 1, 'output_sha256': 'd' * 64,
             'batch_id': 'b1', 'started_ns': 1000000, 'ended_ns': 11000000}]
    receipt = {'schema_version': 'workload-measurement/v1', 'profile': profile, 'protocol': protocol, 'rows': rows,
               'provenance': {'source_id': 'test-fixture-only', 'source_revision': '0' * 40,
                              'source_sha256': {'fixture.py': 'a' * 64}, 'freeze_sha256': 'f' * 64}}
    record = {'schema_version': 'workload-capability/v1', 'origin': 'measured_authored_pilot',
              'record_id': 'r1', 'issuer_id': 'issuer-A', 'profile_id': 'model-A',
              'profile_sha256': digest(profile), 'task_kind': 'arbitrary-task', 'rubric_revision': 'task/v1',
              'environment': 'local-pilot', 'input_unit': 'characters', 'sensitivities': ['public'],
              'procedure_sha256': 'a' * 64, 'observed_at': '2026-10-19T10:00:00Z',
              'expires_at': '2026-10-20T10:00:00Z', 'quality': 'passed',
              'load_points': [{'concurrency': 1, 'input_size_max': 20, 'response_p95_ms': 10}],
              'preference_rank': 0, 'receipt_sha256': digest(receipt), 'protocol_sha256': digest(protocol),
              'status': 'active', 'production_qualified': False, 'authorizes_execution': False}
    packet = {'record': record, 'receipt': receipt, 'signature': key.sign(canon(record)).hex()}
    request = {'request_id': 'request', 'subject_sha256': 'b' * 64, 'task_kind': 'arbitrary-task',
               'rubric_revision': 'task/v1', 'environment': 'local-pilot', 'sensitivity': 'public',
               'input_unit': 'characters', 'input_size': 20, 'requested_concurrency': 1, 'deadline_ms': 1000}
    availability = {'origin': 'local_experiment_budget', 'profile_id': 'model-A',
                    'profile_sha256': digest(profile), 'environment': 'local-pilot',
                    'observed_at': '2026-10-19T10:01:00Z', 'ready': True, 'active_requests': 0, 'available_slots': 1}
    return key, {'issuer-A': public}, packet, request, availability


class MeasuredContractTests(unittest.TestCase):
    now = '2026-10-19T10:01:00Z'

    def setUp(self):
        self.key, self.trust, self.packet, self.request, self.availability = fixture()

    def resign(self):
        self.packet['record']['receipt_sha256'] = digest(self.packet['receipt'])
        self.packet['record']['protocol_sha256'] = digest(self.packet['receipt']['protocol'])
        self.packet['signature'] = self.key.sign(canon(self.packet['record'])).hex()

    def test_verified_measured_packet_selects_without_synthetic_coercion_or_authority(self):
        result = select_measured(self.request, [self.packet], [self.availability], self.now, self.trust)
        self.assertEqual('selected', result['status'])
        self.assertEqual('measured_authored_pilot', result['origin'])
        self.assertFalse(result['authorizes_execution'])
        self.assertFalse(result['profile_executed'])
        self.assertFalse(result['capacity_reserved'])

    def test_issuer_key_must_be_pinned_outside_packet(self):
        with self.assertRaises(ValueError):
            import_packet(self.packet, {}, self.now)

    def test_tampered_record_receipt_and_wrong_signature_refused(self):
        for field in ('record', 'receipt', 'signature'):
            packet = copy.deepcopy(self.packet)
            if field == 'record': packet[field]['quality'] = 'failed'
            elif field == 'receipt': packet[field]['rows'][0]['latency_ms'] = 1
            else: packet[field] = '00' * 64
            with self.subTest(field=field), self.assertRaises(ValueError):
                import_packet(packet, self.trust, self.now)

    def test_expired_future_and_revoked_records_refused(self):
        for now in ('2026-10-18T10:00:00Z', '2026-10-20T10:00:00Z'):
            with self.subTest(now=now), self.assertRaises(ValueError):
                import_packet(self.packet, self.trust, now)
        with self.assertRaises(ValueError):
            import_packet(self.packet, self.trust, self.now, revoked_records={'r1'})

    def test_missing_duplicate_or_failed_measurements_cannot_claim_pass(self):
        original = copy.deepcopy(self.packet)
        for kind in ('missing', 'duplicate', 'failed', 'wrong_input', 'invented_latency', 'relaxed_threshold'):
            self.packet = copy.deepcopy(original)
            rows = self.packet['receipt']['rows']
            if kind == 'missing': rows.clear()
            elif kind == 'duplicate': rows.append(copy.deepcopy(rows[0]))
            elif kind == 'failed': rows[0]['accepted'] = False
            elif kind == 'wrong_input': rows[0]['input_sha256'] = 'e' * 64
            elif kind == 'invented_latency': self.packet['record']['load_points'][0]['response_p95_ms'] = 1
            else: self.packet['receipt']['protocol']['required_correct_per_load'] = 0
            self.resign()
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                import_packet(self.packet, self.trust, self.now)

    def test_failed_quality_is_retained_and_abstains(self):
        self.packet['receipt']['rows'][0]['accepted'] = False
        self.packet['record']['quality'] = 'failed'
        self.resign()
        result = select_measured(self.request, [self.packet], [self.availability], self.now, self.trust)
        self.assertEqual('abstain', result['status'])
        self.assertIn('quality_failed', result['assessment'][0]['qualification_reasons'])

    def test_task_profile_and_source_revision_are_producer_agnostic(self):
        self.packet['receipt']['provenance']['source_revision'] = 'release:another-producer-42'
        self.resign()
        record = import_packet(self.packet, self.trust, self.now)
        self.assertEqual('arbitrary-task', record.task_kind)
        self.assertEqual('model-A', record.profile_id)

    def test_published_record_schema_matches_the_typed_boundary(self):
        path = Path(__file__).resolve().parents[1] / 'contracts/workload-capability-v1.schema.json'
        expected = {'$schema': 'https://json-schema.org/draft/2020-12/schema', **MeasuredCapability.model_json_schema()}
        self.assertEqual(expected, json.loads(path.read_text()))

    def test_unsupported_load_scope_and_stale_capacity_never_dispatch(self):
        for field, value in (('requested_concurrency', 2), ('task_kind', 'different'), ('input_size', 21)):
            request = dict(self.request, **{field: value})
            result = select_measured(request, [self.packet], [self.availability], self.now, self.trust)
            self.assertEqual('abstain', result['status'])
        stale = dict(self.availability, observed_at='2026-10-19T10:00:00Z')
        self.assertEqual('defer', select_measured(self.request, [self.packet], [stale], self.now, self.trust)['status'])

    def test_declared_concurrency_requires_observed_overlap(self):
        protocol = self.packet['receipt']['protocol']
        protocol['case_manifest']['c2'] = dict(protocol['case_manifest']['c1'])
        protocol['required_correct_per_load'] = 2
        protocol['load_levels'] = [2]
        row = self.packet['receipt']['rows'][0]
        row['concurrency'] = 2
        second = dict(row, case_id='c2', started_ns=12000000, ended_ns=22000000)
        self.packet['receipt']['rows'].append(second)
        self.packet['record']['load_points'][0]['concurrency'] = 2
        self.resign()
        with self.assertRaisesRegex(ValueError, 'overlap'):
            import_packet(self.packet, self.trust, self.now)

    def test_execution_authority_and_production_claims_are_not_in_this_contract(self):
        for field in ('authorizes_execution', 'production_qualified'):
            self.packet['record'][field] = True
            self.resign()
            with self.subTest(field=field), self.assertRaises(ValueError):
                import_packet(self.packet, self.trust, self.now)
            self.packet['record'][field] = False
