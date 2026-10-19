import copy
import unittest
from unittest.mock import patch
from sdavl import document_onboarding as onboarding
from test_measured_capability import fixture, canon, digest


class DocumentOnboardingTests(unittest.TestCase):
    def test_malformed_inputs_are_reviewed_before_any_model_call(self):
        doc = 'Document: Purchase order\nOrder ID: RX-4179\nQuantity: 7\nDelivery date: 2028-02-29\n'
        key, trust, packet, _, _ = fixture()
        protocol = packet['receipt']['protocol']
        for name in ('task_kind', 'rubric_revision'):
            protocol[name] = packet['record'][name] = onboarding.PROCEDURE[name]
        protocol['procedure_sha256'] = packet['record']['procedure_sha256'] = digest(onboarding.PROCEDURE)
        protocol['case_manifest']['c1']['input_size'] = 2048
        packet['record']['load_points'][0]['input_size_max'] = 2048
        packet['record']['receipt_sha256'] = digest(packet['receipt'])
        packet['record']['protocol_sha256'] = digest(protocol)
        packet['signature'] = key.sign(canon(packet['record'])).hex()
        for invalid in (doc.replace('Delivery date: 2028-02-29\n', ''),
                        doc + 'Order ID: YY-0000\n', doc.replace('2028-02-29', '2028-02-31'),
                        doc.replace('Quantity: 7', 'Quantity: 0'), doc.replace('Purchase order', 'Invoice')):
            with self.subTest(document=invalid):
                calls = []
                result = onboarding.execute(invalid, packet, packet['receipt']['profile'], trust,
                                            lambda d: calls.append(d), as_of='2026-10-19T10:01:00Z')
                self.assertEqual([], calls)
                self.assertEqual(0, result['model_calls'])
                self.assertEqual('review', result['disposition'])
                self.assertEqual('deterministic_input_guard', result['answer_origin'])
                self.assertEqual(onboarding.reference_parse(invalid), result['answer'])
                self.assertNotIn('response', result)
                self.assertFalse(result['authorizes_execution'])

    def test_v2_scope_is_explicit_and_new_cases_are_not_v1_replays(self):
        import json
        v1 = json.loads((onboarding.ROOT / 'contracts/document-intake-cases-v1.json').read_text())
        v2 = json.loads((onboarding.ROOT / 'contracts/document-intake-cases-v2.json').read_text())
        self.assertEqual('validated-purchase-order-fields/v2', onboarding.PROCEDURE['rubric_revision'])
        old_inputs = {c['document'] for stage in ('qualification', 'confirmation') for c in v1[stage]}
        new_inputs = {c['document'] for stage in ('qualification', 'confirmation') for c in v2[stage]}
        self.assertEqual(24, len(new_inputs))
        self.assertFalse(old_inputs & new_inputs)
        for stage in ('qualification', 'confirmation'):
            for case in v2[stage]:
                self.assertEqual(case['expected'], onboarding.reference_parse(case['document']))

    def test_transport_identity_completion_and_token_bounds_are_checked_independently(self):
        profile = {'id':'p', 'api_base':'https://example.invalid/v1', 'model':'m',
                   'system_fingerprint':'f', 'max_tokens':128, 'timeout_seconds':30}
        response = {'model':'m', 'system_fingerprint':'f',
                    'usage':{'prompt_tokens':10,'completion_tokens':5,'total_tokens':15},
                    'choices':[{'index':0,'finish_reason':'stop',
                                'message':{'content':'{"status":"review","order_id":null,"quantity":null,"delivery_date":null}'}}]}
        with patch.object(onboarding.portable_transport, 'request', return_value=response):
            self.assertEqual('review', onboarding.complete(profile, 'Document: quotation')['answer']['status'])
        for field in ('model', 'system_fingerprint', 'finish', 'usage', 'duplicate'):
            bad = copy.deepcopy(response)
            if field in ('model','system_fingerprint'): bad[field] = 'changed'
            elif field == 'finish': bad['choices'][0]['finish_reason'] = 'length'
            elif field == 'usage': bad['usage']['completion_tokens'] = 129
            else: bad['choices'][0]['message']['content'] = '{"quantity":1,"quantity":2}'
            with self.subTest(field=field), patch.object(onboarding.portable_transport, 'request', return_value=bad):
                with self.assertRaises(ValueError):
                    onboarding.complete(profile, 'Document: quotation')

    def test_runtime_profile_rejects_credentials_in_url_and_non_https_destinations(self):
        profile = {'id':'p', 'api_base':'https://example.invalid/v1', 'model':'m',
                   'system_fingerprint':'f', 'max_tokens':128, 'timeout_seconds':30}
        for base in ('http://example.invalid/v1','https://user:fake@example.invalid/v1',
                     'https://example.invalid/v1?credential=fake'):
            with self.subTest(base=base), self.assertRaises(ValueError):
                onboarding.portable_transport.validate_profile(dict(profile, api_base=base))

    def test_independent_source_verifier_accepts_contract_and_refuses_fabrication(self):
        doc = 'Document: Purchase order\nOrder ID: RX-4179\nQuantity: 7\nDelivery date: 2028-02-29\n'
        answer = {'status': 'extract', 'order_id': 'RX-4179', 'quantity': 7, 'delivery_date': '2028-02-29'}
        self.assertTrue(onboarding.verify(doc, answer))
        for change in ({'quantity': True}, {'order_id': 'RX-0000'}, {'execute': True}):
            self.assertFalse(onboarding.verify(doc, dict(answer, **change)))
        self.assertFalse(onboarding.verify(doc + 'Quantity: 8\n', answer))

    def test_new_documents_with_unknown_scope_are_refused_before_model_call(self):
        key, trust, packet, request, availability = fixture()
        calls = []
        result = onboarding.execute('Document: Purchase order\n', packet, packet['receipt']['profile'],
                                    trust, lambda doc: calls.append(doc), as_of='2026-10-19T10:01:00Z')
        self.assertEqual('abstain', result['disposition'])
        self.assertFalse(calls)

    def test_verified_result_bad_answer_and_transport_error_are_distinct(self):
        doc = 'Document: Purchase order\nOrder ID: RX-4179\nQuantity: 7\nDelivery date: 2028-02-29\n'
        expected = {'status': 'extract', 'order_id': 'RX-4179', 'quantity': 7, 'delivery_date': '2028-02-29'}
        key, trust, packet, _, _ = fixture()
        protocol = packet['receipt']['protocol']
        for name in ('task_kind', 'rubric_revision'):
            protocol[name] = packet['record'][name] = onboarding.PROCEDURE[name]
        protocol['procedure_sha256'] = packet['record']['procedure_sha256'] = digest(onboarding.PROCEDURE)
        protocol['case_manifest']['c1']['input_size'] = len(doc)
        packet['record']['load_points'][0]['input_size_max'] = len(doc)
        packet['record']['receipt_sha256'] = digest(packet['receipt'])
        packet['record']['protocol_sha256'] = digest(protocol)
        packet['signature'] = key.sign(canon(packet['record'])).hex()
        for answer, disposition in ((expected, 'accepted'), (dict(expected, quantity=8), 'rejected')):
            calls = []
            def client(document):
                calls.append(document)
                return {'answer': answer}
            result = onboarding.execute(doc, packet, packet['receipt']['profile'], trust, client,
                                        as_of='2026-10-19T10:01:00Z')
            self.assertEqual(disposition, result['disposition'])
            self.assertEqual([doc], calls)
            self.assertFalse(result['authorizes_execution'])
        def broken(document):
            raise TimeoutError('test only')
        result = onboarding.execute(doc, packet, packet['receipt']['profile'], trust, broken,
                                    as_of='2026-10-19T10:01:00Z')
        self.assertEqual('transport_error', result['disposition'])
        self.assertEqual(1, result['model_calls'])

    def test_invalid_source_goes_to_review_without_fabricated_values(self):
        for doc in ('Document: Quotation\n', 'Document: Purchase order\n',
                    'Document: Purchase order\nOrder ID: RX-4179\nQuantity: 7\nDelivery date: 2028-02-31\n'):
            self.assertEqual({'status':'review','order_id':None,'quantity':None,'delivery_date':None},
                             onboarding.reference_parse(doc))
