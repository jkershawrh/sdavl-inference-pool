"""Render the measured selective-repair selection as a fleet-llm-d provider profile.

A registration proposes a provider profile; it never authorizes execution,
fabricates an endpoint or establishes capacity. The retained cascade-selective-v2
evidence and its iteration pin are verified before any document is produced.
fleet-llm-d is consumed as an unmodified reference (CRD and Go contracts); this
module renders what its existing public surfaces already accept.
"""
import argparse
from pathlib import Path
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr

from .support_routing import file_sha, read, write_new

ROOT = Path(__file__).resolve().parents[1]
PROFILE_PATH = ROOT / 'contracts/fleet-profile-v1.json'
FLEET_API_VERSION = 'fleet.llm-d.ai/v1beta1'
GRID_API_VERSION = 'grid.praxis-proxy.io/v1alpha1'


class Contract(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True)


class Selection(Contract):
    policy: StrictStr = Field(min_length=1)
    module: Literal['sdavl.cascade_selective_v2']
    gate_function: Literal['select']
    fail_open: Literal[True]
    baselines: List[StrictStr] = Field(min_length=1)
    behavior: StrictStr = Field(min_length=1)


class MeasuredProfileBinding(Contract):
    profile_id: StrictStr = Field(min_length=1)
    model: StrictStr = Field(min_length=1)


class Results(Contract):
    cases: StrictInt = Field(gt=0)
    cascade_correct: StrictInt = Field(ge=0)
    always_llm_correct: StrictInt = Field(ge=0)
    cascade_calls: StrictInt = Field(ge=0)
    always_llm_calls: StrictInt = Field(ge=0)
    calls_avoided: StrictInt = Field(ge=0)


class GateColors(Contract):
    """Only the measured colors parse; GREEN is impossible where evidence is AMBER."""
    scoped_retention_gate: Literal['GREEN']
    avoided_calls_gate: Literal['GREEN']
    policy_enforcement_gate: Literal['GREEN']
    inference_necessity_gate: Literal['AMBER']
    business_value_gate: Literal['AMBER']
    scale_gate: Literal['AMBER']
    production_gate: Literal['AMBER']
    learning_gate: Literal['AMBER']


class Evidence(Contract):
    experiment_id: Literal['cascade-selective-v2']
    iteration_pin: StrictStr = Field(min_length=1)
    score: StrictStr = Field(min_length=1)
    protocol: StrictStr = Field(min_length=1)
    measured_profile_binding: MeasuredProfileBinding
    results: Results
    gate_colors: GateColors
    evidence_sha256: Dict[StrictStr, StrictStr] = Field(min_length=1)
    scope_note: StrictStr = Field(min_length=1)


class Limits(Contract):
    """Declared-not-implemented stays unparsable as implemented."""
    learn_implemented: Literal[False]
    authorizes_execution: Literal[False]
    production_qualified: Literal[False]
    live_endpoint_included: Literal[False]
    capacity_or_scale_claim: Literal[False]
    declared_gaps: List[StrictStr] = Field(min_length=1)


class ModelIdentity(Contract):
    name: StrictStr = Field(min_length=1)
    source: StrictStr = Field(min_length=1)
    version: StrictStr = Field(min_length=1)


class Serving(Contract):
    target: Literal['inferencePool']
    target_ports: List[StrictInt] = Field(min_length=1)


class FleetRegistration(Contract):
    fleet_api_version: Literal[FLEET_API_VERSION]
    grid_api_version: Literal[GRID_API_VERSION]
    pool_name: StrictStr = Field(min_length=1)
    home_fleet_example: StrictStr = Field(min_length=1)
    model: ModelIdentity
    serving: Serving
    infrastructure_provider: Literal['ModelPlane', 'DirectAgent']
    provider_kind: Literal['InCluster', 'Remote', 'External']
    backend_kind: StrictStr = Field(min_length=1)
    model_capabilities: List[StrictStr] = Field(min_length=1)
    prerequisites: List[StrictStr] = Field(min_length=1)


class Wiring(Contract):
    provider_set_path: StrictStr = Field(min_length=1)
    routing_providers: List[StrictStr] = Field(min_length=1)
    reference_only: StrictStr = Field(min_length=1)


class FleetProfile(Contract):
    schema_version: Literal['sdavl.fleet-profile/v1']
    profile_id: StrictStr = Field(min_length=1)
    task_kind: StrictStr = Field(min_length=1)
    rubric_revision: StrictStr = Field(min_length=1)
    selection: Selection
    evidence: Evidence
    limits: Limits
    fleet_registration: FleetRegistration
    wiring: Wiring


def load_profile(path: Optional[Path] = None) -> FleetProfile:
    return FleetProfile.model_validate(read(path or PROFILE_PATH))


def verify_pin_honesty(pin: dict) -> None:
    """The retained run must still declare its own bounded, separate, stopped state."""
    for field in ('production_qualified', 'authorizes_execution'):
        if pin.get(field) is not False:
            raise ValueError('Iteration pin must retain ' + field + '=false')
    for field in ('no_postfresh_tuning', 'fixed_stopping_point_reached', 'separate_repositories'):
        if pin.get(field) is not True:
            raise ValueError('Iteration pin must retain ' + field + '=true')


def verify_consumer_sources(pin: dict, root: Path = ROOT) -> int:
    """The packaged selection behavior stays byte-identical to the measured revision."""
    sources = (pin.get('consumer_source') or {}).get('sha256')
    if not isinstance(sources, dict) or not sources:
        raise ValueError('Iteration pin has no consumer source binding')
    for name, expected in sorted(sources.items()):
        path = Path(root) / name
        if not path.is_file():
            raise ValueError('Consumer source missing: ' + name)
        if file_sha(path) != expected:
            raise ValueError('Consumer source drift: ' + name)
    return len(sources)


def verify_score_binding(pin: dict, score_path: Path) -> None:
    if file_sha(score_path) != pin.get('score_sha256'):
        raise ValueError('Retained score does not match the iteration pin')


def verify_declared_results(profile: FleetProfile, score: dict) -> None:
    results = profile.evidence.results
    if (results.cases != len(score.get('per_case', []))
            or results.cases != score['completed']['cascade']
            or results.cases != score['completed']['always_llm']):
        raise ValueError('Declared case count drift')
    for field, expected in (('cascade_correct', score['correct']['cascade']),
                            ('always_llm_correct', score['correct']['always_llm']),
                            ('cascade_calls', score['calls']['cascade']),
                            ('always_llm_calls', score['calls']['always_llm']),
                            ('calls_avoided', score['calls_avoided'])):
        if getattr(results, field) != expected:
            raise ValueError('Declared result drift: ' + field)
    for field, color in profile.evidence.gate_colors.model_dump().items():
        if score.get(field) != color:
            raise ValueError('Declared gate color drift: ' + field)


def verify_file_digests(mapping: Dict[str, str], root: Path = ROOT) -> int:
    if not mapping:
        raise ValueError('No evidence file digests declared')
    for name, expected in sorted(mapping.items()):
        path = Path(root) / name
        if not path.is_file():
            raise ValueError('Evidence file missing: ' + name)
        if file_sha(path) != expected:
            raise ValueError('Evidence file drift: ' + name)
    return len(mapping)


def verify_evidence(profile: Optional[FleetProfile] = None, root: Path = ROOT) -> dict:
    """Fail closed on any drift between the profile and the retained measurement."""
    profile = profile or load_profile()
    root = Path(root)
    pin = read(root / profile.evidence.iteration_pin)
    score = read(root / profile.evidence.score)
    protocol = read(root / profile.evidence.protocol)
    verify_pin_honesty(pin)
    if (profile.evidence.experiment_id != protocol['experiment_id']
            or profile.rubric_revision != protocol['schema_version']):
        raise ValueError('Profile does not bind the retained experiment protocol')
    sources = verify_consumer_sources(pin, root)
    verify_score_binding(pin, root / profile.evidence.score)
    verify_declared_results(profile, score)
    files = verify_file_digests(profile.evidence.evidence_sha256, root)
    return {'profile_id': profile.profile_id,
            'experiment_id': profile.evidence.experiment_id,
            'iteration_pin_honesty': True,
            'consumer_sources_verified': sources,
            'results_verified': True,
            'gate_colors_verified': True,
            'evidence_files_verified': files,
            'authorizes_execution': False,
            'boundary': 'Local source-bound verification of retained files; hashes bind files, '
                        'not independent producer identity, and no grade authorizes execution.'}


def fleet_inference_pool_manifest(profile: FleetProfile, home_fleet: str,
                                  namespace: str = 'fleet-llm-d',
                                  infrastructure_provider: Optional[str] = None) -> dict:
    """FleetInferencePool v1beta1: the registration that joins the provider set.

    Required fields follow the fleet.llm-d.ai/v1beta1 CRD and the controller's
    Go consumption path (serving.inferencePoolTemplate.spec.targetPorts). No
    authorizationRef, endpoint or capacity claim is fabricated.
    """
    registration = profile.fleet_registration
    return {
        'apiVersion': registration.fleet_api_version,
        'kind': 'FleetInferencePool',
        'metadata': {
            'name': registration.pool_name,
            'namespace': namespace,
            'labels': {
                'app.kubernetes.io/part-of': 'sdavl-inference-pool',
                'fleet.llm-d.ai/use-case': profile.task_kind,
            },
            'annotations': {
                'sdavl.inference-pool/profile-schema': profile.schema_version,
                'sdavl.inference-pool/evidence-experiment': profile.evidence.experiment_id,
                'sdavl.inference-pool/learn-implemented': 'false',
                'sdavl.inference-pool/authorizes-execution': 'false',
                'sdavl.inference-pool/production-qualified': 'false',
                'sdavl.inference-pool/live-endpoint-included': 'false',
                'sdavl.inference-pool/evidence-scope': 'cascade-selective-v2-designed-synthetic-cohort',
                'sdavl.inference-pool/placement-policy': 'operator-bound; none declared by this profile',
            },
        },
        'spec': {
            'model': {'name': registration.model.name,
                      'source': registration.model.source,
                      'version': registration.model.version},
            'placement': {'minClusters': 1, 'maxClusters': 1},
            'serving': {
                'target': registration.serving.target,
                'inferencePoolTemplate': {'spec': {'targetPorts': list(registration.serving.target_ports)}},
            },
            'homeFleet': home_fleet,
            'infrastructureProvider': infrastructure_provider or registration.infrastructure_provider,
        },
    }


def inference_provider_manifest(profile: FleetProfile, grid_network: str) -> dict:
    """InferenceProvider projection: what the Praxis translator renders from the pool.

    This documents the grid.praxis-proxy.io/v1alpha1 shape the validated Praxis
    routing path produces. The endpoint is omitted: no live endpoint exists.
    """
    registration = profile.fleet_registration
    return {
        'apiVersion': registration.grid_api_version,
        'kind': 'InferenceProvider',
        'metadata': {
            'name': registration.pool_name,
            'labels': {'fleet.llm-d.ai/managed-by': 'fleet-controller'},
            'annotations': {
                'sdavl.inference-pool/profile-schema': profile.schema_version,
                'sdavl.inference-pool/projection': 'reference projection of the fleet-translated resource',
            },
        },
        'spec': {
            'gridNetworkRef': grid_network,
            'providerKind': registration.provider_kind,
            'backendKind': registration.backend_kind,
            'models': [{'name': registration.model.name,
                        'capabilities': list(registration.model_capabilities)}],
        },
    }


def provider_set_member(profile: FleetProfile, clusters: Optional[List[str]] = None,
                        metrics_endpoint: str = '') -> dict:
    """The routing.FleetPoolInfo member this pool contributes to the provider set.

    Keys mirror the Go adapter contract consumed by RoutingProvider.Sync
    (Name, ModelName, PhysicalModel, ModelSource, Clusters, TargetPorts,
    MetricsEndpoint) so a fleet integrator can pre-verify the projection.
    """
    registration = profile.fleet_registration
    return {
        'name': registration.pool_name,
        'modelName': registration.model.name,
        'physicalModel': registration.model.name,
        'modelSource': registration.model.source,
        'clusters': list(clusters or []),
        'targetPorts': list(registration.serving.target_ports),
        'metricsEndpoint': metrics_endpoint,
    }


def render(profile: Optional[FleetProfile] = None, home_fleet: Optional[str] = None,
           namespace: str = 'fleet-llm-d', grid_network: str = 'sdavl-grid') -> dict:
    """Verify the evidence binding first; only then produce registration documents."""
    profile = profile or load_profile()
    verification = verify_evidence(profile)
    home_fleet = home_fleet or profile.fleet_registration.home_fleet_example
    return {
        'fleet-inference-pool.json': fleet_inference_pool_manifest(
            profile, home_fleet=home_fleet, namespace=namespace),
        'inference-provider-projection.json': inference_provider_manifest(
            profile, grid_network=grid_network),
        'provider-set-member.json': provider_set_member(profile),
        'verification.json': verification,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True, type=Path,
                        help='New directory for the rendered registration documents.')
    parser.add_argument('--home-fleet', help='Fleet identity for spec.homeFleet (default: profile example).')
    parser.add_argument('--namespace', default='fleet-llm-d', help='Namespace for the pool manifest.')
    parser.add_argument('--grid-network', default='sdavl-grid', help='GridNetwork name for the provider projection.')
    args = parser.parse_args(argv)
    documents = render(home_fleet=args.home_fleet, namespace=args.namespace,
                       grid_network=args.grid_network)
    args.output_dir.mkdir(parents=True, exist_ok=False)
    for name, document in documents.items():
        write_new(args.output_dir / name, document)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
