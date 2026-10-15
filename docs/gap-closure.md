# Current status and gap-closure plan

Updated October 15, 2026, after Fabric's complete fresh-reference review and pending adoption proposal. This is the maintained consumer status page. The [documentation index](index.md) separates current guides, versioned specifications and historical results. Producer progress is maintained in [Fabric's status](https://github.com/jkershawrh/governed-agent-fabric/blob/main/docs/status.md), rather than duplicated here as an expanding chronology.

## What is implemented

The workload-neutral selector filters exact task/rubric/profile/scope bindings and fresh synthetic availability, then selects, defers or abstains. Document extraction and three-way clause classification have separate request adapters and verifiers. The optional single-host admission ledger reserves an experimental budget across cooperating processes, permits one dispatch-intent claim and retains uncertain work. Scoped Cascade memory checks evidence revisions, expiry and revocation.

There is no real capability-record importer/exporter, model dispatch, provider-confirmed capacity reservation or production execution authority. Qualification records remain synthetic. The implemented clause adapter's original protocol identifies the v1 producer reference boundary; Fabric's newly adopted v2 references are a different scope and are not automatically compatible or imported.

The latest retained [112-test engineering matrix](../evidence/documentation-maintenance-v1/fresh-v3-preparation-validation/matrix.json) has GREEN required engineering and exception-boundary checks. The original selector's [historical TDD violation](selector-history-audit.md) remains a visible RED row under the owner's explicit legacy exception; the exception changes aggregation, not the historical sequence. New behavior still requires prospective TDD. The four product gates and required aggregate remain AMBER.

The [20-scenario synthetic document comparison](document-experiment-results.md) does not show an adaptive advantage: adaptive selection accepted ten extractions; fixed GPU accepted the same ten and one correct review. These are authored responses and timings, with zero model calls.

## Four product gates remain AMBER

1. **Fresh independent quality.** Fabric's [new qualification failed at 34/40 final decisions](https://github.com/jkershawrh/governed-agent-fabric/blob/main/docs/fresh-clause-qualification-results-v2.md), versus 38/40 raw and 34/40 baseline decisions. All 80 decisions completed; two audits reproduced exactly. The checker corrected one error and introduced five. The stage required 40/40, so confirmation remains unused and blocked. This is distinct from the historical v1 confirmation failure, which also scored 34/40. No compatible measured capability is imported; the consumer's product gate stays AMBER rather than inheriting an engineering or diagnostic pass.
2. **Connected scale and recovery.** Connect only through an optional adapter after compatible evidence and dispatch authority are established. Freeze workload mix, sizes, concurrency points and deadlines. Measure quality under load, accepted work, queueing, tail latency, races, fairness, interruptions and terminal receipts. A serial model run or local ledger contention check does not establish provider capacity or distributed recovery.
3. **Measured business value.** The first target is more accepted tasks within deadline at equal capacity. Freeze numerical benefit/risk thresholds, reviewer effort, resource limits, quality boundaries and the strongest feasible fixed or deterministic baseline before confirmation. Count every planned task, error, deferral and review, including orchestration and evaluation overhead. Those measurements and thresholds are not yet complete.
4. **Independent learning transfer.** Freeze scoped candidate lessons and supporting evidence before new cases. Compare memory enabled/disabled and a credible fixed baseline with identical information and constraints. Measure correct outcomes, harmful transfer, abstention and overhead. Recall, replay or a changed prompt is not proof of transfer; promotion remains explicit.

## Immediate sequence

Fabric's [complete combined development v13 passed](https://github.com/jkershawrh/governed-agent-fabric/blob/main/docs/clause-combined-results-v13.md) at 73/73 final decisions, including 57 correct automatic decisions and sixteen correct reviews. Both audits matched and every historically correct outcome was preserved. Under the [fixed fresh-reference v3 protocol](https://github.com/jkershawrh/governed-agent-fabric/blob/main/docs/fresh-reference-protocol-v3.md), [preparation passed](https://github.com/jkershawrh/governed-agent-fabric/blob/main/docs/fresh-reference-preparation-results-v3.md): eighty cases from eighty distinct sources and two matching preparations. The [complete independent review](https://github.com/jkershawrh/governed-agent-fabric/blob/main/docs/fresh-reference-review-results-v3.md) preserves 73 agreements, two disagreements and five unresolved judgments. The complete proposal awaits owner adoption. Fresh qualification/confirmation remain ahead; no candidate inference has run on these cases. Earlier fresh failures and reserved confirmation remain unchanged; no capability is exported or admitted, and all four consumer product gates remain AMBER.

The consumer remains an offline prototype; Fabric has a development-validated candidate for its bounded clause experiment. Zero of the four product gates is GREEN, which measures gate closure rather than percentage of work completed. A complete exposed-development pass does not establish an overall readiness percentage or a production candidate.

Then agree the minimum measured handoff against the existing [draft capability contract](capability-record-draft.md). Preserve exact task/reference/profile identity, unknowns, failed gates, validity and provenance. Add a byte-level fixture and compatibility/refusal checks in both separate repositories before connecting it. No core dependency on Fabric, a model provider or a serving framework is needed.

Connected scale, equal-capacity value and transfer evaluations follow their own preregistered protocols. The previously observed CPU pilot configuration and console measurements do not establish current free slots, physical CPU identity, exclusive capacity or per-request consumption. Saved observations are not current health checks.

## Later RHPDS validation through StarGate

RHPDS is the intended operational validation target **after every required gate in the current scope is GREEN**. This sequence does not authorize new production-data collection or workload actions now. An unresolved historical exception remains visible; any owner-approved change to that requirement must be recorded explicitly rather than presented as recovered evidence.

The later stage asks: **which RHPDS workloads have enough reliable evidence for useful, bounded inference, and what additional proof is needed for production use?** Current prototype qualification is an entry condition, not transferable proof that RHPDS is ready. Open a separate RHPDS-specific matrix before beginning that stage:

1. **Discover usable evidence through read-only access.** Use an optional StarGate adapter to inventory available case records, timestamps, failure observations, actions and verified outcomes. Establish permitted data fields, access scope, retention and processing location. Record absent or conflicting evidence. A terminal error is an observation, not a proven root cause or remediation. Historical captures already used in development remain exposed development data.
2. **Select a bounded workload and freeze its evaluation.** Choose the task only after assessing evidence coverage and reference quality. Candidate tasks include evidence classification, hypothesis assessment, recommending a next diagnostic read, or proposing remediation for review; none is assumed supported. Bind the task/rubric, model/runtime configuration, constraints, reference adjudication, credible existing-process baseline and numerical acceptance thresholds before confirmatory runs. Split by incident or source and time to avoid duplicate cases and leakage from later outcomes.
3. **Run shadow decisions and verify outcomes.** Give the system only evidence available at the decision time, retain every planned case, and compare proposals with independently reviewed outcomes and the declared baseline. Measure accepted tasks within deadline at equal capacity, reviewer effort, unsupported recommendations, abstentions and boundary violations. Missing outcome evidence stays AMBER. Shadow proposals do not execute remediation or change RHPDS state.
4. **Qualify the production path separately.** Validate the intended environment's data controls, live availability, admission, load, recovery, auditability and rollback. Define the permitted action scope and release criteria before any bounded pilot. Moving from shadow proposals to production actions requires a separate authorization decision; neither current GREEN nor an RHPDS quality pass grants execution authority. Continue observation and withdraw qualification when evidence expires or the task, configuration or operating conditions change.

Fabric owns the RHPDS qualification protocol and scoped evidence. Workload-Side Inference owns task selection and result verification against that evidence. StarGate and RHPDS mappings stay in optional adapters; the core contracts and the two separate repositories remain usable for other workloads. This roadmap does not implement the adapter or claim a verified RHPDS remediation.


## Completion and documentation checks

For every active gate, retain the protocol and thresholds written before the run, exact source/profile/dataset hashes, all outcomes, reference provenance, observed conditions and limitations. Preserve RED failures and AMBER unknowns. No all-green or production-readiness claim is justified until the required conditions are met.

Update this page when consumer behavior, evidence or a gate changes. Keep the README's status brief and link to the producer's maintained status rather than copying its test counts and chronology. Before a direct-main commit, verify current commands, local and cross-repository links, code/contract claims and the full engineering matrix. Add new documents to the index. Leave frozen protocols and historical evidence unchanged; their pending/current language applies to the recorded stage. Record later decisions separately.

The [October 15 documentation audit](../evidence/documentation-maintenance-v1/README.md) records checked commands, link scope and preserved historical records.

The [combined-v13 preparation link audit](../evidence/documentation-maintenance-v1/combined-v13-audit.json) checks the updated current status and protocol links.

The [combined-v13 result link audit](../evidence/documentation-maintenance-v1/combined-v13-result-audit.json) checks this subsequent result update and cross-repository links.
