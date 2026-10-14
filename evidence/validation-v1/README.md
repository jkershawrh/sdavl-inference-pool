# Engineering validation evidence — 2026-10-14

The final local run passed **69 tests**, all three published-schema comparisons and the frozen 20-case/three-policy evaluation. The matrix has **9 engineering GREEN rows and 5 AMBER rows**: original selector TDD provenance plus measured quality, connected scale, business value and learning transfer. Overall is AMBER; execution authority remains false.

- `tdd-red.json` and `tdd-red.txt`: the nine new matrix tests were saved before the module existed. The failure is explicitly a missing implementation, not a safety incident. The recorded test and protocol hashes match the versions in the final run.
- `schema-comparison-red/`: the first complete run passed 66 tests but reported a schema mismatch. The checker omitted the published JSON Schema dialect metadata from its comparison; the runtime contracts themselves had not changed. This real checker defect and its full report are retained.
- `schema-tdd-red.json` and `schema-tdd-red.txt`: three additional schema-comparison tests failed before their helper existed. They cover the required dialect and contract differences.
- `final/`: after correcting the comparison, all 69 tests and engineering gates passed. `matrix.json` records exact source hashes, timestamps, outcomes and artifact hashes; `tests.txt` and `document-experiment.json` retain the underlying results.

No frozen workload cases, references, protocol or original selector/verifier implementation were changed. The authored comparison still gives the fixed GPU more accepted outcomes than adaptive selection. No new model calls, deployment or learning promotion occurred. These are locally recorded development observations, not independently attested chronology or proof that earlier work followed TDD.

Use `python -m sdavl.validation --output-dir runs/NEW-RUN --require engineering` to collect a fresh report. A stored GREEN describes its recorded source snapshot and does not establish current runtime health or product readiness.
