# Uncertain evidence interpretation: results v1

Measured October 20, 2026, under the frozen [protocol](ambiguous-evidence-protocol-v1.md).

## Business conclusion

This model procedure did not establish added value over every strong deterministic baseline on the uncertainty-selected challenge set. Qwen scored **47/48 correct end-to-end outcomes**; the highest baseline score was **47/48**. An outcome requires the original reference intent and both policy decisions within deadline. An incorrect intent cannot pass simply because two categories happen to reach the same queue.

**Interpretation quality: GREEN. Deterministic policy enforcement: GREEN. Incremental value: AMBER. Full business value: AMBER.** No production or capability promotion occurred.

## Frozen comparisons

- **Qwen3-4B-Instruct-2507 CPU-named API configuration:** 47/48 correct; 48 bounded attempts, no retries. Status counts: `{"completed": 48}`.
- **Original trained SVC:** 47/48 correct. Model-only wins 0, baseline-only wins 0; net model gain 0; exact one-sided paired p = 1.
- **Training-CV-selected SVC:** 47/48 correct. Model-only wins 0, baseline-only wins 0; net model gain 0; exact one-sided paired p = 1.
- **Training-CV-selected logistic regression:** 47/48 correct. Model-only wins 0, baseline-only wins 0; net model gain 0; exact one-sided paired p = 1.
- **Nearest-neighbor classifier:** 39/48 correct. Model-only wins 8, baseline-only wins 0; net model gain 8; exact one-sided paired p = 0.00390625.
- **Frozen keyword rules:** 27/48 correct. Model-only wins 20, baseline-only wins 0; net model gain 20; exact one-sided paired p = 9.5367432e-07.

Quality required 44/48 correct. Added value required quality, zero policy violations, at least four additional correct outcomes and paired p <= 0.05 against **each** baseline. All 48 messages are retained in the denominator; review, invalid, late, mechanical and unrun outcomes count wrong. Policies, prompt, labels and thresholds were not tuned after observation.

The runner recorded **0 unrun cases** and stop reason `None`. The first mechanical failure would stop subsequent calls; malformed intent proposals count as errors but do not trigger repair. All deterministic baselines still cover the full cohort.

## What “ambiguous” means here

The producer excluded all **132 previously used messages**, including unrun cases, normalized whole-training overlap and test duplicates. The consumer ranked **108 eligible messages** using the original C=1 SVC's top-two score margin, then selected the **48 smallest margins** with a fixed hash tie-break. Selection did not inspect correct or incorrect test outcomes. The entire candidate ranking is retained; the other 60 candidates have been processed for ranking and cannot later be described as untouched by this research process.

Margins are relative classifier uncertainty, not calibrated probabilities or independent human judgments of ambiguity. The selected set is conditional on that uncertainty rule; it does not estimate overall inbox accuracy or workload prevalence. Original BANKING77 annotations remain unchanged, including wording that may be underdetermined. Public-model pretraining exposure and semantic near-duplicate overlap are unknown.

The original public messages and intent labels come from [PolyAI BANKING77](https://github.com/PolyAI-LDN/task-specific-datasets), pinned at `57ec275d8078af65b7731c2a98be812d844a6d6b`, licensed CC BY 4.0. Attribution: Casanueva, Temčinas, Gerz, Henderson and Vulić, [Efficient Intent Detection with Dual Sentence Encoders](https://arxiv.org/abs/2003.04807), 2020. Original files, hashes and license are retained in Fabric's `data/support-routing-v1`.

## Baselines and policy boundary

All trained methods used the same **986 original training examples**. Five-fold grouped stratified cross-validation fit each fold's vocabulary and IDF only on its training partition. For C in 0.1, 1 and 10, the highest summed out-of-fold score selected C=10 for both SVC (**960/986**) and logistic regression (**955/986**); no test labels selected those settings. The original C=1 SVC, nearest neighbor and keyword rules remained fixed comparators.

The model received the message, category meanings and six retrieved labeled training examples. It proposed only an intent. Policy, case age, priority, test answers and baseline predictions were excluded from its prompt. The consumer applied both unchanged policies locally to every accepted model and baseline intent. Those policy/context references are authored test conditions derived from original intent labels, not independent production outcomes.

The independently implemented policy oracle and consumer agreed on all **868** allowed policy decisions before inference. Post-run auditing found **0 policy violations** given proposed intents. A semantically wrong intent can still be processed consistently by policy, which is why interpretation quality is separately scored.

## Where inference helped or hurt

The [case analysis](https://github.com/jkershawrh/governed-agent-fabric/blob/main/evidence/ambiguous-evidence-v1/case-analysis.json) retains every message, original annotation, model intent, baseline intents, uncertainty margin and model-only win/loss comparisons. These are descriptive follow-up evidence, not a new pass criterion. Individual wins cannot establish general value when the frozen aggregate gate does not pass. No reference was relabeled or response repaired.

The model and all three trained classifiers missed the same one message. It described a duplicate charge whose second entry was pending and asked about money returning after a refund. Its original annotation is `pending_card_payment`; every evaluated method proposed `transaction_charged_twice`. The overlapping evidence is a possible task-definition or annotation ambiguity, not proof that the original label is wrong. The original answer and failed score remain unchanged; any later adjudication must be separate and cannot turn this cohort into fresh evidence.

There were **zero model-only wins against any trained classifier**. Their 47/48 scores leave at most one additional correct case of headroom, below the frozen four-case benefit threshold even for a perfect model. This is a result learned from the run, not a reason to relax that threshold. Relative margin ranking did not isolate a population with demonstrated inference advantage.

## Resources

Model workflow p95, including retrieval and deterministic policy, was **4108 ms**. Baseline p95 milliseconds: `{"keyword_rules": 0.212, "nearest_neighbor": 52.86, "original_svc": 94.723, "tuned_logistic": 20.055, "tuned_svc": 34.237}`. Training-only CV took **18510 ms** and final baseline fitting took **2402 ms**, excluding library import.

Verified usage from **48 responses** was **21545 prompt + 514 completion = 22059 tokens**. Usage lost through a failed transport, if any, is unknown. Limits were 128 output tokens, client concurrency 1 and 30 seconds per workflow. Local and remote timing are different execution conditions; a CPU-named endpoint does not attest physical hardware. Provider capacity, equal-hardware resource use, monetary cost, reviewer effort and ROI remain unmeasured.

## Verification, source pins and limits

The full suites passed **836 Fabric tests** and **284 consumer tests**. Eighteen controls against the real signed plan passed. The independent audit passed **29 checks**; deterministic replay reproduced the training-only CV results, all **108 rankings/540 candidate predictions**, all **240 measured baseline intent-and-policy outputs**, and all **48 retrieval sets**. No additional inference was used. The [development record](../evidence/ambiguous-evidence-v1/development.json) distinguishes initial missing-interface RED from the corrected test-fixture mistake and retains full-suite evidence.

Producer source: `fb0cc7f1c0e68cc5db6bd0918cf01773ae452bd4`. Consumer source: `0139f40ecbcfd51fc6b101e5391c6a5120f2aea1`. Frozen plan commit: `3da3ff2919208bb3aa05c51e145a0f4312c07c34`. The [iteration pin](../evidence/ambiguous-evidence-v1/iteration-pin.json) binds both independent sources and retained evidence.

Fabric owns reference provenance, signing and qualification scoring. Workload-Side Inference owns bounded interpretation and deterministic policy application. Both are optional research adapters; neither imports the other's runtime, changes a core selector, adds a shared service or updates an application host. The packet grants no execution authority. The prior [policy-routing failure](policy-routing-results-v1.md) remains unchanged; comparing these different cohorts and prompts is not evidence of learned improvement.

Preserve this cohort as exposed evidence. A future study needs a separately justified population and fresh references, with the same strong-baseline discipline. Do not tune these 48 cases into a claimed fresh success. General onboarding, physical workload sizing, connected scale/recovery, measured business value, learning transfer and production qualification remain open.

For this bounded task, retain the trained classifier plus deterministic policy as the reference choice. The next useful research question concerns independently adjudicated evidence across multiple messages or records, where missing or conflicting facts may require clarification. Define acceptable interpretations and review outcomes before testing, and retain strong deterministic extraction, retrieval and rule-based alternatives. This would be a new workload, not another attempt to improve this exposed single-label benchmark.

## Evidence

- [Score summary](../evidence/ambiguous-evidence-v1/score-summary.json), [audit summary](../evidence/ambiguous-evidence-v1/postrun-audit-summary.json), [observations](../evidence/ambiguous-evidence-v1/observations/summary.json), [ranking and training CV](../evidence/ambiguous-evidence-v1/ranking.json), [controls](../evidence/ambiguous-evidence-v1/offline-controls.json), [replay](../evidence/ambiguous-evidence-v1/baseline-replay.json) and [engineering matrix](../evidence/ambiguous-evidence-v1/engineering/matrix.json).
