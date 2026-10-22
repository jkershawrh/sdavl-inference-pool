# Engineering validation rubric v2

Protocol declared before implementing the matrix command on 2026-10-14. It supplements, and does not modify, the frozen document-workload v0.2 protocol or its outcomes.

## Question and acceptance criteria

Can the repository report scoped engineering checks without presenting passing synthetic tests as product qualification?

The new command must discover and run the complete local unittest suite, retain its output, verify published schemas against their runtime models, and run the frozen document comparison. It must retain all 60 case/arm rows, reference the frozen manifest and capture hashes of relevant source, tests, contracts, fixtures, dependencies and this protocol before and after the run. A source change during collection is RED. Reports are written only to a new directory.

The machine-readable definition is `contracts/engineering-rubric.json`. Each row declares its methods, scope and required checks. Required False is RED; all required checks exactly True is GREEN; missing, skipped or non-boolean checks are AMBER. RED dominates AMBER, which dominates GREEN. Empty gates cannot pass. Component coverage uses declared test-class prefixes and minimum counts; the full-suite gate additionally includes newly discovered tests. Counts guard against accidental loss, not semantic adequacy.

Test these rules before implementation: all three colors, failed-check veto, empty/incomplete input, boolean strictness, invalid or duplicate gate definitions, separation of engineering from product scope, unchanged execution authority, empty/skipped/failed component runs, and refusal to overwrite a retained run. These are the falsifiers for the matrix implementation. The initial missing-module failure must be labeled as such, not as an observed runtime safety failure.

## Current scope and gaps

- The original selector's historical test-first claim is now **RED**: a [recovered task-history audit](selector-history-audit.md) shows implementation before the test file and a passing first test command. The sequence predates the explicit TDD request. Earlier reports correctly retained AMBER when the sequence was unknown; they remain unchanged. The collector binds the retained audit by digest and returns False for this contrary evidence, or unknown if it is missing/changed. It has no route to manufacture a historical pass. New changes' actual RED/GREEN sequences remain separate; the owner-approved legacy exception is now recorded in rubric v2. Its historical row remains RED and visible, with `required_for_overall: false` only when the pinned approval and unchanged contrary history validate. A separate required process row checks that boundary. No other gate can use the exception.
- CDD checks cover strict request/capability/availability boundaries and published-schema consistency. They do not establish compatibility with a live external producer.
- BDD checks exercise the frozen 20 scenarios and three policies. For example: given private work with only a public pool available, when selecting, then defer; given an unsupported answer, when verifying, then reject it. `fixtures/document-review/cases.json` and `expected.json` bind these assertions. An expected rejection is a successful guardrail check, not successful task completion.
- CBT reports selector, verifier, operational-contract and memory tests separately. Components remain in this repository; no service integration is introduced.
- The [local admission protocol](admission-protocol-v1.md) adds its own engineering gate and retained test-first evidence. It checks a dedicated single-host budget with synthetic qualification records, including actual competing local processes. It neither collects model-serving scale measurements nor promotes the connected-scale product gate.
- The [optional clause adapter](clause-adapter-protocol-v1.md) has a separate component gate for request/reference/profile/deadline binding and review-versus-completion accounting. It uses authored fixtures and the unchanged selector. It imports no live producer qualification.
- EDD compares adaptive, fixed CPU and fixed GPU on the same authored cases. The fixed GPU's stronger result stays visible. It is development evaluation, not independent model-quality evidence.
- Measured model quality, business value, connected scale and learning transfer remain **AMBER**. There is no new live inference, deployment, model training or automatic promotion in this change.

## Running and interpreting the report

Run `python -m sdavl.validation --output-dir runs/NEW-RUN`. Exit 0 means all required rubric rows GREEN; 2 means a required RED; 3 means AMBER. The current full matrix is expected to be AMBER because product evidence remains missing. `overall_including_excepted_history` retains RED. The process GREEN describes the approved exception boundary, not a historical TDD pass. `--require engineering` gates only engineering rows while still writing and printing the complete matrix, including process and product gaps. CI uses this engineering scope; its success must never be called product qualification.

The run directory retains `matrix.json`, `tests.txt` and `document-experiment.json`. The matrix includes observations, provenance and artifact hashes. Data are locally collected, not independently attested. Current checks are recomputed, not imported from a previous GREEN. Process/product rows without collectors cannot turn GREEN by changing their labels. Adding a new measured gate requires an explicit protocol, collector, tests and review of its scope.

### Unittest outcome integrity repair (2026-10-18)

The collector now starts every discovered parent test as unknown and observes actual unittest start, stop and outcome callbacks. Passing subtests do not establish parent completion. A failed or errored child marks its parent False, which vetoes the relevant component and the full-suite check. A skipped child marks its parent unknown. Parent skips and expected failures likewise remain AMBER; unexpected successes are RED. A later success callback cannot erase an earlier failure or skip.

Class and module fixture errors are attributed to their discovered descendants, including tests a setup error prevented from starting. An unsuccessful result always vetoes `all_tests`, even when an error is not a discovered test ID. If an unsuccessful event cannot be attributed to a known parent or fixture ancestor, every component conservatively loses its passing verdict because the affected scope is unknown. Unrelated components retain their own observations when the failure scope is known.

Inventory completeness requires a nonempty unique discovered plan, exactly those parent identities starting and stopping once, and an agreeing runner count. Equal counts with substituted tests cannot pass. An incomplete inventory cannot produce a passing `all_tests` observation, and the required inventory-integrity gate is RED. The report retains `test_inventory` (planned, started and stopped IDs plus runner success) and `test_events` (actual parent, child and fixture outcomes) alongside `test_outcomes`. Subtest and fixture event IDs are retained separately from the parent-test denominator.

Regression probes run real unittest suites against disposable synthetic collector roots, covering normal success, passing/failing/errored/skipped children, parent failures/errors/skips, expected failures, unexpected successes, class/module fixture errors, unattributable errors, unfinished parents, and missing, duplicate or substituted identities. Their collector discovery is replaced only inside each isolated probe to avoid recursively running the full suite. Earlier retained matrices and their historical claims are unchanged; rerun the collector to obtain observations for the repaired source.

These checks measure the behavior of trusted local development tests. They do not sandbox hostile code, authenticate a same-user report, prove semantic test adequacy, qualify live workloads or grant execution authority. A process that terminates before collection finishes has no newly completed matrix; use a fresh output directory for any retry.

## Next evaluation gates

Before live quality or value claims, preregister a fresh independently labeled corpus, credible baselines, risk and benefit thresholds, all-case reporting and adjudication. Before scale claims, declare workload mix and load points, then measure quality, accepted completion, tail latency, admission races, fairness and interruption/recovery under actual load. Before learning claims, compare memory-enabled and memory-disabled decisions on new cases, retain counterexamples and require explicit promotion, expiry and revocation rules. These are independent gates; success in one does not promote another.
