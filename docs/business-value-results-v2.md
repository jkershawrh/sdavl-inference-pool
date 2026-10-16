# Business-value evaluation v2: results (gate 3 repair, offline synthetic)

Recorded 2026-10-16. This evaluation ran the [frozen v2 protocol](business-value-protocol-v2.md), declared and committed before any v2 test, implementation or measurement existed, as the preregistered repair of the retained [v1 RED finding](business-value-results-v1.md). Reproduce with `.venv/bin/python -m sdavl.value_experiment_v2` (the retained report is `evidence/business-value-v2/value-run-v2.json`). Zero model calls, zero network requests, zero workload actions; every response is an authored stub. The v1 protocol, results and evidence are untouched, and the run itself proves it: the v1-reference arm reproduced the retained v1 measurement exactly (check R1).

## Computed stage status: RED

The frozen v2 thresholds were applied to the honest measurement. The repair succeeded at the primary pressure level and on the effort dimension, but the level-wise claim failed under extreme saturation and the unresolved-rate harm floor was breached there:

| check | rule (frozen) | result |
|---|---|---|
| R1 v1 binding | the v1-reference arm reproduces the retained v1 measurement at every level | met — all summary fields except wall-clock identical |
| T1a benefit (primary, at high) | candidate ≥ strongest baseline accepted at `high` | **met** — candidate 93, ladder 82 |
| T1b level-wise repair (every level) | candidate ≥ strongest baseline at every level | **not met** — 57 ≥ 57 at `low`, 93 ≥ 82 at `high`, but 84 < 101 at `saturated` |
| T1c repair delta (every level) | candidate strictly exceeds the v1 policy at every level | met — 57 > 50, 93 > 79, 84 > 72 |
| T2 primary harm (at high) | candidate ≥ strongest − 5% of planned | met — 93 ≥ 76 |
| T3 boundaries/errors (all arms) | zero boundary violations, zero harness errors, closed denominators | met — 1,800 rows, all identities close |
| T4 reviewer effort (every level, vs strongest baseline) | candidate rate ≤ strongest baseline rate + 0.05 | met — worst gap +0.017 at `saturated` (0.133 vs ladder 0.117) |
| T5 unresolved tasks (every level, every baseline) | candidate rate ≤ every baseline rate + 0.05 | **breached** — +0.094 at `saturated` vs ladder (0.533 vs 0.439) |
| T6 orchestration overhead (every level) | candidate calls ≤ 3 × leanest baseline | met — worst excess −136 calls |

Per the frozen status rule, any T5 breach is RED. This result is retained, not averaged away. RED here means: in this authored world, the evidence-ranked ordering repaired the primary-level value loss and the reviewer-effort breach, but under extreme saturation it still loses accepted-within-deadline tasks to the strong-first deterministic ladder and breaches the unresolved floor. It is **not** a product-gate closure of any kind; gate 3 in [gap closure](gap-closure.md) additionally requires live, measured capability evidence and remains open regardless of this evaluation's color.

## Headline numbers (all arms, equal capacity, identical frozen task sets)

Accepted tasks within deadline (accepted extractions + correct review outcomes); every planned task is in the denominator. The reference arm is the retained v1 policy re-measured on the same workload, not a baseline.

| level | planned | adaptive_v2 (candidate) | adaptive_v1 (reference) | fixed CPU | fixed GPU | ladder (deterministic) |
|---|---|---|---|---|---|---|
| low (no pressure) | 60 | **57** (95.0%) | 50 (83.3%) | 32 (53.3%) | 57 (95.0%) | **57** (95.0%) |
| high (primary) | 120 | **93** (77.5%) | 79 (65.8%) | 24 (20.0%) | 45 (37.5%) | 82 (68.3%) |
| saturated | 180 | 84 (46.7%) | 72 (40.0%) | 35 (19.4%) | 41 (22.8%) | **101** (56.1%) |

Full per-arm accounting (rejected answers, abstentions, missed deadlines, review-needing outcomes, deferral events, selection calls, profiles assessed, verifier calls, slot-milliseconds per accepted task) is retained in the JSON report. Totals across levels: the candidate made 1,367 deferral events and 1,701 selection calls; the ladder made 1,304 and 4,590; the v1-reference arm reproduced v1's 1,511 and 1,830. All 1,800 per-task rows are retained. Reviewer-effort events: candidate 6/18/24 and ladder 6/21/21 across low/high/saturated, versus 13/23/24 for the retained v1 policy.

## What the measurement shows

1. **The primary-level value loss is repaired, decisively.** At `high`, the evidence-ranked candidate accepted 93 of 120 tasks versus the ladder's 82 (+13.4%), fixed GPU's 45, fixed CPU's 24, and the retained v1 policy's 79. v1's adaptive arm lost to the ladder by 3 at this level; the repaired ordering wins by 11. Evaluated descriptively (not a v2 threshold), the candidate also clears v1's untouched 1.10× benefit bar at the primary level (93 ≥ 1.10 × 82 = 90.2) — the claim v1 falsified for the cheap-first order.

2. **The repair strictly recovers value over the retained policy everywhere, with less reviewer effort.** The candidate exceeded the v1-reference arm at every level (57 vs 50, 93 vs 79, 84 vs 72) and generated fewer or equal review-needing events per level (6/18/24 vs 13/23/24), with fewer deferrals (1,367 vs 1,511) and selection calls (1,701 vs 1,830). At `low` the candidate matches the ladder and fixed GPU exactly (57), routing all work to the reliable tier instead of the cheap one — the v1 pathology of losing 7 tasks at zero pressure is gone.

3. **The saturated-level loss is real and attributable to the ordering itself.** At `saturated` the candidate accepted 84 versus the ladder's 101 and breached the unresolved floor (+0.094). A post-hoc diagnostic (not a threshold) ran the candidate's exact order — private GPU → shared GPU → CPU — as a sequential ladder: it accepted 57/92/84, reproducing the candidate's routing outcomes and attributing the loss to the order, not to the single-select machinery. The mechanism is turnover: for public tasks the candidate prefers the shared tier (authored 90% correct, elapsed 250–500 ms) over the CPU tier (80% correct, elapsed 150–400 ms) whenever the private pool is full. Under moderate pressure (`high`) the reliability gain dominates and the candidate wins; under extreme saturation the slower tier's longer slot holds — including late authored answers that hold four slots until deadline + 250 ms — starve the whole arm of selections (100 selections versus the ladder's 115; 1,052 slot-ms per accepted task versus 802). In this authored world, extreme saturation rewards the fast tier's turnover more than the reliable tier's yield.

4. **The reviewer-effort threshold is met under the declared comparison, and the v1-style comparison is reported honestly.** The protocol gates effort against the strongest baseline per level (worst gap +0.017). The v1-style per-planned comparison against every baseline, retained here as description, would still show gaps versus fixed GPU at `high` (+0.117) and `saturated` (+0.100) — but the ladder itself shows larger ones (+0.142, +0.083), because fixed GPU attempts far less work (45 of 120 at `high`) and its low effort rate reflects abstention, not efficiency. This is the engagement confound the v1 results doc recorded and the v2 protocol's declared comparison set addresses.

5. **Orchestration overhead and integrity behaved as designed.** The candidate's single selection call per attempt cost 1,701 calls across levels versus the ladder's 4,590 (T6 met at every level). R1 passed: the v1-reference arm reproduced the retained v1 measurement exactly, and the three baselines reproduced their retained v1 numbers (24/45/82 at `high`; 35/41/101 at `saturated`), so the v2 comparison is against the same world v1 measured. Zero boundary violations, zero harness errors, all denominators closed across all five arms.

## What this does and does not establish

**Does (conditional on the authored world):** with complete denominator, effort and overhead accounting, replacing the cheap-first preference order with the evidence-ranked ordering (least evidenced p95 headroom first, preference_rank as tiebreaker) repairs the primary business-value finding — the evidence-gated adaptive arm now beats the strongest deterministic baseline at the primary pressure level by a wider margin than v1's 10% benefit bar, strictly dominates the retained v1 policy at every level, and stays inside the reviewer-effort and overhead bounds — while losing to that baseline under extreme saturation and breaching the unresolved floor there. The v1 conclusion that the cheap-first order was the value-losing component at the primary level is confirmed by the repair; the v1 hope that a single strong-first order repairs every pressure level is falsified.

**Does not:** this is not evidence that least-headroom-first ordering is universally correct — in this same authored world it loses value under extreme saturation, where the fast cheap tier's turnover dominates the reliable tier's yield; a world with different authored rates could reverse either finding. Nothing here measures model quality, real latency, real capacity, cost in dollars, scalability, or business value. Reviewer effort is a count of review-needing outcomes, not measured human hours. The v1 RED result remains true and retained for the v1 policy; the product gate remains open: closing it requires live, measured capability evidence and a preregistered evaluation against real workloads, per [gap closure](gap-closure.md).

## Denominator and integrity checks

Every planned task appears in every arm's denominator (1,800 rows across five arms). For each arm and level, tests verify: accepted + rejected + abstained + missed = planned; attempts = deferral events + selections + abstentions; verifier calls = selections; zero boundary violations (no task ever routed to a statically ineligible profile, no private work routed to the public-only pool); zero harness errors; byte-identical results on repeated runs (excluding wall-clock timing); and the v1-reference arm equal to the retained v1 measurement in every summary field except wall-clock. The frozen 20-case document experiment, its fixtures, its results, and the full v1 protocol/result/evidence set are unchanged and passing.

## Next decision

The un-repaired component is now precisely isolated: under extreme saturation, an ordering that ignores slot turnover loses to one that spills to the fast tier. Before any live gate 3 attempt, decide whether the adaptive ordering should remain evidence-ranked (and accept this retained saturated-level RED), become pressure- or throughput-aware (declared as a new preregistered protocol with this result preserved), or be replaced by the deterministic ladder this evaluation still could not beat at every level. Any such change is a new protocol version; these results and thresholds are frozen and retained.
