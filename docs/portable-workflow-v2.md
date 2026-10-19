# Portable document workflow v2

The [completed v2 result](portable-workflow-v2-results.md) passed this bounded pilot. The protocol below retains the criteria declared before measurement.

This is an explicitly narrower follow-on to the [failed v1 experiment](portable-workflow-v1-results.md). V1 remains **RED at 18/24**. Its model mishandled missing fields, duplicates and invalid dates. V2 moves those exact constraints into deterministic input validation and qualifies the model only for extracting valid inputs. A future pass cannot establish that the model learned to handle malformed inputs.

The workflow is **intake → deterministic input check → measured capability admission → inference → independent source verification → accepted or review**. Malformed documents receive a labeled deterministic review with zero model calls and no fabricated model response. A changed field in a model answer is rejected. Review means a recorded disposition; this pilot does not contact a reviewer or execute an action.

Fabric measures and signs; Workload-Side Inference verifies, selects and executes the explicitly enabled experiment. The repositories remain independent and exchange a versioned JSON packet. The existing `workload-capability/v1` evidence schema is unchanged. The new task scope is `validated-purchase-order-fields/v2`, bound to a [new procedure](../contracts/document-intake-procedure-v2.json), [new cases](../contracts/document-intake-cases-v2.json) and [prospective protocol](../contracts/portable-document-pilot-v2.json). Application hosts are absent from the runtime path. No cluster, provider, domain or application adapter enters the generic selector.

## Prospective acceptance

- **Qualification:** 12 valid fictional documents, each measured once at client concurrency 1 and 2. All 24 model answers must match the declared references within 30 seconds. Every outcome remains in the denominator. No retries, fallback or response repair.
- **Workflow execution:** 12 different fictional documents: eight valid inputs require eight verified model answers; four malformed inputs require four deterministic review outcomes and zero model calls. All 12 must be correct within 35 seconds per workflow; each model call plus verification must finish within 30 seconds. A failed qualification blocks execution.
- **Boundary:** source/profile/case/procedure hashes, complete measurements, pinned issuer, signature, expiry and revocation must be checked. Unsupported task, input and client load must abstain; stale experimental capacity must defer. Tampered evidence and invented model values must be refused. Zero workload actions.
- **Baseline:** exact deterministic parsing on all 24 unique documents, reported separately. Inference must not be claimed to outperform that baseline simply by matching it.

These cases were authored after inspecting the v1 failure categories. They are fresh document texts, not independent task families, human-adjudicated labels or generalization evidence. All v1 inputs, scores and unexecuted confirmation cases remain preserved.

The issuer key is pinned in [both repositories](../contracts/portable-pilot-issuer-v1.json); its private key and the model credential remain outside Git. The receipt is valid for at most 24 hours. Its observed alias/fingerprint does not prove physical CPU/GPU identity, weights or exclusive capacity. The local experimental slot budget is not provider-confirmed free capacity. Client concurrency measurements do not measure fleet size.

## Reproducibility and limits

Pass the complete local suite, commit the runner and v2 protocol, create and commit the unchanged freeze, then allow exactly one qualification attempt. A permanent claim prevents changing the output path to retry the same freeze. The consumer also requires committed unchanged source and creates a permanent packet/cases/procedure claim. Source revisions, hashes and results are retained to pin this iteration independently of application release schedules.

A passing run demonstrates assisted onboarding of this exact grammar and model profile. Hardware sizing, provider capacity, independent quality, recovery at scale, monetary cost, business advantage, general workflow graphs, learning transfer and production eligibility remain AMBER or unknown. The deterministic parser alone already solves this narrow grammar. V2 is an engineering integration proof, not a reason to buy inference for this workload.

## Consumer command

```sh
.venv/bin/python -m sdavl.validation --output-dir runs/new-engineering-check --require engineering
.venv/bin/python -m sdavl.document_onboarding --packet /path/to/producer/packet.json --trusted-key-file contracts/portable-pilot-issuer-v1.json --cases contracts/document-intake-cases-v2.json --connection /private/runtime/connection.json --output evidence/portable-workflow-v2/execution --enable-inference
```

The runtime connection contains `id`, `api_base`, `model`, `system_fingerprint` and `api_key_file`. The producer repository is not a runtime import or service dependency. Only its authenticated file packet crosses the boundary. See the [separate producer](https://github.com/jkershawrh/governed-agent-fabric/blob/main/docs/portable-workflow-v2.md).
