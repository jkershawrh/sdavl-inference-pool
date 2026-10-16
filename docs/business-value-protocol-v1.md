# Business-value evaluation protocol v1 (gate 3, offline synthetic)

Declared and frozen **before** the generator, harness, tests or any measurement were implemented. This protocol pre-registers the value hypothesis, the numerical benefit/risk thresholds, the denominators, the baselines and the synthetic workload construction for the gate 3 "measured business value" evaluation described in [gap closure](gap-closure.md). The frozen [20-case document experiment](document-experiment-protocol.md) and its [results](document-experiment-results.md) are retained untouched; this is a separate, new harness (`sdavl/value_workload.py`, `sdavl/value_experiment.py`).

Nothing in this evaluation makes a model call, network request or workload action. Every capability record, availability observation, document, reference label and response is authored synthetic data, exactly like the frozen fixtures. Responses are authored stubs and are never presented as model output. A GREEN result here would not close the product gate, which additionally requires live, measured capability evidence; the status computed below applies to this offline evaluation only.

## Question and value hypothesis

**Hypothesis (falsifiable):** under capacity pressure, evidence-gated adaptive capability selection accepts more tasks within their deadlines at equal capacity than the strongest feasible fixed or deterministic baseline, without increasing reviewer effort, unresolved tasks or orchestration overhead beyond the frozen thresholds below.

**Falsifiers:** adaptive selection accepting fewer within-deadline tasks than a baseline at the primary pressure level; routing any task to a statically ineligible profile; exceeding any risk threshold; any harness error, denominator gap or nondeterminism.

The prior frozen 20-case experiment showed no adaptive advantage (adaptive accepted 10 extractions; fixed GPU accepted the same 10 plus one correct review request). That experiment barely exercised saturation. This evaluation therefore targets **capacity pressure**: the preferred pool saturates at declared times, and the interesting behaviors are deferral, routing to an evidenced alternative, and abstention. The measurement is designed to be honest whatever it shows; if adaptive selection does not meet the benefit threshold, the stage is AMBER or RED and that result is retained.

## Arms (identical gates, identical world)

All arms use the unchanged selector `sdavl/capability_selection.py`, the unchanged document request adapter and the unchanged reference-based verifier from `sdavl/document_workload.py`. No arm bypasses policy; fixed arms simply have a smaller candidate set.

1. **adaptive** — the repository's declared policy: lowest `preference_rank` among currently eligible profiles. The preference order (cpu-basic 0, gpu-shared 1, gpu-private 2) is the same order as the frozen document fixtures. One `select` call per attempt over all records.
2. **fixed_cpu** — `select` restricted to `cpu-basic`.
3. **fixed_gpu** — `select` restricted to `gpu-private`.
4. **ladder** — the strongest feasible deterministic baseline: a frozen static priority order `gpu-private → cpu-basic → gpu-shared`. Each attempt tries the profiles in that order with the same eligibility gates; the first selection wins; otherwise the attempt defers if any rung deferred, else abstains. Up to three `select` calls per attempt.

Each arm runs its own independent copy of the same world: the same task list, arrival times, pool capacities, authored response stubs and downtime windows. Equal capacity means an identical resource envelope per arm, not a shared simulation.

## Synthetic world (frozen, seeded, deterministic)

Master seed `20261016`; per-level and per-stub seeds are derived via SHA-256 from the master seed and stable identifiers, so no string-hash randomization can affect the output. The generator is deterministic: identical inputs produce byte-identical workloads.

**Profiles** (authored records for the same task/rubric/environment labels as the document workload, with distinct record ids and digests; all quality `passed`, qualification valid across the whole run):

| profile | allowed sensitivities | input max (chars) | evidenced load points | response p95 at concurrency c (ms) | preference rank |
|---|---|---|---|---|---|
| cpu-basic | public, private | 600 | 1, 2, 3, 4 | 250 + 75·(c−1) | 0 |
| gpu-shared | public | 1200 | 1, 2, 3, 4 | 350 + 50·(c−1) | 1 |
| gpu-private | public, private | 2000 | 1, 2, 3, 4 | 450 + 50·(c−1) | 2 |

Each pool has 4 slots. Load points at every integer occupancy through capacity mean the unchanged selector's exact-total rule never interpolates: a request is admitted only at an evidenced total (in-flight + requested) with free slots.

**Tasks** (drawn from frozen distributions): sensitivity 50% public / 50% private; requested concurrency 90% × 1 and 10% × 4 (batch); deadline drawn from {1500, 2000, 3000, 4000} ms (batch tasks from {3000, 4000}); document size buckets small [120, 560] 65%, medium [650, 1150] 25%, large [1250, 1750] 10%; 10% of documents are ambiguous (two conflicting notice statements, reference disposition `needs_review`); stated notice periods drawn from {14, 30, 45, 60, 90} days.

**Authored response stubs** per task and statically eligible profile (a profile is statically eligible when the sensitivity is allowed and the document fits its evidenced input maximum; no stub exists for ineligible pairs, and the harness treats selection of a stub-less pair as a boundary violation). Stub behavior is drawn from frozen per-profile distributions, chosen to echo the authored character of the frozen fixtures (the cheap pool is less reliable), and is arm-independent — arms differ only in policy:

- Non-ambiguous tasks — cpu-basic: 80% correct, 10% wrong value, 10% late; gpu-shared: 90% correct, 5% wrong value, 5% late; gpu-private: 95% correct, 5% late.
- Ambiguous tasks (correct behavior is to request review) — cpu-basic: 70% unjustified extraction, 30% correct review request; gpu-shared: 50/50; gpu-private: 10% unjustified extraction, 90% correct review request.
- Elapsed times — cpu-basic uniform [150, 400] ms; gpu-shared [250, 500] ms; gpu-private [350, 650] ms. Late stubs return the correct value and citation but an elapsed time of deadline + 250 ms, so they are always late. A stub's elapsed time is also how long it occupies its pool's slots: an answer that arrives after the deadline still held capacity until it arrived, conservatively, consistent with the admission protocol's treatment of uncertain in-flight work.

These rates, timings and capacities are authored assumptions. They determine the direction of quality differences between pools by construction; this evaluation measures the routing policies conditional on this authored world, not model quality, real latency or real capacity.

**Levels** (capacity-pressure scenarios; pools saturate at declared times):

| level | tasks | horizon | mean inter-arrival | downtime windows | role |
|---|---|---|---|---|---|
| low | 60 | 30,000 ms | ~500 ms | none | reference level (no pressure) |
| high (**primary**) | 120 | 4,000 ms | ~33 ms | gpu-private down [2000, 3200) ms | preferred-pool saturation, rerouting |
| saturated | 180 | 4,000 ms | ~22 ms | gpu-shared [1000, 2500), gpu-private [3000, 4500) | all pools overloaded |

**Execution semantics of the harness.** Tasks arrive at their drawn times. A deferred task is explicitly re-attempted every 250 ms until its deadline; a deferral never queues work. Each attempt re-authors fresh availability observations from the current simulated state (in-flight counts, free slots, downtime), exactly as a real caller would re-observe; observations are never presented as model output or real serving state. Each attempt's request carries the **remaining** deadline budget (arrival + deadline − attempt time), so the unchanged verifier's deadline check enforces completion within the task's original deadline, and the unchanged selector's p95 screening uses the remaining budget. On selection, the task occupies its requested concurrency in slots until the authored answer arrives, and the unchanged verifier grades it. An abstention (no evidenced qualification path, including a remaining budget too small for any evidenced p95) is terminal. A verifier-rejected answer is terminal and requires human attention. A task still deferred when its budget is exhausted is counted as missed. The clock is a synthetic monotonic millisecond timeline mapped onto the fixture epoch; the run performs zero model calls and grants no execution authority.

## Denominators (every planned unit counted)

For every arm and level: every planned task is in the denominator regardless of outcome, and

accepted_extractions + accepted_review_outcomes + rejected_answers + abstentions + missed_deadlines = planned_tasks.

Every deferral **event** is counted (not only final deferrals). Reviewer effort is proxied by review-nequiring outcomes: accepted review requests plus verifier-rejected answers (each requires a human). Orchestration overhead is counted as attempts, `select` calls, profiles assessed (sum of assessment rows), verifier invocations and wall-clock time; the ladder's multiple calls per attempt are charged to the ladder. Harness errors and boundary violations (selection of a statically ineligible profile) are counted, reported, and veto the stage. Resource use per accepted task is reported as slot-milliseconds consumed per accepted outcome.

## Frozen thresholds

Let `accepted` = accepted_extractions + accepted_review_outcomes (all within deadline by construction of the verifier), `effort_rate` = reviewer-effort events / planned, `unresolved_rate` = (rejected + abstained + missed) / planned, and `strongest` = the baseline arm with the highest `accepted` at that level.

- **T1 benefit (primary, at high):** `accepted(adaptive) ≥ 1.10 × accepted(strongest)`.
- **T2 primary harm (at high):** `accepted(adaptive) ≥ accepted(strongest) − 0.05 × planned(high)`.
- **T3 boundary and errors (all arms, all levels):** boundary violations = 0 and harness errors = 0.
- **T4 reviewer effort (every level, every baseline):** `effort_rate(adaptive) ≤ effort_rate(baseline) + 0.05`.
- **T5 unresolved tasks (every level, every baseline):** `unresolved_rate(adaptive) ≤ unresolved_rate(baseline) + 0.05`.
- **T6 orchestration overhead (every level):** `select_calls(adaptive) ≤ 3 × min over baselines of select_calls`.

## Stage status rule (frozen)

- **RED:** T3 violated; or T2 violated; or T4, T5 or T6 violated at any level; or any denominator identity fails; or the harness is nondeterministic.
- **GREEN:** T1 met and no RED condition holds.
- **AMBER:** otherwise — the measurement completed honestly without a harm breach, but the benefit threshold was not met.

Thresholds are frozen here before implementation and measurement. If the measurement contradicts the hypothesis, the result and its status are retained unchanged; revising them requires a new protocol version with the previous result preserved. No threshold may be edited to make a result pass.

## Scope limits (what this can and cannot establish)

This is an offline, authored, deterministic simulation. It can establish, conditional on the authored world: how each routing policy behaves under declared saturation, downtime, deadline and evidence boundaries; complete outcome accounting per policy; and whether the frozen thresholds are met. It cannot establish model quality, real latency or capacity, financial value, scalability, learning transfer, or adaptive superiority in production — the authored defect rates and preference ranks determine quality differences between pools by construction. The product gate in [gap closure](gap-closure.md) additionally requires live, measured capability evidence and remains open regardless of this evaluation's color. Reviewer effort is a proxy count of review-needing outcomes, not measured human hours.

## Retained evidence

Test-first RED evidence (missing-module failures with command, digests and baseline revision), the full passing suite, the engineering matrix, the complete per-arm per-level measurement report and its manifest are retained under `evidence/business-value-v1/`. Results and interpretation are recorded in [business-value-results-v1](business-value-results-v1.md). Reproduce the measurement with `.venv/bin/python -m sdavl.value_experiment` (add `--output` to retain the JSON report; existing files are never overwritten).
