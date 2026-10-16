# Admission fairness repair evidence (v2 / v2.1)

Scope and interpretation: [v2 protocol](../../docs/admission-fairness-protocol-v2.md), [v2.1 revision protocol](../../docs/admission-fairness-protocol-v2.1.md), [results](../../docs/admission-fairness-results-v2.md). The [v1 AMBER baseline](../../evidence/scale-recovery-v1/README.md) is preserved unchanged.

- `red.txt`, `red.json`: baseline revision, unchanged initial test/protocol digests and the actual missing-module/missing-policy RED before the v2 implementation. Not an observed runtime safety failure.
- `red-v2.1.txt`, `red-v2.1.json`: the revision's test-first RED (missing patience bound and v2.1 binding) before the v2.1 implementation.
- `results.json`: the single retained run of the v2 protocol (unbounded wide-request floor). Written once; never overwritten. Local stage AMBER: every hard invariant zero; acceptance 0.35, spread 1.0, minimum class rate 0.167.
- `results-v2.1.json`: the single retained run of the v2.1 protocol (floor with patience 10). Written once; never overwritten. Local stage AMBER: every hard invariant zero; acceptance 0.583, spread 1.0, minimum class rate 0.417.
- `green/matrix.json`, `green/tests.txt`, `green/document-experiment.json`: fresh full-suite engineering matrix (201 tests) including the `local-admission-fairness` gate.
- `manifest.json`: hashes of the retained artifacts.

## Headline observations from the retained runs

- Every hard invariant was zero in both runs, and all eight interruption scenarios passed with the fairness policy active: no overbooked sample (maximum held 8 of 8), exactly one claim winner in the 8-process race, no lost or duplicated records, no contention errors, all 12 mismatched proposals rejected with `input_exceeds_evidence`, no unresolved holds, no unreceipted terminal work, no deferred-deadline drift.
- The v2 floor repaired the declared starvation mechanism (large 5/12 in v1 → 9/12) but inverted it: unbounded yielding blocked the narrow classes to 12/48 (acceptance 0.35). The v2.1 patience bound restored narrow recovery (30/48, acceptance 0.583) and returned the wide class to v1's level (5/12).
- The pair of runs measures the trade-off frontier: at the frozen workload's caller-paced rates (~0.4 protected wide admissions and ~4.2 recovered narrow admissions per round), the joint thresholds (≥ 6 wide for the class floor, ≥ 48 total for acceptance) would need ~25 rounds against the phase's 17. The misses are a measured property of the frozen round budget versus the capacity-time cost of wide admissions, not an integrity failure and not repairable by admission ordering.
- The connected-scale product gate stays AMBER for provider capacity and distributed recovery regardless of either local result.

There were zero model calls, zero network access and zero workload actions. Results are machine- and run-dependent single-host observations, not portable benchmarks. Both protocols ran exactly once; thresholds were never edited; reruns require an explicitly revised protocol retaining all results.
