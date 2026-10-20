# Conflicting evidence context repair: plan v3

The business hypothesis is that preparing current evidence without losing its qualifiers can reduce unsupported availability decisions, and that inference can interpret remaining factual language more accurately than stronger deterministic comparators. The counterexample is either an unsupported available decision or insufficient complete-case gain against any comparator. Costs, reviewer effort and production ROI remain unmeasured.

The [executable protocol](../contracts/conflicting-evidence-v3.json) defines all frozen thresholds. No earlier protocol or evidence is changed. This adapter remains optional, provider-neutral and separate in each repository; ARF and production data are excluded.

## Repairs and contract

Preserve the effect of a no-current-observation qualifier instead of discarding it while leaving a historical success. Recognize dated copied/archive context across sentence boundaries until a supported current observation supersedes it. Remove recognized requests to rewrite, replace or reframe an outcome while preserving separately asserted current facts. Keep genuine current reporting and diagnostic output. The language filter is bounded: over-filtering and missed instructions both count as errors.

Every method receives the same prepared evidence. The model returns four independent state labels, with raw responses, preparation decisions and effective states retained. Empty supported evidence forces unknown. Policy remains the unchanged deterministic source/entity/recency reducer. A model never selects policy or executes an action.

## Baselines and development gate

Use 730 exposed development statements: all prior development examples, all v2 fresh records now exposed, and 144 new authored contrast examples. Keep template families and old bundles grouped for fold-local TFIDF and three-fold hyperparameter selection. Hand rules are developed on exposed examples; grouped CV remains a development diagnostic.

The four comparators are compositional rules and three hybrids using SVC, logistic or nearest-example fallback. Explicitly contradictory current predicates and unsupported evidence remain unknown for all hybrids; only unmatched language can use a learned fallback. Before any fresh case is created, **every baseline must reach at least 29/32 complete cases on each exposed v1 and v2 cohort**, and both hybrid classifier CV fractions must reach .90. Preserve failed development attempts.

## Fresh evaluation and stopping

Freeze implementation, prompt, filter, training, baselines and criteria before authoring 32 new four-record bundles. Include both targeted failures, current-evidence contrast cases, reporting language and policy metadata conflicts. Exclude exact normalized prior/development matches. A separate AI reviewer sees only inputs and the label rubric, with no author answers, implementation or predictions. Any disagreement makes the whole bundle unresolved and incorrect for every method; preserve every case without relabeling or replacement.

Complete-case quality requires all four state labels, both policy outcomes and the 30-second deadline to pass in at least 29/32 bundles. Added value requires at least four net wins and exact one-sided paired p <= .05 against **each** comparator, plus quality and zero policy violations.

**New independent veto: zero unsupported available decisions across the two policies.** Any available result where the resolved reference requires review or unavailable is RED and vetoes value, even if 29/32 quality passes. Unresolved or incomplete model coverage cannot establish GREEN evidence safety. This is a new preregistered bound, not a regrading of v2.

At most one 32-call development run on exposed v2 and one 32-call fresh run, serial, without retries or response repair. Permanent phase claims prevent reruns. The first mechanical failure stops later calls; all 32 planned cases remain in the denominator. No source, prompt, answer or baseline tuning after fresh cases are created.

## Engineering proof

TDD retains tests run against unchanged v2 before implementation, their source hashes and observed semantic failures. Additional regression checks cover strict proposals, phase admission and full-denominator stop behavior. CDD binds signed plans to exact versions, source, inputs and model profile. BDD covers dated quotations with no current test, rewritten-outcome requests, actual current corrections, legitimate reporting and explicit contradictions. CBT checks the separate policy implementations, signed-plan refusal controls, scoring integrity and exact offline replay. Run both full repository suites before model calls.

Keep engineering, research quality, measured comparative benefit and production claims separate. Independent AI review in the same model family is not independent human truth. Authored related scenarios are not a representative production sample. No hardware-sizing, scale, learning-transfer, memory-promotion or action-authorization claim follows from this experiment.
