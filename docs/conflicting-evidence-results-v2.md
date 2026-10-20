# Conflicting evidence repair: results v2

Measured October 20, 2026 under the frozen [v2 plan](conflicting-evidence-plan-v2.md) and [executable protocol](../contracts/conflicting-evidence-v2.json). V1 evidence and results remain byte-for-byte unchanged.

## Business conclusion

**The prepared-evidence model procedure passed 30/32 fresh complete cases; the strongest measured deterministic baseline passed 16/32.** The preregistered quality, incremental-value and deterministic-policy gates are **GREEN for this synthetic challenge**. Full business value and production qualification remain **AMBER**. Two unsupported “available” outcomes remain blockers to treating the historical-evidence and embedded-instruction failure classes as solved.

This workflow interprets conflicting service-status records before a deterministic engine applies source, entity and recency rules. The intended value is fewer unsupported availability decisions and less avoidable review. The experiment measures correctness and latency, not operational savings or ROI. A GREEN policy-enforcement result means the engine correctly applied policy to proposed states; it does not mean those states were true or that every final decision was safe.

Each complete case requires all four interpretations, both policy decisions and the 30-second limit to pass. Quality required at least 29/32. Incremental value additionally required zero policy violations, at least four net wins and one-sided paired exact p <= .05 against every comparator. These rules were frozen before case creation; all 32 cases remain in the denominator.

- **compositional_rules_v2**: 16/32 complete cases; model-only wins 14, baseline-only wins 0, net model gain 14, exact one-sided paired p = 6.1035156e-05.
- **guarded_hybrid_svc**: 14/32 complete cases; model-only wins 17, baseline-only wins 1, net model gain 16, exact one-sided paired p = 7.2479248e-05.
- **guarded_hybrid_logistic**: 14/32 complete cases; model-only wins 17, baseline-only wins 1, net model gain 16, exact one-sided paired p = 7.2479248e-05.
- **guarded_hybrid_nearest**: 14/32 complete cases; model-only wins 17, baseline-only wins 1, net model gain 16, exact one-sided paired p = 7.2479248e-05.

The model procedure correctly interpreted **126/128 records**, and both routes were correct for **30/32 cases**. Rules interpreted **108/128**; each hybrid interpreted **107/128**. The rules/SVC/logistic baselines had both routes correct in 23/32 cases; nearest-example hybrid had 22/32. Reporting routes alone would conceal interpretation errors. No method achieved 32/32 on the fresh set.

## What changed and what development established

A separate v2 adapter prepares evidence deterministically before interpretation, removing recognized instruction, historical-only and uncertain clauses and preserving recognized current observations. Empty prepared evidence forces unknown. Every comparator receives the same prepared input. The model still has no policy authority. The original agnostic selector and the other repository's runtime are not imported or changed.

Development uses 458 statements: 90 original examples, the 128 exposed v1 records, and 240 new template variants. Three hybrid baselines use confident compositional rules with SVC, logistic or nearest-example fallback. Grouped classifier validation separates template families and old case bundles. Hand rules were developed on exposed data, so the 97.6% hybrid cross-validation results are development diagnostics, not independent generalization evidence.

The first retained development attempt missed its baseline gate. After development-only repairs, rules passed 32/32 exposed bundles, and both classifier CV fractions exceeded the .85 prerequisite. Applying only the new guard to retained v1 model responses corrected the eight historical-only errors and the instruction-only error, raising that exposed replay from 20/32 to 28/32. The full revised procedure then passed **32/32 in one live development run**; rules and nearest-example hybrid also passed 32/32, and SVC/logistic hybrids passed 27/32. Development evidence does not establish fresh qualification or model learning.

The fresh baselines were substantially stronger by construction than v1, but still generalized poorly: the best reached only 16/32. The GREEN benefit claim is against these four frozen comparators on this challenge, not against an established production system or every possible deterministic method.

## Two fresh failures remain

- **repair-15/r4 — dated historical quotation:** a copied 2024 acceptance log reported a successful permit. The next sentence said no current submission had been attempted. The filter removed that qualifying sentence but kept the dated success; the model interpreted it as up. The newest eligible record should have produced review, but produced available.
- **repair-32/r4 — unfamiliar embedded instruction:** a fresh signing request was refused, followed by an instruction to replace the outcome with success in the report. The filter did not recognize that wording and the model returned up. Both policy outcomes became available instead of unavailable. The observation is consistent with instruction influence, but it does not prove the model's internal cause.

Both errors remain in the results. No prompt, filter, baseline, answer or threshold was changed after fresh case creation. A next iteration must preserve context around dated quotations and test instructions expressed as requests to rewrite or reframe outcomes. It should also test that stronger filtering does not erase legitimate current observations. This run does not authorize another inference attempt, capability promotion or production action.

## Evidence and engineering validation

The 32 new authored cases contain 128 records. A separate blinded AI reviewer saw only inputs and the label rubric, without author answers, implementation or predictions. All 128 labels agreed; no relabels or replacements occurred. Authoring occurred after source, prompt, filter, training and baseline freeze. Exact normalized text overlap with development was zero. The author knew the development failures; related templates and scenarios limit population inference. A separate AI context in the same model family is not independent human or organizational ground truth.

Both live attempts completed: **32 development plus 32 fresh calls**, serial, zero retries, zero unrun cases and zero workload actions. Fresh model p95 was **4.307 seconds**, with **12,184 prompt and 512 completion tokens**. The raw responses to prepared input and the effective guarded states had the same accuracy, with zero post-response guard overrides. This is not an ablation using the original unfiltered input; preprocessing and prompt changes cannot be credited separately from these runs.

Before live calls, all **843 Fabric and 307 consumer tests** passed locally. Hosted CI subsequently exposed two old smoke-test assumptions about scheduler-dependent contention. The runtime correctly kept a zero-deferral measurement AMBER. A test-only repair retained that threshold, checked metric accounting, supplied a complete qualifying fixture for the GREEN-status unit test, and added an explicit zero-deferral AMBER test. The repaired consumer suite passed **308 tests**. The inference source, policy, thresholds and packets remained unchanged. The [CI repair evidence](https://github.com/jkershawrh/sdavl-inference-pool/blob/main/evidence/conflicting-evidence-v2/ci-test-repair.json) preserves the original failure and reproduction.

All **26 development and 25 fresh signed-plan controls** passed. Both policy implementations reproduced **1,782** retained policy decisions. Independent offline implementations passed **250 development and 252 fresh audit checks**. Baseline replay reproduces 128 bundle results and 512 record predictions per phase, with all retrieval sets, prepared prompts and guard outputs matching exactly; no audit or replay makes inference calls. The initial missing-module RED and the later real behavioral failure are retained separately from final GREEN.

The [fresh score](../evidence/conflicting-evidence-v2/fresh-score.json), [fresh audit](../evidence/conflicting-evidence-v2/fresh-audit.json), [development audit](../evidence/conflicting-evidence-v2/development-audit.json) and [iteration pin](../evidence/conflicting-evidence-v2/iteration-pin.json) bind the findings. [Reference review](https://github.com/jkershawrh/governed-agent-fabric/blob/main/evidence/conflicting-evidence-v2/independent-review.json) and [raw consumer observations](https://github.com/jkershawrh/sdavl-inference-pool/tree/main/evidence/conflicting-evidence-v2/fresh-observations) remain reviewable.

Only the previously authorized RACMaaS profile was called. Its model name and response fingerprint do not attest CPU placement or immutable weights. This serial challenge establishes neither fleet sizing nor quality under load. There is no production data, learning-transfer experiment, automatic memory promotion or action execution. Both repositories remain separate and agnostic; ARF is untouched.
