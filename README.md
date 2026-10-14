# SDAVL inference pool

An evidence-driven prototype for choosing the next permitted investigation and the specialist capability that can perform it. The business goal is to help operations teams resolve failures and stalled workflows with fewer unsupported diagnoses and less repeated investigation.

**SDAVL = Sense → Decide → Act → Verify → Learn.** The inference pool is logical: select a suitable capability near the workload's evidence and tools. Moving model weights or changing infrastructure placement is outside this prototype.

## Current implementation

- A shared decision core evaluates current evidence, explicit hypothesis support and falsifiers, permissions, environment scope and declared capability availability.
- Three adapters translate VM, batch-build and approval-workflow data into a common evidence packet. The core stays unchanged across these adapters.
- An AAP-specific pilot checks exact read requests and records a hash-linked investigation history.
- A Cascade memory adapter retains evidence-linked candidate lessons with scope, expiry and revocation checks. Recall does not increase a lesson's strength or grant execution authority.

This is a read-only engineering prototype. The offline demonstration selects operations and capability profiles; it does not execute them, call models, modify workloads or establish a successful remediation. Profiles are illustrative declarations, not measured model qualifications. The earlier live investigation used separately authorized reads; its operational captures are excluded from this repository.

## Run locally

Tested with Python 3.9.6 and the versions in `requirements.txt`. From the repository root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m sdavl.demo
```

No credentials or external services are required after dependency installation. The demo prints JSON showing the next read selected from a summary, the more specific read selected after details arrive, and an advisory memory recall. Its fixed illustrative clock makes freshness tests repeatable.

Expected detailed-case selections:

- VM not ready: inspect guest conditions.
- Build reports source-fetch failure: inspect source retrieval diagnostics.
- Workflow awaits required approval: inspect the approval owner and deadline.

All three remain read-only and report `remediation_verified: false`.

## Evidence and limits

The initial suite has **30 passing tests**. VM and batch fixtures are deidentified derivatives of observed mechanisms. The approval-workflow fixture is simulated. These are development cases, not an independent accuracy benchmark or proof of generalized learning. See [validation and provenance](docs/validation.md).

Workload independence applies to the decision contract. Each workload still needs its own schema adapter, identity rules, evidence collector, permitted operations and success criteria. The first portability demonstration covers those contracts, not complete production integrations. See the [business use case](docs/business-use-case.md).

## Repository map

- `sdavl/portability.py`: shared evidence and capability selection.
- `sdavl/workloads.py`: workload contracts, adapters and demo capability registry.
- `sdavl/loop.py`: AAP evidence gate, exact read authorization and investigation ledger.
- `sdavl/memory_adapter.py`, `sdavl/learning_memory.py`: Cascade integration and candidate lessons.
- `fixtures/`, `tests/`: sanitized examples and contract tests.
- `vendor/`: frozen Cascade proof-engine snapshot with license and provenance.

## Next development steps

1. Freeze hypotheses and expected outcomes before collecting a new held-out case for each workload class.
2. Add scoped live collectors and bind observations to verified resource identity, source revision and collection time.
3. Measure eligible specialist profiles for correctness, latency and cost before adding model selection.
4. Evaluate candidate lesson reuse on independent cases; retain failures and counterexamples as well as successes.
5. Add any mutation capability only with a separate action contract, approval policy, rollback and measured postconditions.

When contributing, keep operational captures, credentials and runtime memory out of Git. Add a contract test for changes to evidence, authority or outcome semantics and rerun the suite and demo. Do not edit the vendored engine casually: its recorded hashes identify the tested snapshot.

Related repositories: [StarGate](https://github.com/rhpds/stargate), [Cascade proof implementation](https://github.com/jkershawrh/cascade-production-proof), and [Cascade upstream](https://github.com/andrew-jones/cascade-compression). See [third-party attribution](vendor/README.md).
