# Workload-Side Inference

Status: implemented offline experiments, not a production service. See [current status and remaining gates](gap-closure.md).

## User and problem

Application and workflow owners need to choose inference capabilities for individual tasks while preserving quality, privacy, deadlines and capacity limits. Hard-wiring a model to every step is simple, but a fixed choice can become unsuitable when the task or available capacity changes.

The product question is: **given this task and current conditions, which evidenced capability is appropriate, and how will we check its result?** Operations is one possible workload family. Document processing is the current non-operational test case.

## Inputs, behavior and outputs

Inputs are a task contract, the relevant document or other evidence, versioned capability records, current availability observations and a separately established permitted scope. The task contract names its output rubric and limits. Capability records describe scoped qualification evidence; they do not grant permission or prove present availability.

The selection layer filters unsuitable capabilities before applying a declared preference. It records why candidates were excluded, returns a proposed selection or an explicit defer/abstain result, and uses a task-specific verifier on a returned answer. A failed answer is retained for review. The original synthetic document experiment does not dispatch a model. The optional portable document runner performs only explicitly enabled, bounded inference, with independent source verification and no retry, workload actions or authority grant. A separate optional local ledger now tests capacity reservation and recovery using synthetic qualification records; it does not invoke a model.

## Boundary with Governed Agent Fabric

[Fabric](https://github.com/jkershawrh/governed-agent-fabric) owns qualification experiments and their evidence. Workload-Side Inference consumes the resulting records and owns task-level selection and verification. Neither product owns the serving engine, fleet autoscaler or external authorization system. GCL remains a candidate governance component without an integration here. The included Cascade adapter implements bounded advisory memory using a vendored proof snapshot; it does not establish learning transfer.

Keep the repositories separate. The initial offline consumer experiment established the record boundary. The separate [portable pilot](portable-workflow-v2.md) now has a [completed bounded live result](portable-workflow-v2-results.md), with signature checks, explicit scope and independent answer verification. A synthetic capability record must never be represented as an issued Fabric qualification.

## Independence from the demonstration

The OCTO demo is an optional evidence producer and consumer example, not the product host or an upstream dependency. This repository imports no demo code, SDK, deployment configuration or endpoint. Its tests need no OpenClaw, OpenShell, llm-d, Kubernetes, GPU or external service. Core selection accepts opaque task/rubric identities and generic input units; document interpretation and answer checks stay in the document adapter. Profile names and CPU/GPU preferences live in fixtures, not in core selection rules.

Another workflow can supply its own task and rubric without changing the selector. The document and optional three-way clause adapters now exercise that boundary with separate reference-based verifiers. Both remain offline experiments; additional workloads need their own adapter, reference data and success criteria. The initial public/private sensitivity vocabulary and load-point model are bounded experimental contracts, not a claim that all workload requirements are already represented.

## Value hypothesis and validation

The hypothesis is that selecting among evidenced capabilities can complete more acceptable tasks under changing constraints than a fixed choice, without increasing boundary violations. Compare fixed CPU and fixed GPU choices using the same eligibility gates and output verifier. Count abstentions, deferrals, verifier failures and unavailable profiles; retain every planned case.

The initial document experiment checks only decision and verification behavior with authored inputs and response stubs. It cannot measure real model quality, CPU/GPU economics, latency, throughput or learned improvement. The authored v2 pilot adds one measured profile and a bounded live path. The next stage requires independently scored realistic documents and broader measured profiles. Promotion requires improvement against a credible fixed-policy baseline with no additional privacy or qualification violations.

## Scale responsibility

Selection must respect a profile's evidenced input and concurrency conditions, fresh availability and task deadlines. A snapshot is not a reservation. The [local admission experiment](admission-protocol-v1.md) checks a dedicated budget across concurrent processes and preserves uncertain in-flight work after cancellation, timeout or restart. Actual provider capacity, authorized dispatch, fairness across tenants, queue persistence, backpressure and provider-confirmed recovery still require a connected load test with the serving system. Hardware concurrency numbers in synthetic fixtures are illustrative conditions, not measurements.

## Later operational validation

After all required current gates are GREEN, apply the approach to a bounded RHPDS workload using StarGate for read-only evidence access first. Assess which tasks the available data can support, then compare shadow proposals with independently reviewed outcomes under a frozen protocol. RHPDS needs its own qualification matrix and production-release criteria. Keep the access and workload mappings in optional adapters; neither RHPDS nor StarGate becomes a core dependency. The [staged path](gap-closure.md#later-rhpds-validation-through-stargate) preserves the distinction between qualification, selection and permission to act.

## Attribution and contribution

The user-supplied OCTO materials, “Private, Governed Agents on Hybrid CPU + GPU Inference” (draft v0.1) and “OCTO Demo: Validation JIRA Stories (V1–V18),” inform the document-workload scenario and validation questions. Their routing, evaluation, governance and resilience work remains credited to that effort. No text, deployment scripts, benchmark results or JIRA backlog is imported here.

The proposed additional contribution is a portable capability-record consumer and task-result verification that can be reused beyond the demonstration. Its distinct value remains to be established. Reuse existing interfaces or implementations where they already meet that need.
