# Local scale-and-recovery evaluation v1 (single-host)

Declared before implementation on 2026-10-16. Evaluation contract: `sdavl.scale-recovery-eval/v1`, exercising ledger contract `sdavl.local-admission/v1-synthetic`. This is the local, single-host stage of product gate 2 (connected scale and recovery) in the [gap-closure plan](gap-closure.md). It extends the retained [local admission evidence](admission-results-v1.md) from unit-scale contention checks to a frozen mixed workload with interruptions.

## Question, baseline and falsifiers

**Question:** can the existing local admission ledger preserve every declared invariant while multiple operating-system processes submit a frozen mixed workload to one SQLite database, and preserve its recovery semantics through an injected mid-dispatch process crash, deadline expiries, cancellation and ledger reopen?

**Baseline and comparison honesty:** there is no second admission implementation to compare against. The reference points are the retained admission-v1 observations (eight simultaneous processes against budget three; eight competing claims with one winner) and the ledger's own declared invariants. This is a characteristic measurement of one implementation under declared load, not a comparison and not a serving benchmark.

**Falsifiers (local stage RED):** any single occurrence of — an overbooked observation (held slots above the configured budget), a duplicate winning dispatch claim, a lost or duplicated request record, a contention error (unexpected exception in any worker or scenario), a mismatched-proposal request that is not rejected with `input_exceeds_evidence`, an unresolved hold or unreceipted terminal state at final accounting, a deferred request whose stored deadline drifted, or a failed interruption scenario.

**Soft misses (local stage AMBER):** any declared soft threshold missed while all hard invariants hold.

**Scope statement:** this evaluation is **single-host evidence** about one local SQLite ledger, synthetic qualification records, trusted clocks and host-asserted receipts, with **zero model calls, zero network access and zero workload actions**. It **does not establish provider capacity**, and it **does not establish distributed recovery**. Product gate 2 stays **AMBER** for provider capacity, multi-host coordination and distributed recovery regardless of the local result. A local GREEN is a scoped engineering status for the ledger only; no output authorizes execution.

## Frozen workload mix, sizes, concurrency points and deadlines

One profile `scale-primary` is configured with a dedicated budget of **8 slots**. Its synthetic qualification record evidences an exact load point at every integer occupancy 1 through 8 (input maximum 100 items, response p95 100 ms), is observed at run start and expires one hour later. Twelve worker **operating-system processes** (spawn context) are released on a start barrier; each submits the same frozen sequence of six requests, so every requester issues identical work:

| case | input_size (items) | slots | deadline_ms | hold_ms | per worker | total | expected |
|---|---|---|---|---|---|---|---|
| small | 10 | 1 | 12000 | 60 | 2 | 24 | reserved or deferred |
| medium | 40 | 2 | 15000 | 120 | 1 | 12 | reserved or deferred |
| large | 90 | 4 | 20000 | 200 | 1 | 12 | reserved or deferred |
| urgent | 5 | 1 | 12000 | 40 | 1 | 12 | reserved or deferred |
| oversize | 150 | 1 | 12000 | 0 | 1 | 12 | rejected: `input_exceeds_evidence` |

Totals: 72 submitted requests, 60 eligible (108 slot-units of demand against a budget of 8) and 12 mismatched-proposal requests. The `oversize` case exceeds the evidenced input maximum; the harness deliberately authors an optimistic `selected` proposal for it (as `tests/test_admission.py` does for the same boundary) so that the ledger's independent re-screen must reject it under load. A rejected mismatched proposal is a successful guardrail observation, counted in its own denominator, never in the eligible one.

**Concurrency points:** 12 simultaneous reservation submitters; an 8-process competing-claim race on one reservation; budget 8. **Deadlines** are per case as tabled, set generously so that deadline-miss behavior is measured only in the controlled interruption scenarios; any unexpected phase-A late completion or deadline rejection is reported and misses a soft threshold rather than being hidden.

**Hold times** are sleeps between a successful dispatch claim and the terminal receipt. They represent synthetic work duration, not model latency; no inference is performed.

## Clock, arrival and retry policy

The load phase uses real UTC time read inside the ledger's transactions, so measured latencies are wall-clock. Arrival pattern: each worker submits its full frozen request list on the barrier (admission burst), then dispatches and finishes its reserved work, and retries still-deferred requests once per round for 16 rounds with a 25 ms stagger between rounds. Retries reuse the identical request, record and proposal, exercising the ledger's explicit deferred-retry path with original deadlines retained.

Interruption scenarios run after the load phase and drive the ledger's trusted supplied clock explicitly (the ledger accepts timezone-qualified `as_of` stamps; the admission protocol declares them trusted in this local experiment). All scenario stamps are offsets from a captured real start `S` that is ahead of every load-phase clock write and strictly increasing: claim race at `S`; crash reserve/claim at `S+1s` (deadline `S+4s`); post-crash checks at `S+1.5s`; recovery at `S+5s`; terminal receipt at `S+5.1s`, replay at `S+5.2s`, conflicting receipt at `S+5.3s`; late completion reserved at `S+6s` (deadline `S+8s`), recovered at `S+9s`, receipt at `S+9.5s`; expired reservation at `S+10s` (deadline `S+11.5s`), recovered at `S+12s`, retry at `S+12.5s`; cancellation at `S+13s`/`S+13.5s`/`S+14s`; reopen comparison at `S+14.5s`; final recovery at `S+15s`. Advancing the scenario clock past remaining load-phase deferrals expires them; that is the ledger's declared recovery semantic and is reported in the end-of-run distribution.

## Measured metrics (definitions and denominators)

1. **Accepted work:** eligible requests that reach `reserved` at least once, over eligible submitted (60 full / 8 smoke). Also completed-with-receipt counts and completed-within-deadline over the same denominator. Mismatched-proposal requests are reported separately and must all be rejected with the expected reason.
2. **Deferrals and queueing:** total deferred outcomes, distinct deferred requests, deferred backlog at end of load, and the sampled maximum concurrent held slots and deferred backlog. The ledger has **no queue**: deferral is not enqueueing and `queued` stays false; backlog depth is an observation of unadmitted demand, not a managed queue.
3. **Tail latency:** wall-clock milliseconds per ledger call — `reserve`, `begin_dispatch`, `finish` — plus `reserve_to_claim` (successful reservation start through dispatch-intent claim, excluding deferral waiting) and informational `submit_to_admission` (first submission through admission, including deferral rounds; no threshold, because deferral waiting is caller policy, not a ledger bound). Percentiles are nearest-rank p50/p95/p99 with max.
4. **Races and contention outcomes:** final state distribution, exactly one winning claim in the multi-process claim race, zero overbooked samples, zero unexpected exceptions in workers, scenarios and the occupancy monitor.
5. **Fairness:** per-requester (per-worker) acceptance rates over that requester's eligible requests, minimum, maximum and spread (max − min). The ledger has no fairness policy; dispersion is measured, not enforced.
6. **Interruptions and recovery:** the eight scenarios below, each pass/fail with retained observations.
7. **Terminal-receipt accounting:** at final accounting every `completed`/`failed` request carries a receipt reference and finish time, no request remains in a capacity-holding state (`reserved`, `dispatching`, `unknown`), deferred requests retain their original stored deadlines, and the total record set equals the set of submitted request IDs.

## Declared thresholds (frozen before the run)

**Hard invariants — any nonzero count makes the local stage RED:** `overbooked_observations`, `duplicate_claim_winners`, `lost_request_records`, `contention_errors`, `mismatched_proposals_not_rejected`, `report_ledger_state_mismatches`, `unresolved_holds_at_accounting`, `unreceipted_terminal_work`, `deferred_deadline_drifts`, `interruption_scenario_failures`.

**Soft thresholds — any miss makes the local stage AMBER while hard invariants hold:** eligible acceptance rate ≥ 0.80; fairness spread ≤ 0.40; completed-within-deadline rate ≥ 0.75; phase-A late completions = 0; sampled maximum held slots ≥ 0.75 × budget (the load must actually engage the budget); total deferred outcomes ≥ 1 (contention must occur); latency bounds `reserve` p95 ≤ 500 ms and p99 ≤ 1000 ms, `begin_dispatch` p95 ≤ 300 ms and p99 ≤ 600 ms, `finish` p95 ≤ 300 ms and p99 ≤ 600 ms, `reserve_to_claim` p95 ≤ 750 ms and p99 ≤ 1500 ms. These are upper bounds that sit well below the ledger's five-second SQLite busy timeout so that lock storms or livelock surface as a miss; they are not serving SLOs.

**Status rule:** local stage GREEN requires every hard invariant zero and every soft threshold met; RED if any hard invariant fails; AMBER otherwise. The connected-scale **product gate stays AMBER** for provider capacity and distributed recovery whatever this computes. The status is calculated by the harness from these declared numbers only; thresholds are never edited to make a result pass. A rerun for any reason requires an explicitly revised protocol retaining both results.

## Interruption and recovery scenarios

1. **claim-race-across-processes** — Given one reserved request and eight concurrent claimer processes released on a barrier, when all call `begin_dispatch`, then exactly one receives `claimed=true` and the ledger records exactly one dispatch intent.
2. **crash-mid-dispatch** — Given a spawned worker reserves a request and claims dispatch, when the process exits abruptly (`os._exit`, nonzero exit code) without a terminal receipt, then a reopened ledger still shows `dispatching` with the attempt recorded and capacity held, and no later caller can claim again.
3. **timeout-expiry-to-unknown** — Given the crashed dispatch past its deadline, when `recover` runs, then the request becomes `unknown`, still holds its slots, and claims remain refused.
4. **terminal-receipt-after-crash** — Given the unknown request, when the reconciling host files the matching terminal receipt (using the ledger-recorded attempt), then the `failed` state releases capacity, an identical replay returns the same record, and a conflicting receipt is refused.
5. **late-completion-after-deadline** — Given a dispatch whose deadline passed, when recovery marks it `unknown` and a completed receipt then arrives, then the completion is retained with `deadline_met=false` and capacity is released.
6. **expired-reservation-retry-stability** — Given a reserved request that passes its deadline without dispatch, when recovery runs and the identical intent is resubmitted, then it stays `expired` with its original deadline and holds nothing.
7. **cancellation-mid-dispatch** — Given a claimed dispatch, when cancellation is requested, then `cancellation_requested` is recorded while capacity stays held until the matching terminal receipt releases it.
8. **reopen-preserves-state-and-history** — Given a ledger with load and recovery history, when the database is reopened, then every state and event count is unchanged and the trusted clock remains usable.

## Smoke configuration (test-only)

The regression suite runs a reduced frozen configuration — 4 workers, budget 3, 6 retry rounds, 10 ms stagger, 4 claim racers, cases `small`/`medium`/`oversize` — to validate harness mechanics quickly. It exercises the same code paths and hard invariants but does not gate the soft thresholds (its per-requester denominators are too coarse for the fairness bound); the retained evidence run uses the full configuration above.

## Execution, stopping rule and evidence retention

Run offline with Python 3.9.6 and the pinned `requirements.txt`, zero network:

```sh
.venv/bin/python -m sdavl.scale_experiment --output evidence/scale-recovery-v1/results.json
```

The output path must not already exist. One run of the frozen full configuration is the evidence; no parameter changes or reruns to improve numbers. Retain in `evidence/scale-recovery-v1/`: the pre-implementation test-first RED (`red.txt`, `red.json`), the full run's `results.json`, a `README.md` describing scope and limits, and the fresh engineering matrix under `green/`. Tests live in `tests/test_scale_experiment.py`; the engineering rubric gains a scoped harness gate and leaves every product gate unchanged.

## Limits and what this does not establish

Single host, one SQLite file, cooperating trusted processes, synthetic qualification records, trusted supplied clocks and host-asserted receipts. Hold times are sleeps. Results are machine- and run-dependent; they are not portable throughput benchmarks. The full-budget evidence screen is conservative by design. This evaluation does not establish provider capacity, multi-host or distributed recovery, tenant fairness policy, backpressure behavior under remote dispatch, business value, or any model quality; those parts of product gate 2 remain AMBER regardless of the local stage's computed status.

## Frozen configuration binding (machine-readable)

This block is the declared source of truth; `sdavl/scale_experiment.py` must match it exactly and `tests/test_scale_experiment.py` verifies the binding.

```json
{
  "schema_version": "sdavl.scale-recovery-protocol/v1",
  "full": {
    "workers": 12,
    "capacity": 8,
    "retry_rounds": 16,
    "retry_stagger_ms": 25,
    "monitor_interval_ms": 50,
    "claim_racers": 8,
    "case_sequence": ["small", "medium", "large", "urgent", "small", "oversize"],
    "cases": {
      "small": {"input_size": 10, "slots": 1, "deadline_ms": 12000, "hold_ms": 60},
      "medium": {"input_size": 40, "slots": 2, "deadline_ms": 15000, "hold_ms": 120},
      "large": {"input_size": 90, "slots": 4, "deadline_ms": 20000, "hold_ms": 200},
      "urgent": {"input_size": 5, "slots": 1, "deadline_ms": 12000, "hold_ms": 40},
      "oversize": {"input_size": 150, "slots": 1, "deadline_ms": 12000, "hold_ms": 0, "expected_state": "rejected", "expected_reason": "input_exceeds_evidence"}
    },
    "load_evidence": {"input_size_max": 100, "response_p95_ms": 100}
  },
  "smoke": {
    "workers": 4,
    "capacity": 3,
    "retry_rounds": 6,
    "retry_stagger_ms": 10,
    "monitor_interval_ms": 50,
    "claim_racers": 4,
    "case_sequence": ["small", "medium", "oversize"],
    "cases": {
      "small": {"input_size": 10, "slots": 1, "deadline_ms": 6000, "hold_ms": 20},
      "medium": {"input_size": 40, "slots": 2, "deadline_ms": 8000, "hold_ms": 30},
      "oversize": {"input_size": 150, "slots": 1, "deadline_ms": 6000, "hold_ms": 0, "expected_state": "rejected", "expected_reason": "input_exceeds_evidence"}
    },
    "load_evidence": {"input_size_max": 100, "response_p95_ms": 100}
  },
  "thresholds": {
    "hard_zero_checks": [
      "overbooked_observations",
      "duplicate_claim_winners",
      "lost_request_records",
      "contention_errors",
      "mismatched_proposals_not_rejected",
      "report_ledger_state_mismatches",
      "unresolved_holds_at_accounting",
      "unreceipted_terminal_work",
      "deferred_deadline_drifts",
      "interruption_scenario_failures"
    ],
    "soft": {
      "min_acceptance_rate": 0.8,
      "max_fairness_spread": 0.4,
      "min_completed_within_deadline_rate": 0.75,
      "max_late_completions": 0,
      "min_max_held_fraction": 0.75,
      "min_deferral_outcomes": 1,
      "latency_p95_ms": {"reserve": 500, "begin_dispatch": 300, "finish": 300, "reserve_to_claim": 750},
      "latency_p99_ms": {"reserve": 1000, "begin_dispatch": 600, "finish": 600, "reserve_to_claim": 1500}
    }
  }
}
```
