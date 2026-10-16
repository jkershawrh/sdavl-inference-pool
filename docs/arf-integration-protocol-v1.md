# arf! application integration protocol v1

Business purpose: connect the workload-side selection machinery to its first real application — arf!, the owner's personal assistant ([github.com/jkershawrh/arf](https://github.com/jkershawrh/arf)) — so that model choice for real daily work becomes an explicit, evidence-ranked, inspectable decision instead of a fixed configuration. Declared before implementation of the integration. This protocol binds the integration architecture only: it grants no dispatch authority, changes no arf! behavior by itself and runs no model. The qualification, the record import and any value evaluation each require their own declared protocols before running.

## Purpose and boundary

arf! is a tested application (1,043 passing tests) with the Kern orchestrator; 15 capability definitions, all currently `qualification: unqualified` and `can_execute: false`; a vendored pinned copy of this repository's selector (`vendor/sdavl_selection.py` with SHA256 source pins); an approval-gated model-assignment store (`model_assignments.py`, proposals limited to `pending_approval`/`withdrawn`, `human_approval_connected: false`); a workflow-readiness seam over the vendored selector (`workflow_selection.py`); a capability catalog with a digest-identified HTTP surface (`kern_api.py`, `capability_catalog.py`); and exactly one real model transport: an EnMaaS gateway check against `https://api.enmaas.devshift.net/v1` with the pinned model `rits/zai-org/glm-5-3` — discovery plus one fixed smoke prompt, with no background inference, no retries and no credential persistence.

This is the first application of the selection machinery outside this repository's own experiments. No dispatch authority is granted. Every model choice produced through this integration enters arf!'s existing approval store as an AssignmentProposal; the human approval gate stays disconnected until an explicit owner decision connects it, and nothing in this protocol is that decision. A selection that dispatches directly, a record accepted without its declared checks, a vendored-selector upgrade outside arf!'s review, or a proposal that bypasses the approval store contradicts this protocol and fails the integration.

## The record handoff

Real capability records — constructed under producer protocols in [Governed Agent Fabric](https://github.com/jkershawrh/governed-agent-fabric), where the Cascade construction exists as the first real-record source — flow into arf!'s capability catalog, replacing `qualification: unqualified` with evidence-bound references. A GLM 5.3 qualification is the first arf!-relevant target.

The handoff uses the [draft capability contract](capability-record-draft.md) semantics: exact task/rubric/profile/scope binding, explicit quality state, evidenced load points, validity interval and preference rank, with unknowns and failed gates preserved rather than flattened. Before any live import, both repositories retain a byte-level fixture plus compatibility and refusal checks. arf! must demonstrate that it accepts a compatible record and refuses records with insufficient evidence, wrong scope or unknown quality; refusal is required behavior, not silent acceptance, and every refusal retains its reasons. The vendored selector pin in arf! is upgraded only through arf!'s own review process with source-pin verification against this repository's revision and SHA256; no out-of-band file replacement.

## The first qualification target

The pinned model `rits/zai-org/glm-5-3` via the EnMaaS transport, for an arf! task to be declared in its own producer-side protocol. Candidate tasks, in the owner's priority order: coding assistance with executable-test verification, then attention-brief summarization with review-based verification. Neither is qualified by this document.

The existing EnMaaS smoke test proves transport only — gateway reachability and one fixed prompt — not task quality; its `task_qualified` result stays false until a qualification says otherwise. The qualification follows the producer's discipline: task/rubric declaration, evaluation cases, references and gates, under the fabric repository's machinery. This repository does not host the qualification; it consumes records only when they are compatible with the declared task, rubric and scope.

## The selection flow

arf!'s `workflow_selection.assess` and `specialist_routing.compose` consume the catalog populated with real records. Every selection produces its trace — included candidates, exclusions with reasons, and the resulting proposal — and remains a proposal only, retaining `authorizes_execution=false`. Selection traces are inspectable through arf!'s own surfaces.

The consumer's [local admission ledger](admission-protocol-v1.md) is not part of this integration: arf! is single-user with no capacity contention. The ledger enters only through a later declared protocol.

## The dispatch boundary

Hard boundary: no automatic dispatch. Model choices become AssignmentProposals in arf!'s approval store, limited to `pending_approval`/`withdrawn`, with `human_approval_connected: false`. The EnMaaS transport remains the only model path and extends only under a separately declared protocol — no second provider, fallback or retry loop. Anything public-facing or Red Hat-facing stays human-in-the-loop per the owner's standing rules. Coding execution is locally approved, but commits and PRs remain gated. Connecting the human approval gate is an explicit owner decision recorded in arf!, never an effect of this protocol.

## Verification and value

Each arf! task that flows through a selected model carries its workload-specific verifier: executable tests for coding assistance, review-based checks for attention-brief summarization. A response that passes the transport is not thereby task-accepted. The value measurement — does evidence-ranked selection beat the owner's fixed model choice on real daily work — requires its own declared evaluation with frozen thresholds after qualification exists; the owner's fixed choice is the baseline, and no advantage is claimed until that evaluation is retained.

## Scope and limits

No authority, no background inference, no credential persistence, no automatic model switching. This protocol binds the integration architecture only; the qualification, the record import and any evaluation each require their own declared protocols before running. Scope is single-user: no capacity contention, multi-tenant fairness or scale claim is made. Records that expire or change scope are refused again until re-qualified under the draft contract.
