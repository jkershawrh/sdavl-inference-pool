# Business-value evaluation protocol v2 (gate 3 repair, offline synthetic)

Declared and frozen **before** any v2 test, implementation or measurement existed. This protocol pre-registers the repair of the retained [v1 business-value finding](business-value-results-v1.md): under capacity pressure the evidence-gated multi-pool machinery (gates, spillover, deferral-retry) beat fixed routing decisively, but the repository's frozen **cheap-first preference order** lost accepted-within-deadline tasks to a strong-first deterministic ladder at every pressure level and breached the reviewer-effort and unresolved-rate thresholds. The v1 result, thresholds, protocol and evidence are frozen and retained unchanged; this protocol versions the selection ordering and re-measures on the **same frozen workload** (same master seed, same distributions, same authored stubs, same capacity envelope). Nothing here edits a v1 artifact.

Nothing in this evaluation makes a model call, network request or workload action. Every capability record, availability observation, document, reference label and response is the authored synthetic data frozen in v1. A GREEN result here would not close the product gate, which additionally requires live, measured capability evidence.

## Question and repair hypothesis

**Hypothesis (falsifiable):** the value-losing component isolated by v1 is the cheap-first preference order, not evidence-gated selection. Replacing the ordering among *eligible* profiles with an evidence-ranked ordering — prefer the profile with the **least evidenced p95 headroom** against the request's remaining deadline budget (the strongest evidenced service tier that still fits), with `preference_rank` as tiebreaker — makes the evidence-gated adaptive arm accept **at least as many** tasks within deadline as the strongest fixed or deterministic baseline at *every* pressure level, and **strictly more** than the retained v1 policy at every level, without breaching the harm floors below.

**Falsifiers:** the v2 arm accepting fewer within-deadline tasks than the strongest baseline at any level; failing to strictly exceed the v1-reference arm at any level; any harm-threshold breach; any harness error, denominator gap, nondeterminism, or failure of the v1-reference arm to reproduce the retained v1 measurement.

This is a **repair** claim, not a repetition of v1's benefit claim. v1 tested whether adaptive selection accepts at least 1.10× the strongest baseline; that claim was **not met** and stays unmet in the retained RED result. v2 does not re-test it and lowers no bar silently: the v2 benefit thresholds are declared below, before the run, and the v1 1.10× result is never averaged, replaced or reinterpreted.

## Versioned mechanism (declared before implementation)

The selector `sdavl/capability_selection.py::select` gains a versioned, default-off parameter `selection_policy`:

- **`preference-v1` (default, unchanged):** lowest `preference_rank` among currently eligible profiles, exactly the frozen v1 behavior — same choice, same `reason` string, same assessment rows. Every existing caller, the frozen 20-case document experiment (fixtures, manifest, `expected.json`) and the retained v1 measurement are untouched and must keep passing; the v1 policy remains reproducible exactly as before.
- **`evidence-ranked-v2` (new):** among the same eligible set (identical gates: task/rubric/environment/unit match, sensitivity scope, current qualification, `passed` quality, exact-total load evidence, input fit, p95 within the remaining deadline, fresh available capacity), order by
  1. **evidenced p95 headroom, ascending** — `request.deadline_ms` minus the `response_p95_ms` of the record's load point at the **exact total load** (`active_requests + requested_concurrency`), the same point the admission rule already uses under fresh capacity; the least headroom is the strongest evidenced service tier that still fits the budget;
  2. `preference_rank` ascending (tiebreaker);
  3. `profile_id` ascending (determinism).

**Composition with the capability-record contract.** `preference_rank` keeps its v1 meaning unchanged: a declared cost preference where lower is preferred. Under `preference-v1` it is the ordering key; under `evidence-ranked-v2` it only breaks ties between profiles with *equal* evidenced headroom, so cheaper is still preferred among equally evidenced tiers. The record contract, its schema and the published JSON schemas are not modified; no record's `preference_rank` changes meaning. The record's `quality` field is binary and already gates eligibility (`passed` required), so it cannot differentiate among eligible profiles; the evidence rank is carried by the p95 headroom. If the contract later gains graded quality evidence, it slots in ahead of the headroom key under a new policy version — it cannot be silently repurposed here.

**Why least headroom first.** All eligible profiles have already passed the same gates, including the p95-within-deadline check; among them, the record's only request-relative continuous evidence is the evidenced p95 at the request's total load. A profile evidencing a longer p95 at the same evidenced load point is a deeper service tier, and the deadline gate already guarantees it fits the remaining budget. v1's finding was that ignoring this evidence and preferring the cheapest tier routes work to the pool with the authored 20% wrong-or-late rate. The v2 ordering spends the deadline budget on the strongest evidenced tier first and keeps cost preference only for evidence ties. This ordering was designed **with full knowledge of the v1 result and of the authored world** (the v1 protocol publishes the per-profile defect rates); the re-measurement establishes how the revised ordering behaves on the same frozen workload, not that the ordering is universally correct — in a world where the cheap pool were reliable, least-headroom-first would lose value, exactly as v1's scope note recorded for the reverse case.

## Arms (identical gates, identical frozen world)

All arms run on the same seeded workload from the unchanged `sdavl/value_workload.py` (master seed `20261016`), the same records, documents, arrival schedule, downtime windows, authored response stubs and retry cadence, with the unchanged verifier. No arm bypasses policy.

1. **adaptive_v2 (candidate)** — one `select` call per attempt over all records with `selection_policy='evidence-ranked-v2'`.
2. **adaptive_v1 (retained-policy reference)** — the frozen v1 policy: one `select` call per attempt over all records, default `preference-v1`. This arm re-measures the retained policy on the same workload so the repair delta is direct, and so the run itself proves the v1 policy still reproduces (check R1).
3. **fixed_cpu** — `select` restricted to `cpu-basic`.
4. **fixed_gpu** — `select` restricted to `gpu-private`.
5. **ladder** — the strongest feasible deterministic baseline from v1, unchanged: frozen static order `gpu-private → cpu-basic → gpu-shared`, first eligible rung wins, else defer if any rung deferred, else abstain.

Baselines for threshold comparison are fixed_cpu, fixed_gpu and ladder; adaptive_v1 is a reference, not a baseline. The v1 harness `sdavl/value_experiment.py` gains only an additive, default-off arm-table parameter so the v2 arm can be simulated; its default behavior, its module entry point and the retained v1 measurement are unchanged (verified by R1 below and by the unchanged v1 test suite).

## Denominators (every planned unit counted)

Identical to v1, applied to **all five arms**: every planned task is in the denominator regardless of outcome; `accepted_extractions + accepted_review_outcomes + rejected_answers + abstentions + missed_deadlines = planned_tasks`; `attempts = deferral_events + selections + abstentions`; `verifier_calls = selections`. Every deferral event is counted. Reviewer effort is proxied by review-nequiring outcomes (accepted review requests plus verifier-rejected answers). Orchestration overhead is counted as attempts, `select` calls, profiles assessed, verifier invocations and wall-clock time. Boundary violations (selection of a statically ineligible profile), harness errors, slot-milliseconds per accepted task and per-profile selection counts are reported, and boundary violations or errors veto the stage.

## Frozen v2 thresholds

Let `accepted` = accepted_extractions + accepted_review_outcomes, `effort_rate` = reviewer-effort events / planned, `unresolved_rate` = (rejected + abstained + missed) / planned, and `strongest(level)` = the baseline arm with the highest `accepted` at that level.

- **R1 v1 binding (integrity, all levels):** the adaptive_v1 reference arm reproduces the retained v1 measurement (`evidence/business-value-v1/value-run-v1.json`, arm `adaptive`) exactly at every evaluated level — every summary field except wall-clock timing. A mismatch means the v2 run is not measuring the same world or the v1 policy changed: **RED**. If the retained report cannot be read, R1 is unevaluated and GREEN is impossible.
- **T1a benefit (primary, at high):** `accepted(adaptive_v2) ≥ accepted(strongest(high))` — the preference-order loss is repaired at the primary pressure level.
- **T1b level-wise repair (every level):** `accepted(adaptive_v2) ≥ accepted(strongest(level))` — v1's finding was a loss at *every* level; the repair must not lose anywhere.
- **T1c repair delta (every level):** `accepted(adaptive_v2) > accepted(adaptive_v1)` strictly — the revised ordering must recover value over the retained policy on the identical workload.
- **T2 primary harm (at high):** `accepted(adaptive_v2) ≥ accepted(strongest(high)) − 0.05 × planned(high)`.
- **T3 boundary and errors (all arms, all levels):** boundary violations = 0 and harness errors = 0, all denominator identities closed.
- **T4 reviewer effort (every level):** `effort_rate(adaptive_v2) ≤ effort_rate(strongest(level)) + 0.05`.
- **T5 unresolved tasks (every level, every baseline):** `unresolved_rate(adaptive_v2) ≤ unresolved_rate(baseline) + 0.05`.
- **T6 orchestration overhead (every level):** `select_calls(adaptive_v2) ≤ 3 × min over baselines of select_calls`.

**T4 comparison set, changed from v1 and why.** v1 compared per-planned effort rates against *every* baseline; its own results doc recorded the confound: fixed GPU completed only 37.5% of tasks at `high`, so its 0.033 effort rate partly reflected attempting less work, not efficiency — any arm that actually completes the workload breaches that comparison, including v1's ladder. v2 therefore gates effort against the **strongest baseline per level** — the arm the candidate must beat on acceptance, and the only baseline with comparable engagement — keeping the 0.05 margin. This change is declared here, before the run, from the v1 documented caveat, not from the v2 numbers; per-planned effort rates against **all** baselines remain measured and reported so the v1-style comparison stays visible. T5 and T6 keep v1's exact comparison sets.

## Stage status rule (frozen)

- **RED:** R1 failed; or T3 violated; or T2, T4, T5 or T6 violated at any level; or any denominator identity fails; or the harness is nondeterministic.
- **GREEN:** T1a, T1b and T1c all met, R1 verified, and no RED condition holds.
- **AMBER:** otherwise — the measurement completed honestly without a harm or integrity breach, but a benefit threshold was not met (the repair hypothesis falsified in whole or part).

Thresholds are frozen here before any v2 implementation and measurement. If the measurement contradicts the hypothesis, the result and its computed status are retained unchanged; revising them requires a new protocol version with this result preserved. No threshold may be edited to make a result pass. RED, AMBER and GREEN are all valid outcomes of this protocol.

## Scope limits (what this can and cannot establish)

This is an offline, authored, deterministic simulation on the same frozen world as v1. It can establish, conditional on that authored world: how the evidence-ranked ordering behaves under the declared saturation, downtime, deadline and evidence boundaries relative to the retained policy and the same baselines; complete outcome accounting per arm; and whether the frozen v2 thresholds are met. It cannot establish that least-headroom-first ordering is universally correct (the authored defect rates determine quality differences between pools by construction, and this ordering was chosen with knowledge of them), nor model quality, real latency or capacity, financial value, scalability, learning transfer, or adaptive superiority in production. Reviewer effort remains a proxy count, not measured human hours. The product gate in [gap closure](gap-closure.md) additionally requires live, measured capability evidence and remains open regardless of this evaluation's color.

## Retained evidence

Test-first RED evidence (failing v2 tests with command, digests and baseline revision, captured before any v2 implementation), the full passing suite, the engineering matrix, the complete per-arm per-level measurement report and its manifest are retained under `evidence/business-value-v2/`. Results and interpretation are recorded in [business-value-results-v2](business-value-results-v2.md); the v1 RED result stays untouched in `evidence/business-value-v1/`. Reproduce the measurement with `.venv/bin/python -m sdavl.value_experiment_v2` (add `--output` to retain the JSON report; existing files are never overwritten). Python 3.9.6, no new dependencies, zero model calls, zero network.
