# Collector integrity repair v1 evidence

Retained RED/GREEN evidence for the 2026-12-09 repair that completed the outcome-integrity
specification committed in 07c4e89 ([docs/engineering-validation.md](../../docs/engineering-validation.md),
"Unittest outcome integrity repair") and regenerated the arf handoff fixture digests left
stale by the 9490fcd fixture recapture.

The [record](record.json) states the finding, hypothesis, falsifier, commands, outcomes and
artifact hashes. The baseline RED artifacts are verbatim re-runs at the pinned revision in
a detached worktree (see `recapture_note`); the original run outputs were retained only in
the untracked `runs/` directory. `engineering-final/` retains the complete passing validation
run: 443 tests, engineering and process categories GREEN, product gates unchanged AMBER.

No artifact here authorizes execution, qualifies production, or establishes any product
claim beyond the recorded local engineering checks.
