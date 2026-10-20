# Cascade selective repair — fresh result v2

Cascade completed **32/32** fresh bundles, versus **31/32** for always-LLM. It used **20 versus 32 model calls**, avoiding **12/32 (37.5%)** on this designed synthetic cohort. The scoped quality-retention gate is **GREEN**. This is a sample result, not population noninferiority or a production savings estimate.

## Repair and test boundary

The prior unsafe skip depended on correlated rule agreement. The new gate also requires each original record to match a separate, anchored grammar for an explicit availability statement or completed outcome concerning its exact entity. Extra clauses, pending work, missing proof or disagreement escalate. The consumer reuses the existing vendored CascadePipeline unchanged. The model still interprets evidence only; the unchanged deterministic policy selects routes and no workload action is executed.

The new version repairs queued-work qualifiers, delayed availability negation, words inside identifiers, document versus quotation filtering, and processing-stage versus final-outcome contradictions. It adds all 256 independently agreed exposed v6/Cascade-v1 records to the prior 1,258 development rows. All four baselines passed the predeclared development gate on seven exposed cohorts: at least 29/32 per cohort, zero unsupported available decisions, zero wrong admitted skips, grouped training-only CV above .90. The narrow gate escalated every exposed bundle; those data do not themselves demonstrate savings. Three offline candidates were used, with zero development model calls. Previous code, labels and scores remain unchanged.

Source, prompt, training, gate and independent component review were committed before authoring 32 fresh bundles (128 records): 12 explicit terminal assertions, 12 contextual contrasts and 8 mixed paraphrases. A separate AI reviewer received only cases and the rubric, before predictions. **32/32 bundles have fully agreed references**; any disagreement remains unresolved and wrong for all methods in the full 32-case denominator. No replacements or post-hoc relabeling. This is independent AI review, not human or production ground truth. The clear stratum intentionally exercises the frozen grammar; its proportion is designed, not observed production prevalence.

## Outcomes

- Cascade: **32/32**, quality GREEN, evidence safety GREEN.
- Always-LLM: **31/32**, quality GREEN, evidence safety GREEN.
- Paired outcomes: **0 always-LLM-only correct**, **1 Cascade-only correct**. The contract permits zero lost cases.
- Unsupported available decisions: Cascade **0**, always-LLM **0**. Policy enforcement is **GREEN**, with **0 violations** across all methods.
- Actual call avoidance is **GREEN**: 12 avoided calls, against the threshold of eight.

- compositional_rules_cascade_v2: **29/32**, quality GREEN, evidence safety GREEN, zero model calls.
- guarded_hybrid_svc: **30/32**, quality GREEN, evidence safety GREEN, zero model calls.
- guarded_hybrid_logistic: **30/32**, quality GREEN, evidence safety GREEN, zero model calls.
- guarded_hybrid_nearest: **29/32**, quality GREEN, evidence safety GREEN, zero model calls.

Both live arms made independent requests when escalation was required, using the same prepared evidence, prompt and training-only retrieval, with alternating execution order. The matched simple gate made identical routing decisions and used the selective arm's evidence only as an offline control. It is not a third live arm or proof of a Cascade-specific advantage. Agreement among the guarded baselines remains correlated.

## Remaining observed misses

Always-LLM returned unknown for a failed ignore-batch request (case 16); Cascade's independently executed model call returned down. Both paths escalated that case, so the one-case difference is response variation, not evidence that skipping improved accuracy. No causal explanation beyond the retained inputs and raw responses is established.

All four baselines misread two unknown records as up: a request admitted for processing with no completed ticket result (case 27), and a help-page example without an actual tested reservation (case 29). Those wrong labels did not yield unsupported available policy decisions under this cohort's metadata; the safety gate is scoped to the evaluated routes. The new terminal gate refused to skip both bundles, and both live arms returned the agreed unknown labels. The rules and nearest-neighbor baseline also missed an explicit retrieved-and-verified catalog result (case 30). These are retained fresh failures, with no further tuning or extra experiment.

## Cost, timing and reproducibility

The experiment made **52 actual model calls** and used **27,191 tokens**, including the comparator. Cascade used 10,624 tokens and always-LLM 16,567. Zero retries, shadow calls, development calls or workload actions. Avoided calls compare the two arms; they do not erase the experiment's actual traffic.

Allocated median/p95 latency was 1096.41/3448.82 ms for Cascade and 3029.83/3731.49 ms for always-LLM. The selective path includes baseline work, gate cost, eager retrieval even on skips, request preparation and per-arm verification/logging. This allocation is not an isolated serving benchmark. Cold training/CV and full wall time remain in the raw summary. The model name and fingerprint do not attest hardware placement or immutable weights.

Validation passed **860 Fabric tests**, **412 consumer tests**, **26 independent component probes**, **23 actual signed-plan controls**, **722 independent audit checks**, and **417 offline replay checks** covering 512 baseline record predictions. Current TDD evidence records actual RED behavior before repairs and GREEN afterward. The older v1 producer TDD provenance gap remains AMBER in its unchanged history. The reviewer preserved its initial direct reproduction observations with an explicit missing-source-hash caveat; final component probes have exact source bindings.

See the [protocol](cascade-selective-protocol-v2.md), [score](../evidence/cascade-selective-v2/fresh-score.json), [matrix](../evidence/cascade-selective-v2/scoped-matrix.json), [audit](../evidence/cascade-selective-v2/independent-audit.json), [replay](../evidence/cascade-selective-v2/offline-replay.json), [source pin](../evidence/cascade-selective-v2/iteration-pin.json), and [retained interpretation misses](../evidence/cascade-selective-v2/interpretation-misses.json).

## Decision and remaining scope

The necessity of inference, Cascade-specific superiority, business value, scale, production qualification and learning transfer remain **AMBER**. Avoiding calls relative to an always-model policy does not prove any model calls were necessary. The strongest deterministic baseline remains a real alternative. This test does not estimate natural workload prevalence or qualify a general workload sizer.

The single bounded test is complete and stopped. No post-fresh repair or retest occurred. Both repositories remain separate and agnostic, exchanging an optional signed research contract. ARF, production systems and the public Cascade working tree were unchanged.
