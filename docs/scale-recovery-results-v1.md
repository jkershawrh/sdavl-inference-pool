# Local scale-and-recovery results v1

The [preregistered single-host protocol](scale-recovery-protocol-v1.md) ran once with its frozen full configuration. Every hard invariant held; two preregistered soft thresholds missed, so the **local stage computed AMBER**. The [connected-scale product gate](gap-closure.md) stays **AMBER** for provider capacity and distributed recovery regardless: this is single-host SQLite evidence with zero model calls and zero network.

Evidence: [`evidence/scale-recovery-v1/`](../evidence/scale-recovery-v1/README.md). The full suite passes **122 tests**, including the **10 new scale-harness checks**. The engineering matrix adds the `local-scale-recovery-harness` gate; process and product gates are unchanged.

## What the run measured

Twelve operating-system worker processes submitted 72 frozen requests (60 eligible, 108 slot-units of demand) against a dedicated budget of 8 slots, in 17 admission rounds with explicit deferral retries; an 8-process claim race, a hard mid-dispatch process crash, deadline expiries, cancellation and ledger reopen followed.

- **Invariants (all zero):** no overbooked occupancy sample (maximum held 8 of 8, so the budget was fully engaged), exactly one winning claim in the race, no lost or duplicated records, no contention errors over 625 reserve calls and 566 deferral outcomes, all 12 mismatched-proposal requests rejected with `input_exceeds_evidence`, no unresolved holds or unreceipted terminal states at final accounting, no deferred-deadline drift.
- **Interruption and recovery (all eight scenarios passed):** the crashed dispatch stayed `dispatching` with its attempt recorded and capacity held after an abrupt `os._exit`; reopen refused a second claim; recovery past deadline moved it to `unknown` while still counting the uncertain call; only the matching terminal receipt released the slots, idempotently, with conflicting receipts refused; late completion was retained with `deadline_met=false`; an expired reservation stayed expired through an identical retry; cancellation after a claim retained capacity until the receipt; reopen preserved every state and event count.
- **Tail latency (well inside declared bounds):** reserve p95 38.9 ms / p99 165.4 ms (bounds 500/1000); begin_dispatch p95 7.4 / p99 13.5 (300/600); finish p95 117.5 / p99 164.6 (300/600); reserve-to-claim p95 244.5 / p99 468.4 (750/1500). Zero late completions; all 47 completions met their deadlines.
- **Queueing:** maximum deferred backlog 44 requests; deferral is not enqueueing — the ledger has no queue.

## Why the local stage is AMBER, not GREEN

Two preregistered soft thresholds missed while every hard invariant held:

1. **Acceptance 0.783 against the declared 0.80 bound.** Thirteen of 60 eligible requests were still deferred after 16 retry rounds under sustained overload.
2. **Fairness spread 0.6 against the declared 0.40 bound.** Per-requester acceptance ranged from 0.4 to 1.0 across the twelve identical requesters.

The per-case distribution shows the mechanism: all 12 one-slot urgent requests and 21 of 24 small requests were admitted, but only 5 of 12 four-slot large requests — first-come-first-served slot admission starves wide requests under fragmentation, and the ledger deliberately provides **no queue, fairness policy, autoscaler or automatic retry** (see the [admission protocol](admission-protocol-v1.md)). The misses measure that policy absence under overload; they are not an integrity failure, and per the stopping rule the thresholds were not edited and the run was not repeated. A connected deployment must supply capacity-sharing policy at the serving layer; this local ledger correctly refuses to pretend to be one.

## Retained RED/GREEN sequence

The protocol and ten tests were written before the module; `red.txt`/`red.json` record the missing-module failure with baseline revision and source digests. The implementation then passed all ten tests. The full fresh matrix and suite output are retained under `evidence/scale-recovery-v1/green/`.

## Limits

Single host, one SQLite file, cooperating trusted processes, synthetic qualification records, trusted clocks, host-asserted receipts and sleep-based hold times. Machine- and run-dependent; not portable throughput benchmarks. No provider capacity, multi-host coordination, distributed recovery, tenant fairness, backpressure under remote dispatch, business value or model quality is established. The four product gates remain AMBER, and no output authorizes execution.
