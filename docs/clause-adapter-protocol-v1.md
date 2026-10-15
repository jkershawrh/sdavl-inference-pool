# Optional three-way clause adapter: engineering protocol v1

Business purpose: let a caller describe a bounded clause-classification task and distinguish a verified automatic decision from a correct request for review. This adapter is a prerequisite for a later compatible qualification handoff. It does not consume a Fabric report, call a model, authorize execution or demonstrate business benefit.

Hypothesis: the existing workload-neutral selector can support this separate task without source changes, and a task-specific verifier can refuse substituted, late or incorrect responses while preserving review accounting. A false acceptance, category/rubric crossover, changed selector source, or review counted as completion falsifies this engineering hypothesis. All authored tests must pass. No retries, dropped scenarios or changed expectations can repair a failing result. The existing document experiment and its baselines remain unchanged.

## Contract declared before implementation

`sdavl.clause_workload` supplies `request_for(case)` and `verify_answer(case, request, selection, answer, reference, reference_sha256=...)`. Cases carry an ID, environment, sensitivity, requested concurrency and deadline, plus exactly `category` and `excerpt` in `input`. Only `Governing Law` and `Notice Period To Terminate Renewal` are supported in v1; excerpts contain 1–1800 characters. Each category maps to a distinct opaque task identifier. The rubric is `three-way-clause-exact-reference/v1`. The subject digest covers canonical JSON of both category and exact excerpt, so identical text under another question is another subject. Selection receives size and scope, never text, expected answers or references.

Answer envelopes contain exactly `request_id`, `subject_sha256`, `profile_sha256`, `result` and `elapsed_ms`. `result` contains only `decision`, one of `relevant`, `irrelevant`, `needs_review`. Runtime and producer identity are not authenticated by these fields. The independently supplied reference contains exactly request ID, subject digest, task, rubric and decision. Its complete canonical digest must match a host-pinned `reference_sha256`, supplied separately from the response. Changing the reference while retaining its previous digest must fail. Digests establish local integrity, not reference correctness, trusted origin or human legal validation.

The verifier rebuilds the expected request from the case, requires a selected matching proposal/profile, exact envelope/reference binding, strict output shape and integer elapsed time within the request deadline. All refusals retain `authorizes_execution=false`. A correct relevant/irrelevant answer sets `accepted_completion=true`; a correct needs-review answer sets `correct_review_request=true` and `accepted_completion=false`. Unsupported answers and unnecessary review fail. An absent or changed reference cannot be treated as a correct answer.

## Observable scenarios and independent checks

- Given the same excerpt under different categories, requests have distinct tasks and subject digests; extra case reference/expected fields cannot affect selection.
- Given malformed input, unknown category, missing scope or invalid budgets, request construction refuses it.
- Given notice-day extraction qualification, classification abstains; a matching synthetic classification fixture can select using the unchanged selector and still grants no authority.
- Given a correct, bound, timely relevant or irrelevant answer, the verifier accepts automatic completion.
- Given a correct review judgment, the verifier accepts review separately; an unnecessary review is rejected.
- Given malformed, substituted, late or incorrectly graded answers, verification rejects every case.
- Given a missing, altered, cross-task or cross-subject reference, verification rejects even when the answer agrees with the substituted judgment.
- Given a changed protocol, the validation source snapshot must include its digest so evidence cannot silently outlive its declared rules.

Tests use authored text and synthetic selection records. They do not evaluate model behavior on either public cohort. Initial missing-module RED and any subsequent behavioral failures are retained with source hashes before repairs. Run the full engineering matrix after the component tests; preserve all product AMBER gates and historical RED rows.

## Compatibility boundary

The producer's public clause task uses the same three decisions, but its verifier is `public-clause-adopted-review-v1` and its procedure/profile/evidence lineage are richer. This adapter's exact-reference rubric is intentionally explicit. A future versioned handoff must prove that mapping, pin the adopted reference lineage, preserve procedure and category scope, authenticate the declared producer boundary, and supply measured load and current capacity. Matching output vocabulary alone is insufficient. No synthetic record is relabeled as real qualification. The notice-day extraction adapter and shared selector remain separate and unchanged.
