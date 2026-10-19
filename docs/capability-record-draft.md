# Draft capability-record consumer

This page describes the original synthetic API. The separate [measured-pilot interface](portable-workflow-v1.md) has explicit signatures and receipt validation; it does not relabel these fixtures as measured evidence.

This is an experimental consumer-side schema, **not an agreed or implemented Fabric export**. Its `origin` is restricted to `synthetic_fixture` and its version explicitly includes `synthetic`. No production admission or evidence authentication is implemented.

The executable definitions are in `sdavl/capability_selection.py`; JSON Schema snapshots are in `contracts/`. Keep schema and behavior changes versioned and review producer/consumer compatibility before implementing a real bridge.

## Separate inputs

- A **task request** identifies an opaque task and rubric revision, subject digest, environment, sensitivity, input unit/size, additional requested concurrency and deadline. The document adapter supplies characters; another adapter can use tokens, bytes or items. Ground-truth answers never enter selection.
- A **capability record** binds a profile digest to the task/rubric and scope, an explicit quality state, exact evidenced load points, observation/expiry and a declared preference rank. Rank is not a monetary cost. This fixture schema does not carry a complete authenticated evaluation lineage.
- An **availability observation** binds the same profile/configuration/environment to a recent ready state, active request count and available slots. It is separate from qualification. The current experiment accepts observations up to thirty seconds old and requires timezone-qualified time.

The host supplies these inputs as trusted configuration and authored evidence for this experiment. Digests identify content; they do not prove source identity or correctness. A future real record requires producer authentication, report/reference bindings, revocation, policy scope and a documented trust boundary before admission can depend on it.

## Selection semantics

1. Reject malformed or duplicate/conflicting inputs. All policies use the same checks.
2. Require exact task, rubric, environment and input-unit matches; enforce sensitivity, quality and qualification validity.
3. Require current configuration-bound capacity and enough slots. Match existing active requests plus requested concurrency to an exact evidenced load point. Do not interpolate between tested points.
4. Apply the input-size and p95 screening conditions from that same point. A p95 below the requested deadline does not guarantee each answer meets it.
5. Choose the eligible profile with the lowest preference rank, breaking ties by identifier. Fixed-policy comparisons restrict the candidate set before the same gates run.
6. Return `selected`, `defer` or `abstain`, with explicit exclusion reasons. Missing matching qualification yields abstention; otherwise unavailable/unknown capacity yields deferral. A deferral does not enqueue anything.

Every result retains `authorizes_execution=false`, `profile_executed=false`, `capacity_reserved=false` and `queued=false`. Selection is a proposal. The separate document verifier rejects a late response even if the profile passed its p95 screen.

## Limits and future handoff

This is a snapshot decision, with no reservation or synchronization between concurrent selectors. It does not establish queue fairness, aggregate memory safety, throughput, mixed-input load behavior, failover or real autoscaling. Public/private labels are experimental scope labels, not authenticated data classification.

The separate [local admission experiment](admission-protocol-v1.md) can consume a selected proposal and reserve a dedicated SQLite-backed budget across cooperating processes. It rechecks the same synthetic scope plus a conservative envelope of every allowed occupancy level. It does not change selector outputs, authenticate these records, measure provider capacity or connect to a model. Reservation and dispatch intent remain separate from authorization and task verification.

Fabric reports currently use richer per-gate colors and keep operational eligibility false. Do not flatten those reports into `quality=passed` or invent load points. A future adapter must explicitly select compatible measurements, preserve unknown gates and source provenance, and be qualified on both sides. The experiment's record shapes identify questions that adapter must answer; they are not permission to infer missing answers.
