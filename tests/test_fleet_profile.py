"""Fleet-llm-d inference-pool profile: registration proposes, never executes."""
import copy
import importlib
import json
import tempfile
import unittest
from pathlib import Path

from pydantic import ValidationError

from sdavl import fleet_profile
from sdavl.fleet_profile import (
    FleetProfile, inference_provider_manifest, fleet_inference_pool_manifest,
    load_profile, main, provider_set_member, render, verify_consumer_sources,
    verify_declared_results, verify_evidence, verify_file_digests,
    verify_pin_honesty, verify_score_binding,
)


def urls(value):
    found = []
    if isinstance(value, dict):
        for item in value.values():
            found.extend(urls(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(urls(item))
    elif isinstance(value, str) and (value.startswith('http://') or value.startswith('https://')):
        found.append(value)
    return found


class FleetProfileTests(unittest.TestCase):
    def setUp(self):
        self.profile = load_profile()
        self.raw = json.loads(fleet_profile.PROFILE_PATH.read_text())
        self.pin = json.loads(Path(fleet_profile.ROOT / 'evidence/cascade-selective-v2/iteration-pin.json').read_text())
        self.score = json.loads(Path(fleet_profile.ROOT / 'evidence/cascade-selective-v2/fresh-score.json').read_text())

    # -- CDD: the published contract is the typed boundary ------------------

    def test_published_contract_loads_into_the_typed_model(self):
        self.assertEqual('sdavl.fleet-profile/v1', self.profile.schema_version)
        self.assertTrue(self.profile.profile_id)
        self.assertTrue(self.profile.task_kind)
        self.assertTrue(self.profile.rubric_revision)

    def test_typed_model_round_trips_the_published_instance_exactly(self):
        self.assertEqual(self.raw, self.profile.model_dump())

    def test_dishonest_limit_claims_cannot_parse(self):
        for field in ('learn_implemented', 'authorizes_execution', 'production_qualified',
                      'live_endpoint_included', 'capacity_or_scale_claim'):
            mutated = copy.deepcopy(self.raw)
            mutated['limits'][field] = True
            with self.subTest(limit=field):
                with self.assertRaises(ValidationError):
                    FleetProfile.model_validate(mutated)

    def test_unmeasured_gate_colors_cannot_parse(self):
        for field, color in (('scoped_retention_gate', 'RED'), ('production_gate', 'GREEN'),
                             ('learning_gate', 'GREEN'), ('inference_necessity_gate', 'GREEN')):
            mutated = copy.deepcopy(self.raw)
            mutated['evidence']['gate_colors'][field] = color
            with self.subTest(gate=field, color=color):
                with self.assertRaises(ValidationError):
                    FleetProfile.model_validate(mutated)

    def test_limits_declare_the_learn_phase_not_implemented(self):
        self.assertIs(False, self.profile.limits.learn_implemented)
        gaps = ' '.join(self.profile.limits.declared_gaps)
        self.assertIn('Learn phase is not implemented', gaps)
        self.assertIs(False, self.profile.limits.authorizes_execution)

    # -- Evidence binding: the deployed claim is the measured claim ---------

    def test_verify_evidence_binds_the_retained_cascade_result(self):
        report = verify_evidence()
        self.assertTrue(report['iteration_pin_honesty'])
        self.assertGreaterEqual(report['consumer_sources_verified'], 40)
        self.assertTrue(report['results_verified'])
        self.assertTrue(report['gate_colors_verified'])
        self.assertTrue(report['evidence_files_verified'] >= 3)
        self.assertIs(False, report['authorizes_execution'])

    def test_declared_results_cannot_drift_from_the_retained_score(self):
        for section, key, value in (('results', 'cascade_correct', 31),
                                    ('results', 'always_llm_correct', 32),
                                    ('results', 'cascade_calls', 21),
                                    ('results', 'calls_avoided', 11)):
            mutated = copy.deepcopy(self.raw)
            mutated['evidence'][section][key] = value
            profile = FleetProfile.model_validate(mutated)
            with self.subTest(key=key, value=value):
                with self.assertRaises(ValueError):
                    verify_declared_results(profile, self.score)

    def test_declared_gate_colors_cannot_drift_from_the_retained_score(self):
        tampered = copy.deepcopy(self.score)
        tampered['policy_enforcement_gate'] = 'AMBER'
        with self.assertRaises(ValueError):
            verify_declared_results(self.profile, tampered)
        tampered = copy.deepcopy(self.score)
        tampered['scoped_retention_gate'] = 'RED'
        with self.assertRaises(ValueError):
            verify_declared_results(self.profile, tampered)

    def test_evidence_file_digests_bind_the_retained_files(self):
        mutated = copy.deepcopy(self.raw)
        mutated['evidence']['evidence_sha256']['contracts/cascade-selective-v2.json'] = '0' * 64
        profile = FleetProfile.model_validate(mutated)
        with self.assertRaises(ValueError):
            verify_file_digests(profile.evidence.evidence_sha256, fleet_profile.ROOT)

    def test_consumer_source_drift_fails_closed(self):
        drifted = copy.deepcopy(self.pin)
        name = sorted(drifted['consumer_source']['sha256'])[0]
        drifted['consumer_source']['sha256'][name] = '0' * 64
        with self.assertRaises(ValueError):
            verify_consumer_sources(drifted, fleet_profile.ROOT)

    def test_missing_consumer_source_fails_closed(self):
        missing = copy.deepcopy(self.pin)
        name = sorted(missing['consumer_source']['sha256'])[0]
        del missing['consumer_source']['sha256'][name]
        missing['consumer_source']['sha256']['sdavl/does_not_exist.py'] = '0' * 64
        with self.assertRaises(ValueError):
            verify_consumer_sources(missing, fleet_profile.ROOT)

    def test_iteration_pin_honesty_invariants_are_required(self):
        for field, value in (('production_qualified', True), ('authorizes_execution', True),
                             ('no_postfresh_tuning', False), ('fixed_stopping_point_reached', False),
                             ('separate_repositories', False)):
            mutated = copy.deepcopy(self.pin)
            mutated[field] = value
            with self.subTest(pin_field=field):
                with self.assertRaises(ValueError):
                    verify_pin_honesty(mutated)

    def test_score_digest_must_match_the_retained_score_file(self):
        mutated = copy.deepcopy(self.pin)
        mutated['score_sha256'] = '0' * 64
        with self.assertRaises(ValueError):
            verify_score_binding(mutated, fleet_profile.ROOT / 'evidence/cascade-selective-v2/fresh-score.json')

    def test_selection_binding_names_the_measured_gate(self):
        module = importlib.import_module(self.profile.selection.module)
        self.assertEqual(self.pin['consumer_source']['sha256'][self.profile.selection.module.replace('.', '/') + '.py'],
                         __import__('hashlib').sha256(
                             (fleet_profile.ROOT / (self.profile.selection.module.replace('.', '/') + '.py')).read_bytes()
                         ).hexdigest())
        self.assertEqual(module.BASE_PROTOCOL['baselines'], self.profile.selection.baselines)
        self.assertTrue(callable(getattr(module, self.profile.selection.gate_function)))

    # -- fleet-llm-d consumables: reference-checked, never fabricated -------

    def test_fleet_manifest_matches_the_v1beta1_pool_contract(self):
        manifest = fleet_inference_pool_manifest(self.profile, home_fleet='research-fleet')
        self.assertEqual('fleet.llm-d.ai/v1beta1', manifest['apiVersion'])
        self.assertEqual('FleetInferencePool', manifest['kind'])
        self.assertEqual(self.profile.fleet_registration.pool_name, manifest['metadata']['name'])
        spec = manifest['spec']
        for required in ('model', 'placement', 'serving', 'homeFleet'):
            self.assertIn(required, spec)
        self.assertEqual('sdavl/selective-evidence-interpretation', spec['model']['name'])
        self.assertTrue(spec['model']['source'] and spec['model']['version'])
        self.assertEqual('research-fleet', spec['homeFleet'])
        self.assertIn(spec['infrastructureProvider'], ('ModelPlane', 'DirectAgent'))
        self.assertLessEqual(spec['placement']['minClusters'], spec['placement']['maxClusters'])
        # pkg/apis/fleet v1beta1 Go types consume serving.inferencePoolTemplate.spec.targetPorts.
        self.assertEqual(self.profile.fleet_registration.serving.target_ports,
                         spec['serving']['inferencePoolTemplate']['spec']['targetPorts'])
        self.assertEqual('inferencePool', spec['serving']['target'])

    def test_fleet_manifest_never_fabricates_authority_or_endpoints(self):
        manifest = fleet_inference_pool_manifest(self.profile, home_fleet='research-fleet')
        self.assertNotIn('authorizationRef', manifest['spec'])
        self.assertEqual([], urls(manifest))
        annotations = manifest['metadata']['annotations']
        self.assertEqual('false', annotations['sdavl.inference-pool/learn-implemented'])
        self.assertEqual('false', annotations['sdavl.inference-pool/authorizes-execution'])
        self.assertEqual('false', annotations['sdavl.inference-pool/production-qualified'])
        self.assertEqual('false', annotations['sdavl.inference-pool/live-endpoint-included'])

    def test_inference_provider_projection_matches_the_grid_contract(self):
        manifest = inference_provider_manifest(self.profile, grid_network='sdavl-grid')
        self.assertEqual('grid.praxis-proxy.io/v1alpha1', manifest['apiVersion'])
        self.assertEqual('InferenceProvider', manifest['kind'])
        spec = manifest['spec']
        for required in ('gridNetworkRef', 'providerKind', 'backendKind'):
            self.assertIn(required, spec)
        self.assertEqual('sdavl-grid', spec['gridNetworkRef'])
        self.assertEqual('External', spec['providerKind'])
        self.assertNotIn('endpoint', spec)
        self.assertEqual(self.profile.fleet_registration.model.name, spec['models'][0]['name'])
        self.assertEqual(self.profile.fleet_registration.model_capabilities, spec['models'][0]['capabilities'])

    def test_provider_set_member_matches_the_routing_contract(self):
        member = provider_set_member(self.profile)
        self.assertEqual({'name', 'modelName', 'physicalModel', 'modelSource',
                          'clusters', 'targetPorts', 'metricsEndpoint'}, set(member))
        self.assertEqual(self.profile.fleet_registration.pool_name, member['name'])
        self.assertEqual(self.profile.fleet_registration.model.name, member['modelName'])
        self.assertEqual(self.profile.fleet_registration.model.name, member['physicalModel'])
        self.assertEqual(self.profile.fleet_registration.model.source, member['modelSource'])
        self.assertEqual(self.profile.fleet_registration.serving.target_ports, member['targetPorts'])
        self.assertEqual([], member['clusters'])
        self.assertEqual('', member['metricsEndpoint'])

    def test_render_verifies_evidence_before_producing_documents(self):
        documents = render(home_fleet='research-fleet', namespace='fleet-llm-d', grid_network='sdavl-grid')
        self.assertEqual({'fleet-inference-pool.json', 'inference-provider-projection.json',
                          'provider-set-member.json', 'verification.json'}, set(documents))
        self.assertIs(False, documents['verification.json']['authorizes_execution'])
        mutated = copy.deepcopy(self.raw)
        mutated['evidence']['results']['cascade_correct'] = 31
        with self.assertRaises(ValueError):
            render(profile=FleetProfile.model_validate(mutated), home_fleet='research-fleet')

    def test_cli_writes_each_document_exactly_once(self):
        with tempfile.TemporaryDirectory(prefix='sdavl-fleet-profile-') as directory:
            output = Path(directory) / 'rendered'
            main(['--output-dir', str(output), '--home-fleet', 'research-fleet',
                  '--namespace', 'fleet-llm-d', '--grid-network', 'sdavl-grid'])
            for name in ('fleet-inference-pool.json', 'inference-provider-projection.json',
                         'provider-set-member.json', 'verification.json'):
                self.assertTrue((output / name).is_file(), name)
            with self.assertRaises(FileExistsError):
                main(['--output-dir', str(output), '--home-fleet', 'research-fleet'])


if __name__ == '__main__':
    unittest.main()
