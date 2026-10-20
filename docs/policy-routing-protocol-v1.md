# Policy-dependent support routing: prospective v1 protocol

## Business question and hypothesis

Can a bounded inference procedure propose the correct support queue and governing policy rule more reliably than a strong text classifier followed by a deterministic policy engine? A queue depends on the customer message, structured case age and priority status, and the active rule version. Changing policy alone is not evidence that inference is needed.

The previous [support-routing evaluation](support-routing-results-v1.md) is preserved: 72/72 model proposals tied the 72/72 trained classifier. This study changes the task and uses different messages. It is not a repair or regrade of that result.

## Cases and reference provenance

Use the original [PolyAI BANKING77 data](https://github.com/PolyAI-LDN/task-specific-datasets), pinned at `57ec275d8078af65b7731c2a98be812d844a6d6b`, licensed CC BY 4.0. Attribution: Casanueva, Temčinas, Gerz, Henderson and Vulić, [Efficient Intent Detection with Dual Sentence Encoders](https://arxiv.org/abs/2003.04807), 2020. Original data, license and attribution remain in Fabric's `data/support-routing-v1` directory. Its 986 selected-class training examples remain available to every trained baseline; the model receives three retrieved training examples.

Select 60 previously unused official test messages, ten per original category, using the prospective hash ordering in the [machine-readable protocol](../contracts/policy-routing-v1.json). Exclude every normalized training message, every message from the prior 72-case cohort, and duplicate test messages. Retain exclusions. Do not inspect predictions to choose cases.

For each category, assign the declared ten case ages and priority flags by selected hash order. Test every message with identical facts under both `standard-v1` and `accelerated-v2`, giving **120 policy scenarios grouped into 60 independent-message pairs**. Scenario dispatch order is the hash-derived case id. The policy revisions differ in when five types of aging cases go to specialist review. Risk review takes precedence over priority, and priority over aging/default handling. Policies are fictional operational triage rules, not legal rules, financial advice or eligibility to issue a payment/refund. Case age means business days since the support case opened.

The original **intent** labels are independent upstream annotations. Case facts and policies are authored conditions; final routing answers are mechanically derived policy references, **not independently observed production outcomes**. Fabric uses a direct specification implementation; the consumer uses ordered first-match rules. Their outputs must agree for all 744 combinations of six intents, two policy versions, integer ages 0–30 and both priority values before preparation. Their implementation agreement supports the constructed oracle, not external validity. The declared contexts produce 15 changed-decision pairs and 45 unchanged controls.

Freshness means unused by this project. Foundation-model pretraining exposure is unknown. The balanced closed-set cohort is not representative of production prevalence; near-duplicate language beyond normalized equality is not independently adjudicated. No labels are changed after measurement.

## Fair comparison and frozen acceptance

Every baseline uses the same active structured policy and case facts as the model. The baselines are the existing frozen word/character TF-IDF balanced linear SVC, the same-space nearest neighbor, and keyword rules, each followed by the **same ordered policy interpreter**. The rule engine receives the predicted intent, not the original test label. The model receives the same policy rules and facts, category meanings, and three training examples; the consumer receives no evaluation answers. The input digest binds message, facts and policy version.

The model returns only `queue` and `rule_id`. Correctness requires both to match the separate reference within the 30-second workflow deadline, including retrieval overhead. Valid JSON and a permissible rule/queue combination do not prove a correct decision. Ambiguous review, late, malformed, error and unrun outcomes count incorrect.

- **Quality GREEN:** at least 108/120 exact decisions and at least 54/60 complete pairs. A complete pair requires both versions correct. Otherwise RED.
- **Incremental routing value GREEN:** quality passes and the model produces at least four more complete pairs than **each** baseline, with exact one-sided paired binomial p <= 0.05 against each. The statistical unit is the message pair, not 120 independent calls. Any complete-pair loss or quality failure is RED; no loss but insufficient benefit is AMBER.
- **Full business value, production, scale and learning:** remain AMBER/unqualified. Report fit/prediction times, model latency and token use without claiming equal hardware, saved reviewer time, positive ROI, capacity or learned transfer.

Freeze protocol, source, data, context, labels, prompt, baselines and stopping rules before inference. There is one attempt, at most 120 calls, client concurrency 1, at most 128 output tokens per call, no retries or answer repair. A transport/envelope/identity/token-accounting failure stops further calls; every remaining scenario is retained as unrun and remains in the denominator. Invalid proposals remain failures but do not stop the evaluation. Source drift or expiry blocks dispatch and cannot produce a successful complete report. Do not tune and rerun this cohort after observation.

## Contract and product boundary

The optional interface is a signed `workflow-evaluation-plan/v1` research packet. Its task/rubric/version, source hashes, active policy, inputs, training data and reference-map digest are bound. An independently pinned issuer, explicit enablement and private runtime connection are required. No raw credential or signing key enters either repository.

Fabric prepares and scores; Workload-Side Inference executes its own classifiers, rule interpreter and model transport. There is no cross-repository runtime import, shared service, new application dependency or core-selector change. No customer message is sent, live queue assigned, refund/payment issued, capability promoted or production action authorized. The earlier strict `workload-capability/v1` admission boundary remains unchanged.

## Development and verification

TDD retains initial absent-interface failures as such; do not treat them as behavioral defects. Meaningful regression evidence covers malformed response envelopes that previously escaped accounting. CDD covers signed-plan, context/policy/source binding and exact response schema. BDD covers risk versus priority precedence, threshold crossings, unchanged controls, missing facts, changed policy, malformed response, stop accounting and repeat-attempt refusal. CBT checks producer selection/oracle/pair scoring separately from consumer interpretation/prompt/transport. EDD freezes the hypothesis, three baselines, denominators and gates before measurement.

Run the complete local suites before measurement. The consumer engineering matrix must include all policy component tests. Run the 744-state cross-implementation grid, then freeze source and packet before a single live attempt. Independently audit original labels, exclusion of prior cases, pair structure, policy/context digests, source and artifact hashes, exact requests, token use, complete denominators and pair-level scores afterward. Replay baselines without new model calls to check reproducibility. Preserve every failure.

## Reproduction

Install the consumer's existing `requirements.txt` and `requirements-support-routing.txt`; no new library is required. After tests and source commits, run `python -m sdavl.policy_routing pin --output evidence/policy-routing-v1/source-pin.json` and `python -m sdavl.policy_routing grid --output evidence/policy-routing-v1/policy-grid.json`.

Fabric prepares using `python policy_routing.py prepare --connection /private/runtime/connection.json --consumer-pin /path/to/consumer/source-pin.json --policy-grid /path/to/consumer/policy-grid.json --signing-key /private/runtime/issuer.bin --output evidence/policy-routing-v1/plan`. Commit that plan before calls. The consumer runs `python -m sdavl.policy_routing run --packet /path/to/fabric/plan/packet.json --connection /private/runtime/connection.json --output evidence/policy-routing-v1/observations --enable-inference`. Fabric scores with `python policy_routing.py score --plan evidence/policy-routing-v1/plan --results /path/to/consumer/observations --output evidence/policy-routing-v1/score.json`.

Use new output paths; create-only evidence and the permanent experiment claim prevent silent replacement or retry. A later protocol must retain this run's outcome and explain its different scope.
