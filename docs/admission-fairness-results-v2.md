# Admission fairness repair results v2

The preregistered repair of the [local scale-and-recovery AMBER finding](scale-recovery-results-v1.md) was declared, implemented and measured twice under the declared stopping rule: the [v2 protocol](admission-fairness-protocol-v2.md) ran once, its falsified hypothesis was diagnosed, and the explicitly revised [v2.1 protocol](admission-fairness-protocol-v2.1.md) ran once. **Both runs computed AMBER; every hard integrity invariant held in both.** The v1 AMBER result is preserved untouched in its own evidence folder, and the thresholds were never edited. The [connected-scale product gate](gap-closure.md) stays AMBER regardless.

Evidence: [`evidence/admission-fairness-v2/`](../evidence/admission-fairness-v2/README.md). The full suite passes **201 tests**, including the **15 policy checks** and **12 harness checks** behind the new `local-admission-fairness` engineering gate; every pre-existing gate is unchanged.

## What was declared and implemented

A versioned, opt-in, per-profile fairness policy for the local admission ledger inside its no-queue contract (ledger contract `sdavl.local-admission/v2-fairness`, database `user_version=2`):

- **v2 — the wide-request floor:** while a strictly wider request waits, a fitting narrower request is deferred with `fairness_wider_request_waiting` unless it leaves enough free capacity for the widest waiter to still fit. Deferral still never enqueues; one dispatch-intent claim, uncertain-call accounting, deadlines and append-only history are unchanged; undeclared profiles and v1 databases keep exact v1 semantics.
- **v2.1 — the floor with bounded yielding:** after the v2 run, yielding was bounded by a declared patience of ten deferrals on the yielding request's own history, guaranteeing the narrow classes a first-come-first-served recovery window as the load ages.

## What the two runs measured

Same frozen workload as v1: twelve worker processes, 72 requests (60 eligible, 108 slot-units of demand), budget 8, 17 admission rounds, 8-process claim race, crash/expiry/cancel/reopen scenarios.

| measurement | v1 (no policy) | v2 run (unbounded floor) | v2.1 run (patience 10) | declared bound |
|---|---|---|---|---|
| acceptance | 0.783 | **0.35** | **0.583** | ≥ 0.80 — missed in both |
| per-requester spread | 0.6 | **1.0** | **1.0** | ≤ 0.40 — missed in both |
| min per-class acceptance | 0.417 (large) | 0.167 (urgent) | **0.417 (large)** | ≥ 0.50 — missed in both |
| large (4-slot) admitted | 5/12 | **9/12** | 5/12 | — |
| narrow admitted | 42/48 | 12/48 | 30/48 | — |
| hard invariants | all zero | all zero | all zero | all zero — held |
| interruption scenarios | 8/8 | 8/8 | 8/8 | all pass — held |

Both runs retained every v1 integrity invariant: no overbooked sample (maximum held 8 of 8), exactly one claim winner in the race, no lost or duplicated records, no contention errors, all 12 mismatched proposals rejected with `input_exceeds_evidence`, no unresolved holds or unreceipted terminal work, no deferred-deadline drift, and all eight interruption scenarios passed with the policy active (the crashed dispatch stayed counted and reclaim-refused; only the matching terminal receipt released it).

## Why both repairs missed, and what the pair of runs establishes

**The v2 floor repaired the declared starvation mechanism and inverted it.** The wide class recovered (large 5/12 → 9/12) because narrower admissions no longer eroded the four-slot gap. But yielding was unbounded: twelve four-slot requests with 200 ms holds drain at most two per ~450 ms wave (caller retry cadence), needing ~2.9 s against a ~2.15 s load phase, so the floor never lifted and the narrow classes collapsed to 12/48 — the inversion risk the v2 protocol declared, measured.

**The v2.1 patience bound restored narrow recovery and gave back the wide class.** Aged-out requests recovered first-come-first-served (narrow admissions 12/48 → 30/48, concentrated at deferral counts 10–16 exactly as designed), but the recovery window consumed the rest of the phase and the wide class fell back to v1's level (5/12).

**The measured trade-off arithmetic.** Across the three runs the ledger admits wide requests at ~0.4 per round when protected and recovers narrow requests at ~4.2 per round after aging out. The joint thresholds require at least 6 of 12 wide admissions (min per-class ≥ 0.50) **and** at least 48 of 60 total (acceptance ≥ 0.80, which at v1's narrow throughput means ~42 narrow admissions). At the measured rates that is ~15 protected rounds plus ~10 recovery rounds — about 25 rounds against the frozen phase's 17. No patience value escapes this: acceptance across the measured family is maximized at no policy at all (v1's 47, one short of the bound), because each wide admission consumes roughly thirteen times the capacity-time of a one-slot admission (4 slots × 200 ms vs 1 × 40–60 ms) while counting once in the acceptance denominator.

**What this establishes:** the v1 finding's mechanism — first-come-first-served slot admission starving wide requests — is real and policy-repairable at the ledger (large 5/12 → 9/12 under the floor, with every integrity invariant intact). The floor's protection and the patience bound behave exactly as declared; the engagement is retained in the ledger history (206 and 260 `fairness_wider_request_waiting` deferral events).

**What this does not establish — and now measurably so:** the joint soft thresholds are not reachable by any admission-order policy inside this contract under the frozen workload. The acceptance miss is not a fairness defect the ledger can repair: it is the frozen phase's round budget (17 rounds, caller-paced retries) trading against the capacity-time cost of wide admissions. Repairing the acceptance and spread misses requires changing the workload contract itself — more retry rounds, longer phase, more capacity, or admission of fewer wide requests — which is a workload-owner decision, not a ledger policy. Two declared protocols were measured once each and retained; per the stopping rule no further revision was attempted to move the number.

## Retained RED/GREEN sequence

The v2 protocol and tests were written before implementation; `red.txt`/`red.json` record the missing-module and missing-policy-surface failures with baseline revision and digests. The v2.1 revision repeated the discipline: `red-v2.1.txt`/`red-v2.1.json` record the missing patience bound before its implementation. Both runs are retained write-once (`results.json`, `results-v2.1.json`), each bound to its protocol document by digest; the v2 document stays byte-identical to the digest recorded in the v2 run. The fresh matrix and suite output are under `evidence/admission-fairness-v2/green/`.

## Status

- **Local stage: AMBER** (both runs), computed by the harness from the declared thresholds only: every hard invariant zero, four soft thresholds missed (acceptance, completed-within-deadline, fairness spread, minimum per-class acceptance). Completed-within-deadline equals the acceptance rate in both runs because every admitted request completed inside its deadline.
- **Connected-scale product gate: AMBER**, unchanged — single-host SQLite evidence with zero model calls and zero network establishes neither provider capacity nor distributed recovery, whatever the local stage computes. No output authorizes execution.

## Limits

Single host, one SQLite file, cooperating trusted processes, synthetic qualification records, trusted clocks, host-asserted receipts, sleep-based holds; machine- and run-dependent results. The policy's declared limits stand as measured: yielding is bounded by a declared constant calibrated to this workload's pace, not a guarantee; protection ends at deadlines; equally wide requests are never reordered; the floor defers, never enqueues or preempts. The frontier result is specific to the frozen workload's mix, holds and round budget; a workload with cheaper wide requests, more rounds or more capacity would sit elsewhere on the same trade-off. Tenant fairness, serving-layer capacity sharing, backpressure under remote dispatch, business value and model quality remain unestablished.
