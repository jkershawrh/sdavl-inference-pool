# Local admission results v1

The [preregistered local protocol](admission-protocol-v1.md) passes its engineering scope. The full suite passes **92 tests**, including **23 admission checks**. The matrix reports ten engineering gates GREEN; the historical process gate and all four product gates remain AMBER. There were zero model calls and no external workload actions.

Eight simultaneous local processes submitted distinct one-slot requests against a dedicated budget of three. Exactly three became reserved and five remained recorded as deferred; all eight request records were retained. In a separate eight-process contention test, one caller claimed dispatch and seven did not. These are controlled software assertions, not throughput or model-serving measurements.

The tests also preserve original deadlines through deferral, reject unsupported scope and occupancy levels, prevent profile reconfiguration while slots are held, and keep uncertain dispatches counted after restart, timeout and cancellation. Only a matching terminal receipt assertion from the trusted host releases in-flight capacity. Completed execution remains separate from successful task verification. No output grants execution authority.

## Retained RED/GREEN sequence

Evidence is in [`evidence/admission-v1/`](../evidence/admission-v1/README.md).

1. The protocol and initial 21 tests were written before the module. `red.txt` records the resulting missing-module failure; `red.json` binds their digests and baseline revision `6df38c01d52ad1ab4545f51252af34324adbcd42`. This was an unavailable implementation, not an observed concurrency failure.
2. The first implementation passed all 21 tests (`implementation-check.txt`). Review then identified two storage boundaries. The added tests demonstrated actual failures: an oversized positive slot count overflowed SQLite instead of being retained as a rejected request, and absent database version metadata raised an unexpected exception. Both failures and the original implementation are preserved in `storage-red.*` and `implementation-before-storage-fixes.py.txt`.
3. The implementation now preserves arbitrary-size slot counts as decimal text; only screened, bounded reservations contribute to occupancy. Missing version metadata is explicitly refused without repair. The full fresh run in `green/` passes all 92 tests and records exact source and artifact digests. The original protocol and 21-test file are unchanged from their RED digests.

This new TDD record does not reconstruct the original selector's missing historical RED run. No frozen document cases, reference labels, quality thresholds or existing process/product requirements changed.

## Limits

The ledger coordinates one local database and a dedicated experiment budget. Synthetic records, trusted clocks, caller-asserted receipts and content hashes are not independent qualification or authentication. Requiring every occupancy point is conservative but does not prove heterogeneous input behavior. A crash between claiming and sending remains ambiguous; there is no automatic retry or exactly-once remote-execution claim. Unknown work can hold capacity indefinitely until the host establishes a terminal outcome.

Actual provider evidence, an authenticated qualification handoff, authorized model dispatch, independent references, measured mixed-load recovery and frozen business thresholds are still required before product qualification. The stronger fixed baseline and existing AMBER/RED findings remain visible. RHPDS collection and actions remain behind the original prerequisites.
