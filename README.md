# SDAVL inference pool

An evidence-driven prototype for matching a workload's requirements to an appropriate inference capability and checking the result. The product direction is **Workload-Side Inference**: document processing, software, analysis and operations can supply their own task contracts and verifiers. Operations provided the initial experiments; it does not define the product boundary.

**SDAVL = Sense → Decide → Act → Verify → Learn.** The inference pool is logical: select a suitable capability near the workload's evidence and tools. Moving model weights or changing infrastructure placement is outside this prototype.

## Current implementation

- A workload-neutral capability selector consumes task requirements, synthetic qualification records and current capacity observations. It compares adaptive selection with equally constrained fixed CPU/GPU choices in an offline document experiment.
- A separate document adapter checks values, exact citations, request/profile bindings and deadlines against frozen reference labels. A non-document record-normalization contract test exercises the same unchanged selector; it is not a complete second workload implementation.
- A shared decision core evaluates current evidence, explicit hypothesis support and falsifiers, permissions, environment scope and declared capability availability.
- Three adapters translate VM, batch-build and approval-workflow data into a common evidence packet. The core stays unchanged across these adapters.
- An AAP-specific pilot checks exact read requests and records a hash-linked investigation history.
- A Cascade memory adapter retains evidence-linked candidate lessons with scope, expiry and revocation checks. Recall does not increase a lesson's strength or grant execution authority.

This is a read-only engineering prototype. The offline demonstration selects operations and capability profiles; it does not execute them, call models, modify workloads or establish a successful remediation. Profiles are illustrative declarations, not measured model qualifications. The earlier live investigation used separately authorized reads; its operational captures are excluded from this repository.

Start with the [product definition](docs/product-definition.md), [document experiment and results](docs/document-experiment-results.md), and [draft capability contract](docs/capability-record-draft.md). [Governed Agent Fabric](https://github.com/jkershawrh/governed-agent-fabric) remains a separate qualification project. There is no runtime import, service connection or implemented producer adapter between the repositories.

## Run locally

Tested with Python 3.9.6 and the versions in `requirements.txt`. From the repository root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m sdavl.document_experiment
.venv/bin/python -m sdavl.demo
```

No credentials or external services are required after dependency installation. The document experiment prints summaries for all three policies over twenty fictional scenarios. Add `--output /path/to/new-report.json` to retain the full report; the destination must not exist. The older operations demo prints the next read selected from a summary, the more specific read selected after details arrive, and an advisory memory recall. Both use a fixed illustrative clock for repeatable freshness tests.

Expected detailed-case selections:

- VM not ready: inspect guest conditions.
- Build reports source-fetch failure: inspect source retrieval diagnostics.
- Workflow awaits required approval: inspect the approval owner and deadline.

All three remain read-only and report `remediation_verified: false`.

## Evidence and limits

The suite has **57 passing tests**, including the original 30 operational/memory tests. VM and batch fixtures are deidentified derivatives of observed mechanisms. The workflow and document/capability scenarios are synthetic. These are development cases, not an independent accuracy benchmark or proof of generalized learning. See [validation and provenance](docs/validation.md).

Workload independence applies to the decision contract. Each workload still needs its own schema adapter, identity rules, evidence collector, permitted operations and success criteria. The first portability demonstration covers those contracts, not complete production integrations. See the [business use case](docs/business-use-case.md).

## Repository map

- `sdavl/capability_selection.py`: workload-neutral synthetic qualification and capacity consumer.
- `sdavl/document_workload.py`, `sdavl/document_experiment.py`: document adapter, verifier and frozen comparison.
- `contracts/`, `fixtures/document-review/`: draft schemas, fictional inputs, answer stubs and reference labels.
- `sdavl/portability.py`: shared evidence and capability selection.
- `sdavl/workloads.py`: workload contracts, adapters and demo capability registry.
- `sdavl/loop.py`: AAP evidence gate, exact read authorization and investigation ledger.
- `sdavl/memory_adapter.py`, `sdavl/learning_memory.py`: Cascade integration and candidate lessons.
- `fixtures/`, `tests/`: sanitized examples and contract tests.
- `vendor/`: frozen Cascade proof-engine snapshot with license and provenance.

## Next development steps

1. Review the two product boundaries and this consumer contract before implementing an exporter in Fabric.
2. Replace authored qualification assumptions with measured results for a precisely matching task and rubric; preserve unknowns and provenance.
3. Freeze independently annotated documents before actual authorized model runs. Compare with fixed routing and existing demo routing where available.
4. Test quality, deadline completion and admission under real concurrent load. A fresh capacity snapshot does not reserve capacity.
5. Test any candidate lesson on a new case before promotion. Keep policy, authority and automatic learning unchanged during evaluation.

When contributing, keep operational captures, credentials and runtime memory out of Git. Add a contract test for changes to evidence, authority or outcome semantics and rerun the suite and demo. Do not edit the vendored engine casually: its recorded hashes identify the tested snapshot.

Related repositories: [StarGate](https://github.com/rhpds/stargate), [Cascade proof implementation](https://github.com/jkershawrh/cascade-production-proof), and [Cascade upstream](https://github.com/andrew-jones/cascade-compression). See [third-party attribution](vendor/README.md).
