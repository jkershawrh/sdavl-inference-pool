# Business-value evaluation v1: results (gate 3, offline synthetic)

Recorded 2026-10-16. This evaluation ran the [frozen protocol](business-value-protocol-v1.md), declared and committed before the generator, harness, tests or measurement existed. Reproduce with `.venv/bin/python -m sdavl.value_experiment` (the retained report is `evidence/business-value-v1/value-run-v1.json`). Zero model calls, zero network requests, zero workload actions; every response is an authored stub.

## Computed stage status: RED

The frozen thresholds were applied to the honest measurement and two harm thresholds were breached while the benefit threshold was not met:

| check | rule (frozen) | result |
|---|---|---|
| T1 benefit | adaptive ≥ 1.10 × strongest baseline accepted at `high` | **not met** — adaptive 79, ladder 82, required 90.2 |
| T2 primary harm | adaptive ≥ strongest − 5% of planned at `high` | met — 79 ≥ 76 |
| T3 boundaries/errors | zero boundary violations, zero harness errors, closed denominators | met — 1,440 rows, all identities close |
| T4 reviewer effort | adaptive effort rate ≤ every baseline rate + 0.05, each level | **breached** — worst +0.158 at `high` vs fixed GPU (0.192 vs 0.033 per planned task); also breached at `low` (+0.117) |
| T5 unresolved tasks | adaptive unresolved rate ≤ every baseline rate + 0.05, each level | **breached** — worst +0.161 at `saturated` vs ladder (0.600 vs 0.439); also breached at `low` (+0.117) |
| T6 orchestration overhead | adaptive selection calls ≤ 3 × leanest baseline, each level | met — worst excess −136 calls |

Per the frozen status rule, any T4/T5/T6/T3/T2 breach is RED. This result is retained, not averaged away. RED here means: in this authored world, the adaptive policy under test demonstrated harm relative to baselines on the frozen risk dimensions, and no benefit over the strongest deterministic baseline. It is **not** a product-gate closure of any kind; gate 3 in [gap closure](gap-closure.md) additionally requires live, measured capability evidence and remains open regardless of this evaluation's color.

## Headline numbers (all arms, equal capacity, identical task sets)

Accepted tasks within deadline (accepted extractions + correct review outcomes); every planned task is in the denominator.

| level | planned | adaptive | fixed CPU | fixed GPU | ladder (deterministic) |
|---|---|---|---|---|---|
| low (no pressure) | 60 | **50** (83.3%) | 32 (53.3%) | 57 (95.0%) | **57** (95.0%) |
| high (primary) | 120 | **79** (65.8%) | 24 (20.0%) | 45 (37.5%) | **82** (68.3%) |
| saturated | 180 | **72** (40.0%) | 35 (19.4%) | 41 (22.8%) | **101** (56.1%) |

Full per-arm accounting (rejected answers, abstentions, missed deadlines, review-needing outcomes, deferral events, selection calls, profiles assessed, verifier calls, slot-milliseconds per accepted task) is retained in the JSON report. Totals across levels: adaptive made 1,511 deferral events and 1,830 selection calls; the ladder made 1,304 deferral events and 4,590 selection calls; fixed CPU/GPU made 1,842/1,691 selection calls. All 1,440 per-task rows are retained.

## What the measurement shows

1. **Under capacity pressure, evidence-gated multi-pool routing beats fixed single-pool routing by a wide margin.** At `high`, adaptive and the ladder accepted 79 and 82 of 120 tasks while fixed CPU accepted 24 and fixed GPU 45. At `saturated`, 72 and 101 versus 35 and 41. Spillover to an evidenced alternative (respecting sensitivity, input-size, deadline and load-point boundaries) plus explicit deferral-retry recovers most of what fixed arms lose to saturation. This is the capacity-pressure effect the 20 frozen fixture cases barely exercised.

2. **The adaptive policy did not beat the strongest deterministic baseline at any level.** The adaptive arm is the repository's frozen policy: lowest declared preference rank first, which is the cheap CPU pool. The ladder is a static strong-first order (private GPU → CPU → shared GPU) using the same gates. The ladder accepted more tasks at every level (57 vs 50, 82 vs 79, 101 vs 72). T1 required adaptive to accept at least 10% more than the strongest baseline; it accepted fewer.

3. **The mechanism is visible in the selection yield, and it is pure preference order at low pressure.** At `low`, both arms selected all 60 tasks exactly once; adaptive converted 50 (83.3%) because its cheap-first preference routed them to the pool with the authored 20% wrong-or-late rate, while the ladder converted 57 (95.0%) from the reliable pool. Under pressure the gap becomes both yield and throughput: at `saturated` the ladder completed 115 selections and accepted 101 (87.8% yield, 81,041 slot-ms consumed) while adaptive completed 89 and accepted 72 (80.9% yield, 72,379 slot-ms). A late authored answer also holds its pool's slots until it arrives, so every rejection wastes capacity as well as the task. Reviewer effort follows the same pattern: adaptive generated 0.26–0.33 review-needing events per accepted task across levels, versus 0.105–0.26 for the ladder.

4. **The T4 breach deserves an honest caveat.** The frozen threshold compares reviewer-effort events per planned task. Fixed GPU completed only 37.5% of tasks at `high`, so its low effort rate (0.033) partly reflects attempting less work, not efficiency. Per accepted task the ordering against the ladder is unchanged (at `low`: adaptive 0.26 vs 0.105; at `saturated`: 0.333 vs 0.208) though the gap against fixed GPU narrows (at `high`: 0.291 vs 0.089). The per-accepted view is post-hoc description, not a threshold; the frozen per-planned threshold was breached either way.

5. **Orchestration overhead behaved as designed (T6 met).** Adaptive's single selection call per attempt (assessing three profiles) cost fewer calls than the ladder's sequential rungs at every level (1,830 vs 4,590 total), and both are reported with profiles assessed, verifier calls and slot-milliseconds per accepted outcome. Fixed GPU used the fewest slot-milliseconds per accepted task because it never spills and its accepted work is reliable; fixed CPU used the most at `high` (1,175 slot-ms per accepted task) because scarce slots were consumed by late, rejected answers.

## What this does and does not establish

**Does (conditional on the authored world):** with complete denominator, effort and overhead accounting, the frozen cheap-first adaptive policy loses accepted-within-deadline tasks to a strong-first deterministic ladder at every pressure level in this synthetic world, breaches the frozen reviewer-effort and unresolved-task harm thresholds, and does not approach the benefit threshold. Capacity pressure does not rescue the cheap-first preference: it erases the fixed arms but not the ladder's advantage. This extends, and is consistent with, the frozen 20-case experiment's finding of no adaptive advantage.

**Does not:** this is not evidence that adaptive selection is inherently worse than deterministic routing, that CPU pools are unreliable, or that any real system would behave this way. The authored defect rates, service times and capacities determine the direction of quality differences between pools by construction; a world in which the cheap pool were reliable would favor cheap-first ordering. Nothing here measures model quality, real latency, real capacity, cost in dollars, scalability, or business value. Reviewer effort is a count of review-needing outcomes, not measured human hours. The product gate remains open: closing it requires live, measured capability evidence and a preregistered evaluation against real workloads, per [gap closure](gap-closure.md).

## Denominator and integrity checks

Every planned task appears in every arm's denominator (1,440 rows). For each arm and level, tests verify: accepted + rejected + abstained + missed = planned; attempts = deferral events + selections + abstentions; verifier calls = selections; zero boundary violations (no task ever routed to a statically ineligible profile, and no private work routed to the public-only pool); zero harness errors; byte-identical results on repeated runs (excluding wall-clock timing). The frozen 20-case document experiment, its fixtures and its results are untouched.

## Next decision

The cheap-first preference order — not evidence-gated selection itself — is what this evaluation isolates as the value-losing component: the gates, spillover and deferral-retry machinery all beat fixed routing decisively. Before any live gate 3 attempt, decide whether the adaptive policy's preference should remain cheap-first (and accept these retained harm findings), be re-derived from measured quality/latency evidence per profile, or be replaced by the simpler deterministic ladder this evaluation could not beat. Any such change is a new preregistered protocol; these results and thresholds are frozen and retained.
