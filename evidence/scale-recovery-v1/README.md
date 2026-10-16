# Local scale-and-recovery evidence

Scope and interpretation: [protocol](../../docs/scale-recovery-protocol-v1.md), [results](../../docs/scale-recovery-results-v1.md).

- `red.txt`, `red.json`: baseline revision, unchanged initial test/protocol digests and the actual missing-module RED before implementation. The failure is an unavailable implementation, not an observed runtime safety failure.
- `results.json`: the single retained run of the frozen full configuration (12 worker processes, budget 8, 72 requests, 17 admission rounds, 8-process claim race, crash/expiry/cancel/reopen scenarios). Written once; never overwritten.
- `green/matrix.json`, `green/tests.txt`, `green/document-experiment.json`: fresh full-suite engineering matrix including the ten scale-harness tests and the new `local-scale-recovery-harness` gate.
- `manifest.json`: hashes of the retained artifacts.

## Headline observations from the retained run

- Every hard invariant was zero: no overbooked sample (maximum held slots 8 of 8), exactly one claim winner in the 8-process race, no lost or duplicated records, no contention errors across 625 reserve calls and 566 deferral outcomes, all 12 mismatched-proposal requests rejected with `input_exceeds_evidence`, no unresolved holds or unreceipted terminal states at accounting, no deferred-deadline drift, and all eight interruption scenarios passed (crash mid-dispatch kept the uncertain call counted and refused a second claim; only the matching terminal receipt released it).
- Tail latency stayed far inside the declared bounds: reserve p95 38.9 ms / p99 165.4 ms, begin_dispatch p95 7.4 ms / p99 13.5 ms, finish p95 117.5 ms / p99 164.6 ms, reserve-to-claim p95 244.5 ms / p99 468.4 ms.
- The local stage computed **AMBER**: acceptance 0.783 (47/60) against the declared 0.80 bound, and per-requester acceptance spread 0.6 (0.4–1.0) against the declared 0.40 bound. All 12 one-slot urgent requests were admitted while 7 of 12 four-slot large requests stayed deferred — size-based starvation under first-come-first-served slot admission with no queue or fairness policy, which the ledger declares and does not implement. The misses measure that policy absence, not an integrity failure.
- The connected-scale product gate stays **AMBER** for provider capacity and distributed recovery regardless of this local result.

There were zero model calls, zero network access and zero workload actions. Results are machine- and run-dependent single-host observations, not portable benchmarks. Keep older evidence unchanged; reruns require an explicitly revised protocol.
