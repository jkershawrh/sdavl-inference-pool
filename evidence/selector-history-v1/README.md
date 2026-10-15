# Recovered original-selector process evidence

The [audit explanation](../../docs/selector-history-audit.md) distinguishes the original sequence from current functional correctness. The selector was added before its test file, and the first recorded test command passed. This occurred before the later explicit TDD instruction. The existing historical requirement is therefore contradicted, rather than merely missing evidence. No legacy exception has been applied.

- `audit.json`: minimal retained extract from the completed original task turn, with ordered visible event IDs and the original commit. No reasoning, credentials or unrelated messages are retained. The commit command is explicitly summarized.
- `tdd-red.json`, `tdd-red.txt`: new collector tests failed before the collector existed. These concern current reporting behavior and do not reconstruct the original selector's history.
- `current/matrix.json`, `current/tests.txt`, `current/document-experiment.json`: 96 current tests pass; engineering is GREEN, historical process is RED and product is AMBER. The full aggregate is RED. All 60 original authored evaluation rows remain unchanged.
- `manifest.json`: retained source/artifact checks, including the unchanged new test and historical extract digests.

The collector recognizes the pinned contrary audit and cannot emit a historical pass. Missing or changed evidence stays unknown. The digest binds this extract's content but is not an independent signature or proof that the historical process complied.

Earlier reports remain unchanged at their recorded state of knowledge. An explicit owner-approved legacy exception would need a visible rubric revision preserving this finding and every product gate. CI continues to require engineering GREEN; its success does not override the process failure or authorize execution.
