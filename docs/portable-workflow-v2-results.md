# Portable document workflow v2: bounded onboarding passed

Measured October 19, 2026. **GREEN for this assisted engineering pilot:** Fabric completed **24/24** valid-input qualification responses at the declared client loads; Workload-Side Inference then completed **12/12** separate workflow inputs correctly: **eight verified model extractions and four deterministic reviews with zero model calls on those four inputs**. There were no retries, workload actions or application-host changes.

The complete path ran outside any application host: document intake → exact input constraints → signed evidence admission → eligible model selection → bounded inference → independent source verification → retained accepted/review disposition. Both repositories remain independently runnable and communicate only through an explicit file packet. One configured candidate was evaluated; this is not a multi-model optimization comparison.

## What changed after v1

[V1 remains RED at 18/24](portable-workflow-v1-results.md). Its failed signed record was authenticated and refused by the consumer without any model call. The model incorrectly extracted three malformed documents at both load levels. All original responses and the unused v1 execution cohort remain preserved.

V2 qualifies a narrower valid-input extraction task. Deterministic checks handle missing, duplicate, invalid and wrong-type source fields before model access. V2 also uses a revised prompt and new fictional documents; its higher score is not a like-for-like quality improvement on v1. Several parts changed, so this run does not isolate a causal contribution or establish model learning. The model still has to return correct values for every eligible input; source verification rejects fabricated answers.

The [v2 protocol](portable-workflow-v2.md), thresholds, cases, source and public issuer were committed before the live run. The new inputs were authored after examining v1 failure categories. They were fresh to this target model, but are not independent human labels or a representative population sample.

## Observations

- Qualification retained all **24 calls**: 12 unique valid documents at each exact client in-flight level, 1 and 2. Both levels passed 12/12 within the fixed 30-second limit.
- Sample response p95: **5,252 ms** at client concurrency 1 and **8,813 ms** at concurrency 2. Maximum observed input size: **1,683 characters**. These are observed points, not interpolation or exhaustive coverage of every input below that size.
- Workflow execution retained all **12 outcomes** at client concurrency 1. Eight model calls produced eight verified extractions; four malformed inputs produced four explicitly labeled deterministic review outcomes. No reviewer was contacted or external action performed.
- Workflow sample p95: **4,140 ms** against a 35-second per-workflow deadline. Model-call-plus-verification sample p95: **4,138 ms** against 30 seconds. Maximum deterministic-review workflow duration: **5 ms**.
- The nearest-rank p95 equals the sample maximum for these small samples. No population latency guarantee, physical model parallelism or fleet capacity follows from these measurements.
- The deterministic baseline passed **24/24 unique v2 documents**. Inference demonstrated no business-value advantage over that parser. Its role here is to exercise qualification, transport and verification across the two products.
- **15 offline negative controls passed**: altered record/receipt/signature, unknown issuer, expiry, revocation, wrong task, unsupported concurrency, input beyond the measured bound, stale local budget, missing/empty/oversized input, a fabricated answer and a duplicate field. These controls made zero real model calls.
- V2 used **32 real model calls** (24 qualification + 8 execution). Including the preserved v1 failure, this iteration used **56 calls**, with zero application-level retries.

## Evidence and pinned revisions

The [iteration pin](../evidence/portable-workflow-v2/iteration-pin.json) records both source revisions and exact contract, procedure, case, issuer, packet and result hashes. The [operating envelope](../evidence/portable-workflow-v2/operating-envelope.json) separates observed limits from unknown resource requirements. The [post-run audit](../evidence/portable-workflow-v2/postrun-audit.json) checks committed source bytes, all artifact hashes, the full denominator, disjoint case texts, response/reference bindings, dispositions and negative controls. It is an engineering audit, not independent adjudication of model quality.

- Fabric measurement source: `0c44a139a7f9c4255a229c7de91945c6e3b2b9bc`; committed freeze: `9cf03ebdd5d8dbab0d36ac179af329473ab7f092`.
- Consumer execution source: `678bfbc4fa09da49fdc135037445db597009ad5d`.
- [Producer qualification receipts](https://github.com/jkershawrh/governed-agent-fabric/tree/main/evidence/portable-workflow-v2/qualification) and [consumer execution receipts](https://github.com/jkershawrh/sdavl-inference-pool/tree/main/evidence/portable-workflow-v2/execution).
- Record observed at `2026-10-19T16:33:57.100790+00:00`, expires at `2026-10-20T16:33:57.100790+00:00`. Historical proof remains inspectable after expiry; admission does not remain current. Offline audit can replay its recorded time but cannot renew qualification.

The full local suites passed **821 Fabric tests** and **261 consumer tests**. The consumer matrix is GREEN for engineering and the required process boundary, AMBER for product claims; the previously approved historical TDD exception remains visible. Both repair commits and the v2 consumer source passed GitHub CI. The v2 Fabric freeze revision's CI was still queued when results were recorded; local validation is not reported as remote CI success.

## Candidate status and next gate

**Assisted onboarding for this exact workflow is demonstrated.** General self-service workflow onboarding and a hardware workload sizer remain unproven. The reported model alias includes CPU, but physical hardware and weight identity were not independently verified. Resource sizing, provider-confirmed free capacity, cost, multi-tenant load/recovery, independent quality, model-choice advantage, business value and learning transfer remain AMBER or unknown. Production qualification and execution authority remain false.

The separate coding-qualification path remains disabled for export until candidate-independent test-completion attestation is established. Fixing isolation and accounting does not remove that remaining gate.

The next useful test is a different, realistic workflow with independently reviewed outcomes and a credible existing-process baseline, where exact parsing alone cannot solve the task. Freeze its adapter, constraints, task rubric and acceptance criteria; then collect provider resource/load/recovery evidence before issuing any hardware-sizing recommendation. Keep this iteration pinned while applications continue on their own release schedules.
