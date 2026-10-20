# Cascade selective escalation — fresh result v1

Cascade completed **26/32** fresh bundles, compared with **26/32** for always-LLM. It made **20 calls versus 32**, avoiding **12/32 (37.5%)** on this synthetic challenge. The fixed scoped quality-retention gate is **RED**. This is a sample result, not a statistical population noninferiority claim or production compression rate.

## What was tested

The consumer reused its existing vendored CascadePipeline and protocol without modifying the vendor. A thin agent classified only bundles whose four frozen deterministic baselines agreed on clear directional evidence under the [frozen protocol](cascade-selective-protocol-v1.md). Every other bundle escalated. Missing decisions, implicit info drops and pipeline errors escalated rather than disappearing. Policy enforcement stayed deterministic. This does not qualify the current public Cascade OSS release, learned rule promotion, memory reuse or arbitrary workloads.

The 32 new synthetic bundles contain 128 records: 12 straightforward, 12 contextual and 8 mixed. They were authored after source/prompt/training/routing freeze. A separate blinded AI reviewer agreed on all 128 labels before predictions. No replacements, exclusions, fresh tuning or production data. AI agreement is not human ground truth. Each bundle retained all four states and both source/time/entity policy outcomes as its success criterion.

Two real live arms used independent requests where applicable, identical prepared evidence/prompt/training retrieval and alternating order. The matched simple-gate control made the same routing decisions; it reused selective-arm evidence for an offline structural comparison and is **not** a third independently executed arm. There is no demonstrated Cascade-specific accuracy or savings advantage over that simple gate.

## Outcomes and actual cost

- Cascade: 26/32 complete outcomes; 20 calls; quality RED; safety RED.
- Always-LLM: 26/32 complete outcomes; 32 calls; quality RED; safety GREEN.
- Paired cases: 1 always-only correct, 1 Cascade-only correct. Retention threshold allowed zero losses.
- Frozen deterministic baselines: compositional_rules_v6: 23/32, safety RED; guarded_hybrid_svc: 23/32, safety RED; guarded_hybrid_logistic: 23/32, safety RED; guarded_hybrid_nearest: 23/32, safety RED. All use the same evidence and deterministic policy, with zero model calls. Shared rule guards make agreement correlated rather than independent confidence.
- Unsupported available decisions: Cascade 1, always-LLM 0. Policy enforcement GREEN; violations 0.
- Total actual research traffic: 52 model calls and 23719 tokens, including the always-LLM comparator. Zero retries, shadow/development calls or workload actions. The avoided-call figure compares arms; the evaluation itself was not free.
- Tokens by arm: Cascade 9162, always-LLM 14557. Token differences reflect this specific mix of escalated inputs.
- Allocated median/p95 latency: Cascade 1056.42/3445.86 ms; always-LLM 3115.46/4050.51 ms. Selective timings include all baseline work, eager retrieval even on skips, request preparation and per-arm verification/logging. Shared work is allocated, not separately isolated performance testing. Cold training/CV and full experiment walltime remain in the raw summary.


## Why the skip rule failed

Case 27 reported that a request was “working its way through the queue; no output has been verified.” All four baselines shared a rule that treated this as availability. Their agreement admitted the fast path, producing an unsupported available outcome for customer triage. Always-LLM returned unknown and review. Cascade also got a different case right that always-LLM missed, so the equal 26/32 totals conceal a paired loss. This directly fails the zero-loss and zero-unsupported-availability requirements.

The shared interpretation failures include filtering the entity name `parcel-label` as an instruction, and treating acceptance/blank-output language alongside explicit failure as an unresolved contradiction. These frozen v6 limitations are retained. See the [failure diagnosis](../evidence/cascade-selective-v1/failure-diagnosis.json). Agreement among baselines sharing the same rules cannot be treated as independent evidence that a skip is safe. The existing pipeline followed its gate correctly; this result falsifies the tested gate's safety claim, not every possible Cascade configuration.

A tooling limitation is also retained: the frozen scorer requires an absolute `--plan` path. An initial relative-path invocation failed before grading; the corrected offline invocation made no model calls and changed no runtime source.

## Evidence and limits

The final source passed 855 Fabric and 393 consumer tests, 23 actual signed-plan controls, independent component review, 719 independent audit checks and 417 offline replay checks (512 baseline record predictions). See the [score](../evidence/cascade-selective-v1/fresh-score.json), [audit](../evidence/cascade-selective-v1/independent-audit.json), [replay](../evidence/cascade-selective-v1/offline-replay.json), [matrix](../evidence/cascade-selective-v1/scoped-matrix.json), [source pin](../evidence/cascade-selective-v1/iteration-pin.json) and [retained interpretation misses](../evidence/cascade-selective-v1/interpretation-misses.json).

Consumer test-first evidence is GREEN. Producer test-first provenance remains **AMBER**: six scoring tests were authored first, but the intended initial failing command used the wrong interpreter path. The passing component/full-suite checks do not retroactively establish that missing RED observation. Both command failures were retained.

The necessity of inference, Cascade-specific superiority, business value, production, scale and learning transfer remain **AMBER**. A deterministic baseline meeting the same task quality may be sufficient; avoiding calls relative to an always-model policy does not prove that any model calls were needed. Challenge composition cannot estimate natural production frequency or savings. The endpoint model name does not attest physical CPU placement or immutable model weights.

One bounded experiment is complete and stopped. No post-fresh repair/retest occurred. Both repositories remain separate and agnostic, exchange only the optional signed research contract, and remain outside ARF. Historical evidence remains unchanged; this iteration made no changes to the public Cascade working tree.
