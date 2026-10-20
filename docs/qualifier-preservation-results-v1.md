# Qualifier preservation and delegated label adjudication

This checkpoint repairs the demonstrated loss of unfinished-result qualifiers in an optional offline consumer component. It stops before fresh testing. Policy remains deterministic, repositories remain separate and agnostic, and ARF is untouched.

## Decision

**Scoped offline qualifier repair: GREEN. Fresh qualification: not run. Historical v4 repair: RED, unchanged.**

The component preserves “completion is still pending” in prepared evidence and prevents a retained “working on” clause from supporting a directional state. It also preserves explicit current availability or unavailability stated separately from an unfinished diagnostic. The fix therefore does not require every availability claim to have a completed test. Historical and instruction-only clauses do not gain authority from a pending-work phrase.

This is an opt-in offline component in the consumer, not a replacement for the frozen v4 runner or a live v5 experiment. Its functions can prepare evidence, check a rule/hybrid proposal, or guard retained model labels; they make no network requests and grant no action authority. Bare “working on” semantics in the old adapter remain unchanged at this checkpoint. The new judged semantics must be bound explicitly in the next protocol and training/reference overlays.

## LLM adjudication requested by the owner

The owner delegated the ambiguous labels to an LLM judge. A separate context received only the task definition and 27 literal records: the 14 disputed statements, 10 existing unknown contrasts and three explicit anchors. It did not receive historical labels, implementation, model predictions or the primary agent’s recommendation.

The judge chose **unknown for all 14 disputed statements**, unknown for the ten contrasts, up for explicit availability and successful completion, and down for the failed-request anchor. Its prospective rule is:

> “Working on” a request or check alone describes ongoing activity. Use unknown unless the record independently establishes current availability, successful operation, unavailability or failure. Explicit availability can suffice for up without a completed test. Recency and absence of reported errors do not establish success.

The [complete label review](working-on-label-review-v1.md) lists all 14 statements. The [adjudication decision](../evidence/qualifier-preservation-v1/adjudication-decision.json) adopts this rule for future protocols under the user’s delegated review, not as human-labeled truth. The initial proposal remains preserved as a predecision artifact; the decision record contains the subsequent resolution. Medium-confidence alternative language readings remain documented. A clarification distinguishes an unknown service state from an unresolvable reference label: all 27 labels were adjudicated under the proposed rule.

No historical label, training row, score or cohort membership changed. We did not regrade v4 under the new rule or call the changed labels improved model accuracy. The judge is a same-family AI in a separate context; this is not independent human or production ground truth.

## Checks and observed limits

The initial 12-method TDD run retained 14 failed assertions/subtests against unchanged v4. The initial candidate passed those 12 methods. Two additional contrasts, prompted by the judge’s distinction between explicit availability and unfinished diagnostics, exposed over-conservative suppression. One implementation correction resolved both. Review then exposed an exception that could ignore an explicitly contradictory clause in the presence of separate success and pending-check statements. A new failing test preceded the second correction, which preserves that contradiction as unknown. The final **15 component tests** and the full **345-test consumer suite** pass. This used three implementation candidates, exactly the cap of the initial candidate plus two corrections. All intermediate failures and passing runs are retained.

Exposed offline replay covered **128 bundles / 512 records** from v1-v4. It compared the candidate guard with both the original retained outputs and the inherited v4 guard, separating inherited filtering from this repair. Only two compositional-rule records changed: the pending batch and the queued lookup without a completed result. Both become unknown. Fourteen per-method label changes are attributable to the new qualifier handling and match unchanged unknown references.

On retained v4 baseline proposals, the two unsupported availability decisions per baseline fall to zero. These were two policies applied to one case, not two independent failure cases. No new unsupported availability appeared on any of the four exposed cohorts. This is a counterfactual guard replay: no model was rerun and no classifier was retrained. The model’s retained v4 result remains 22/32. Baseline guard-replay complete-case counts are retained in [replay evidence](../evidence/qualifier-preservation-v1/replay.json); they are not fresh generalization or a reissued historical score. The first replay report is also retained; the second separates incremental qualifier effects from inherited filtering.

A separately implemented reducer agreed with the unchanged consumer policy on **20,736 decisions**, covering all 81 label combinations for each exposed bundle under both policies. Fabric runtime and all earlier consumer runtime files remain unchanged. Fabric received only evidence and documentation updates; its previous published revision passed CI. We did not claim a new Fabric test run for documentation-only changes.

The previous consumer main CI run failed three existing load/fairness checks when it observed no deferrals. Its [failure evidence](../evidence/qualifier-preservation-v1/prior-ci-observed.json) is preserved. The same tests pass in this checkpoint’s full local suite. No fairness code or threshold was changed, and this checkpoint does not claim that separate issue is repaired. Hosted results apply only to their exact revision.

## Fixed stopping point

The [preimplementation contract](../contracts/qualifier-preservation-v1.json) bounded the code repair and review checkpoint. The user’s later request authorized one independent LLM judge context and one clarification, replacing personal label review. There were **zero workload inference calls and zero fresh cases**, with no production access, actions or memory promotion.

This checkpoint is complete. Stop here. A later fresh experiment must explicitly bind the adjudicated semantics, revised development overlays, candidate code, references, acceptance criteria and a finite case/call budget before authoring fresh cases. Do not expand the current repair into new integrations, scale qualification or a campaign to force an inference advantage. Broader product claims retain their own scope.
