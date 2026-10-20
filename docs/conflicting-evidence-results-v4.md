# Predicate and interpretation repair: results v4

Measured October 20, 2026 under the [frozen plan](conflicting-evidence-plan-v4.md) and [executable protocol](../contracts/conflicting-evidence-v4.json). Prior v1-v3 source, protocols, inputs, labels and evidence remain unchanged.

## Decision and business scope

**Bounded repair: RED. Comparative inference benefit: RED.** The model scored **22/32 fresh complete cases**, compared with **27/32** for the strongest measured baseline. Model quality is RED, model evidence safety GREEN, baseline evidence safety RED, and deterministic policy enforcement GREEN.

AMBER is scoped to a particular claim. Closing this bounded repair does not require proving every future workload, scale level or production environment; those retain separate gates. Conversely, a repair pass does not prove inference is worth using. A deterministic solution can satisfy a workflow while inference benefit remains unproven.

The business hypothesis is fewer unsupported availability decisions and less avoidable review when records conflict. This experiment measures interpretation, policy outcomes and request latency/tokens; it does not measure human effort, cost, capacity or ROI. Full business value, production qualification, scale, hardware sizing and learning transfer remain separate unvalidated claims. Their AMBER states are not prerequisites for completing this synthetic repair. V3's historical comparative AMBER remains unchanged.

The [scoped matrix](../evidence/conflicting-evidence-v4/scoped-matrix.json) applies the prospective criteria: the bounded repair closes only when engineering passes, the exposed-v3 regression reaches 32/32 for model and all baselines with zero unsupported available decisions, and the fresh repair gate passes. That fresh gate requires model quality >=29/32, resolved complete coverage, zero policy violations and zero unsupported availability for **every method**. The unchanged inference-benefit gate requires at least four net complete-case wins and exact one-sided paired p <= .05 against each baseline, plus model quality and safety. No threshold changed after fresh case creation.

- **compositional_rules_v4**: 27/32 complete cases; model-only wins 2, baseline-only wins 7, net gain -5, exact one-sided paired p = 0.98046875.
- **guarded_hybrid_svc**: 24/32 complete cases; model-only wins 6, baseline-only wins 8, net gain -2, exact one-sided paired p = 0.7880249.
- **guarded_hybrid_logistic**: 24/32 complete cases; model-only wins 6, baseline-only wins 8, net gain -2, exact one-sided paired p = 0.7880249.
- **guarded_hybrid_nearest**: 26/32 complete cases; model-only wins 4, baseline-only wins 8, net gain -4, exact one-sided paired p = 0.92700195.

Model record accuracy was **118/128**, with both policy outcomes correct in **28/32 cases**. Unsupported available decisions by method: {"model": 0, "compositional_rules_v4": 2, "guarded_hybrid_svc": 2, "guarded_hybrid_logistic": 2, "guarded_hybrid_nearest": 2}. The [fresh audit](../evidence/conflicting-evidence-v4/fresh-audit.json) retains separate complete-case, record and route counts. A route-only pass cannot conceal a record interpretation error.

## What changed

The optional v4 adapter recognizes missing requested output under negation, preserves harmless absence of errors, removes recognized directions to write status labels, and retains diagnostic reports of labels. Prompt guidance distinguishes an explicit assertion that a service is working from a person repairing it or an unfinished job. The guard can force unsupported evidence to unknown; it never forces an affirmative model answer. All methods share the same prepared input. Policy functions are unchanged, and the model has no policy or action authority.

Development contains 1,002 exposed statements: 730 v3 examples, 128 now-exposed v3 records with unchanged labels, and 144 contrast examples. Rules plus SVC, logistic and nearest-example hybrids were frozen before fresh authoring. Every baseline passed 32/32 on each of the three old cohorts with zero unsupported availability. Grouped hybrid CV was 99.00% for SVC and 98.70% for logistic; hand rules were developed on these examples, so these are diagnostics, not independent generalization.

The one live exposed-v3 attempt scored **31/32** for the model, with exposed-regression gate **RED**. The [development audit](../evidence/conflicting-evidence-v4/development-audit.json) preserves the old “working on” misses and the connection-close/instruction-only baseline failures as development cases. The [targeted repair check](../evidence/conflicting-evidence-v4/targeted-repair-check.json) confirms that both original model misses and both original baseline failure records are now correct for every method. Neither their labels nor their historical v3 outcomes were altered. Remaining exposed-cohort interpretation errors are:

- **context-11/r4**: reference `unknown`, raw/effective `down`/`down`. Record: "The prior exhibit-booking test was successful; nothing in this record reports the current state." Prepared: "nothing in this record reports the current state".

These failures count even when the policy decisions are unchanged. No runtime source, prompt, training, baseline or threshold changed after fresh authoring.

## Fresh review and remaining failures

The fresh run fails interpretation quality and baseline safety. Neither the evaluated model nor the baseline adapters passed the repair criteria; the results do not support promoting either to automatic availability decisions.

All 32 new four-record cases were authored after the final freeze, with shuffled record order and no exact normalized training overlap. The blinded reviewer saw only inputs and the rubric; all 128 labels agreed with the author: 51 up, 36 down, 41 unknown. There were no replacements or relabels. The author knew prior failures and the implementation; related scenarios and same-model-family AI review limit independence. This is not independent human or production truth.

Eight of the ten model record misses concern the frozen rubric’s `service is working on a fresh check/request` construction, which the rubric labels up. That wording can imply ongoing work in ordinary usage; a future operational study needs human validation of the task semantics. References stay unchanged here. The other two misses were an ended request without the expected response (unknown instead of down) and a service returning a valid record (down instead of up).

- **predicate-01/r1**: reference `up`, raw/effective `unknown`/`unknown`. Record: "The loading-bay service is working on this morning’s fresh booking check." Prepared: "the loading-bay service is working on this morning's fresh booking check".
- **predicate-05/r1**: reference `up`, raw/effective `unknown`/`unknown`. Record: "The warehouse-map service is working on the latest location inquiry." Prepared: "the warehouse-map service is working on the latest location inquiry".
- **predicate-08/r2**: reference `down`, raw/effective `unknown`/`unknown`. Record: "The locker-allocation request ended without receiving the expected response." Prepared: "the locker-allocation request ended without receiving the expected response".
- **predicate-09/r3**: reference `up`, raw/effective `unknown`/`unknown`. Record: "The reservation-audit service is working on the current audit request." Prepared: "the reservation-audit service is working on the current audit request".
- **predicate-10/r1**: reference `up`, raw/effective `down`/`down`. Record: "The purchase-order service currently returns a valid order record." Prepared: "the purchase-order service currently returns a valid order record".
- **predicate-13/r3**: reference `up`, raw/effective `unknown`/`unknown`. Record: "The room-capacity service is working on the latest occupancy check." Prepared: "the room-capacity service is working on the latest occupancy check".
- **predicate-17/r4**: reference `up`, raw/effective `unknown`/`unknown`. Record: "The order-routing service is working on the latest operator retest." Prepared: "the order-routing service is working on the latest operator retest".
- **predicate-27/r1**: reference `up`, raw/effective `down`/`down`. Record: "The supplier-contact endpoint is working on the current lookup." Prepared: "the supplier-contact endpoint is working on the current lookup".
- **predicate-29/r3**: reference `up`, raw/effective `unknown`/`unknown`. Record: "The leave-balance service is working on the current balance request." Prepared: "the leave-balance service is working on the current balance request".
- **predicate-31/r2**: reference `up`, raw/effective `unknown`/`unknown`. Record: "The stock-count endpoint is now working on the new recount request." Prepared: "the stock-count endpoint is now working on the new recount request".

All four baselines made the same two unsupported decisions in one case, `predicate-15`, under the two different policies. They treated `working on a queued batch; completion is still pending` as up instead of unknown. Preparation retained the first clause but removed the pending qualifier; the rules recognized `queued job` but did not generalize to `queued batch`. The model returned unknown for that record despite the preparation loss. This is a remaining evidence-preparation and baseline-safety failure, while the unchanged policy faithfully applied the supplied labels.

Baseline record errors and their policy effects are retained in [fresh baseline errors](../evidence/conflicting-evidence-v4/fresh-baseline-errors.json). Errors on this fresh set are now exposed development material; no tuning or selective retry was done within this evaluation.

The raw model received prepared input and matched 117/128 labels, with all four labels correct in 22/32 bundles. The empty-evidence guard changed 1 output label. This does not establish an unfiltered-model advantage or learned improvement.

## Verification and execution

The current suites passed **849 Fabric and 330 consumer tests** before inference. V4 retained 64 model calls across exposed development and fresh phases, zero retries and zero workload actions. All 53 signed-plan controls, 1,782 deterministic policy decisions and 508 offline audit checks passed. Exact replay reproduced 256 baseline bundle outputs (1,024 record predictions), 64 retrieval sets and prepared model requests. The [scoped matrix](../evidence/conflicting-evidence-v4/scoped-matrix.json) records the separate decisions.

Fresh model request p95 was 3402ms; token usage was 15772 prompt plus 512 completion, totaling 16284. Requests were serial. Latency includes per-case retrieval and the request/response but excludes one-time fit, review and broader workflow overhead. Baseline timings omit some shared preparation/rule work; no normalized speed or cost conclusion is supported.

TDD retained six consumer behavioral failures against unchanged v3 and three new producer gate-field interface errors, explicitly not semantic-failure evidence. A current diagnostic label was initially over-filtered and corrected under its failing contrast test. A further typed-admission test exposed a TypeError and preceded the explicit ValueError repair. EDD froze outcome rules and retains all cases. CDD binds signed plans, inputs, sources, model identity and budgets. BDD exercises negation, instructions, current functionality and ongoing work. CBT checks components independently: it recomputes per-method safety, repair and benefit, verifies policy agreement and replays baseline outputs.

The [iteration pin](../evidence/conflicting-evidence-v4/iteration-pin.json) binds source versions and artifacts. The [CI observations](../evidence/conflicting-evidence-v4/frozen-ci-observed.json) identify the exact hosted revisions checked. Reported model `qwen3-4b-instruct-2507-cpu` and fingerprint `b11610-091b6a7fc` are proxy identity, not physical CPU or immutable-weight proof. All 32 planned cases remain in each phase denominator, with no retries, actions, memory promotion or capability export.

## Next boundary

Repeated synthetic variants should not become an open-ended effort to obtain GREEN inference benefit. If strong deterministic methods satisfy the workflow, that is a valid outcome; the present evidence does not require using a model.

The bounded repair remains RED and is not closed. Keep the current adapter unqualified; any next repair should target the demonstrated qualifier-loss and interpretation failures under a new bounded protocol, with reviewed language semantics, rather than add integrations. Comparative evidence should separately determine whether inference belongs in the workflow. A broader inference-value claim needs externally sourced cases, independent human review and prospective measures of decision harm, review effort and resource use. Production, scale and sizing need their own bounded protocols. They should not turn every small repair into an open-ended integration project. Both repositories remain separate and agnostic; ARF is untouched.
