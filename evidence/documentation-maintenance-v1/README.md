# Documentation maintenance — October 15, 2026

Current guides were reconciled with implemented code and retained evidence. Each repository now has one maintained status page and a documentation index. Stale adoption status, duplicated producer chronology, historical test-count ambiguity and obsolete workspace command paths were corrected. Historical protocol/result bodies, raw references, scores and acceptance thresholds were preserved; the reference-boundary evidence note gained a clearly separated adoption follow-up.

`audit.json` records the checked Markdown inventory, document digests and link results. The audit covers local links and GitHub main document links between these two checkouts. It excludes vendored third-party documentation, external sites, historical commit URLs and private runtime paths. Link integrity alone is not semantic correctness or current service health. Current claims were separately checked against code, adopted references and retained matrices. This is a point-in-time audit, not continuous monitoring or a claim that drift can never recur.

Documentation-only changes use content/link and executable-example checks, not manufactured failing tests. Both full engineering suites were rerun; Fabric passed 392 tests and the consumer passed 112, with its four product gates still AMBER. The Fabric seed example retained RED (24 decisions, zero new model calls), as documented. Consumer document and operations examples completed offline. The first manual Fabric example invocation omitted the documented parent-directory creation and failed before freezing; the complete documented sequence then ran as expected.

A whole-directory credential scan found no consumer findings. All 269 producer findings were mechanically matched to existing SHA-256 digests; none were in changed or new files. No credentials were added. Existing evidence and failed quality results were not regraded.

Maintain the status page with each gate/evidence change, link rather than duplicate cross-repository status, check commands and links before direct-main commits, and add new documents to the index. Frozen records retain their original revision/time scope.
