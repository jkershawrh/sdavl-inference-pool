# Conflicting evidence repair experiment v2

This iteration tests whether recognized historical-only statements and embedded instructions can be prevented from becoming current evidence, while preserving useful current observations. It strengthens deterministic comparators before collecting fresh results. Policy remains the unchanged deterministic source/time/entity reducer. This optional research adapter does not change either product's agnostic core or connect to ARF.

## Frozen decision rules

The executable [protocol](../contracts/conflicting-evidence-v2.json) is authoritative. All methods receive the same prepared evidence. Empty prepared evidence forces unknown. The model supplies four independent state interpretations; its raw answer and the guard's effective states are retained separately. Filtering improvements are engineering changes, not learned model capability. The language filter is bounded and may miss constructions or remove genuine observations; fresh testing must count both error types.

The primary unit is a four-record bundle: all four interpretations, both deterministic policy outcomes and the 30-second limit must pass. Quality requires 29/32 complete bundles. Incremental value additionally requires zero policy violations, at least four net wins and one-sided paired exact p <= .05 against each of four frozen baselines. A quality failure or negative net benefit is RED; insufficient benefit is AMBER. Business and production qualification require separate evidence.

## Development before fresh cases

Development contains 458 statements: the 90 original development examples, all 128 exposed v1 records and 240 authored template variants. Grouped cross-validation separates template families and old bundles, but hand rules were developed on exposed data: these are development diagnostics, not independent generalization estimates. The rules must first reach at least 29/32 exposed bundles and both hybrid classifiers at least .85 grouped-CV accuracy. All four baselines share the evidence guard; three combine confident compositional rules with SVC, logistic or nearest-example fallback.

At most one 32-call development run may reuse the exposed cohort. A separate phase-specific permanent claim permits one 32-call fresh run. Calls are serial with no retry or response repair. Mechanical failure stops subsequent calls while retaining the full denominator. No tuning is allowed after fresh cases are exposed.

## Test plan and reference integrity

- TDD: retain the initial test snapshot and missing-module RED, the subsequent behavioral failure and final GREEN. Do not misrepresent interface absence as behavioral failure.
- CDD and BDD: strict proposal/input contracts, signed source-bound plans, development/fresh separation, current recovery, instruction-only evidence, mixed observation plus command, uncertainty and quotations.
- CBT: separately implemented producer policy oracle and consumer reducer; offline refusal controls; repeatable baseline/retrieval replay. Run both repositories' complete required suites before live inference.
- EDD: freeze code, prompt, preparation, training, baselines and thresholds before writing 32 new bundles. An independent blinded AI reviewer receives only inputs and the rubric. Preserve author answers and raw review. Any disagreement makes the whole bundle unresolved and incorrect for all methods; no relabeling or replacement.

The cases are authored synthetic examples, not representative production records. The reviewer is a separate AI context from the same model family, not human or organizationally independent ground truth. Exact text overlap is excluded, but related templates and scenarios limit population inference. Model identity is checked at the proxy boundary; the model name does not establish CPU hardware placement or immutable weight identity. No workload action, memory promotion or production authorization follows from this experiment.
