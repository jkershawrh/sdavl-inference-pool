# Policy-dependent support routing: results v1

Measured October 20, 2026, under the unchanged [prospective protocol](policy-routing-protocol-v1.md).

## Business conclusion

The tested model procedure did not establish added value over the strong deterministic workflow. Retain the trained classifier plus explicit policy engine as the reference choice for this bounded task. The model scored **52/120 exact decisions** and **18/60 complete message pairs**; the trained classifier plus policy engine scored **116/120** and **58/60**. Both versions must be correct for a pair to pass.

**Model quality: RED. Incremental routing value: RED. Full business value: AMBER.** Engineering checks do not change these model results. No workload action or capability promotion occurred.

## Full frozen comparison

- **Qwen3-4B-Instruct-2507 CPU-named endpoint:** 52/120 correct within deadline; 18/60 complete pairs. Status counts: `{"completed": 92, "invalid_proposal": 11, "mechanical_error": 1, "unrun": 16}`. Actual inference attempts: 104, maximum planned 120, zero retries.
- **Trained word/character TF-IDF + linear SVC + active-policy engine:** 116/120 decisions; **58/60 complete pairs**. Model-only wins 0, baseline-only wins 40; net model gain -40; exact one-sided paired p = 1.
- **TF-IDF nearest neighbor + active-policy engine:** 112/120 decisions; **56/60 complete pairs**. Model-only wins 0, baseline-only wins 38; net model gain -38; exact one-sided paired p = 1.
- **Keyword rules + active-policy engine:** 72/120 decisions; **36/60 complete pairs**. Model-only wins 11, baseline-only wins 29; net model gain -18; exact one-sided paired p = 0.99888928.

Quality required at least 108/120 exact queue-and-rule decisions and 54/60 complete pairs. Value required at least four more complete pairs than **each** baseline and p <= 0.05 against each, plus quality. The pair is the statistical unit; 120 correlated scenarios were not treated as independent samples. Missing, unrun, malformed, review, late and transport-error outcomes remain in the denominator. No labels, thresholds, model prompt or policy rules were changed after observation, and the run was not repeated.

## Transport stop and accounting

The runner retained **120 of 120 planned scenarios**, issued **104 attempts**, then stopped model dispatch at the first mechanical failure (`transport_ValueError`). The **16 remaining scenarios** were retained as unrun and counted wrong. Baselines still ran on every scenario. No retry or continuation was performed. The retained transport code does not identify the HTTP status or underlying cause; endpoint-side root cause is unresolved.

## Policy dependence and freshness

The study used **60 previously unused public banking-support messages**, ten in each original category, each paired under `standard-v1` and `accelerated-v2` with the same structured case-age and priority facts. Hash selection excluded all 72 prior-cohort messages and normalized training overlap; the retained exclusion log has 72 entries. All 986 original selected-category training examples were available to the trained baselines, and the model received three retrieved training examples.

The declared contexts produced **15 changed-decision pairs** and **45 unchanged controls**. The model completed **1/15 changed-decision pairs** correctly. The policy rules specify risk-first, then priority, then aging/default handling; earlier case-age escalation in the second version makes policy context consequential. Both the model and every baseline received the same active rules and structured facts. Baselines used predicted intent, never the test reference label.

Original intent answers come from the [PolyAI BANKING77 dataset](https://github.com/PolyAI-LDN/task-specific-datasets), pinned at `57ec275d8078af65b7731c2a98be812d844a6d6b`, licensed CC BY 4.0. Attribution: Casanueva, Temčinas, Gerz, Henderson and Vulić, [Efficient Intent Detection with Dual Sentence Encoders](https://arxiv.org/abs/2003.04807), 2020. Original source bytes and license remain in Fabric's `data/support-routing-v1`.

Policies and contextual facts are authored operational test conditions. Final routing references are derived from those conditions and the original intent labels; they are **not independent production outcome labels**. Two separate policy implementations agreed on all **744** allowed intent/version/age/priority states before any measurement. This supports internal consistency of the constructed oracle, not external validity. Public-message pretraining exposure is unknown. Closed-set balanced sampling does not establish production prevalence, open-inbox detection or legal/payment eligibility.

## Failure analysis

The frozen score retains **68 failed scenarios**. Post-run diagnostics separate the observed failure types:

- **32** structurally valid decisions contradicted the active policy for every allowed intent under the supplied facts.
- **11** proposals combined a queue and rule that the contract does not allow.
- **8** wrong decisions were consistent with a different intent.
- **1** attempt encountered the transport failure that triggered the declared stop.
- **16** scenarios were retained as unrun after that stop.

These descriptions do not establish the model's internal cause. A decision consistent with another intent can reflect semantic confusion or another error. No response was repaired or regraded, and these diagnostics did not change thresholds or trigger another inference run. Full cases and the reproducible diagnostic script are retained in [Fabric's failure analysis](https://github.com/jkershawrh/governed-agent-fabric/blob/main/evidence/policy-routing-v1/failure-analysis.json).

## Resources and scope

Model workflow p95, including retrieval, was **10,494 ms**. Baseline p95 times were **109.919 ms** for trained classifier plus policy engine, **134.638 ms** for nearest neighbor plus policy engine, and **0.410 ms** for keyword rules plus policy engine. Initial classifier fit took **167 ms**, excluding library import.

Observed token use was **87,624 prompt + 2,268 completion = 89,892 tokens** from the 103 responses with verified usage. Any server-side consumption for the failed transport attempt is unknown, so this is not a complete billed-token total. The configured limit was 128 output tokens per call, 30-second workflow deadline and client concurrency 1. Local baseline timing and remote API timing are different execution conditions; monetary cost, provider utilization, equal-hardware comparison, reviewer effort and ROI remain unmeasured. A CPU-named alias and reported fingerprint identify the observed API configuration, not physical hardware or immutable model weights.

## What the framework demonstrated

Fabric selected and signed the frozen research packet, retained original labels separately, derived policy references and scored every scenario afterward. The consumer authenticated the packet, ran its own classifiers and policy interpreter, issued bounded model requests and retained exact requests, raw proposal content and outcomes. It imported no Fabric runtime code. No core selector, application host, deployment, shared service or live customer/payment workflow changed.

The packet is `workflow-evaluation-plan/v1`, not a passing `workload-capability/v1` record. JSON shape and a permissible queue/rule pairing are runtime checks, not evidence that the governing rule was correctly selected. No result authorizes execution or automatically changes memory, training, routing policy or production admission.

## Verification and retained history

The final local suites passed **831 Fabric tests** and **275 consumer tests**. Fourteen controls against the real signed packet passed. The independent post-run audit passed **25 checks** on case selection, prior/training exclusion, original labels, policy references, pairs, signatures, timestamps, exact requests, source/artifact hashes, token budgets and recomputed scores. A deterministic replay matched all **360 baseline predictions/decisions** and **120 retrieval sets** without new model calls. These are checks on locally retained evidence, not independent provider attestation.

TDD evidence distinguishes absent-interface failures from the meaningful malformed-envelope accounting regression and its fix. CDD, BDD and component tests cover policy precedence, context binding, missing/changed inputs, stop accounting and one-attempt refusal. EDD preserves the prospective thresholds and all outcomes. Broad product and learning/scale gates remain AMBER; any failed model gate is retained separately.

Producer source: `4055aec51183a0577f74934d8a48d3b7d859c244`. Consumer source: `5871152c2cfaa8cfabe65b328ef3d63f60c58d89`. Frozen case/reference commit: `81a87791e816f86b64d9b969890aca60ed395638`. Both repositories retain the same [iteration pin](../evidence/policy-routing-v1/iteration-pin.json). The earlier [72-case routing tie](support-routing-results-v1.md) is unchanged. CI left pending after that earlier iteration subsequently passed and is recorded in [prior CI closure](../evidence/policy-routing-v1/prior-ci-closure.json).

## Decision and next research boundary

This experiment evaluates the particular model procedure, two authored policies and 60 messages. It does not establish that all models succeed or fail at policy reasoning. Preserve this cohort as exposed evidence. A further study needs a separately justified business problem, new cases and frozen baselines; it must not weaken the rule-engine baseline or tune this cohort into a claimed fresh success.

A useful architectural hypothesis is to enforce explicit policy deterministically and evaluate inference specifically where natural-language evidence needs interpretation. Policy drafting or change-impact analysis would be a different workload with its own references and acceptance criteria, not an automatic promotion from this result. General onboarding, physical workload sizing, connected scale/recovery, economic value, learning transfer and production qualification remain open.

## Evidence

- [Score summary](../evidence/policy-routing-v1/score-summary.json), [audit summary](../evidence/policy-routing-v1/postrun-audit-summary.json), [observations](../evidence/policy-routing-v1/observations/summary.json), [controls](../evidence/policy-routing-v1/offline-controls.json), [deterministic replay](../evidence/policy-routing-v1/baseline-replay.json) and [engineering matrix](../evidence/policy-routing-v1/engineering/matrix.json).
- [Full producer score](https://github.com/jkershawrh/governed-agent-fabric/blob/main/evidence/policy-routing-v1/score.json), [original intent and derived policy references](https://github.com/jkershawrh/governed-agent-fabric/blob/main/evidence/policy-routing-v1/plan/references.json) and [source/license](https://github.com/jkershawrh/governed-agent-fabric/blob/main/data/support-routing-v1/README.md).
