# Document-workload experiment v0.2

Protocol written before the selector and experiment runner. Development fixtures are intentionally visible; there is no held-out or independent-model-quality claim.

Revision v0.2 adds explicit active-request counts after the first development run exposed an incomplete capacity model. The same twenty scenarios and expected decisions remain; there is no held-out claim. The selector matches existing in-flight requests plus new requested concurrency against an exact evidenced load point. A p95 within a deadline is a screening condition, not a per-request deadline guarantee; the answer verifier separately checks the stub's elapsed time.

## Question

Can a common, workload-neutral capability selector respond to quality, scope and capacity changes for a document task, while a separate verifier refuses unsupported answers?

## Arms and conditions

Compare adaptive selection (lowest declared preference rank among eligible candidates), a fixed CPU profile, and a fixed private GPU profile. All three use exactly the same eligibility gates and output verifier. Fixed choices abstain or defer when unsuitable; they never bypass policy. Include a cheaper shared GPU that is eligible only for public data to test scope filtering. Ranks express an experimental ordering, not measured dollars or performance.

Every capability, capacity observation and response is authored synthetic data. There are zero model calls, network requests, workload mutations or actual queue operations. Responses are stubs bound to the request, document and selected profile. Reference labels and expected decisions remain outside selection inputs. No agent chooses the reference after inspecting its answer.

## Cases to freeze

Use fictional documents requesting an explicitly stated notice period. Cover a normal public and private request; unavailable GPU; full CPU; all pools full; failed and unknown quality; stale qualification; missing or stale availability; private pools unavailable while a shared pool is free; untested concurrency; deadline and input-size limits; a wrong but syntactically valid answer; and an ambiguous source requiring review. Include all cases in the denominator, even when selection abstains or the verifier rejects a stub.

Expected behavior is declared per case before running the arms. Output acceptance requires the matching request/document/profile binding, the expected value or explicit review disposition, and an exact source span for extraction. This is a reference-based offline verifier, not a general legal interpreter.

## Success criteria

- Each arm's returned selections respect task/rubric, environment, sensitivity, qualification time, quality gate, tested load, fresh configuration-bound availability and declared deadline.
- In a capacity-only shortage, return defer; with missing/incompatible qualification, abstain. Neither result claims that work has actually been queued.
- Wrong values, missing/wrong citations, changed document/profile bindings and invalid types never count as accepted extraction.
- Adaptive selection matches the frozen case expectations; any difference fails the experiment's engineering checks.
- Report each arm's accepted extractions, correct review outcomes, rejected answers, deferrals, abstentions and selections by profile. Report differences even if fixed routing is better.
- Treat any observed improvement as behavior on authored development scenarios, not causal model, economic, scale or product-value evidence.

## Next validation gates

Contract tests cover invalid, stale, conflicting and scope-incompatible inputs. Component tests exercise selection and verification. The offline end-to-end experiment checks the frozen cases under identical conditions across arms. Existing operational and memory regression tests must remain green.

Then use independently annotated fresh documents, actual authorized model calls and capability records derived from measured evaluations. Compare against fixed choices and the OCTO demo's stronger routing baseline where available. Repeat under increasing concurrency and mixed interactive/batch load; include tail latency, accepted work within deadline, admission races, interruption and recovery. Synthetic input limits do not establish any of these properties.

Keep all automatic learning and policy promotion disabled for this experiment. Failed answers can motivate candidate lessons, but proving transfer to a new case is a separate experiment.
