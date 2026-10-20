# Uncertain evidence interpretation with deterministic policy: protocol v1

Declared October 20, 2026, before fresh-case ranking, reference selection or inference. The [machine-readable protocol](../contracts/ambiguous-evidence-v1.json) fixes the experiment. This is a new optional research adapter; the core selectors and historical runs are unchanged.

## Business question and falsifier

When a conventional classifier is relatively uncertain about a support message, can bounded inference interpret its intent more accurately than strong trained baselines, while explicit policy stays entirely deterministic? A tie, inferior quality, policy violation or insufficient paired evidence does not establish added value. Even a task-value pass cannot establish ROI or production eligibility.

The previous policy-routing failure motivates moving policy application out of the model. This experiment tests that design on fresh messages, not a repaired replay of the previous cohort. It does not test whether larger models would behave differently, claim the current endpoint's physical hardware, or establish general autonomous onboarding.

## Freshness and operational ambiguity

Use the existing pinned PolyAI BANKING77 corpus at `57ec275d8078af65b7731c2a98be812d844a6d6b`, under CC BY 4.0. Attribution: Casanueva, Temčinas, Gerz, Henderson and Vulić, [Efficient Intent Detection with Dual Sentence Encoders](https://arxiv.org/abs/2003.04807), 2020; [original dataset](https://github.com/PolyAI-LDN/task-specific-datasets). Original source, hashes and license remain in Fabric's `data/support-routing-v1`.

Keep the six previously declared support intents. Exclude every normalized message in both previous cohorts, including unrun scenarios, all normalized whole-training overlap and duplicate test messages. The consumer receives only the remaining candidate texts, never their answers. Rank candidates by the original frozen C=1 SVC's difference between its top two class scores, ascending, rounded to 12 decimal places; break ties by SHA256(experiment id + NUL + normalized text). Select the first **48** before looking at their reference outcomes. Preserve the entire ranking and exclusions. Insufficient fresh data blocks the experiment; do not relax the rule.

This is a relative uncertainty challenge set. Classifier margins are not calibrated probabilities or human-adjudicated ambiguity. Selection enriches the precise population in which inference is proposed for use and does not estimate normal inbox prevalence. Original upstream intent annotations remain the reference without correction; disputed or underdetermined wording may limit interpretation. Public-model pretraining exposure and semantic near-duplicates are unknown. All candidate texts processed for ranking are exposed to this research process; only the selected 48 become measured cases, and future studies must state any prior ranking exposure.

## Strong baselines and training-only selection

All classifiers use the 986 original training examples for the six categories. The original word/character TF-IDF + balanced LinearSVC C=1 remains a fixed comparator and selects uncertainty. Additional SVC and logistic-regression comparators choose C from **0.1, 1, 10** using **five-fold stratified normalized-text-grouped cross-validation**, seed 0. Each fold fits its own vocabulary and IDF on the training fold only. Choose the largest summed out-of-fold correct count, breaking ties toward the smallest C, separately for each algorithm. Then refit on all training data. Preserve fold membership hashes and all candidate scores. No test answers or model outputs enter tuning.

Features are word unigrams/bigrams and character-within-word 3–5 grams with sublinear term frequency and L2 normalization. Include frozen nearest-neighbor retrieval and keyword rules as additional comparators. The model receives the same category definitions and six nearest labeled training examples. Classifier training and retrieval share the authorized training corpus; the model does not receive all 986 examples directly. No baseline predictions or test references are supplied to it.

## Contract and deterministic policy boundary

The model returns exactly `{"intent": "an allowed category or review"}`. Extra keys, duplicate fields, non-string or unknown values fail. It sees only the message, category definitions and training examples—no queue, policy, priority, age or reference answers. A valid proposal is still semantically unverified.

The consumer applies the unchanged, ordered `standard-v1` and `accelerated-v2` policies to every model and baseline intent. Given a selected message's index modulo ten, assign case age from `[0,1,2,3,4,5,7,9,10,12]` and priority true at indices 0 and 9. Facts mean business days since support case opened. These are authored test conditions, not real account or transaction data. Both policies run locally from one intent proposal; **48 model calls maximum**, not 96. No model can submit a policy decision, change a rule or authorize an action.

Fabric derives expected policy results independently from the original intent label and facts, retains references separately, then signs a `workflow-evaluation-plan/v1` packet. This is not a qualified capability record. The repositories communicate through files and signatures; neither imports the other's runtime.

## Frozen gates and resources

The independent statistical unit is one message. A passing outcome requires the correct upstream intent **and both correct deterministic policy outputs within 30 seconds**. Policy masking cannot make a wrong intent correct. Count every planned message, including review, invalid, late, transport failure and unrun outcomes.

- **Quality GREEN:** at least **44/48** correct outcomes.
- **Policy enforcement GREEN:** zero decisions inconsistent with the deterministic policy given the proposed intent, across model and baselines. Semantic error is scored separately.
- **Incremental value GREEN:** quality and policy pass, at least **four** additional correct messages over **each** baseline, and exact one-sided paired binomial p <= 0.05 against each. Any loss, quality failure or policy failure is RED; no loss with insufficient superiority is AMBER.
- **Business, production, scale and learning:** AMBER/unqualified. No automatic promotion or execution.

Use the previously authorized Qwen3-4B-Instruct-2507 endpoint and reported fingerprint, temperature 0, seed 0, max 128 output tokens, client concurrency 1 and a 30-second workflow deadline including retrieval and policy. Record training/CV overhead, per-case baseline timing, model workflow timing and returned token usage. Local baseline and remote API timing are different conditions; equal-hardware consumption, cost, review minutes and ROI are unmeasured.

One permanent claim per experiment, no retries or repair. The first transport, envelope, reported-identity or token-accounting failure stops later calls; keep the remaining cases as unrun and finish their deterministic baselines. Invalid intent proposals fail but do not stop. Source drift, expiry or interruption consumes the attempt and prevents a complete passing report. No prompt, labels, cohort, thresholds or policy changes after observation. Safe HTTP status codes may be recorded; no secret or arbitrary exception payload is retained.

## TDD, EDD, CDD, BDD and component checks

Tests are added before implementation; the initial missing-module failure establishes absent interfaces only. Preserve subsequent fixture mistakes separately from software regressions. Producer tests cover exclusion, ranking completeness, wrong-intent masking, changed policy, full denominators and committed references. Consumer tests cover intent-only output, prompt isolation, deterministic policy, sanitized errors, malformed responses, stable ranking, context/refusal, grouped training-only CV and stop accounting/repeat refusal.

Given model output includes a policy field, reject it. Given an accepted intent, compute both policies locally. Given a wrong intent that reaches the same queue, score the outcome wrong. Given a transport failure, preserve that failure and all remaining unrun cases. Full local suites, real-packet controls, an exhaustive policy grid, independent post-run scoring and deterministic replay must pass before making an engineering claim. Preserve failed model gates separately from engineering GREEN.

## Execution sequence

1. Commit source/protocol/tests and pass component and full suites.
2. Fabric emits a fresh unlabeled candidate pool; consumer records training-only CV and uncertainty ranking without inference.
3. Verify the deterministic policy grid. Fabric freezes selection, original intent references, derived policy outcomes and signed packet; commit before calls.
4. Consumer validates source/profile/plan bindings and runs the single bounded attempt.
5. Fabric scores all 48 planned cases; independently audit provenance, selection, requests, policies, timing and totals. Replay the conventional baselines without inference.
6. Publish honest results, resource limits, current status and source/evidence pins in both separate repositories. Keep historical outcomes unchanged and all application hosts untouched.
