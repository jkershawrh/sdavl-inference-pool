# Validation and provenance

This page preserves the initial validation and provenance history. See [current status](gap-closure.md) for the latest evidence and remaining gates. The [engineering validation rubric](engineering-validation.md) separates local correctness, process provenance and product claims. The historical [matrix implementation run](../evidence/validation-v1/README.md) recorded 69 passing tests; it is not today's test count.

The subsequent workload-side development experiment and its then-57-test regression suite are documented in [document experiment results](document-experiment-results.md). The initial operational pilot below remains historical evidence with its original scope.

## Initial repository verification

On 2026-10-14, the offline suite passed 30 tests using Python 3.9.6, Pydantic 2.13.4 and PyYAML 6.0.3. The suite contains 17 tests adapted from the AAP/candidate-memory pilot and 13 workload-contract tests. The demo makes zero model calls and executes zero workload actions.

The tests exercise exact read authorization, current-evidence sufficiency, positive counterevidence requirements, ledger alteration detection, candidate-memory persistence and integrity, expiry, scope and revocation. Contract tests cover missing, stale, future, conflicting and uncited facts; permission and availability gates; workload-specific success predicates; and approval boundaries.

These tests establish the behavior of the prototype on controlled inputs. They do not establish diagnostic accuracy, model quality, recovery success, deployment readiness or financial benefit.

## Case provenance

**VM:** The local investigation inspected an AAP failure whose outer message was a generic item failure. Nested evidence showed a successful API response and a VM that was not ready at the recorded terminal observation. This supported the observed readiness-wait mechanism and contradicted a complete API-query failure at that observation. Root cause, the correctness of the executed wait condition and successful remediation remained unestablished. The committed fixture retains only that mechanism with illustrative identities and time.

**Batch build:** A newly inspected historical build status reported `Failed` with `FetchSourceFailed`. This supports the controller-reported stage, not its underlying cause. No source-fetch logs or causal remediation were validated. The committed fixture uses illustrative identity and time. Other later successful builds are not treated as evidence that this failure was fixed.

**Workflow:** The waiting-for-approval example is synthetic. The inspected StarGate inventory supplied no queue-history samples for this exercise. It is a contract demonstration, not a fresh operational workflow validation.

The earlier VM investigation recorded hypotheses before fetching job details. The committed portability fixtures were constructed with knowledge of the observed outcomes. They must not be described as blind or held-out evaluation cases. Operational captures, production identifiers, source excerpts and the prior populated memory archive are not included.

## Memory and integrity boundaries

The demo creates a small illustrative memory from scratch. A candidate lesson requests better evidence acquisition; it is not a verified fix. Recall checks lesson scope, seven-day expiry, revocation and retained evidence revisions. Ranking strength is not a probability of correctness. Retrieval alone does not reinforce memory or expand authority.

The included Cascade engine is a frozen local proof snapshot, not qualification of the current public release. Its module hashes and source base revision are recorded in `vendor/provenance.json`.

Hashes detect alterations relative to stored hashes. They do not authenticate a source, prevent an attacker from rewriting an entire file or make the local ledger a signed audit service. The ledger assumes a single writer. Production collection, trusted identity binding, durable access control, independent review and tamper-resistant audit storage remain future work.

## Contract interpretation

`required_evidence` lists the diagnostic fields needed before selecting a more specific investigation. `success` is a separate set of positive outcome predicates. For example, a completed build with a verified artifact can satisfy the outcome predicates without having a failure stage. This still does not prove that a remediation caused that outcome. Conflicting current facts prevent a success claim.

The registry is trusted configuration containing declared capabilities, environment eligibility, permissions and a fixed cost rank. The selected profile has not run. Before integrating execution, collectors must authenticate evidence and bind it to the exact requested target; capabilities need measured qualification; and actions need independent enforcement and outcome verification.

## Original proposed follow-up

Freeze a small held-out set before tuning: a new VM case, a new build/data case and a real workflow or queue case. Pre-register hypotheses and falsifiers, collect evidence with explicit identity and time boundaries, and have an independent reviewer score the next step. Include unavailable evidence, access denial, changing resource state and contradictory observations. Compare memory-assisted and memory-free decisions without allowing future evidence into either run. Promote a lesson only after repeated, scoped validation; record contrary cases and expiry rules.
