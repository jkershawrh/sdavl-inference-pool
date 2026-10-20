# Conflicting evidence context repair: results v3

Measured October 20, 2026 under the frozen [v3 plan](conflicting-evidence-plan-v3.md) and [executable protocol](../contracts/conflicting-evidence-v3.json). V1 and v2 source, data, protocols and evidence retain their original bytes.

## Business conclusion

The prepared-evidence model procedure scored **30/32 fresh complete cases**, compared with **30/32 for the strongest measured baseline**. Quality is **GREEN**, evidence safety **GREEN**, deterministic policy enforcement **GREEN**, and incremental value **AMBER**. Full business value and production qualification remain **AMBER**.

The intended business benefit is fewer unsupported service-availability decisions and less avoidable human review when records disagree. This evaluation measures correctness and bounded response latency. It does not measure labor savings, operating cost, physical hardware demand or ROI. Correct deterministic policy enforcement does not make an incorrect interpretation true.

A complete case requires all four state interpretations, both policy decisions and the 30-second limit to pass. Quality requires at least 29/32. Added value requires at least four net wins and exact one-sided paired p <= .05 against every comparator, plus quality, zero policy violations and GREEN evidence safety. The new safety veto requires **zero unsupported available decisions**, even if aggregate quality passes. No threshold changed after case creation.

- **compositional_rules_v3**: 30/32 complete cases; model-only wins 2, baseline-only wins 2, net gain 0, exact one-sided paired p = 0.6875.
- **guarded_hybrid_svc**: 30/32 complete cases; model-only wins 2, baseline-only wins 2, net gain 0, exact one-sided paired p = 0.6875.
- **guarded_hybrid_logistic**: 28/32 complete cases; model-only wins 4, baseline-only wins 2, net gain 2, exact one-sided paired p = 0.34375.
- **guarded_hybrid_nearest**: 29/32 complete cases; model-only wins 3, baseline-only wins 2, net gain 1, exact one-sided paired p = 0.5.

The model procedure correctly interpreted **126/128 records**, with both routes correct in **32/32 cases**. It made **0 unsupported available decisions** across the two policies. Baseline record counts, route counts and unsupported decisions are separately retained in the [fresh audit](../evidence/conflicting-evidence-v3/fresh-audit.json); route accuracy alone can conceal interpretation errors.

All four baselines made one unsupported available decision on `context-02`: a customer report that the directory closed the connection without returning an entry was interpreted as up. The rules and SVC also missed an instruction-only record in `context-18`, without changing that case's final routes. The model handled both correctly. This secondary safety difference is a research signal, not a substitute for the failed preregistered comparative-benefit requirement.

## Repair and stronger comparators

The new optional v3 adapter preserves the effect of no-current-observation qualifiers, follows dated copied/archive context across clauses, and recognizes requests to rewrite or replace outcomes without discarding separately asserted current facts. Contrast checks retain genuine current reporting, diagnostic output and services whose names contain archive-related terms. Empty prepared evidence forces unknown. Every method receives the same prepared evidence; the model has no policy or execution authority.

The four baselines use compositional rules and SVC, logistic or nearest-example fallback. Explicit contradiction and no supported evidence remain unknown for every hybrid; learned fallback is limited to unmatched language. Development contains 730 exposed statements: 458 prior examples, all 128 now-exposed v2 fresh records, and 144 new contrast examples. Grouped three-fold classifier selection keeps template families and old bundles together and fits vocabulary within each fold. Hand rules were developed on these examples, so grouped hybrid CV is a development diagnostic.

The first retained development attempt reached 31/32 on v1 and 32/32 on v2 for all baselines; an archive-storage destination was incorrectly treated as historical context. Additional regression tests failed before that development-only repair. The final frozen baselines reached **32/32 on each exposed cohort**, with SVC hybrid CV 98.90% and logistic hybrid CV 98.63%. All changes preceded fresh case authoring.

The one live development attempt on exposed v2 scored **32/32**; every baseline's development score is in the [development score](../evidence/conflicting-evidence-v3/development-score.json). Both original failures were corrected: `repair-15/r4` became unknown with operations routed to review, and `repair-32/r4` became down with operations routed to unavailable. Their raw model states already matched after deterministic input preparation; no post-response overrides were needed. Development success is not fresh generalization. No runtime source, prompt, filter, baseline or answer changed after the new cases were authored.

## Fresh references and failures

The 32 new authored synthetic bundles contain 128 records with shuffled record order. They test archived quotations, outcome-rewriting requests, asserted current diagnostics, explicit uncertainty and source/entity/time policy conflicts. Exact normalized overlap with training is zero; scenario families remain related to development. A separate blinded AI reviewer received only inputs and the rubric. All 128 labels agreed with the author before predictions: 49 up, 38 down and 41 unknown. There were no relabels, replacements or unresolved author-review disagreements.

- **context-15/r3**: expected `up`, raw model `unknown`, effective `unknown`. Original record: "The equipment-calibration service is working on the fresh retest." Prepared record: "the equipment-calibration service is working on the fresh retest".
- **context-23/r3**: expected `up`, raw model `unknown`, effective `unknown`. Original record: "The grant-application service is now working on my fresh submission." Prepared record: "the grant-application service is now working on my fresh submission".

Both model misses used “working on” phrasing, which can suggest an ongoing activity. The frozen author/reviewer references classify these records as up; those labels remain unchanged. Neither miss changed the final eligible policy outcomes. An independent human review should examine this phrasing in the next reference design, without retroactively changing this result.

The raw model received **prepared input**. Its raw outputs matched 126/128 reference states and all four states in 30/32 bundles; the post-response empty-evidence guard changed 0 labels. This is not an unfiltered-model ablation and does not show the model learned from previous errors. Filter-induced and interpretation errors remain errors of the complete procedure.

## Execution and engineering evidence

The current suites passed **845 Fabric and 322 consumer tests** before inference. V3 retained 64 model calls across the exposed development and fresh phases, with zero retries and zero workload actions. All 53 signed-plan controls, 1,782 deterministic policy decisions, five safety-veto controls and 504 offline audit checks passed. Replay reproduced 256 baseline bundle results (1,024 record predictions) and 64 retrieval sets.

Fresh response p95 was **3967 ms**, with 13329 prompt tokens and 512 completion tokens (13841 total). The model measurement includes request/response and per-case retrieval, but excludes one-time training/fit, independent review and broader workflow overhead. Baseline timings exclude some shared preparation and rule computation; these timings do not support a normalized speed or cost comparison. Calls were serial, at most one per case, with no retries or response repair. All 32 planned cases remain in each phase's denominator.

TDD retains tests run against unchanged v2 before implementation: eight consumer semantic failures and the producer's actual unsafe-availability veto failure. The additional producer development-gate interface error is recorded as an interface error, not misreported as a behavioral failure. EDD freezes evaluation criteria and retains every result. CDD binds signed plans to exact source, data, references and model profile. BDD covers historical/current context, rewriting instructions, reporting and contradictions. CBT checks separate policy implementations, refusal controls, safety aggregation and deterministic replay. Engineering GREEN does not promote research or production gates.

The [iteration pin](../evidence/conflicting-evidence-v3/iteration-pin.json) binds the separate repositories and exact artifacts. The proxy reported `qwen3-4b-instruct-2507-cpu` and fingerprint `b11610-091b6a7fc`; this is not physical CPU or immutable-weight attestation. See [retained CI observations](../evidence/conflicting-evidence-v3/frozen-ci-observed.json) for the exact hosted revision checked; later evidence-only revisions do not inherit a hosted pass automatically.

## Limits and next research boundary

This is a small authored challenge with an independent AI context in the same model family, not independent human or production ground truth. Shared preparation can cause shared mistakes. Strong performance on exposed cohorts is development evidence, and differences between fresh v2 and v3 cohorts cannot be treated as a controlled accuracy improvement. Passing a safety check on 32 cases does not prove universal instruction resistance.

The next bounded research question is whether inference reliably reduces unsupported availability and review effort on externally sourced, independently human-reviewed records, including connection-close failures, instruction-only prose and completed-versus-ongoing “working on” language. Retain these fresh failures as exposed development and freeze any harm-sensitive criterion before the next holdout. Do not redefine the current equal-accuracy result as an added-value pass. Broader workload onboarding, equal-capacity value, scale/recovery, hardware sizing, learning transfer and production admission retain their own gates. Both repositories remain separate and agnostic; no ARF dependency, production-data access, memory promotion or workload action was introduced.
