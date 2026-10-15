# Workload-Side Inference

**Match the work to an appropriate inference capability—and verify that the result meets the task's requirements.**

Workload-Side Inference starts with the business task: the result needed, the available evidence, the permitted data scope, the deadline and the capacity available to serve it. Its purpose is to make model and capability selection an explicit, evidence-based decision that can be inspected and evaluated.

This repository, `sdavl-inference-pool`, develops that approach through **SDAVL: Sense → Decide → Act → Verify → Learn**. The inference pool is logical: existing capabilities can serve workloads without physically moving models to each application.

**Current status:** an executable offline prototype. Capability selection, task-specific verification, bounded candidate memory and a local capacity-reservation ledger are implemented as experiments. The [validation rubric](docs/engineering-validation.md) reports engineering checks separately from unproven product claims. Live dispatch, production admission, broad scalability and measurable business benefit remain to be validated.

## The business problem

An application can have several models or tools available and still lack a defensible way to choose among them. A configuration that works for one task may fail on a longer input, an unfamiliar document, a stricter deadline or a different data boundary. A previously suitable endpoint may also be unavailable or overloaded.

The cost of a poor choice includes incorrect answers, unnecessary review, missed deadlines, wasted capacity and work sent outside its permitted scope. Successful generation alone does not establish successful completion of the business task.

Workload-Side Inference aims to answer four questions for each task:

1. What result is required, and what evidence would establish that it is acceptable?
2. Which capabilities have supporting evidence for this task and its constraints?
3. Which eligible capability fits the current conditions—or should the task wait or require review?
4. Did the returned result meet the requirements, and what can responsibly inform a later decision?

## Who it serves and what value to measure

- **Application and workflow owners:** make capability selection reusable across steps, with explicit reasons for selection, escalation and refusal.
- **Business process owners:** evaluate completed, acceptable work and human review effort rather than generation volume alone.
- **Platform teams:** expose measured capabilities and capacity limits without embedding infrastructure-specific choices throughout applications.
- **Risk and governance teams:** inspect the evidence, scope and checks behind a proposed selection and its result.

The value hypothesis is more acceptable work completed within its constraints, with better use of available resources and fewer unsupported outcomes. Evaluate it through accepted tasks within deadline, reviewer effort, resource use per accepted task, boundary violations and recovery behavior. Savings, quality improvement and adaptive-routing superiority are hypotheses, not established results.

## Workload-agnostic core, workload-specific verification

The shared selector accepts task and rubric identifiers, capability records, input limits, sensitivity, environment, deadlines and availability. It contains no document parsing, incident diagnosis, CPU/GPU routing rule or model-server integration. Hardware and profile names are data supplied by the caller.

Each workload supplies an adapter and a definition of success:

- **Document processing:** extract a requested fact and verify its value and source citation. Implemented as an offline experiment with fictional documents and response stubs.
- **Operations and provisioning:** distinguish insufficient evidence from an observed failure, evaluate diagnostic hypotheses and choose a permitted next read. Implemented in the original VM, build and workflow experiments.
- **Structured data processing:** select against a schema/rubric and input-size contract. A record-normalization contract test exercises the unchanged selector; a complete processing adapter is still future work.
- **Software development:** select an implementation or review capability, then validate through tests and task acceptance criteria. Proposed application.
- **Analysis and planning:** compare explanations or options against evidence, uncertainty and stated objectives. Proposed application.

Agnostic means the selection mechanism is reusable. It does not mean arbitrary tasks already work. New workloads still need their own input mapping, qualification evidence, reference data and verifier. Hypothesis falsification is appropriate for diagnosis; extraction uses source checks, and software can use executable tests.

## Technical approach

```mermaid
flowchart LR
    T[Task requirements] --> S[Capability selection]
    E[Scoped qualification evidence] --> S
    C[Current capacity] --> S
    S --> D[Select, defer or abstain]
    D -->|Selected profile binding| V[Task-specific verifier]
    D -->|Defer or abstain| H[Refresh evidence or capacity]
    R[Returned answer or offline stub] --> V
    V --> O[Accepted result, review or rejection]
```

The current selector and verifier operate offline. The diagram does not imply that a selected profile has been invoked. A future runtime adapter must independently enforce authorization and admission before execution.

The SDAVL lifecycle provides the broader development structure:

1. **Sense:** identify the task, current evidence, constraints and availability. Keep missing, stale and conflicting information visible.
2. **Decide:** filter unsuitable capabilities before applying a declared preference. Preserve the reasons for exclusions and the option to abstain.
3. **Act:** submit a bounded request through an independently authorized runtime. This connection is planned; current selection outputs are proposals only.
4. **Verify:** check the returned result against the workload's rubric, evidence and deadline. An accepted request or valid JSON response does not establish task success.
5. **Learn:** retain scoped, evidence-linked candidate lessons and evaluate their usefulness on later cases. Candidate recall exists in a separate experiment; automatic promotion, model training and a connected learning loop are not implemented.

## Contracts, governance and scale

Three separate inputs keep qualification distinct from current conditions:

- **Task request:** required task/rubric, subject digest, environment, sensitivity, input unit and size, requested concurrency and deadline.
- **Capability record:** exact profile binding, applicable task/rubric and scope, quality state, evidenced load points, validity interval and preference rank.
- **Availability observation:** current configuration binding, readiness, work already in flight and available slots.

The selector checks exact scope and configuration matches, qualification freshness and explicit quality status. When fresh capacity is available, it checks **existing in-flight work plus requested concurrency** against an exact evidenced load point. It does not interpolate untested concurrency levels. A p95 within a deadline is a screening condition; the verifier separately checks whether the returned answer met its deadline.

Selections include rejection reasons and always retain `authorizes_execution=false`. A deferral does not enqueue work, and a capacity snapshot does not reserve it. The current records and observations are synthetic, trusted development inputs; their digests do not authenticate producers or establish truth.

An optional [local admission ledger](docs/admission-protocol-v1.md) now reserves a dedicated experiment budget atomically across cooperating processes. It permits one dispatch-intent claim per request, retains deferrals, and keeps uncertain calls counted after cancellation, timeout or restart. It remains provider and workload agnostic and makes no model calls. Its synthetic qualification records and local budget do not establish real server capacity or authorize execution.

Production scale still requires measured capacity, authorized dispatch, bounded fan-out, tenant fairness, backpressure, durable queues, provider-confirmed cancellation/recovery and task quality under load. Serving and orchestration systems should provide execution and capacity management. This repository develops the task-facing decision and verification behavior that must operate within those limits.

See the [draft capability contract](docs/capability-record-draft.md) for exact semantics and limitations.

## Relationship to qualification and memory

[Governed Agent Fabric](https://github.com/jkershawrh/governed-agent-fabric) is a separate qualification project. Its responsibility is to establish what a procedure/model/runtime configuration has demonstrated. Workload-Side Inference's responsibility is to use appropriate qualification evidence for a current task and verify the result.

There is no runtime dependency, service connection or implemented record exporter between the repositories. The proposed handoff is a versioned capability record. The prototype can run independently of a particular evidence producer, agent framework, serving platform or cluster.

The [Fabric reference review](https://github.com/jkershawrh/governed-agent-fabric/blob/main/docs/blinded-reference-review-results-v1.md) covers 120 public excerpts. The owner approved a separate three-way task version: relevant, irrelevant or needs review, preserving original labels and scores. Its [first qualification run](https://github.com/jkershawrh/governed-agent-fabric/blob/main/docs/three-way-qualification-results-v1.md) remains **39/40 correct decisions** for Qwen, versus **35/40** for the fixed baseline. The [source-context procedure](https://github.com/jkershawrh/governed-agent-fabric/blob/main/docs/clause-evidence-results-v4.md) passed a live **9/9 diagnostic prerequisite**, then failed the larger development phase at **30/40 combined decisions**, versus **39/40 raw model decisions** and **35/40 baseline decisions**. The checker corrected one error but caused ten unnecessary reviews. Its 29 automatic completions and one correct review are reported separately; all 80 decisions are retained. Earlier results and thresholds are unchanged. Qualification40 is exposed development data; confirmation40 was candidate-unused at its separate freeze and is now consumed by the completed confirmation run, which failed at 34/40 final decisions. These classification results do not qualify the separate notice-day extraction task or create an admitted capability here. The failed Fabric stage is RED; the consumer's independent quality, scale, business-value and learning-transfer claims remain unproved and AMBER.

The included Cascade adapter supports scoped advisory memory with evidence-revision checks, expiry and revocation. Retrieval strength is not confidence or authority. The vendored engine is a frozen proof snapshot with [license and provenance](vendor/README.md), not qualification of the current upstream release.

Fabric's subsequent [source-alignment revision](https://github.com/jkershawrh/governed-agent-fabric/blob/main/docs/clause-evidence-results-v5.md) passed both its live 9/9 diagnostic and 40/40 development phases. The latter produced 39 automatic completions and one correct review; all forty raw model evidence responses matched v4, whose ten unnecessary reviews were eliminated by the revised checker. Both audits reproduced byte for byte. The unchanged candidate subsequently [failed confirmation](https://github.com/jkershawrh/governed-agent-fabric/blob/main/docs/clause-confirmation-results-v1.md) at **34/40 final decisions**, versus **39/40 raw** and **36/40 baseline**. There were 33 automatic completions, one correct review and six unnecessary reviews. All 80 planned decisions completed, and two audits reproduced the result byte for byte. Development success does not promote consumer quality, and earlier RED results remain visible.

Fabric's later [standalone checker repair](https://github.com/jkershawrh/governed-agent-fabric/blob/main/docs/clause-evidence-results-v6.md) passes 89/89 exposed response replays across 88 identities, with zero new model calls and retained behavioral RED/GREEN evidence. Its optional live adapter and nine-case diagnostic gate are now implemented, and the [frozen live probe passed 9/9](https://github.com/jkershawrh/governed-agent-fabric/blob/main/docs/clause-live-probe-results-v6.md). It produced three automatic completions and six correct reviews; all eighteen model/baseline decisions completed and two audits reproduced exactly. New-cohort inference has not begun; the earlier 34/40 confirmation remains RED.

Fabric's [new reference boundary](https://github.com/jkershawrh/governed-agent-fabric/blob/main/docs/clause-reference-v2.md) now distinguishes a reproducible 80-case proposal from adopted evaluation references. It refuses unadopted or altered records. The owner decision remains pending; no new-case quality result or capability is imported here.

Fabric's [fresh-stage runner](https://github.com/jkershawrh/governed-agent-fabric/blob/main/docs/fresh-clause-runner-v2.md) now enforces committed evaluation freezes and one-attempt qualification/confirmation gates. This is producer-side experiment control; both fresh cohorts remain unused, and no quality result or capability is imported here.

An optional [three-way clause adapter](docs/clause-adapter-protocol-v1.md) now supplies category-specific requests and reference-based answer checks through the unchanged selector. It binds category, excerpt, request, profile, rubric and deadline, and separates correct review from automatic completion. Ten component tests and the full 112-test engineering matrix pass. This is an offline adapter with authored references; the versioned producer handoff, live dispatch and compatible quality/load evidence remain unimplemented.

## What the current evidence shows

The document experiment evaluates **20 authored scenarios under three policies**: adaptive selection, fixed CPU and fixed private GPU. All three use the same eligibility gates and answer verifier. The scenarios cover unavailable capacity, missing qualification, privacy boundaries, configuration changes, unsupported answers and deadlines.

Adaptive selection produced 10 accepted extractions. Fixed GPU produced the same 10 plus one correct request for human review. Adaptive selection's three incorrect or late answer stubs were rejected by the verifier. These results do **not** establish an adaptive advantage overall.

All capability profiles, quality statements, timings and answers in this experiment are synthetic. There are zero model calls and zero workload actions. The regression suite also preserves the original operational/memory checks and tests a non-document contract against the same selector. This is engineering evidence about controlled behavior, not a model-quality, financial or scalability benchmark.

Read the [experiment protocol](docs/document-experiment-protocol.md), [results](docs/document-experiment-results.md) and [validation history](docs/validation.md).

## Run locally

Tested with Python 3.9.6 and the pinned dependencies in `requirements.txt`. From the repository root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m sdavl.document_experiment
```

No credentials or external services are required after dependency installation. To retain the full report, add `--output /path/to/new-report.json`; its parent directory must exist and the file must not already exist. The experiment uses a fixed illustrative clock for repeatable freshness checks.

Run the original operations and candidate-memory examples with `.venv/bin/python -m sdavl.demo`.

## Repository guide

- `sdavl/capability_selection.py`: workload-neutral capability and capacity selection.
- `sdavl/admission.py`: optional single-host reservation, dispatch-intent and recovery experiment.
- `sdavl/document_workload.py`: document request adapter and reference-based answer verifier.
- `sdavl/document_experiment.py`: frozen comparison of adaptive and fixed policies.
- `contracts/`, `fixtures/document-review/`: draft schemas, fictional inputs, responses and reference labels.
- `sdavl/portability.py`, `sdavl/workloads.py`, `sdavl/loop.py`: original operational contracts, hypothesis assessment, exact-read checks and investigation ledger.
- `sdavl/memory_adapter.py`, `sdavl/learning_memory.py`: evidence-linked candidate memory.
- `tests/`: regression and contract-boundary checks.
- `docs/product-definition.md`: product responsibility and validation criteria.
- `vendor/`: frozen Cascade modules, license and provenance.

## Validation roadmap

The [gap-closure record](docs/gap-closure.md) tracks the evidence still required and the first real-model findings without changing the rubric.

1. **Measured capability evidence:** replace authored assumptions with results bound to a matching task, rubric, configuration and operating conditions. Preserve unknown and failed gates.
2. **Independent workload evaluation:** freeze fresh annotated cases before authorized model runs. Compare adaptive selection with credible fixed-policy baselines using identical quality and scope checks.
3. **Connected execution and scale:** enforce admission separately, then measure acceptable completion under mixed load, interruptions and changing capacity.
4. **Learning that transfers:** test candidate lessons on new cases before promotion. Keep evaluation data separate from any future training or tuning.
5. **Business validation:** measure reviewer effort and resources per acceptable outcome before claiming improvement or defining commercial packaging.
6. **RHPDS validation through StarGate, after current gates are GREEN:** discover suitable operational evidence through read-only access, freeze a bounded workload evaluation, and compare shadow decisions with independently reviewed outcomes. RHPDS receives its own qualification and production-release gates; current prototype success does not establish production readiness. StarGate remains an optional adapter. See the [staged RHPDS path](docs/gap-closure.md#later-rhpds-validation-through-stargate).

## Engineering and evaluation discipline

We use **TDD** (test-driven development), **EDD** (evaluation-driven development), **CDD** (contract-driven development), **BDD** (behavior-driven development) and **CBT** (independent component checks, following the existing repository convention). The [contribution rules](CONTRIBUTING.md) require declared hypotheses and baselines, versioned contracts, observable scenarios, retained test-first evidence and component boundary checks.

The [machine-readable rubric](contracts/engineering-rubric.json) reports **GREEN** for complete scoped evidence, **RED** for a demonstrated required failure and **AMBER** for missing or insufficient evidence. Failures cannot be averaged away. Passing synthetic software checks does not establish model quality, business value, scale or learning transfer, and no grade grants execution authority.

Run `.venv/bin/python -m sdavl.validation --output-dir runs/NEW-RUN --require engineering` to retain the complete test output, frozen evaluation and matrix. CI gates engineering checks and retains the product gaps. The [validation protocol](docs/engineering-validation.md) explains scope, exit codes and the original selector's recovered TDD history. Approved changes go directly to main after checks.

The [recovered original selector history](docs/selector-history-audit.md) establishes implementation before tests, predating the explicit TDD request. The owner approved a disclosed exception for that original work. Matrix v2 keeps its RED row visible and excludes it from required aggregation only when the retained approval and historical evidence validate. The current [112-test validation](evidence/clause-adapter-v1/green/matrix.json) has GREEN engineering and exception-boundary checks; product gates and the required aggregate remain AMBER. Subsequent changes still require actual test-first evidence. The exception does not establish historical test-first compliance.

Keep operational captures, credentials and runtime memory out of Git. Preserve the hashes and attribution of the vendored snapshot.
