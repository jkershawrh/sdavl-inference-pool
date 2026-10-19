# Portable document onboarding pilot v1

Historical v1 protocol. Its [live result is RED](portable-workflow-v1-results.md); use the pinned revisions in that result to reproduce the historical implementation. The current runner implements the separately versioned [v2 workflow](portable-workflow-v2.md).

This iteration connects two independently runnable repositories through a versioned file contract. Fabric owns measurement and evidence publication. Workload-Side Inference owns evidence admission, task selection and answer verification. No application host is involved. Provider, model and runtime identifiers are configuration data; the generic selector contains no document rules.

## Frozen question and limits

Can one bounded document workflow travel from declared task requirements through measured qualification, portable evidence admission, inference and verified completion? The [prospective protocol](../contracts/portable-document-pilot-v1.json) fixes all cases, load points, deadlines, denominators and no-retry rules before model measurement.

The workflow is intake → classify/extract → independently verify → accepted or review. The [procedure](../contracts/document-intake-procedure-v1.json) describes a small purchase-order field grammar, with duplicate/missing/invalid fields requiring review. Inputs are authored fictional documents. Twelve qualification documents are measured at client concurrency 1 and 2 (24 calls). Twelve separate execution documents may then run at concurrency 1 (at most 12 calls), only after matching qualification passes. All 12 must be correct within their deadlines. These are fresh-to-target-model engineering cases, not independently labeled population-quality evidence. The deterministic parser is a credible baseline; no model advantage is assumed.

## Versioned boundary

`workload-capability/v1` is a separate, explicit measured-pilot boundary. The original synthetic API and schemas keep their old behavior. `select_measured` verifies the packet before sharing the same selection rules. It never converts a measured record into a synthetic fixture.

A packet contains an exact record, a complete measurement receipt and a detached Ed25519 signature over canonical record JSON (UTF-8, sorted keys, compact separators, finite numbers). The record binds the canonical receipt and protocol hashes. The issuer key must be pinned separately before measurement; the pilot [public key](../contracts/portable-pilot-issuer-v1.json) is committed on both sides. The private signing key and model credential stay outside the repositories. A signature authenticates the pinned issuer, not independent truth or execution authority.

The receipt carries an opaque profile, task/rubric/procedure/scope, case input/reference digests and sizes, full planned case-by-load outcomes, and source/freeze lineage. Every row has one model attempt, an output digest, monotonic start/end timestamps, batch identity and latency. All declared concurrent calls in each batch must overlap. The importer recomputes the full denominator, quality and nearest-rank p95; it rejects omitted/duplicate measurements, changed inputs, invented latency, unsupported protocol fields, wrong signatures, unknown issuers, expiry, revocation and authority claims. Validity is at most 24 hours. [Record schema](../contracts/workload-capability-v1.schema.json).

Selection requires exact task/rubric/profile/scope, input bound, evidenced concurrency, deadline and a current local experimental budget. That budget describes this serial client's own slots; it does not claim provider or fleet capacity. Unsupported tasks/load levels abstain; stale capacity defers. No interpolation, deployment, external side effect, automatic learning or authority transfer occurs.

## Reproduce the bounded execution

Install the pinned requirements, then run the complete local engineering matrix. The pilot requires committed source, unchanged registered cases, a prospectively pinned issuer and a passing matching packet. It creates a permanent one-attempt claim under `runs/portable-claims` plus a new output directory; changing the output path cannot retry the same packet/cases/procedure.

```sh
.venv/bin/python -m sdavl.validation --output-dir runs/new-engineering-check --require engineering
.venv/bin/python -m sdavl.document_onboarding \
  --packet /path/to/producer/packet.json \
  --trusted-key-file contracts/portable-pilot-issuer-v1.json \
  --cases contracts/document-intake-cases-v1.json \
  --connection /private/runtime/connection.json \
  --output runs/new-document-execution --enable-inference
```

The private connection declares `id`, `api_base`, `model`, `system_fingerprint` and `api_key_file`; only the non-secret profile enters evidence. This adapter supports bounded HTTPS chat completions with reported alias/fingerprint checks; another provider can supply a separately tested adapter. The core evidence contract and selector do not depend on this transport.

## What a pass would and would not establish

A pass establishes one assisted, reproducible onboarding path and observed client load points for this exact document grammar/profile. It does not establish broad natural-language understanding, physical CPU/GPU identity, fleet capacity, monetary cost, hardware sizing, business advantage, general workflow graphs, independent learning transfer or production eligibility. The report must keep those unknowns visible. The field grammar also permits a deterministic solution; correct model answers alone do not justify inference expenditure.

The [test evidence](../evidence/portable-workflow-v1/) includes genuine interface-absence RED results and subsequent positive/negative controls. Missing new modules prove only that the interfaces did not yet exist; they are not claimed as behavioral regressions. A dependency-setup failure is retained separately and is not TDD evidence. The independent producer-to-consumer check uses a fabricated contract fixture and makes zero model calls; it is not measurement evidence.
