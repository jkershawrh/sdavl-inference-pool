# Payment-support routing: fresh evaluation v1

Measured October 19, 2026, against the [prospective protocol](support-routing-protocol-v1.md).

## Business decision

**Inference matched the strongest deterministic baseline; incremental value is unproved.** The Qwen proposal procedure and the trained word-and-character classifier both scored **72/72**. The result supports using the deterministic classifier as the starting choice for this bounded six-intent workflow. It does not establish a universal advantage for either method.

A wrong support queue can cause unnecessary handoffs. This experiment tested whether inference could improve proposed routing among duplicate charge, unrecognized card payment, pending payment, declined payment, requesting a refund, and an issued refund that has not arrived. No customer response, live queue assignment, payment or refund was executed.

## All planned outcomes

- **Qwen3-4B-Instruct-2507 CPU-named endpoint:** 72/72 correct within the declared deadline; zero transport, format or review outcomes. Model quality is GREEN for this cohort.
- **Trained word/character TF-IDF + linear SVC:** 72/72. Model gain: zero; exact one-sided paired p = 1.0.
- **TF-IDF nearest neighbor:** 70/72. Model gain: two, with no losses; p = 0.25.
- **Fixed keyword rules:** 44/72. Model gain: 28, with no losses; p = 0.00000000372529.

The declared value requirement was at least four extra correct outcomes and p <= 0.05 against **each** baseline, plus the quality gate. Beating keyword rules alone does not satisfy it. Incremental routing value therefore remains **AMBER**, as does full business value. There was no accuracy loss and hence no RED result under this protocol. The strongest comparator reached the cohort ceiling; this run offers no evidence that model inference improves on it. No labels, prompts, thresholds or cases were changed after observation, and there was no second live attempt.

## Resources and limits

Model workflow p95, including retrieval, was **2,732 ms**. The trained classifier's local prediction p95 was **8.27 ms**, nearest-neighbor p95 **9.42 ms**, and keyword-rule p95 **0.118 ms**. One-time classifier fitting took **118 ms** after library import. These observations cover different execution locations, not equal hardware: the classifier ran locally and inference crossed the network to the existing endpoint. They do not measure provider utilization, financial cost or ROI.

All 72 model calls used client concurrency 1, a maximum of 128 output tokens and a 30-second deadline. Observed use was **25,316 prompt tokens + 756 completion tokens = 26,072 tokens**. There were zero retries or workload actions. The CPU-named model alias and returned fingerprint identify the observed API configuration; they do not attest physical hardware, model weights, exclusive capacity or provider-side concurrency.

## Freshness and independent answers

The input source is the original [PolyAI BANKING77 dataset](https://github.com/PolyAI-LDN/task-specific-datasets), pinned to upstream commit `57ec275d8078af65b7731c2a98be812d844a6d6b`, under [CC BY 4.0](https://github.com/PolyAI-LDN/task-specific-datasets/blob/57ec275d8078af65b7731c2a98be812d844a6d6b/LICENSE). Attribution: Casanueva, Temčinas, Gerz, Henderson and Vulić, [Efficient Intent Detection with Dual Sentence Encoders](https://arxiv.org/abs/2003.04807), 2020.

All **986** original training examples from the six categories were available to the trained baselines. The model received the label definitions and three retrieved training examples per message. The 72 official test inputs were selected prospectively by hash order, 12 per category. There were no normalized training overlaps, duplicate selected inputs or exclusions. Original upstream labels stayed with Fabric until scoring and were not supplied to the consumer's runner. They were neither generated nor corrected by this agent.

These cases were previously unused by this project. Exposure during foundation-model pretraining is unknown. This balanced six-category sample does not represent production class prevalence or establish open-inbox/out-of-domain detection. A 72/72 score on a public cohort is not independent production confirmation or proof of perfect future performance. Human handoff savings and customer outcomes were not measured.

## Framework proof and boundaries

Fabric selected and froze the data, references, protocol and source hashes, signed a `workflow-evaluation-plan/v1` packet, and independently scored the consumer observations afterward. The consumer authenticated the explicitly enabled research plan, ran its own three baselines and bounded model adapter, and retained every proposal and dispatch intent. It imports no Fabric runtime code. There is no new shared service, application dependency, deployment or change to the generic selector.

This adds a second workload shape beyond the earlier document pilot: semantic queue proposals whose correctness requires separate reference-based evaluation. The runtime checked shape, configuration, identity and timing; it did not equate valid JSON with a correct queue. The research plan is not a passing `workload-capability/v1` record and cannot promote the model through the existing qualified-capability interface.

The exact pre-measurement sources were Fabric `3d172f5741c11eeb49ff5b90b41f025aa981939e` and consumer `2ce201355455579b0f0ba670fd8197e950f4e623`. The signed plan and original answers were committed at Fabric `06f51477ab40191b013bc6f02940bfd008deb5df` before dispatch. Sources remained unchanged throughout the run and scoring. Both repositories retain the same [iteration pin](../evidence/support-routing-v1/iteration-pin.json).

## Engineering and evaluation discipline

The final local suites passed **826 Fabric tests** and **267 consumer tests**. Actual failing regressions preceded fixes for unfrozen-plan scoring, omitted dependency bindings, and missing failed-call prompt/timing receipts. Initial new-module import failures remain explicitly labeled interface-absence evidence, not manufactured behavioral regressions. The consumer matrix is GREEN for engineering/process and AMBER for broad product gates; its historical owner-excepted RED remains visible.

Twelve offline controls against the real packet passed. An independent audit passed 23 checks covering original labels, disjointness, prospective selection, signatures, exact prompts, source and artifact hashes, complete denominators and recomputed paired scores. A separate deterministic replay reproduced **216/216 baseline predictions** and all **72 retrieval sets**, without model calls. These are checks of locally retained evidence, not independent provider attestation.

## What follows from this result

Keep the trained classifier as the reference choice for this narrowly defined task. Do not add model calls merely to make the architecture look useful. A subsequent value study should target a separately justified source of difficulty—for example, decisions that depend on changing policy context—and compare against a credible rule engine and trained classifier under the same information constraints. Freeze a new, independently labeled cohort and acceptance criteria before any such run. This result must remain preserved.

General workflow onboarding, physical hardware sizing, connected scale/recovery, measured business value, learning transfer and production qualification remain unproved. A successful research handoff is progress toward the framework, not automatic support for arbitrary workflows.

## Retained evidence

- [Score summary](../evidence/support-routing-v1/score-summary.json), [audit summary](../evidence/support-routing-v1/postrun-audit-summary.json), [all consumer observations](../evidence/support-routing-v1/observations/summary.json) and [offline controls](../evidence/support-routing-v1/offline-controls.json).
- [Deterministic replay](../evidence/support-routing-v1/baseline-replay.json), [final development provenance](../evidence/support-routing-v1/development-final.json) and [267-test engineering matrix](../evidence/support-routing-v1/engineering-final/matrix.json).
- [Full producer scores](https://github.com/jkershawrh/governed-agent-fabric/blob/main/evidence/support-routing-v1/score.json), [independent audit](https://github.com/jkershawrh/governed-agent-fabric/blob/main/evidence/support-routing-v1/postrun-audit.json), [original references](https://github.com/jkershawrh/governed-agent-fabric/blob/main/evidence/support-routing-v1/plan/references.json) and [source attribution](https://github.com/jkershawrh/governed-agent-fabric/blob/main/data/support-routing-v1/README.md).
