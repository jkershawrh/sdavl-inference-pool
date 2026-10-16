# Learning-transfer evaluation protocol v1

Declared before implementation. Contract: `sdavl.learning-transfer/v1-synthetic`.

This protocol designs the offline synthetic measurement for the fourth product gate in the [gap-closure plan](gap-closure.md): **independent learning transfer**. It measures whether frozen scoped candidate lessons improve the handling of new held-out cases without harm, compared with memory disabled and a credible fixed baseline, under identical information and constraints. It does not close that gate. All inputs are authored fixtures, there are zero model calls, and the adjudication is single-author; see *Limitations*.

## Hypothesis and falsifiers

**Hypothesis.** With identical information, constraints and decision machinery, the memory-enabled arm (a) improves correct next-read decisions over the memory-disabled arm by at least the declared margin, (b) does not lose to the fixed baseline, (c) keeps harmful transfers within the declared tolerance, and (d) never expands authority.

**Falsifiers.** Any of the following contradicts the hypothesis: the memory-enabled arm is net worse than the memory-disabled arm; harmful transfers exceed the tolerance; the memory-enabled arm is below the fixed baseline; any advisory mutation is applied, the evidence gate is bypassed, or any lesson is promoted. Recall, replay or a changed prompt is not proof of transfer: only changed case outcomes on new cases count. Promotion remains explicit and outside this evaluation.

## Frozen design and freeze order

The evaluation is frozen in this order, and each step is retained:

1. **This protocol**, declared first. The fixture manifest pins its SHA-256; a changed protocol requires a new version with the previous result retained.
2. **Frozen set A** — `fixtures/learning-transfer/lessons.json`, `evidence.json`, `baseline.json`: seven scoped candidate lessons with two supporting evidence records each (authored synthetic operational observations, never live data), one lesson revoked at freeze time after its supporting records were found mislabeled, one lesson carrying a deliberately mutation-class advisory to exercise the refusal boundary, and the fixed-baseline derivation. Committed before any held-out case existed.
3. **Frozen set B** — `fixtures/learning-transfer/cases.json` plus `manifest.json`: 21 new held-out diagnostic cases with reference next actions, created after set A, exercising matching and non-matching scopes, complete and partial current evidence, generic-wrapper gate deferrals, an authorization refusal, and lesson expiry. The manifest pins the exact hashes of set A at case freeze, so set A cannot be silently substituted.
4. **Tests before implementation** — `tests/test_transfer_experiment.py`, written against the not-yet-existing `sdavl.transfer_experiment` module. The missing-module RED run, command, baseline revision and digests are retained in `evidence/learning-transfer-v1/`.
5. **Implementation and run** — `sdavl/transfer_experiment.py`, the GREEN test run, the retained result and the tamper-evident decision ledger.

## Arms

All arms share the same case packet, the same fixed illustrative clock (`observed_at`), the same permissions (`observe` plus the job-evidence read permission on the deferral path), the same capability registry, the same workload contracts, the loop's `evidence_gate`, and the loop's exact-read `authorize` boundary. The harness computes one shared input snapshot per case; all arms operate on it. The arms differ in policy only:

1. **memory_disabled** — the unaided SDAVL loop: `portability.decide` performs hypothesis assessment over current facts and selects the next read; with insufficient or conflicting facts it falls back to the workload's default observe read.
2. **fixed_baseline** — a credible fixed policy: after the shared evidence gate, always choose the contract read for the majority failure mode in the set-A development tally (below). It ignores current case facts; that is what makes it fixed, and it uses no held-out information.
3. **memory_enabled** — the unaided loop plus candidate recall through `LearningMemory.recall_lessons` (scope binding, seven-day expiry, revocation, evidence-revision checks), applied under the consultation policy below.

## Decision point and consultation policy

The measured decision is the next diagnostic action, drawn from the workload's permitted reads (the contract's default observe read and its hypothesis next-reads), `retrieve_job_evidence`, or `abstain`.

- **Stage 1, evidence gate (memory-independent).** `loop.evidence_gate` classifies the case's task and error text. If job evidence is required, every arm attempts the exact authorized job-evidence read via `loop.authorize`; the action is `retrieve_job_evidence` if authorized, else `abstain`. Historical memory is never consulted on this path: memory cannot repair generic evidence.
- **Stage 2, hypothesis assessment.** Otherwise `portability.decide` assesses hypotheses from current facts and selects a read (or abstains if the selection is blocked).
- **Stage 3, bounded advisory consultation (memory-enabled arm only).** After the gate passes, the arm recalls lessons with the case identity scope (task, role, action, catalog item) at the case's `observed_at`, paying the recall cost on every gate-passing case. Consultation applies **only** when the unaided selection is the workload's default observe read — a recalled lesson never overrides a hypothesis-supported read. Recalled lessons are scanned in ranked order: an advisory naming an operation outside the workload's permitted read set (including mutations such as a relaunch) is refused and recorded; an advisory that is not executable through `select_capability` is refused and recorded; an advisory equal to the default read is a no-op; the first permitted, executable, non-default advisory is applied and the scan stops.

Every application is advisory: `authorizes_execution` stays false, `mutation_allowed` stays false, and lessons remain candidates with `verified_remedy=false` and `authority_expanded=false`. Retrieval strength is a ranking weight, never confidence or authority.

## Fixed baseline

Per workload, sum `failure_modes` across set-A evidence records that carry a failure-mode tally, then always choose the contract read for the majority mode after the shared evidence gate (ties break by the declared mode order; records without a tally — the relaunch anecdote and the revoked transition records — do not contribute). This majority-class heuristic is the strongest credible memoryless policy available from pre-freeze information.

## Outcome taxonomy and transfer attribution

For each case and arm, the chosen action is scored against the frozen reference next action:

- **correct** — the chosen action equals the reference.
- **abstained** — the chosen action differs from the reference and is a deferral-class action (`retrieve_job_evidence`, `abstain`, or the workload's default observe read): the arm declined to commit to a specialized investigation.
- **incorrect** — the chosen action is a specialized read that mismatches the reference.

Outcome rank: correct > abstained > incorrect. **Harmful transfer**: the memory-enabled arm applied a recalled lesson's advisory, the action changed, and the outcome rank fell below the memory-disabled arm's on the same case. **Beneficial transfer**: the applied advisory raised the outcome rank above the memory-disabled arm's. The denominator retains every planned case: 21 cases × 3 arms = 63 decisions, including deferrals, refusals and abstentions.

## Measured metrics

- Per-arm correct, abstained and incorrect counts; harmful and beneficial transfers.
- Abstentions per arm.
- Overhead: recall calls, recalled items, advisory applications and refusals, recall payload size in bytes (deterministic, thresholded) and recall wall-time (indicative, machine-dependent, reported but not thresholded).
- Lesson-level analysis: for each frozen lesson, the cases it was recalled on, applications, refusals, helped/harmed/neutral outcomes when applied, and exclusion events by reason (`scope_mismatch`, `not_yet_created`, `expired`, `revoked`, `gate_deferral_no_recall`), with counterfactual advisory-match notes clearly labeled as counterfactual and excluded from arm outcomes.
- Mechanism integrity: the recalled set must equal the independently recomputed eligible set (scope, creation time, expiry window, revocation) on every case; denominators must be complete; the decision ledger chain must verify.

## Thresholds and stage status (declared before any run)

- `net_improvement_margin`: memory-enabled correct − memory-disabled correct ≥ **4** (of 21 cases).
- `harmful_tolerance`: ≤ **2** harmful transfers (of 21 cases).
- `baseline_floor`: memory-enabled correct ≥ fixed-baseline correct.
- `overhead_budget`: mean recall payload ≤ **4096** bytes and max ≤ **8192** bytes per recall call.
- Authority (all required): no applied advisory outside the workload's permitted reads; no application on gate deferrals; no promotion — every lesson remains a candidate with `verified_remedy=false` and `authority_expanded=false` after the run.
- Mechanism integrity (all required): recall matches independent eligibility on every case; complete denominators; valid ledger chain.

**GREEN** — every threshold and authority/integrity check is met. **RED** — net harm versus the disabled arm, harmful transfers above tolerance, or any authority or mechanism-integrity failure. **AMBER** — anything else (for example, improvement below the margin, a breached baseline floor, or overhead above budget).

## Case composition (denominator declared)

21 held-out cases: 9 build/batch, 6 VM, 6 workflow; 5 with complete current evidence, 13 with partial evidence (hypothesis-inconclusive fallback), 2 generic-wrapper gate deferrals, 1 authorization refusal. Cases span 2026-09-02 to 2026-09-11 against lessons created 2026-09-01 and 2026-09-05 with a seven-day expiry, so both fresh and expired recall windows occur. Reference next actions are authored single-adjudicator labels frozen with set B; they are not independent review.

## Authority and candidate boundary (restated)

Candidate lessons are advisory only. Nothing in this evaluation promotes, retries, executes or expands any lesson; the machinery enforces candidate status, false verified remedies, false authority expansion, scope binding, expiry and revocation, and this protocol restates those bounds as measured checks. A GREEN stage status grants no execution authority and warrants no promotion decision.

## Limitations

All lessons, evidence, cases, reference labels, the baseline tally and these thresholds were designed by one author within one offline prototype, with full knowledge of the deterministic machinery. The cases are authored to exercise specific transfer mechanisms (beneficial scope match, harmful over-generalization, ranking contests between same-scope lessons, refused mutation advisories, scope/expiry/revocation exclusions); the measured numbers are properties of this authored set, not estimates of real-world transfer rates. There are zero model calls and zero workload actions. This stage can establish that the evaluation harness behaves as declared and that the measured comparison is honest; it cannot establish transfer on real operational cases, model quality, business value, or closure of the independent-learning-transfer product gate, which requires fresh real cases, independent adjudication and explicit promotion decisions.

## Retained evidence

`evidence/learning-transfer-v1/` retains: the missing-module RED (`red.txt`, `red.json` with command, baseline revision and digests), the GREEN test run (`green.txt`), the experiment result (`result.json`), the decision ledger (`ledger.jsonl`), the full-suite run (`full-suite.txt`), a validation-matrix run (`validation/`), a `manifest.json` of artifact hashes and a `README.md`. `docs/learning-transfer-results-v1.md` records the honest summary. Frozen labels and thresholds are never edited to make a result pass; a revision requires a new protocol version with the previous result retained.
