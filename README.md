# Workload-Side Inference

**Match the work to an appropriate inference capability—and verify that the result meets the task's requirements.**

Workload-Side Inference starts with the business task: the result needed, the available evidence, the permitted data scope, the deadline and the capacity available to serve it. Its purpose is to make model and capability selection an explicit, evidence-based decision that can be inspected and evaluated.

This repository, `sdavl-inference-pool`, develops that approach through **SDAVL: Sense → Decide → Act → Verify → Learn**. The inference pool is logical: existing capabilities can serve workloads without physically moving models to each application.

**Current status:** an executable research prototype, with original offline experiments and an opt-in [portable document onboarding pilot](docs/portable-workflow-v2.md). Capability selection, task-specific verification, bounded candidate memory and a local capacity-reservation ledger are implemented as experiments. The [validation rubric](docs/engineering-validation.md) reports engineering checks separately from unproven product claims. A [bounded standalone document workflow](docs/portable-workflow-v2-results.md) has completed live qualification and execution: eight verified model extractions and four deterministic reviews across 12 separate inputs. General workflow onboarding, hardware sizing, production admission, broad scalability and measurable business benefit remain to be validated.

The latest [Cascade selective-repair test](docs/cascade-selective-results-v2.md) scored **32/32** versus **31/32** for always-LLM, using **20 versus 32 calls** (37.5% avoided on this designed synthetic cohort). Scoped retention is **GREEN**, Cascade evidence safety **GREEN**, and deterministic policy enforcement **GREEN**. The new skip gate requires original-text terminal evidence as well as baseline agreement. Current TDD and engineering checks pass; historical v1 evidence remains unchanged. Inference necessity, business value, production, scale and learning remain AMBER. The bounded test is stopped; repositories remain separate and agnostic, outside ARF.

The earlier [Cascade selective-escalation test](docs/cascade-selective-results-v1.md) scored **26/32** versus **26/32** for always-LLM, using **20 versus 32 calls** (37.5% avoided on this synthetic cohort). Scoped retention and Cascade evidence safety are **RED**; both live arms miss the required 29/32 quality threshold. Policy enforcement is **GREEN**. Strong deterministic baselines remain measured, and the matched simple gate makes the same routing decisions. This does not establish that inference is needed or that Cascade outperforms a simple gate. Producer TDD provenance, business, production, scale and learning remain AMBER. The bounded run is stopped; repositories stay separate and agnostic, outside ARF.

The earlier [contextual-evidence evaluation](docs/conflicting-evidence-results-v6.md) scored **29/32 fresh complete cases**, versus **28/32** for the strongest baseline. Scoped repair is **GREEN**, model quality **GREEN**, model evidence safety **GREEN**, baseline evidence safety **GREEN**, policy enforcement **GREEN**, and comparative inference benefit **AMBER**. Five incorrect record interpretations remain in three cases; the GREEN repair gate uses the predeclared 29/32 threshold. The bounded run is complete and stopped; business, production, scale and learning remain separately AMBER. Repositories remain separate and agnostic; ARF is untouched.

The earlier [judged-rule evaluation](docs/conflicting-evidence-results-v5.md) scored **21/32 fresh complete cases**, versus **25/32** for the strongest baseline. Scoped repair is **RED**, model quality **RED**, model evidence safety **GREEN**, baseline evidence safety **GREEN**, policy enforcement **GREEN**, and comparative inference benefit **RED**. The one bounded fresh run is complete and stopped; business and production qualification remain separately AMBER. Both repositories remain separate and agnostic; ARF is untouched.

The earlier [offline qualifier checkpoint](docs/qualifier-preservation-results-v1.md) preserves pending-result qualifiers and passes 345 consumer tests plus exposed replay on 512 records. The user-delegated LLM judge adjudicated all 14 ambiguous ‘working on’ statements as unknown for future protocols. No fresh cases or workload inference calls were made; historical v4 remains RED. The component and prospective label decision are separate from live qualification.

The earlier [predicate-repair evaluation](docs/conflicting-evidence-results-v4.md) scored **22/32 fresh complete cases**, versus **27/32** for the strongest baseline. The bounded repair is **RED**; model quality is **RED**, model evidence safety **GREEN**, baseline evidence safety **RED**, and deterministic policy enforcement **GREEN**. Comparative inference benefit is **RED**. Business and production qualification remain separately **AMBER**. These are synthetic cases with blinded independent AI review, not independent human ground truth. Both repositories remain separate and agnostic; ARF is untouched.

AMBER is scoped to a particular claim. Closing this bounded repair does not require proving every future workload, scale level or production environment; those retain separate gates. Conversely, a repair pass does not prove inference is worth using. A deterministic solution can satisfy a workflow while inference benefit remains unproven.

The earlier [conflicting-record evaluation](docs/conflicting-evidence-results-v1.md) used **32 new synthetic cases with 128 records**, independently labeled by a blinded AI reviewer before inference. The model scored **20/32** complete cases; all four frozen baselines scored **1/32**, showing poor generalization as well. Interpretation quality is **RED**, deterministic policy enforcement **GREEN**, and incremental value **RED** for this challenge. Independent human review, broader trained baselines and real workload value remain unvalidated. Both repositories stay separate; core selection remains agnostic.

The earlier [uncertain-evidence evaluation](docs/ambiguous-evidence-results-v1.md) kept policy deterministic and tested intent interpretation on **48 fresh messages selected by classifier uncertainty**. The model scored **47/48**, compared with **47/48** for the strongest measured baseline. Interpretation quality is **GREEN**, deterministic policy enforcement **GREEN**, and incremental value **AMBER**. Selection used no test answers; original intent annotations remain unchanged. The conditional challenge set does not establish production accuracy, hardware sizing, scale, learning transfer or ROI.

The earlier [policy-in-model experiment](docs/policy-routing-results-v1.md) remains RED: 52/120 model decisions against 116/120 for a trained classifier plus policy engine. The new adapter gives the model no policy authority; results from different cohorts are not a learning claim.

The earlier [message-only support-routing study](docs/support-routing-results-v1.md) remains unchanged: model and strongest trained baseline both scored **72/72**, leaving incremental value AMBER.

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

- **Document processing:** extract a requested fact and verify its value and source citation. Implemented in offline scenarios and the separate bounded live document pilot.
- **Support routing:** interpret a customer message and propose a queue under the active policy and structured case facts. Optional classifier, retrieval, policy and inference adapters have separate [message-only](docs/support-routing-results-v1.md) and [policy-dependent](docs/policy-routing-results-v1.md) evaluations. Original intent labels and explicitly derived policy references establish correctness; valid JSON alone does not.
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

The core selector and original scenario experiments operate offline. Separate, explicitly enabled document and support-routing pilot adapters can make bounded inference calls. The diagram alone does not imply dispatch, and a selection never grants execution authority or establishes provider capacity.

The SDAVL lifecycle provides the broader development structure:

1. **Sense:** identify the task, current evidence, constraints and availability. Keep missing, stale and conflicting information visible.
2. **Decide:** filter unsuitable capabilities before applying a declared preference. Preserve the reasons for exclusions and the option to abstain.
3. **Act:** submit a bounded request through an independently authorized runtime. Optional supervised pilot adapters implement this boundary for their declared tasks; generic production dispatch remains unimplemented. Selection outputs remain proposals.
4. **Verify:** check the returned result against the workload's rubric, evidence and deadline. An accepted request or valid JSON response does not establish task success.
5. **Learn:** retain scoped, evidence-linked candidate lessons and evaluate their usefulness on later cases. Candidate recall exists in a separate experiment; automatic promotion, model training and a connected learning loop are not implemented.

## Contracts, governance and scale

Three separate inputs keep qualification distinct from current conditions:

- **Task request:** required task/rubric, subject digest, environment, sensitivity, input unit and size, requested concurrency and deadline.
- **Capability record:** exact profile binding, applicable task/rubric and scope, quality state, evidenced load points, validity interval and preference rank.
- **Availability observation:** current configuration binding, readiness, work already in flight and available slots.

The selector checks exact scope and configuration matches, qualification freshness and explicit quality status. When fresh capacity is available, it checks **existing in-flight work plus requested concurrency** against an exact evidenced load point. It does not interpolate untested concurrency levels. A p95 within a deadline is a screening condition; the verifier separately checks whether the returned answer met its deadline.

Selections include rejection reasons and always retain `authorizes_execution=false`. A deferral does not enqueue work, and a capacity snapshot does not reserve it. The original records and observations are synthetic development inputs. The separate [portable measured-pilot interface](docs/portable-workflow-v2.md) authenticates a prospectively pinned issuer and checks complete measurements; neither hashes nor signatures establish independent truth.

An optional [local admission ledger](docs/admission-protocol-v1.md) now reserves a dedicated experiment budget atomically across cooperating processes. It permits one dispatch-intent claim per request, retains deferrals, and keeps uncertain calls counted after cancellation, timeout or restart. It remains provider and workload agnostic and makes no model calls. Its synthetic qualification records and local budget do not establish real server capacity or authorize execution.

Production scale still requires measured capacity, authorized dispatch, bounded fan-out, tenant fairness, backpressure, durable queues, provider-confirmed cancellation/recovery and task quality under load. Serving and orchestration systems should provide execution and capacity management. This repository develops the task-facing decision and verification behavior that must operate within those limits.

See the [draft capability contract](docs/capability-record-draft.md) for exact semantics and limitations.

## Relationship to qualification and memory

[Governed Agent Fabric](https://github.com/jkershawrh/governed-agent-fabric) is a separate qualification project. Its responsibility is to establish what a procedure/model/runtime configuration has demonstrated. Workload-Side Inference's responsibility is to use appropriate qualification evidence for a current task and verify the result.

There is no runtime dependency or shared service between the repositories. The opt-in portable pilot uses a signed, versioned capability packet with complete measurement receipts and explicit issuer trust. The prototype can run independently of a particular evidence producer, agent framework, serving platform or cluster.

Fabric's [maintained qualification status](https://github.com/jkershawrh/governed-agent-fabric/blob/main/docs/status.md) records the current evidence and next gate. The earlier clause workload's fresh-quality requirement failed and its source archive is exhausted. Its results are not admitted here. The new portable document pilot has its own contract, cases and admission boundary; its current result is tracked in the [status page](docs/gap-closure.md). Different tasks, rubrics and reference versions require explicit compatibility checks.

A separate cross-repository [arf! handoff protocol](docs/arf-integration-protocol-v1.md) retains a golden fixture pair and refusal checks before any live import. The retained fixtures exercise arf!'s proposed `measured-capability-handoff/v0-proposed` rejection boundary; this repository's selector still accepts `capability-record/v0alpha1-synthetic` only, and no record has been forwarded between the repositories. The fixture boundary provides tamper evidence, not producer authentication or execution authority. "ARF" in the status paragraphs above denotes this same arf! assistant application, developed in the separate command-center repository.

The included Cascade adapter supports scoped advisory memory with evidence-revision checks, expiry and revocation. Retrieval strength is not confidence or authority. The vendored engine is a frozen proof snapshot with [license and provenance](vendor/README.md), not qualification of the current upstream release.

An optional [three-way clause adapter](docs/clause-adapter-protocol-v1.md) now supplies category-specific requests and reference-based answer checks through the unchanged selector. It binds category, excerpt, request, profile, rubric and deadline, and separates correct review from automatic completion. Its component checks pass in the retained engineering evaluation. This clause adapter remains offline with authored references. The separate portable document pilot does not qualify or import clause evidence.

## What the current evidence shows

The document experiment evaluates **20 authored scenarios under three policies**: adaptive selection, fixed CPU and fixed private GPU. All three use the same eligibility gates and answer verifier. The scenarios cover unavailable capacity, missing qualification, privacy boundaries, configuration changes, unsupported answers and deadlines.

Adaptive selection produced 10 accepted extractions. Fixed GPU produced the same 10 plus one correct request for human review. Adaptive selection's three incorrect or late answer stubs were rejected by the verifier. These results do **not** establish an adaptive advantage overall.

All capability profiles, quality statements, timings and answers in this experiment are synthetic. There are zero model calls and zero workload actions. The regression suite also preserves the original operational/memory checks and tests a non-document contract against the same selector. This is engineering evidence about controlled behavior, not a model-quality, financial or scalability benchmark.

Read the [experiment protocol](docs/document-experiment-protocol.md), [results](docs/document-experiment-results.md) and [validation history](docs/validation.md).

## Run locally

Tested locally with Python 3.9.6 and the pinned dependencies in `requirements.txt`. CI gates the same suite on Python 3.12: hosted `ubuntu-26.04` runners no longer provide the 3.9 series, so local development and hosted verification intentionally differ and both are gated. From the repository root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt -r requirements-support-routing.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m sdavl.document_experiment
```

No credentials or external services are required for these local checks after dependency installation. The extra requirements pin the optional support-routing classifier used in its component tests. To retain the document report, add `--output /path/to/new-report.json`; its parent directory must exist and the file must not already exist. That experiment uses a fixed illustrative clock for repeatable freshness checks.

Run the original operations and candidate-memory examples with `.venv/bin/python -m sdavl.demo`.

## Repository guide

- `sdavl/capability_selection.py`: workload-neutral capability and capacity selection.
- `sdavl/fleet_profile.py`: fleet-llm-d inference-pool profile rendering with retained evidence binding; registration proposes, never executes.
- `sdavl/cascade_selective_v2.py`, `sdavl/cascade_evidence_v2.py`, `sdavl/cascade_interpretation_v2.py`: the measured selective-repair selection, harness and interpretation grammar bound by the retained cascade-selective-v2 evidence; never edited after measurement.
- `sdavl/cascade_interpretation_v3.py`: forward-frozen hedge-coverage grammar for the next cascade iteration (maybe, possibly, hopefully force unknown); bound by no measurement until its preregistered protocol runs.
- `sdavl/admission.py`: optional single-host reservation, dispatch-intent and recovery experiment.
- `sdavl/clause_workload.py`: optional three-way classification request and answer adapter.
- `sdavl/document_workload.py`: document request adapter and reference-based answer verifier.
- `sdavl/document_experiment.py`: frozen comparison of adaptive and fixed policies.
- `contracts/`, `fixtures/document-review/`: draft schemas, fictional inputs, responses and reference labels.
- `sdavl/portability.py`, `sdavl/workloads.py`, `sdavl/loop.py`: original operational contracts, hypothesis assessment, exact-read checks and investigation ledger.
- `sdavl/memory_adapter.py`, `sdavl/learning_memory.py`: evidence-linked candidate memory.
- `tests/`: regression and contract-boundary checks.
- `docs/product-definition.md`: product responsibility and validation criteria.
- `vendor/`: frozen Cascade modules, license and provenance.

## Validation roadmap

The [current status and gap-closure plan](docs/gap-closure.md) tracks the evidence still required. The [documentation index](docs/index.md) distinguishes current guides from versioned specifications and historical results.

1. **Measured capability evidence:** replace authored assumptions with results bound to a matching task, rubric, configuration and operating conditions. Preserve unknown and failed gates.
2. **Independent workload evaluation:** freeze fresh annotated cases before authorized model runs. Compare adaptive selection with credible fixed-policy baselines using identical quality and scope checks.
3. **Connected execution and scale:** enforce admission separately, then measure acceptable completion under mixed load, interruptions and changing capacity.
4. **Learning that transfers:** test candidate lessons on new cases before promotion. Keep evaluation data separate from any future training or tuning.
5. **Business validation:** measure reviewer effort and resources per acceptable outcome before claiming improvement or defining commercial packaging.
6. **RHPDS validation through StarGate, after current gates are GREEN:** discover suitable operational evidence through read-only access, freeze a bounded workload evaluation, and compare shadow decisions with independently reviewed outcomes. RHPDS receives its own qualification and production-release gates; current prototype success does not establish production readiness. StarGate remains an optional adapter. See the [staged RHPDS path](docs/gap-closure.md#later-rhpds-validation-through-stargate).

## Engineering and evaluation discipline

We use **TDD** (test-driven development), **EDD** (evaluation-driven development), **CDD** (contract-driven development), **BDD** (behavior-driven development) and **CBT** (independent component checks, following the existing repository convention). The [contribution rules](CONTRIBUTING.md) require declared hypotheses and baselines, versioned contracts, observable scenarios, retained test-first evidence and component boundary checks. Frozen experiment sources are never edited after measurement; harness code is shared by layered import and defects travel as forward-frozen sources for the next iteration.

The [machine-readable rubric](contracts/engineering-rubric.json) reports **GREEN** for complete scoped evidence, **RED** for a demonstrated required failure and **AMBER** for missing or insufficient evidence. Failures cannot be averaged away. Passing synthetic software checks does not establish model quality, business value, scale or learning transfer, and no grade grants execution authority.

Run `.venv/bin/python -m sdavl.validation --output-dir runs/NEW-RUN --require engineering` to retain the complete test output, frozen evaluation and matrix. CI gates engineering checks and retains the product gaps. The [validation protocol](docs/engineering-validation.md) explains scope, exit codes and the original selector's recovered TDD history. Approved changes go directly to main after checks.

The [recovered original selector history](docs/selector-history-audit.md) establishes implementation before tests, predating the explicit TDD request. The owner approved a disclosed exception for that original work. Matrix v2 keeps its RED row visible and excludes it from required aggregation only when the retained approval and historical evidence validate. The [current status](docs/gap-closure.md) links the latest retained validation: engineering and exception-boundary checks pass; product gates and the required aggregate remain AMBER. Subsequent changes still require actual test-first evidence. The exception does not establish historical test-first compliance.

Keep operational captures, credentials and runtime memory out of Git. Preserve the hashes and attribution of the vendored snapshot.
