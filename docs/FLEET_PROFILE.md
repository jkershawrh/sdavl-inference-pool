# SDAVL fleet inference-pool profile — deployment readiness

This page records what the [fleet profile](../contracts/fleet-profile-v1.json) deploys, the
measured evidence it is bound to, its declared limits, and the concrete wiring steps into
[fleet-llm-d](https://github.com/jkershawrh/fleet-llm-d). It is a registration artifact: it
proposes a provider profile and never authorizes execution. Its engineering gate is
`fleet-profile-registration` (GREEN), and its status is recorded under
[What is implemented](gap-closure.md) in the current status.

## What the profile deploys

`sdavl.fleet-profile/v1` packages one measured capability — the Cascade selective-repair
selection from [cascade-selective-v2](cascade-selective-results-v2.md) — as a fleet-llm-d
consumable provider profile:

- **Identity:** a logical inference pool `sdavl-selective-evidence-interpretation` serving the
  model name `sdavl/selective-evidence-interpretation` at version `cascade-selective-v2`. The
  pool is logical, matching this repository's model: capabilities serve workloads without
  moving a model to each application.
- **Selection behavior:** escalate to the interpretation model unless every original record in
  a four-record bundle independently matches the anchored terminal-evidence grammar for its
  exact entity and all four frozen baselines agree on all record states; any pipeline error,
  unrecognized record or disagreement escalates (fail open). The deterministic policy reducer
  resolves routes; interpretation never executes workload actions. The bound implementation is
  `sdavl.cascade_selective_v2.select`, pinned byte-identical to the measured revision by the
  retained [iteration pin](../evidence/cascade-selective-v2/iteration-pin.json).
- **Registration documents:** `python -m sdavl.fleet_profile --output-dir DIR` verifies the
  evidence binding first, then renders exactly four files: the `FleetInferencePool` manifest
  (fleet.llm-d.ai/v1beta1), an `InferenceProvider` projection
  (grid.praxis-proxy.io/v1alpha1), the `routing.FleetPoolInfo` provider-set member, and the
  verification report. Nothing is written when verification fails.

## Measured evidence basis

The profile declares, and [`verify_evidence`](../sdavl/fleet_profile.py) checks against the
retained files before any document is produced:

| Measure | Cascade (selective) | Always-LLM |
| --- | --- | --- |
| Correct bundles | 32/32 | 31/32 |
| Model calls | 20 | 32 |
| Avoided calls | 12 (37.5% on this designed synthetic cohort) | — |

Gate colors are bound in both directions: the profile's typed model only parses the measured
colors (scoped retention, evidence safety and policy enforcement **GREEN**; inference
necessity, business value, scale, production and learning **AMBER**), and the runtime check
compares them against the retained [fresh score](../evidence/cascade-selective-v2/fresh-score.json).
The evidence is one designed synthetic 32-case cohort with independent blinded AI review —
not human or production ground truth, not population noninferiority, and not a production
savings estimate. The measured interpretation binding was profile `rac-qwen3-4b-cpu-pilot-v1`
(model `qwen3-4b-instruct-2507-cpu`), disclosed in the profile's evidence block. Hashes bind
files, not independent producer identity.

## Declared limits

These are enforced by the profile's typed contract — a profile claiming otherwise does not
parse — and repeated as annotations on every rendered manifest:

- `learn_implemented: false` — the SDAVL Learn phase is not implemented: no connected
  learning loop, no automatic promotion, no model training. This is Phase 3 work, not a
  blocker for deploying what is measured.
- `authorizes_execution: false` — selection outputs remain proposals; no registration grants
  execution authority.
- `production_qualified: false` and `capacity_or_scale_claim: false` — no measured capacity,
  concurrency, tenant-fairness or scale evidence exists for this profile.
- `live_endpoint_included: false` — no live serving endpoint exists in this repository;
  binding a runtime to the declared target port is an operator step.

## The fleet-llm-d provider model (as consumed, reference-only)

fleet-llm-d was studied, not modified. Its provider set flows through these public surfaces,
all of which the profile targets without requiring any fleet-llm-d change:

1. **`FleetInferencePool`** (fleet.llm-d.ai, v1alpha1 served + v1beta1 storage) declares a
   model's fleet-wide deployment intent: `model{name,source,version}`, `placement`,
   `serving{target, inferencePoolTemplate{spec{targetPorts}}}`, `homeFleet`,
   `infrastructureProvider` (ModelPlane|DirectAgent) and, for actuation, an
   `authorizationRef` EAK grant with audience `fleet-llm-d`. The controller's CRD watcher
   polls these resources into its pool repository.
2. **`routing.FleetPoolInfo`** — each pool becomes a provider-set member
   `{Name, ModelName, PhysicalModel, ModelSource, Clusters, TargetPorts, MetricsEndpoint}`
   that exactly one routing adapter receives via `RoutingProvider.Sync`.
3. **`RoutingProvider`** — `praxis` is the validated default (`llm-d-router` is beta). The
   Praxis Grid CRD translator renders each pool as a **`grid.praxis-proxy.io/v1alpha1
   InferenceProvider`** with `providerKind` (InCluster|Remote|External), `backendKind`,
   `endpoint`, `models[{name, capabilities, contextWindow}]`, `metricsConfig` and
   `siteSelector`, applied server-side to the grid namespace (enabled by `GRID_NETWORK`).

## Wiring steps

On a fleet-llm-d deployment (chart profile `standalone-dev`/`hub`/`spoke`, or the Kustomize
overlays; controller `routingProvider: praxis`):

1. Render the documents:
   `python -m sdavl.fleet_profile --output-dir DIR --home-fleet YOUR_FLEET --namespace fleet-llm-d --grid-network YOUR_GRID`.
   Verification of the retained evidence runs first and fails closed.
2. Apply `fleet-inference-pool.json` (`kubectl apply -f`). The manifest is v1beta1 — the
   storage version whose `spec` preserves unknown fields, and the version whose `homeFleet`
   and (for actuation) EAK `authorizationRef` requirements are explicit. The controller's
   watcher reconciles it into the pool repository and the next grid sync passes it to the
   routing provider as a `FleetPoolInfo`, which the Praxis translator renders as an
   `InferenceProvider` — compare with the rendered projection file.
3. Bind the operator-side prerequisites, in order: a serving runtime for the selection
   behavior on the declared target port (fleet's own agent model already refuses to count
   unproven readiness as live provider evidence); a `PlacementPolicy`/`FleetRoutingPolicy`
   if the fleet requires them; a metrics endpoint if the grid's `metricsConfig` is wanted;
   and an EAK grant (audience `fleet-llm-d`) before any actuation is requested. None of
   these is fabricated by the profile.
4. `inference-provider-projection.json` can instead be applied directly to a Praxis Grid
   that admits providers out-of-band; it is labeled as a reference projection of the
   fleet-translated resource. The fleet-native path above is preferred because fleet-llm-d
   owns admission and authorization.

## Implemented here vs documented as proposed

Implemented in this repository: the versioned profile contract, the typed honesty model, the
evidence verification (iteration-pin honesty invariants, 46 consumer-source digests, score
digest, declared-results and gate-color drift checks), the three registration renderings, the
CLI, and 20 first-run-RED component tests with a rubric gate (`fleet-profile-registration`).

Proposed for fleet-llm-d, deliberately **not** made (reference-only repo):

- **CRD/Go shape divergence:** the v1alpha1 CRD schema nests serving ports as
  `inferencePoolTemplate.targetPorts`, while the controller's Go types (and its own tests)
  consume `inferencePoolTemplate.spec.targetPorts`. The rendered manifest follows the Go
  consumption path and uses v1beta1 (whose `spec` preserves unknown fields), but a fleet-side
  schema reconciliation would remove the trap for v1alpha1 writers.
- **Selection-aware routing adapter:** making SDAVL's selection the fleet's routing provider
  itself would require a new `ProviderName` in fleet-llm-d. Until then the profile registers
  SDAVL as an External provider *behind* the existing adapters, which is the honest fit for
  a proposal-only selection layer.
- **Capability vocabulary:** `models[].capabilities` is free-form; a shared vocabulary for
  selection-style providers (e.g. `evidence-state-interpretation`) would make eligibility
  matching less ad hoc.

## What Phase 3 adds

The connected Learn phase (the README roadmap's "Learning that transfers" item; gap-closure
product gate 4): candidate lessons evaluated on fresh cases before
any promotion, with evaluation data separate from tuning. When that lands with retained
learning-transfer evidence, the profile's `learn_implemented` flag flips — which requires a
new profile version, since `sdavl.fleet-profile/v1` types the flag as `false` — along with a
declared promotion policy and its evidence binding. Nothing in the current registration
pretends toward it.

## Honest deployability statement

The registration is deployable today: the profile, its evidence binding and its rendered
manifests are complete, tested and fail-closed, and they consume only fleet-llm-d's existing
public surfaces. What is deployable is the *measured selective-repair selection* as a
provider profile. What is not deployable — and is declared as such on every artifact — is a
live serving endpoint, execution authority, capacity or scale qualification, and the Learn
phase. Two further honest notes: (1) the evidence is a designed synthetic cohort, so fleet
operators must treat routing eligibility, not workload prevalence, as what it establishes;
(2) the fourteen pre-existing test failures this profile was committed alongside (eight
`test_arf_handoff_fixture` digest mismatches and six `test_validation_outcomes` collector
assertions, both committed ahead of their repairs) were repaired on December 9, 2026 —
[collector-integrity-repair-v1](../evidence/collector-integrity-repair-v1/record.json) retains
the complete passing 443-test validation, engineering and process GREEN, product gates
unchanged AMBER — so the repository-wide engineering aggregate is GREEN from that repair
onward; the `fleet-profile-registration` gate was GREEN throughout.
