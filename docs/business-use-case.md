# Business use case

This document records the initial operations pilot's business framing. The broader current scope, including non-operational workloads and independence from the OCTO demo, is in the [Workload-Side Inference product definition](product-definition.md).

Operations teams often receive a generic failure message, search historical incidents, choose an expert, try a fix and manually check the result. A familiar symptom can tempt the team to reuse a remedy before confirming that the current cause and permissions match.

SDAVL aims to make that investigation repeatable. It identifies the workload and constraints, checks whether the available evidence is sufficient, chooses an eligible specialist and records what observations would support or contradict each hypothesis. After a permitted action, workload-specific postconditions determine what actually changed. Evidence-backed lessons can then help a later investigation within an explicit scope.

The primary users are platform operations, service owners and support teams. The initial buyer hypothesis is an organization with repeated operational incidents, existing telemetry and multiple specialist tools or models. Expected value is reduced investigation time and fewer unnecessary actions; neither savings nor return on investment has been measured yet.

## Application to different workloads

- **VM and service operations:** distinguish failed evidence collection from an observed unhealthy resource; inspect conditions before selecting a cause-specific action. Recovery requires current service or readiness checks.
- **Batch and data processing:** identify the failed stage, inspect relevant diagnostics and verify the resulting artifact or data quality. A completed job alone may not satisfy the business outcome.
- **Business workflows:** distinguish an expected approval wait from a failed transition. Permission to investigate never implies permission to approve.
- **Event pipelines and queues:** a future adapter would distinguish backlog, delivery failure and downstream rejection, then verify progress and handling semantics.
- **AI workloads:** a future adapter could combine task requirements, privacy, cost and latency constraints with measured capability profiles, then validate the output against task-specific criteria.

The last two are proposed applications. At the time of this initial pilot, VM, build and workflow contracts were implemented, with a simulated workflow example. The later document and clause adapters are tracked in the [current status](gap-closure.md).

## What stays shared

Evidence freshness, uncertainty, hypothesis states, capability eligibility, permission checks and the separation of advisory memory from authority belong in the common core. Workload identity, evidence schemas, operational interfaces and success criteria belong in adapters. This makes the design extensible without claiming that arbitrary workloads already work.

The next evaluation should track time to sufficient evidence, supported next-step accuracy, unsupported causal claims, unnecessary actions, investigator effort, inference cost and successful outcome verification. Compare against the same cases without the decision loop and without memory. Freeze cases and scoring rules before review, and report inconclusive results and regressions.
