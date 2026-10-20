# Cascade selective escalation — bounded protocol v1

Test whether the existing consumer Cascade pipeline can avoid model calls while retaining complete workflow outcomes. Reuse the frozen v6 interpreter, four strong baselines, signed research interface, deterministic policies and existing vendored Cascade modules. Fabric owns independent references and qualification; the consumer owns optional execution. Repositories remain separate and agnostic; no ARF dependency or changes.

The normative [contract](../contracts/cascade-selective-v1.json) fixes routing, 32-case denominator, 64-call combined maximum, two real arms, latency budget, reference review and stopping point. The first candidate plus at most two offline corrections are allowed before freeze; no fresh tuning. No model development calls. Both arms receive the same records, preparation, prompt and six training-only examples. Alternate execution order to reduce systematic order effects; each escalated arm makes its own request. Training/CV cost is measured separately; shared baseline timings, eager retrieval and request preparation are charged to the selective arm even on skipped calls. The always-LLM logical path is charged retrieval and request preparation. Per-arm timings allocate shared work; full case and experiment walltime are also retained, not an isolated latency benchmark. All policy outcomes come from the unchanged deterministic reducer.

## Gates and controls

- TDD/BDD: clear evidence skips the client; ambiguous evidence invokes once; pipeline error/implicit drop fails open; latest unknown cannot use older positive evidence; malformed responses have no policy outcome.
- CDD/CBT: signed plan, expiry, source, profile, training, denominator and one-run budget checks before model access; independent review of components and fresh labels. Missing coverage cannot establish safety.
- Evaluation-driven development: commit source before authoring, independent blinded review before predictions, retain disagreements as unresolved/wrong, independent scoring and offline replay. No historical edits.
- GREEN scoped retention requires both arms >=29/32 complete cases, zero unsupported availability/policy violations, no always-LLM-correct case lost, and >=8 actually skipped calls with all32 comparator outcomes completed. Failure is RED; incomplete evidence AMBER where no observed failure already vetoes it.
- Four unchanged strong deterministic baselines use the same evidence. An identical simple gate is an offline structural control with the selective arm's returned evidence, not a third live measurement. Equality explicitly prevents a claim of Cascade-specific superiority over a simple gate.
- Quality, routing safety, avoided calls, retention, baseline necessity, business, scale, production and learning are distinct. A passing synthetic challenge cannot establish production compression rates or ROI. Shared rule guards make ensemble agreement correlated.

The reused engine's info auto-drop is guarded: only an explicit validated CLASSIFY result counts as a completed fast path; missing decisions, exceptions or implicit drops escalate. Info identifies an advisory interpretation task, not incident severity. This test does not suppress workload records or execute remediation. No runtime dependency on Fabric is required: only a signed file contract crosses repositories.

## Fixed stop

One 32-case cohort; at most64 serial live calls across the two arms, zero retries, zero additional development/shadow calls. A mechanical failure stops later calls and leaves every planned case in the denominator. The final result is reported without a repair/retest loop. Known v6 filtering/interpretation limitations stay unchanged and may cause failures here.
