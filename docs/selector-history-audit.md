# Original selector history: a resolved provenance question

The original selector was implemented before its tests. This is now supported by retained task history, rather than inferred solely from files appearing together in a commit. It happened before the user's later explicit TDD instruction. This finding concerns the historical process claim; it is not evidence that the current selector fails its functional tests.

The completed implementation turn ran from `2026-10-14T22:34:37Z` to `22:44:55Z`. Its ordered, visible events show:

1. Item 18 added `sdavl/capability_selection.py` and the document adapter.
2. Item 25 added `tests/test_document_experiment.py` after the implementation.
3. Item 26 ran the full tests and document experiment successfully, with exit code 0.
4. Item 50 committed the change as [`4b516a2`](https://github.com/jkershawrh/sdavl-inference-pool/commit/4b516a2a9cd321097c96edbecb8444f87c285b45).

The turn associated with the explicit TDD/EDD/CDD/BDD/CBT instruction started at `22:52:34Z`. The [retained audit](../evidence/selector-history-v1/audit.json) identifies the source thread, completed turn and exact file/command event IDs. Only a minimal extract of visible activity is retained; it contains no reasoning, credentials or unrelated messages. It is locally collected host-reported history, not independently signed attestation.

## Matrix consequence and owner decision

The existing required check asks for the original selector's retained test-before-implementation sequence. The recovered order contradicts that claim, so the current observation is False and its process gate is RED. Missing or altered audit evidence is unknown, not a pass. A digest verifies content identity; it does not authenticate the host or make the historical process correct.

A new collector recognizes only this pinned contrary observation; it cannot return True. Its tests must first fail while the collector is absent, then prove False for the retained audit, unknown for missing/changed evidence, refusal to manufacture a pass through a changed pin, and separation of passing engineering from the process failure. The existing grading rule is unchanged: any required False vetoes the aggregate. No model, load, value or learning criterion changes.

Rerunning or rewriting tests now cannot recover a sequence that was not followed. The practical decision for the owner is whether to retain this historical requirement as blocking or explicitly classify the original selector as legacy work predating the TDD instruction, with test-first evidence required prospectively. Any accepted exception must preserve this finding and its date, revise the required scope visibly, and leave product-validation requirements intact. The owner subsequently approved that exception with “yes let's do both” on 2026-10-14 (America/Chicago). The [retained decision](../evidence/legacy-exception-v1/decision.json) applies only to the original selector. Matrix v2 retains its RED row, explicitly marks it excepted from required aggregation, and restores blocking behavior if the approval or historical evidence cannot be validated. Subsequent behavior changes still require actual test-first evidence; all product requirements remain unchanged.

The [new audit and collector evidence](../evidence/selector-history-v1/README.md) supplements earlier AMBER snapshots without rewriting them. Current test-first evidence remains valid for subsequent changes. Engineering GREEN is separate from this process finding and from the unproved product gates.
