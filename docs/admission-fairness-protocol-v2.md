# Admission fairness repair v2 (local, single-host)

Declared before implementation on 2026-10-16. Evaluation contract: `sdavl.admission-fairness-eval/v2`, exercising ledger contract `sdavl.local-admission/v2-fairness`. This is the preregistered repair of the retained [local scale-and-recovery AMBER result](scale-recovery-results-v1.md): a declared fairness policy for the local admission ledger inside its existing no-queue contract, measured against the same frozen workload. The v1 protocol, results and evidence are retained unchanged; this document never edits them.

## Question, baseline and falsifiers

**Question:** with a declared, versioned fairness policy active on the local admission ledger, does the **same frozen workload** that produced the v1 AMBER result (twelve operating-system processes, 72 requests, 60 eligible, 108 slot-units of demand against a budget of 8) meet the v1 soft thresholds — acceptance ≥ 0.80 and per-requester fairness spread ≤ 0.40 — while every v1 hard integrity invariant remains zero?

**Baseline:** the retained v1 measurement ([evidence](../evidence/scale-recovery-v1/README.md)): acceptance 0.783, fairness spread 0.6, per-size-class admission large 5/12, medium 9/12, small 21/24, urgent 12/12, every hard invariant zero, all eight interruption scenarios passed. There is still no second admission implementation; the comparison is the v1 run of the identical frozen workload under the identical harness, plus the ledger's own declared invariants. This is a characteristic re-measurement of one implementation with one declared policy change, not a comparison against an external system and not a serving benchmark.

**Falsifiers (local stage RED):** any single occurrence of the ten v1 hard-invariant failures — an overbooked observation, a duplicate winning dispatch claim, a lost or duplicated request record, a contention error, a mismatched-proposal request not rejected with `input_exceeds_evidence`, an unresolved hold or unreceipted terminal state at final accounting, a deferred request whose stored deadline drifted, or a failed interruption scenario.

**Soft misses (local stage AMBER):** any declared soft threshold missed while all hard invariants hold.

**Scope statement:** this is **single-host evidence** about one local SQLite ledger, synthetic qualification records, trusted clocks and host-asserted receipts, with **zero model calls, zero network access and zero workload actions**. It does not establish provider capacity, distributed recovery, tenant fairness policy or serving-layer capacity sharing. Product gate 2 stays **AMBER** regardless of the local result. A local GREEN is a scoped engineering status for the ledger with this declared policy; no output authorizes execution.

## The declared fairness policy

**Policy token:** `sdavl.admission-fairness/v2`, declared per profile at `configure` time and persisted in the ledger database. A profile configured without a policy keeps **exactly the v1 first-come-first-served semantics**; the policy is opt-in, per profile, and never applies retroactively to v1 databases.

**The rule (wide-request floor, demand-relative):** when a `reserve` call for a policy-governed profile passes the unchanged v1 screening and the requested slots fit within the remaining budget, the ledger additionally computes `widest`, the maximum slot demand among the profile's **other currently `deferred` requests**. If `widest` exists, `widest > requested_concurrency`, and `held + requested_concurrency + widest > capacity`, the request is deferred with the new reason `fairness_wider_request_waiting` instead of being reserved. Otherwise it is reserved exactly as in v1.

**The guarantee:** while a wider request waits, every narrower admission leaves at least `widest` free slots, so the widest waiter's ability to fit is never reduced by narrower admissions. In the v1 workload the starved class was the four-slot `large` requests (admitted 5 of 12 while all twelve one-slot `urgent` requests were admitted): one-slot requests consumed every released slot before any four-slot gap could form. The floor removes exactly that mechanism.

**Hypothesis:** under the frozen workload, converting narrow erosion of wide gaps into `fairness_wider_request_waiting` deferrals lets the twelve four-slot requests drain through the budget in two-at-a-time waves, after which the deferred narrow requests flow through the freed capacity; per-requester acceptance converges because every requester's wide request is no longer systematically last. Predicted direction: large-class acceptance rises from 0.417 toward the narrow classes, per-requester spread falls from 0.6 toward 0.2, and overall acceptance rises above the 0.80 bound. This is a prediction to be measured, not an assumption.

**Why aging on deferral count was not chosen:** in this workload the starved wide requests and the repeatedly-deferred narrow requests accumulate deferral counts in lockstep (both defer nearly every round), so deferral seniority alone does not separate the starved class from the class starving it. The demand-relative floor acts on the measured mechanism directly. A seniority component remains a possible future policy version; it is not silently added here.

**Contract preservation (all v1 semantics retained):** a fairness deferral is still a deferral — it does not enqueue work, `queued` stays false, no work is retained across processes beyond the existing request rows, the caller must retry explicitly, and the original stored deadline and append-only event history are retained across fairness deferrals. Exactly one dispatch-intent claim per request is unchanged. Uncertain calls stay counted: `unknown` states still hold capacity until a matching terminal receipt. The policy never preempts held, dispatching or uncertain capacity, never orders equally wide requests (they continue to compete on retry timing), and its protection ends when the wider waiter is admitted, cancelled, rejected or expired at its **original deadline** — so an abandoned waiter cannot protect capacity beyond its own deadline. The floor reads only existing request rows; it retains no new scheduling state.

**Versioning and compatibility:** the ledger contract becomes `sdavl.local-admission/v2-fairness` with database `user_version=2` and a `fairness_policy` column on `profiles`. Fresh databases are created at v2. Existing v1 databases (`sdavl.local-admission/v1-synthetic`, `user_version=1`) open with exactly their v1 semantics and **cannot enable the policy** (refused visibly, never migrated silently); unknown schema versions and unknown version strings are refused as before. Every v1 admission behavior remains the default when no policy is declared.

## Frozen workload (identical to scale-recovery-v1)

The workload, arrival policy, retry rounds, monitor, interruption scenarios, accounting and denominators are the v1 frozen configuration, reused verbatim by importing the v1 harness machinery; only the `configure` call adds the declared policy and the aggregation adds per-size-class and floor-engagement observations. One profile `scale-primary`, budget **8 slots**, qualification record evidencing every integer occupancy 1 through 8, twelve worker processes on a start barrier, each submitting the same frozen sequence of six requests, 16 retry rounds with a 25 ms stagger:

| case | input_size (items) | slots | deadline_ms | hold_ms | per worker | total | expected |
|---|---|---|---|---|---|---|---|
| small | 10 | 1 | 12000 | 60 | 2 | 24 | reserved or deferred |
| medium | 40 | 2 | 15000 | 120 | 1 | 12 | reserved or deferred |
| large | 90 | 4 | 20000 | 200 | 1 | 12 | reserved or deferred |
| urgent | 5 | 1 | 12000 | 40 | 1 | 12 | reserved or deferred |
| oversize | 150 | 1 | 12000 | 0 | 1 | 12 | rejected: `input_exceeds_evidence` |

Totals: 72 submitted, 60 eligible (108 slot-units of demand against 8), 12 mismatched-proposal rejections. Concurrency points, deadlines, hold times, clock policy, arrival pattern and the eight interruption scenarios are the v1 declarations without change. The scenario requests are one-slot and hold at most a few slots concurrently, far below any displacement bound, so the floor cannot block them; if a wide request were still deferred after the load phase, the scenario clocks advance past its deadline and the declared recovery semantics apply as in v1.

## Measured metrics (v1 metrics plus two policy observations)

1. **All v1 metrics unchanged:** accepted work over eligible submitted; deferrals, backlog and occupancy samples; tail latency per operation; races and contention outcomes; per-requester fairness (minimum, maximum, spread); the eight interruption scenarios; terminal-receipt accounting.
2. **Per-size-class admission (new):** acceptance rate per eligible case (`small`, `medium`, `large`, `urgent`), with minimum class rate and class spread. The v1 result measured the starvation through this distribution; v2 declares it as a first-class metric.
3. **Fairness-floor engagement (new):** the number of `fairness_wider_request_waiting` deferral events recorded in the ledger's append-only history during the load phase, and the count of distinct requests that received them. This observes that the declared policy actually engaged under load; it is not a threshold.

## Declared thresholds (frozen before the run)

**Hard invariants — any nonzero count makes the local stage RED (the v1 list, unchanged):** `overbooked_observations`, `duplicate_claim_winners`, `lost_request_records`, `contention_errors`, `mismatched_proposals_not_rejected`, `report_ledger_state_mismatches`, `unresolved_holds_at_accounting`, `unreceipted_terminal_work`, `deferred_deadline_drifts`, `interruption_scenario_failures`.

**Soft thresholds — any miss makes the local stage AMBER while hard invariants hold:** the v1 bounds unchanged — eligible acceptance rate ≥ 0.80; per-requester fairness spread ≤ 0.40; completed-within-deadline rate ≥ 0.75; phase-A late completions = 0; sampled maximum held slots ≥ 0.75 × budget; total deferred outcomes ≥ 1; latency bounds `reserve` p95 ≤ 500 ms and p99 ≤ 1000 ms, `begin_dispatch` p95 ≤ 300 ms and p99 ≤ 600 ms, `finish` p95 ≤ 300 ms and p99 ≤ 600 ms, `reserve_to_claim` p95 ≤ 750 ms and p99 ≤ 1500 ms — **plus one new v2 bound:** minimum per-size-class acceptance ≥ 0.50 (no eligible size class may be admitted below half its requests; the v1 `large` class measured 0.417 and would fail this bound).

**Status rule:** local stage GREEN requires every hard invariant zero and every soft threshold met; RED if any hard invariant fails; AMBER otherwise. The connected-scale **product gate stays AMBER** for provider capacity and distributed recovery whatever this computes. The status is calculated by the harness from these declared numbers only; thresholds are never edited to make a result pass. A rerun for any reason requires an explicitly revised protocol retaining both results.

## Smoke configuration (test-only)

The regression suite runs the v1 reduced configuration — 4 workers, budget 3, 6 retry rounds, 10 ms stagger, 4 claim racers, cases `small`/`medium`/`oversize` — with the fairness policy active, validating harness mechanics and hard invariants quickly. Its per-requester and per-class denominators are too coarse to gate the soft thresholds; the retained evidence run uses the full configuration above.

## Execution, stopping rule and evidence retention

Run offline with Python 3.9.6 and the pinned `requirements.txt`, zero network, from the repository root:

```sh
.venv/bin/python -m sdavl.fairness_experiment --output evidence/admission-fairness-v2/results.json
```

The output path must not already exist. One run of the frozen full configuration is the evidence; no parameter changes or reruns to improve numbers. Retain in `evidence/admission-fairness-v2/`: the pre-implementation test-first RED (`red.txt`, `red.json`), the full run's `results.json`, a `README.md` describing scope and limits, the fresh engineering matrix under `green/`, and a `manifest.json` binding artifact digests. Tests live in `tests/test_fairness_policy.py` (the versioned policy) and `tests/test_fairness_experiment.py` (the re-measurement harness); the engineering rubric gains a scoped `local-admission-fairness` gate and leaves every existing gate unchanged.

## Limits and what this does not establish

Single host, one SQLite file, cooperating trusted processes, synthetic qualification records, trusted supplied clocks and host-asserted receipts; hold times are sleeps; results are machine- and run-dependent. The policy's specific declared limits:

- **Not a queue:** the floor changes which requests are deferred, never whether deferral is enqueueing. The ledger still has no queue, no autoscaler and no automatic retry.
- **No preemption:** held, dispatching and uncertain capacity is untouchable as in v1; an `unknown` request can hold slots until an external terminal receipt regardless of the policy.
- **Protection ends at deadlines:** the floor persists only while the wider waiter is deferred; a waiter whose caller stops retrying protects capacity only until its original deadline expires.
- **No ordering among equals:** equally wide requests compete on retry timing; the floor does not serialize them.
- **Declared inversion risk:** under a sustained stream of wide requests with no deadline pressure, narrow requests can wait for the wide demand to drain — the dual of the v1 finding. The frozen workload's wide demand is finite (twelve requests), so narrow requests are expected to recover; an unbounded wide stream would need a complementary policy (for example deferral seniority), which would be a new declared version.
- **Not a tenant-fairness or serving-layer claim:** this measures one ledger policy on one frozen synthetic workload. It does not establish provider capacity, multi-host or distributed recovery, tenant fairness, backpressure under remote dispatch, business value or model quality; those parts of product gate 2 remain AMBER regardless of the local stage's computed status.

## Frozen configuration binding (machine-readable)

This block is the declared source of truth; `sdavl/fairness_experiment.py` must match it exactly and `tests/test_fairness_experiment.py` verifies the binding, including identity with the v1 frozen workload dictionaries.

```json
{
  "schema_version": "sdavl.admission-fairness-protocol/v2",
  "fairness_policy": "sdavl.admission-fairness/v2",
  "ledger_contract": "sdavl.local-admission/v2-fairness",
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
      "min_per_class_acceptance": 0.5,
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
