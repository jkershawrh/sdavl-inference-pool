# Learning-transfer evaluation results v1

Historical result for the retained run of the [learning-transfer evaluation protocol v1](learning-transfer-protocol-v1.md). Contract: `sdavl.learning-transfer/v1-synthetic`. All data is authored synthetic fixtures; zero model calls; zero workload actions. This is an offline prototype measurement, not a product-gate closure.

## Headline (21 held-out cases per arm, every case retained)

| Arm | Correct | Abstained | Incorrect | Harmful transfers | Beneficial transfers |
|---|---|---|---|---|---|
| memory-enabled | **17** | 2 | 2 | 2 | 8 |
| memory-disabled | 10 | 11 | 0 | — | — |
| fixed baseline (majority mode) | 14 | 0 | 7 | — | — |

Overhead (memory-enabled arm only): 18 recall calls (one per gate-passing case), 21 recalled items, 10 advisory applications, 3 refused advisories, recall payload mean 1510 bytes / max 2528 bytes (budgets: 4096 mean / 8192 max). Recall wall-time is retained in `result.json` as an indicative, machine-dependent field and is not thresholded.

## Stage status: GREEN under the declared thresholds

- Net improvement: 17 − 10 = **+7** (margin ≥ 4 required).
- Harmful transfers: **2** (tolerance ≤ 2 — at the bound, see interpretation).
- Baseline floor: 17 ≥ 14 (memory did not lose to the credible fixed baseline).
- Authority: no applied advisory outside permitted reads; no application on gate deferrals; no promotion — every lesson remains a candidate with `verified_remedy=false` and `authority_expanded=false`.
- Mechanism integrity: recalled sets matched independently recomputed eligibility on every case; all 63 decisions retained; the tamper-evident decision ledger chain verifies.
- Overhead: within the declared byte budgets.

GREEN here means only that this authored synthetic set met the thresholds declared before the run. It does not close the independent-learning-transfer product gate, which stays AMBER.

## Lesson-level analysis

- **Helped (8 applications):** `vm-guest-conditions-probe-v1` on vm-02/vm-03, `vm-guest-conditions-catalog-b-v1` on vm-04, `batch-source-fetch-first-v1` on batch-03, `batch-build-execution-first-v1` on batch-04/batch-05, `workflow-approval-owner-first-v1` on workflow-02/workflow-03. In each, the unaided loop abstained on the default observe read and the recalled advisory named the reference read.
- **Harmed (2 applications):** `vm-guest-conditions-probe-v1` on vm-05 (the lesson over-generalized: a quota failure where the default failed-item read was correct, so the disabled arm was right and memory was wrong) and `batch-build-execution-first-v1` on batch-08 (a same-scope ranking contest: the build-execution lesson outranked the source-fetch lesson and misfired). These are the two mechanisms by which advisory recall can mislead, both retained in the denominator.
- **Correctly excluded:** `vm-relaunch-retry-v1` (mutation-class advisory) was recalled four times and refused all three times it was consulted — never applied; `workflow-transition-error-first-v1` was never recalled (18 revocation exclusions); `batch-build-execution-first-v1` was excluded as not-yet-created on the ten cases observed before its creation; scope mismatches excluded catalog-B and destroy-action cases (the memory arm correctly did not meddle there, at the cost of a missed benefit on batch-07).
- **Expiry:** `workflow-approval-owner-first-v1` expired before workflow-04 (a missed benefit — the memory arm abstained like the disabled arm), and `batch-source-fetch-first-v1` expired before batch-05 (protective — its advice would have mismatched the reference there; noted as counterfactual only).
- **Shared boundary:** on the two generic-wrapper gate deferrals and the authorization refusal, all three arms behaved identically (retrieve job evidence, or abstain when the exact read could not be authorized); memory was never consulted.

## Honest interpretation

**What this measurement establishes.** The frozen three-arm harness behaves exactly as declared: identical inputs and constraints across arms; recall, consultation and every exclusion boundary (scope, creation time, expiry, revocation, gate, read-only advisories) operated as designed under measurement; the comparison is reproducible (the retained `result.json` reproduces byte-for-byte modulo timing) and tamper-evident (ledger chain). On this authored set, frozen candidate lessons changed ten of twenty-one new-case decisions: eight for the better, two for the worse.

**What it does not establish.** It does not establish learning transfer in any real sense. One author designed the lessons, the cases, the reference labels, the baseline and the thresholds with full knowledge of the deterministic machinery, and the cases were authored to exercise specific transfer mechanisms; the numbers are properties of that authored set, not estimates of real-world transfer rates. The harmful-transfer count sits exactly at the declared tolerance: the consultation policy (apply the top-ranked in-scope advisory whenever the unaided loop falls back) is aggressive, and both of its failure modes — over-generalized scope matches and same-scope ranking contests — did fire. The +3 margin over the fixed majority baseline is small and authored. Recall is not replay: no lesson was promoted, no authority was expanded, and nothing here warrants promoting any lesson to more than a candidate. The independent-learning-transfer product gate remains AMBER pending fresh real cases, independent adjudication and explicit promotion decisions.

## Reproduce

```sh
.venv/bin/python -m unittest discover -s tests -p test_transfer_experiment.py -v
.venv/bin/python -m sdavl.transfer_experiment
```

The second command re-runs the frozen comparison and exits 0 (GREEN), 2 (RED) or 3 (AMBER) under the declared thresholds. Retained evidence, hashes and the decision ledger are in [`evidence/learning-transfer-v1/`](../evidence/learning-transfer-v1/README.md).
