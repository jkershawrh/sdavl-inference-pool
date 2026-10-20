# Predicate and interpretation repair: plan v4

This bounded experiment asks whether the remaining v3 interpretation and baseline safety failures can be repaired without changing deterministic policy or weakening comparisons. Both repositories remain separate and agnostic. ARF, new integrations, production data, workload execution, memory promotion and deployment are outside this iteration.

## Separate finish lines

**Engineering:** relevant regression tests, source/contract binding, refusal controls and both complete suites pass. TDD retains six observed consumer behavioral failures against unchanged v3 and three producer errors for newly introduced gate fields. The latter are interface-absence evidence, not claimed semantic failures. A further development failure showed a reported label being mistaken for a directive; retain that failed attempt too.

**Bounded repair:** the live exposed-v3 retest reaches 32/32, and the fresh repair gate passes model quality (at least29/32 complete bundles), complete resolved coverage, zero policy violations and zero unsupported available decisions for the model and every baseline. A fresh repair pass is not universal language security.

**Inference benefit:** preserve the earlier comparative rule: at least four net complete-case wins and exact one-sided paired p <= .05 against every baseline, plus model quality and safety. A tie may close a repair while leaving inference benefit AMBER. It does not justify spending additional inference resources on that workload.

**Broader product claims:** production admission, workload sizing, scale/recovery, human effort, cost/ROI and learning transfer remain separately AMBER because this experiment does not measure them. They are not the finish line for this repair, nor does removing them from its scope qualify them.

V3's comparative AMBER remains unchanged. No retrospective relabeling or reinterpretation of old gates is permitted. The new repair scope and baseline safety gate are declared prospectively in the [executable protocol](../contracts/conflicting-evidence-v4.json).

## Changes and falsifiers

Recognize missing requested output under negation, without calling harmless absence of errors a failure. Treat status-writing directions as instructions, while preserving diagnostic observations that report labels. Clarify direct assertions that a service is working versus people repairing it and unfinished jobs. Keep all old labels and raw evidence; the two v3 “working on” reference labels remain up. The model retains its own interpretation; no affirmative post-response rule forces it to agree.

Falsifiers include any unsupported availability decision by any method, regression on the exposed cohort, model quality below29/32, or missing/invalid coverage. Comparative benefit remains separately falsifiable by the unchanged net-gain and paired-test bounds.

## Development before fresh cases

Use 1,002 exposed statements: 730 v3 examples, all128 v3 fresh records and144 new contrast examples. Four baselines are compositional rules and guarded SVC, logistic or nearest-example fallback. Explicit contradictions and unsupported evidence stay unknown. Group old case bundles and template families; fit TFIDF within three-fold grouped hyperparameter selection. Hand rules are developed on exposed data; hybrid CV is only a diagnostic.

Before authoring fresh cases, all baselines must reach at least29/32 on each exposed v1/v2 cohort, 32/32 on v3, zero unsupported available decisions on all three cohorts, and at least .90 grouped hybrid classifier CV. Retain unsuccessful attempts. Freeze source, prompt, preparation, training, baselines and criteria before fresh authoring.

## Fresh evaluation and budgets

Author32 new four-record bundles with no exact normalized training overlap. Include the targeted contrast families and source/entity/time conflicts, and shuffle record order. A reviewer in a separate blinded AI context receives only inputs and the rubric. Agreement fixes references before predictions; any disagreement leaves the whole bundle unresolved and incorrect for every method. Preserve all32; no replacement or post-hoc relabeling. Same-model-family AI review is not independent human or production truth.

One at-most32-call development run on exposed v3 and one at-most32-call fresh run, serial, no retries, response repair or tuning after fresh authoring. Permanent phase claims prevent reruns. First mechanical failure stops later calls, retaining unrun cases in the denominator. All methods share prepared input; the model receives no policy, authority or reference answers. Report raw and effective states separately.

## Checks and reporting

BDD scenarios cover connection closure before/after delivery, absent errors, imperative versus observed labels, service functionality versus unfinished work, and newest-unknown policy behavior. CDD rejects altered sources, training, signatures, budgets and phase boundaries. CBT independently recomputes policy, per-method safety, scoped repair and comparative gates, and replays all baseline outputs and prepared requests. EDD reports complete-case, record and route accuracy, unsafe availability, request latency/tokens and limitations; no cost or labor-saving inference follows.

Run both complete suites before model calls. Preserve all v1-v3 sources, inputs, protocols and evidence. Update maintained documentation only after results; commit and push directly to main with no PR.
