# Admission fairness repair v2.1 (local, single-host)

Declared before implementation on 2026-10-16. Evaluation contract: `sdavl.admission-fairness-eval/v2.1`, exercising ledger contract `sdavl.local-admission/v2-fairness` with policy `sdavl.admission-fairness/v2.1`. This is **revision 2 of the v2 repair protocol**, issued under the v2 stopping rule ("a rerun for any reason requires an explicitly revised protocol retaining both results"). The [v2 protocol](admission-fairness-protocol-v2.md) and its [retained run](../evidence/admission-fairness-v2/results.json) are frozen unchanged; this document declares the revised policy, and the [v1 AMBER baseline](scale-recovery-results-v1.md) it all repairs is likewise untouched. The declared thresholds do not change in any way.

## Why the protocol is revised: the falsified v2 hypothesis

The v2 run measured, with every hard invariant zero: acceptance **0.35** (v1: 0.783; bound ≥ 0.80), per-requester fairness spread **1.0** (v1: 0.6; bound ≤ 0.40), minimum per-size-class acceptance **0.167** (bound ≥ 0.50), completed-within-deadline 0.35 (bound ≥ 0.75). Per-class admission: large **9/12** (v1: 5/12 — the floor repaired the starved wide class), medium 3/12, small 7/24, urgent 2/12 (v1: 42/48 narrow admissions).

**Diagnosis:** the v2 floor demanded unbounded yielding. While any wider request waited, every narrower fitting admission was deferred, so narrow requests could only use capacity below the widest waiter's gap. The measured wide demand — twelve four-slot requests with 200 ms holds and at most two concurrent against the eight-slot budget — drains at roughly two admissions per ~450 ms wave, needing ~2.9 s, while the seventeen-round load phase lasts ~2.15 s. Three wide requests were still deferred at the end, so the floor never lifted: the narrow classes were blocked for effectively the whole phase and recovered only in brief transients (12 narrow admissions). The v2 protocol declared exactly this inversion risk ("under a sustained stream of wide requests … narrow requests can wait for the wide demand to drain") and predicted recovery because the wide demand is finite; the measurement falsified the recovery prediction — finite wide demand still exceeds the phase's draining capacity. The v2 hypothesis is retained as falsified; the v2 result stands.

## The revised declared fairness policy (v2.1)

**Policy token:** `sdavl.admission-fairness/v2.1`, declared per profile at `configure` time and persisted in the ledger database (same schema as v2: `fairness_policy` column, `user_version=2`). A profile configured without a policy keeps exactly the v1 first-come-first-served semantics; v1 databases still open with v1 semantics and still cannot enable the policy. The v2 token `sdavl.admission-fairness/v2` is retired: it names the falsified unbounded floor and is retained only in the frozen v2 evidence.

**The rule (wide-request floor with bounded yielding):** when a `reserve` call for a policy-governed profile passes the unchanged v1 screening and the requested slots fit within the remaining budget, the ledger computes the request's own **deferral count** — the number of `deferred` outcomes recorded in its append-only history — and, while that count is below the declared **patience** of **10**, also the maximum slot demand `widest` among the profile's other currently `deferred` requests. While the deferral count is below patience, if `widest` exists, `widest > requested_concurrency`, and `held + requested_concurrency + widest > capacity`, the request is deferred with reason `fairness_wider_request_waiting` instead of being reserved. Once a request has been deferred (for any reason) ten or more times, it no longer yields: it is admitted whenever it fits, exactly as in v1.

**The guarantees, revised:** fresh requests always yield to strictly wider waiters, so while demand is young the widest waiter's ability to fit is never reduced by narrower admissions (the v2 guarantee, intact). Yielding is now bounded: no request can be fairness-deferred more than its patience allows, so the narrow classes are guaranteed a recovery window — the load returns to first-come-first-served as it ages. Protection is not retroactive and ends, as in v2, when the wider waiter is admitted, cancelled, rejected or expired at its original deadline.

**Hypothesis (to be measured, not assumed):** with patience 10, the protected prefix of the phase drains roughly five to six wide requests (measured drain rate ~0.54 wide admissions per round, ~126 ms rounds); the remaining rounds run first-come-first-served, where the finite narrow backlog (~40 requests, ~2.6 slot-seconds of demand) drains in two to four rounds and the emptied budget then admits the remaining wide requests at held ≤ 4. Predicted direction: large-class acceptance ≥ 6/12, narrow-class recovery to near-v1 levels, overall acceptance ≈ 0.85, per-requester spread ≤ 0.2. The patience constant is calibrated to the measured drain rate and round pace of the frozen workload; it is a declared policy constant, not a threshold, and it does not change the evaluation bounds.

**Why patience is an absolute deferral count on the yielding request:** the starved wide requests and the blocked narrow requests accumulate deferrals in lockstep (both defer nearly every round), so any *relative* seniority comparison never separates the yielding class from the protected one. An absolute bound on the yielder's own deferrals cannot be trapped by lockstep aging: after ten deferrals every request, narrow or wide, competes first-come-first-served. The cost is honest and declared: wide requests that outlive the patience window lose floor priority and can starve as in v1, bounded by their deadlines.

**Contract preservation (unchanged from v2, all v1 semantics retained):** a fairness deferral is still a deferral — it does not enqueue work, `queued` stays false, no work is retained across processes beyond the existing request rows, the caller must retry explicitly, and the original stored deadline and append-only event history are retained. Exactly one dispatch-intent claim per request. Uncertain calls stay counted: `unknown` states hold capacity until a matching terminal receipt. The policy never preempts held, dispatching or uncertain capacity, never orders equally wide requests, and reads only existing request rows and their event history — the deferral count is derived, not new retained state.

## Frozen workload (identical to scale-recovery-v1 and to the v2 run)

The workload, arrival policy, retry rounds, monitor, interruption scenarios, accounting and denominators are the v1 frozen configuration, reused verbatim by importing the v1 harness machinery. One profile `scale-primary`, budget **8 slots**, qualification record evidencing every integer occupancy 1 through 8, twelve worker processes on a start barrier, each submitting the same frozen sequence of six requests, 16 retry rounds with a 25 ms stagger:

| case | input_size (items) | slots | deadline_ms | hold_ms | per worker | total | expected |
|---|---|---|---|---|---|---|---|
| small | 10 | 1 | 12000 | 60 | 2 | 24 | reserved or deferred |
| medium | 40 | 2 | 15000 | 120 | 1 | 12 | reserved or deferred |
| large | 90 | 4 | 20000 | 200 | 1 | 12 | reserved or deferred |
| urgent | 5 | 1 | 12000 | 40 | 1 | 12 | reserved or deferred |
| oversize | 150 | 1 | 12000 | 0 | 1 | 12 | rejected: `input_exceeds_evidence` |

Totals: 72 submitted, 60 eligible (108 slot-units of demand against 8), 12 mismatched-proposal rejections. Concurrency points, deadlines, hold times, clock policy, arrival pattern and the eight interruption scenarios are the v1 declarations without change.

## Measured metrics (unchanged from v2)

All v1 metrics; per-size-class admission with minimum class rate and class spread; fairness-floor engagement (count of `fairness_wider_request_waiting` deferral events during the load phase and distinct requests receiving them — an observation, not a threshold). The revision additionally reports the patience-bound behavior through the same per-class and per-requester distributions; no new thresholds are added.

## Declared thresholds (frozen before the run; identical to v2 and v1)

**Hard invariants — any nonzero count makes the local stage RED (the v1 list, unchanged):** `overbooked_observations`, `duplicate_claim_winners`, `lost_request_records`, `contention_errors`, `mismatched_proposals_not_rejected`, `report_ledger_state_mismatches`, `unresolved_holds_at_accounting`, `unreceipted_terminal_work`, `deferred_deadline_drifts`, `interruption_scenario_failures`.

**Soft thresholds — any miss makes the local stage AMBER while hard invariants hold:** eligible acceptance rate ≥ 0.80; per-requester fairness spread ≤ 0.40; minimum per-size-class acceptance ≥ 0.50; completed-within-deadline rate ≥ 0.75; phase-A late completions = 0; sampled maximum held slots ≥ 0.75 × budget; total deferred outcomes ≥ 1; latency bounds `reserve` p95 ≤ 500 ms and p99 ≤ 1000 ms, `begin_dispatch` p95 ≤ 300 ms and p99 ≤ 600 ms, `finish` p95 ≤ 300 ms and p99 ≤ 600 ms, `reserve_to_claim` p95 ≤ 750 ms and p99 ≤ 1500 ms.

**Status rule:** local stage GREEN requires every hard invariant zero and every soft threshold met; RED if any hard invariant fails; AMBER otherwise. The connected-scale **product gate stays AMBER** for provider capacity and distributed recovery whatever this computes. Thresholds are never edited to make a result pass.

## Smoke configuration (test-only)

The regression suite runs the v1 reduced configuration — 4 workers, budget 3, 6 retry rounds, 10 ms stagger, 4 claim racers, cases `small`/`medium`/`oversize` — with the v2.1 policy active. Its six retry rounds never reach the patience bound (deferral counts stay below ten), so the smoke exercises the yielding floor, not the aging boundary; its denominators are too coarse to gate the soft thresholds. The retained evidence run uses the full configuration.

## Execution, stopping rule and evidence retention

Run offline with Python 3.9.6 and the pinned `requirements.txt`, zero network, from the repository root:

```sh
.venv/bin/python -m sdavl.fairness_experiment --output evidence/admission-fairness-v2/results-v2.1.json
```

The output path must not already exist. **One run** of the frozen full configuration with the v2.1 policy is the evidence for this revision; no parameter changes or reruns to improve numbers. Retained in `evidence/admission-fairness-v2/`: the original test-first RED (`red.txt`, `red.json`), the revision's test-first RED (`red-v2.1.txt`, `red-v2.1.json`), the frozen v2 run (`results.json`), this revision's run (`results-v2.1.json`), a `README.md`, the fresh engineering matrix under `green/`, and a `manifest.json` binding artifact digests. The v2 protocol document stays byte-identical to the digest recorded in the v2 run. Tests live in `tests/test_fairness_policy.py` and `tests/test_fairness_experiment.py`; the engineering rubric's `local-admission-fairness` gate covers both revisions.

## Limits and what this does not establish

All the [v2 limits](admission-fairness-protocol-v2.md) carry over unchanged — single host, one SQLite file, cooperating trusted processes, synthetic qualification records, trusted clocks, host-asserted receipts, sleep-based holds, machine- and run-dependent results — plus the revised policy's specific declared limits:

- **Patience is a declared constant, not a guarantee:** ten deferrals bounds yielding on this frozen workload's measured pace; a workload with slower wide draining or more wide demand can still end with unadmitted wide requests once patience is exhausted (first-come-first-served, bounded by deadlines). The policy converts unbounded inversion into a bounded trade, it does not create capacity.
- **No queue, no preemption, no ordering among equals, protection ends at deadlines** — exactly as declared in v2.
- **Not a tenant-fairness or serving-layer claim:** one ledger policy on one frozen synthetic workload. Provider capacity, multi-host or distributed recovery, tenant fairness, backpressure under remote dispatch, business value and model quality remain unestablished; product gate 2 stays AMBER regardless of the computed local stage, and no output authorizes execution.

## Frozen configuration binding (machine-readable)

This block is the declared source of truth; `sdavl/fairness_experiment.py` must match it exactly and `tests/test_fairness_experiment.py` verifies the binding, including identity with the v1 frozen workload dictionaries.

```json
{
  "schema_version": "sdavl.admission-fairness-protocol/v2.1",
  "fairness_policy": "sdavl.admission-fairness/v2.1",
  "fairness_patience": 10,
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
