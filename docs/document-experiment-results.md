# Document-workload experiment: development results

Recorded 2026-10-14. See the [frozen protocol](document-experiment-protocol.md) and `fixtures/document-review/manifest.json` for scope and exact fixture hashes. The report can be reproduced with `python -m sdavl.document_experiment`.

## What ran

Twenty fictional document/capacity scenarios were evaluated under three policies: adaptive selection, fixed CPU and fixed private GPU. All policies used the same qualification, scope, capacity and answer checks. All sixty case/arm results are retained. There were **zero model calls, zero workload actions and zero automatic retries**. CPU/GPU profiles, quality states, timings and responses are authored assumptions.

The adaptive decisions matched all twenty declared expectations, including expected answer rejection. That means the implementation matched the scenario contract; it does not mean twenty successful extractions or measured model accuracy.

## Outcomes

- **Adaptive:** 10 accepted extractions, 3 rejected answers, 4 deferrals and 3 abstentions. Thirteen selections used the CPU fixture eight times and the private GPU fixture five times.
- **Fixed CPU:** 5 accepted extractions, 3 rejected answers, 6 deferrals and 6 abstentions.
- **Fixed GPU:** 10 accepted extractions, 1 correct request for human review, no rejected answers, 5 deferrals and 4 abstentions.

Fixed GPU produced more accepted task outcomes than adaptive selection on these authored scenarios. Adaptive selection found alternatives when a fixed choice lacked qualification or capacity, but its preference for CPU still selected three bad response stubs: an unsupported value, an unjustified answer to an ambiguous source, and a late answer. The verifier refused all three. The experiment does not establish that adaptive selection is better overall, that CPU inference is cheaper, or that the fixture quality records predict real answers.

Correct human review is counted separately from successful extraction. Deferral and abstention are deliberate boundary outcomes, not completed tasks. Selecting a capability is never counted as accepted completion without verification.

## Checks and limits

The full suite passes 57 tests, including all 30 original operational/memory tests. New checks cover qualification and availability freshness, strict field types, configuration/scope binding, duplicate observations, exact load points, existing in-flight work, missing measurements, citations, output identity and deadlines. A record-normalization task uses the same selector unchanged; it is a contract test, not a complete second application.

During the first development run, capacity screening considered new requests without an explicit count of work already active. Revision v0.2 adds that count and tests aggregate concurrency. The scenarios and expected decisions were retained. These are visible development revisions, not independent or blind evaluation.

The reference-based verifier checks authored labels and literal source spans. It is not a general document-understanding or legal-reasoning engine. The public/private labels, capacity samples and quality statements are trusted fixtures. There is no authenticated Fabric record, live model runtime, signed GCL proposal, actual queue, reservation, learning update or connection to the OCTO demo.

## Next decision

Before implementing a production handoff, agree the required evidence with Fabric and obtain a genuinely measured matching profile. Then run independently annotated document cases against actual authorized endpoints. Preserve fixed-policy baselines and include the existing demo router as a stronger comparison if available. Measure acceptable outcomes within deadline, resource use, boundary violations and behavior under actual concurrent load. Product value and scalability remain open questions.
