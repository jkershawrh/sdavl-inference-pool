# Local admission experiment v1

Declared before implementation. Contract: `sdavl.local-admission/v1-synthetic`.

## Question and falsifiers

Can cooperating processes share a bounded local capacity budget without duplicate dispatch claims or silently freeing uncertain work after a restart? This is an engineering prerequisite for the business hypothesis of more acceptable tasks within deadline at equal capacity. It measures no business benefit, model quality or serving-system capacity.

Acceptance requires every scenario below to pass, with zero overbooked slots, duplicate successful claims, lost valid request records, automatic inference retries or execution-authority grants. The baseline is the existing snapshot-only selector, which does not reserve capacity. Eight simultaneous distinct requests must leave exactly three one-slot reservations and five retained deferrals under budget three; eight claims on one reservation must produce exactly one winner. Any contrary observation fails this scope. Preserve failures and all submitted valid requests. Invalid contracts raise before admission and are outside the accepted-request denominator. No live model calls are part of this experiment.

## Boundary and data flow

Task + synthetic capability record + selected proposal → SQLite reservation → one dispatch-intent claim → host-provided terminal receipt → release. The workload verifier still decides whether a returned answer is acceptable. The host must independently authorize any actual execution and bind the real endpoint/configuration to the selected profile. No model adapter, external service, credentials or task payload enters this component.

SQLite transactions serialize cooperating processes on one host using one database on a local filesystem. The configured budget is dedicated to this experiment; it cannot account for other clients using the same endpoint. This is neither a server-capacity observation nor distributed coordination. There is no queue, fairness policy, autoscaler or automatic retry. Bounded database contention fails visibly rather than bypassing admission.

The ledger stores immutable request and capability metadata, a selection binding, original absolute deadline, state, slot weight, claim identifier, cancellation intent and terminal receipt reference. An append-only event history retains deferrals and transitions. Content hashes are identity bindings, not authentication. Database access and host-supplied clocks/receipts are trusted within this local experiment.

## Operations and invariants

- `configure`: bind a positive integer budget (at most 1024 slots) to a profile digest and environment. Rebinding or changing budget is refused while any slots are held. Identical configuration is idempotent.
- `reserve`: require the exact selected request/subject/profile/record binding and false execution authority. Re-evaluate quality, scope, validity and input/deadline constraints using the existing strict synthetic contracts. The qualification interval must cover the original deadline. For conservative screening across arrivals and departures, require an explicit qualifying load point at **every integer occupancy from one through the configured budget**; no interpolation. These are single-profile authored screens, not mixed-input qualification. A valid request that fits the profile but lacks free slots becomes `deferred`; an evidenced constraint failure becomes `rejected` with reasons. Every valid submission receives a persistent record. Retrying the same deferred request is explicit and retains its original deadline and history. A changed intent with the same request ID is refused. Other duplicate submissions return their existing state.
- `begin_dispatch`: atomically move one unexpired reservation to `dispatching`, after rechecking the binding and remaining deadline. Exactly one caller receives `claimed=true`. A claim records intent; it does not establish that a request was sent or authorize sending it. A failed recheck releases a reservation as `rejected` or `expired`. Duplicate claims return `claimed=false`.
- `cancel`: before a claim, cancellation releases held slots. After a claim, it records cancellation intent and retains slots; the remote call might still be running.
- `recover`: expired reservations and deferrals become `expired`. Dispatch intents past deadline become `unknown` and retain slots. Reopening the ledger preserves in-flight state. No age, restart or cancellation alone proves that remote work stopped.
- `finish`: accept only `completed` or `failed`, the exact attempt ID and a nonempty terminal receipt reference from the trusted host. The host must establish that remote work ended. Release once; identical receipt/outcome repeats are idempotent, conflicting repeats are refused. Record late completion explicitly. A receipt reference is not independently authenticated; completed execution does not mean verified task success.
- `get`, `snapshot`, `events`: inspect retained states and occupancy. All results keep `authorizes_execution=false`; deferral never sets `queued=true`.

States holding capacity are `reserved`, `dispatching`, and `unknown`. Terminal states are `rejected`, `expired`, `cancelled`, `completed`, and `failed`. `deferred` holds no capacity and is not queued. Supplied timestamps must be timezone qualified and cannot move backwards relative to the last committed mutation; deadline boundaries are inclusive. For real use, omitted timestamps use UTC read inside the transaction.

Schema version is checked when opening; unknown existing databases are refused without migration. Failed operations roll back completely. State reads do not expire anything implicitly; explicit timed operations perform recovery within their transaction and commit resulting non-claim outcomes. This prevents throwing an expired-claim error from rolling back the expiry itself.

## Executable scenarios and retained evidence

`tests/test_admission.py` exercises these Given/When/Then boundaries: valid selection and false authority; weighted contention and complete denominators; competing processes; duplicate IDs and immutable intent; competing dispatch claims; scope/quality/input/expiry/load-point rejection; conservative occupancy envelope; deferral retry without deadline reset; pre-claim cancellation; cancellation after claim; restart/timeout recovery; exact terminal receipt binding and idempotency; late completion; capacity changes; malformed contracts; backwards clocks; unsupported database schema; and refusal to dispatch an expired or no-longer-qualified reservation.

Retain the pre-implementation missing-module RED separately from runtime behavior evidence, with baseline revision and protocol/test digests. After implementation, retain the full engineering matrix and individual tests. Add a scoped local-admission engineering gate; leave connected scale and every other product/process gate unchanged. Existing frozen document cases and labels are unchanged.

## Trade-offs and next boundary

SQLite avoids introducing a service but supports only a shared local budget, not a multi-host pool. Conservative occupancy screening can refuse useful configurations with sparse evidence; test the missing load points rather than inventing them. An uncertain dispatch can block capacity indefinitely; release needs an external terminal observation, not an arbitrary timeout. There is an unavoidable crash window between recording intent and sending a request. This design prevents automatic duplicate claims but does not guarantee exactly-once remote execution or availability.

Before connected load testing, supply actual scoped capability evidence and an authenticated producer/consumer contract, authorized execution and receipt adapters, frozen workload mixes/load points, independent task verification and business thresholds. Measure overhead, acceptable completion, tails, cancellation and recovery against the strongest fixed baseline. Revisit distributed storage, leases with provider-side fencing, queues, fairness and external consumers only when the experiment requires them. RHPDS remains gated on the existing GREEN prerequisites.
