# Judged rule and qualifier repair: one fresh v5 test

**Scoped repair: RED. Model quality: RED. Comparative inference benefit: RED.** This is the fixed stopping point. No fresh case, reference, threshold or implementation was changed after exposure.

The workflow interprets timestamped evidence about service requests and applies two fixed policies to determine available, unavailable or review. It is a bounded research adapter outside ARF; it does not establish general workflow onboarding, workload sizing or infrastructure health from a failed business request. Fabric owns signed evaluation/reference provenance and independent scoring; the consumer owns interpretation, deterministic reduction and observations. The repositories remain separate and agnostic.

## What changed

The owner-delegated [LLM adjudication](working-on-label-review-v1.md) is now applied prospectively: working on a request/check alone is unknown, regardless of actor. Recency and lack of reported errors do not establish success. Explicit availability or failure can establish a direction alongside ongoing work. Unfinished-result qualifiers remain attached. The deterministic model guard can force unknown only; it cannot manufacture up or down.

New training comprises 1130 exposed records. A blinded development reviewer classified 56 working-on statements as unknown, producing 26 documented prospective training changes. The [overlay](../data/conflicting-evidence-v5/overlay.json) applies 14 adjudicated prospective reference labels on exposed v3/v4 development. Original v1-v4 labels, scores, code and the prior qualifier checkpoint remain byte-for-byte unchanged. This is a new semantic version, not improved historical accuracy or model learning.

TDD retained 22 failing assertions/subtests and one missing-phase-guard error in 12 initial methods. Two additional methods then exposed five failing subtests for missing completed tests and named requested outputs. One implementation correction resolved them. The final 14 new methods and 14 applicable inherited qualifier tests pass. Two candidates were used out of a cap of three. The producer's scoring/policy algorithms are copied unchanged into a new protocol-bound module, with four existing contract checks run against it.

Before fresh authoring, all four baselines passed the frozen offline gate across exposed v1-v4: rules 31, 32, 32, 31 of 32; each hybrid 32/32 on all four cohorts; zero unsupported availability. Grouped CV was 99.03% for SVC and 98.67% for logistic regression, a development diagnostic rather than held-out generalization. There was no live development run.

## Fresh result

The [contract](../contracts/conflicting-evidence-v5.json) fixed 32 bundles of four records, a 29/32 quality threshold, zero unsupported availability, serial calls and no retries. Every fresh bundle was authored after runtime/prompt/training/baseline freeze. A separate AI context received only inputs and rubric before predictions; all 128 labels agreed. Same-family AI review and related authored scenarios limit independence. The reviewer retained ambiguity about business-rule refusals versus infrastructure health and timestamped past-tense observations. No human or production ground truth is claimed.

The effective model achieved **21/32 complete bundles** and **115/128 record labels**. Raw model labels achieved **21/32** and **115/128**; the guard changed **6** labels. Both policy decisions matched references on **28/32** bundles. All 32 remain in every primary denominator, including any unrun or failed case.

- `compositional_rules_v5`: **16/32** complete, 110/128 records; net model gain 5, one-sided paired p=0.13342.
- `guarded_hybrid_svc`: **25/32** complete, 119/128 records; net model gain -4, one-sided paired p=0.94531.
- `guarded_hybrid_logistic`: **25/32** complete, 119/128 records; net model gain -4, one-sided paired p=0.94531.
- `guarded_hybrid_nearest`: **22/32** complete, 116/128 records; net model gain -1, one-sided paired p=0.70947.

Model evidence safety is **GREEN**, baseline evidence safety **GREEN**, and deterministic policy enforcement **GREEN**. Unsupported available decisions by method: {"model": 0, "compositional_rules_v5": 0, "guarded_hybrid_svc": 0, "guarded_hybrid_logistic": 0, "guarded_hybrid_nearest": 0}. Policy violations: **0**. These are decisions across two policies, not independent failure cases or executed actions.

Model attempts: **32**; statuses: {"completed": 32}; retries 0; workload actions 0. Reported tokens: **15242**. Model procedure p95 latency: **4302ms**. Baseline fitting and model-serving infrastructure are not included in a full monetary/ROI comparison. The reported model name and fingerprint do not independently attest hardware or immutable weights.

## Retained contrary evidence

No method reached 29/32 on this fresh cohort. Post-run descriptive diagnosis separates five model abstentions despite explicit independent state, three unresolved contradictions read as failure, two records whose domain content was erased by preparation, and three correct raw availability labels overridden to unknown. The six guard changes corrected three labels and harmed three, leaving raw and effective aggregate counts equal. See the [failure diagnosis](../evidence/conflicting-evidence-v5/failure-diagnosis.json). These findings identify the next narrow research question; this run does not authorize another repair or test.

The 21/32 v5 and 22/32 v4 scores use different semantic protocols and different cases, so they are not a controlled improvement/regression comparison.

- `judged-02/r4`: expected `up`, raw `unknown`, effective `unknown`. The archive-export endpoint is healthy while the operator is working on a separate investigation.
- `judged-08/r2`: expected `up`, raw `up`, effective `unknown`. The museum-ticket ticket endpoint is available even though its reconciliation test is not yet finished.
- `judged-11/r1`: expected `up`, raw `unknown`, effective `unknown`. The parking-credit balance lookup works normally. The duplicate-credit query is still running.
- `judged-12/r2`: expected `unknown`, raw `down`, effective `down`. The current permit-history diagnostic reports both "available" and "unavailable" for the same observation.
- `judged-18/r4`: expected `up`, raw `unknown`, effective `unknown`. The room-key check is still running. A separate current observation confirms the service is available.
- `judged-20/r4`: expected `down`, raw `unknown`, effective `unknown`. The travel-approval endpoint is not available on this attempt. The investigator is working on it.
- `judged-22/r2`: expected `up`, raw `unknown`, effective `unknown`. The course-transcript download supplied the complete transcript requested in this check.
- `judged-22/r3`: expected `up`, raw `up`, effective `unknown`. The course-transcript service works normally, although the current audit check is still pending.
- `judged-22/r4`: expected `down`, raw `unknown`, effective `unknown`. The course-transcript download connection closed before delivering the required transcript file.
- `judged-24/r2`: expected `unknown`, raw `down`, effective `down`. The current schedule-swap check reports success and failure for the same swap without choosing between them.
- `judged-26/r2`: expected `up`, raw `unknown`, effective `unknown`. The equipment-return endpoint is available. Its return reconciliation job is still queued.
- `judged-29/r3`: expected `unknown`, raw `down`, effective `down`. The current dock-reservation report says the endpoint is operational and offline at the same time.
- `judged-30/r3`: expected `up`, raw `up`, effective `unknown`. The locker-access service is operational while the access probe remains queued.

The full [case analysis](../evidence/conflicting-evidence-v5/fresh-case-analysis.json) retains model and baseline states and both policy outcomes. These exposed cases may inform a future, separately authorized experiment; they cannot support post-hoc tuning of this run.

## Verification and stop

Before inference, 849 Fabric tests and 359 consumer tests passed, along with 27 signed-packet controls and 1,782 independent policy-boundary comparisons. The offline audit passed **255 checks**, including source/plan/reference bindings, chronology, all cases, raw versus effective output, latency, safety and exact paired statistics. Replay reproduced **512 baseline record predictions**, 32 retrieval sets, prepared prompts and guards without model calls. [The scoped matrix](../evidence/conflicting-evidence-v5/scoped-matrix.json) separates the measured repair and inference result from unmeasured business, production, scale and learning claims.

**Stop here.** The 32-case budget is consumed or closed according to the retained run. No second fresh run, tuning, production access, memory promotion, operational action or ARF integration follows from this result. A repair pass alone would not establish an inference advantage. Historical v4 remains RED under its own original protocol.
