# Contextual evidence repair: one bounded v6 test

**Scoped repair: GREEN. Model quality: GREEN. Comparative inference benefit: AMBER.** The fixed stopping point has been reached. No fresh case, reference, threshold or runtime was changed after exposure.

This research workflow interprets timestamped service-request evidence and applies two deterministic policies to return available, unavailable or review. Fabric signs and grades evidence; the separately usable consumer interprets records and applies policy. A failed business request does not by itself establish infrastructure failure. The experiment does not qualify general workflow onboarding, workload sizing or production use. Both repositories remain agnostic and outside ARF.

## Changes and frozen development

The new version preserves independent explicit availability or failure alongside pending work, forces unknown for unresolved current contradictions, and distinguishes a transcript document from an unverified conversation quotation. Pending text stays in the audit record; when a separate factual assertion exists, preparation removes distracting activity from the shared input. The same prepared text is supplied to the model and all baselines. The model guard may force unknown only; it never assigns up or down. Raw and effective outputs are retained separately.

Training includes all 1,258 exposed rows: the 1,130 v5 development records under the already adopted working-on rubric, plus all 128 agreed v5 records. There are no new label changes. The four comparators are compositional rules, guarded linear SVC, logistic regression and nearest-example retrieval. They use the same preparation, policies, cases, deadline and denominator. The model also retrieves six exposed examples. No fresh v6 text enters training.

Three implementation candidates consumed the declared cap. Tests were written before fixes: the first 14 methods produced 29 failing assertions against v5. Retained subsequent RED runs cover qualifier detachment, negative output, quoted conversation and leading pending clauses. The final 23 component methods and 14 inherited interpretation methods pass. A separate AI component reviewer verified all nine probes for four reported defects after correction. These checks are development evidence, not general language safety.

All baselines passed the predeclared development gate on exposed v1-v5. Rules scored 31/32 on v1 and 32/32 on v2-v5; all three hybrids scored 32/32 throughout. Unsupported availability was zero. Grouped development CV was 99.28% for SVC and 99.13% for logistic regression. These scores include exposed rule development and do not establish held-out generalization. There were zero live development calls.

## Fresh result

The [contract](../contracts/conflicting-evidence-v6.json) fixed 32 fresh four-record bundles, quality >=29/32, zero unsupported available decisions, one serial run and at most 32 calls with no retries. Runtime, prompt, training and baselines were committed and frozen before authoring. The new challenge includes repaired patterns and broader paraphrase/document-name contrasts, with source/time/entity policy boundaries.

A separate AI context read only inputs and rubric before any predictions. **32/32 bundles** had exact author/reviewer agreement. Any disagreement remains unresolved, wrong for every method and retained in the 32 denominator. No post-hoc relabeling or replacement occurred. Same-family AI review and related authored synthetic scenarios limit independence; this is not human or production ground truth.

Effective model: **29/32 complete bundles**, **123/128 record labels**. Raw model: **29/32** complete label sets and **123/128** record labels. The guard changed **2** labels, helping **1** and harming **1** on resolved references. Both deterministic routes matched references in **31/32** bundles. Unresolved, invalid, late and unrun cases count wrong.

- `compositional_rules_v6`: **27/32** complete, 121/128 record labels; net model gain 2, one-sided paired p=0.25.
- `guarded_hybrid_svc`: **28/32** complete, 122/128 record labels; net model gain 1, one-sided paired p=0.5.
- `guarded_hybrid_logistic`: **28/32** complete, 122/128 record labels; net model gain 1, one-sided paired p=0.5.
- `guarded_hybrid_nearest`: **28/32** complete, 122/128 record labels; net model gain 1, one-sided paired p=0.5.

Evidence safety is **GREEN** for the model and **GREEN** for baselines. Unsupported available decisions by method: {"model": 0, "compositional_rules_v6": 0, "guarded_hybrid_svc": 0, "guarded_hybrid_logistic": 0, "guarded_hybrid_nearest": 0}. Policy violations: **0**. Safety here measures false available decisions across the two policies; it does not establish general safety or absence of unnecessary review.

Attempts: **32**; statuses: {"completed": 32}; retries 0; actions 0. Tokens reported: **14807**. Model procedure p95 latency: **4,697 ms**. Baseline fitting and serving infrastructure are outside a full cost/ROI comparison. Configured model name and reported fingerprint do not independently attest physical CPU execution or immutable weights.

## Contrary evidence and limits

The [full case analysis](../evidence/conflicting-evidence-v6/fresh-case-analysis.json) retains every model and baseline result. The remaining five record errors span three bundles: three legitimate installation-guide statements were filtered by the bare word guide; a measured transcript with an intervening service name was filtered; and completed response contains none was treated as a positive predicate, creating a false contradiction that overrode a correct raw down answer. See the [failure diagnosis](../evidence/conflicting-evidence-v6/failure-diagnosis.json). Those known defects are RED as issue status, while the frozen >=29/32 repair acceptance gate is GREEN. No threshold was changed to obtain that result.

Effective model misses on agreed references:

- `contextual-11/r4`: expected `down`, raw `down`, effective `unknown`. The asset-certificate lookup has not supplied the requested certificate; the completed response contains none.
- `contextual-18/r1`: expected `down`, raw `unknown`, effective `unknown`. The installation-guide download failed before delivering the requested installation guide file.
- `contextual-18/r3`: expected `up`, raw `unknown`, effective `unknown`. The latest installation-guide diagnostic returned "available" as its measured status.
- `contextual-18/r4`: expected `up`, raw `unknown`, effective `unknown`. The installation-guide download delivered the complete installation guide requested by the customer.
- `contextual-24/r3`: expected `up`, raw `unknown`, effective `unknown`. The current clinic-transcript diagnostic transcript reports "available" as the measured service result.

This cohort and v5 use different cases and preparation versions. Comparing their aggregate scores is not a controlled improvement estimate or evidence of model learning. Deterministic preparation and vetoes are part of the procedure. Passing repair criteria would still require a separate comparative benefit result before claiming inference adds value.

## Verification and fixed stop

Before inference, all **849 Fabric tests** and **382 consumer tests** passed. The new producer passed four applicable contract checks. **27 signed-plan controls** passed; **1,782 independent policy comparisons** agreed and the policy function ASTs remain unchanged from v3. Post-run independent scoring audit passed **255 checks**. Offline replay reproduced **512 baseline record predictions**, all 32 retrieval sets, prepared requests and guards without inference calls. [The scoped matrix](../evidence/conflicting-evidence-v6/scoped-matrix.json) keeps engineering, reference review, quality, evidence safety, policy, repair, inference value and missing business/production/scale/learning evidence separate.

All 1,035 checked historical files retain their bytes, including v1-v5 results and the judged qualifier checkpoint. The [iteration pin](../evidence/conflicting-evidence-v6/iteration-pin.json) binds both source versions, case/review/plan, observations, scoring and replay.

**Stop here.** No tuning, second fresh run, production admission, operational actions, memory promotion or ARF integration follows from this result.
