# Cascade selective repair v2 — evidence map

One bounded fresh run completed: Cascade 32/32 using 20 calls; always-LLM 31/32 using 32 calls. Zero unsupported available routes, zero policy violations and zero paired retention losses. All gates are scoped; production, scale, learning and business value remain AMBER.

## Review order

1. `preimplementation.json` and the versioned protocol/contract: declared bounds.
2. `tdd-provenance.json`, actual RED logs, correction logs and `tdd-completion.json`: test-first sequence. The original producer v1 gap is preserved in v1.
3. `baseline-freeze.json`: 1,514 exposed training rows, grouped CV and seven-cohort development gates; no fresh data.
4. `component-review.json` and `candidate3-component-output.json`: independent review, 26 passing offline probes and exact reviewed source hashes. The review pins include tests/docs in addition to runtime source.
5. `precase-freeze.json`, `authorship.json`, and `review-provenance.json`: source freeze before case authorship; separate blinded AI review before predictions. Fabric holds author answers, raw review and references. The consumer has the signed answer-free plan and raw observations.
6. `preexecution-checks.json`: 860 Fabric and 412 consumer tests plus 23 actual signed-plan controls, committed before live calls.
7. `fresh-score.json`, `independent-audit.json`, `offline-replay.json`, `interpretation-misses.json`, and `scoped-matrix.json`: complete denominator, safety, costs, failures and separate claims.
8. `iteration-pin.json` and `documentation-history-checks.json`: binding digests and unchanged historical artifacts.

## Offline reproduction

Use Fabric's configured Python environment for `cascade_selective_v2.py score` with its frozen plan and the consumer observation directory. `audit.py` recomputes counts with the standard library and no product imports. In the consumer environment, `replay.py` reconstructs all 512 baseline record predictions, retrieval, gate choices and model-response parsing with zero API calls; `controls.py` checks the actual signed plan. Their output writers are exclusive: preserve the recorded results and use a disposable copy/new output path for reproduction.

The new component tests are `tests/test_cascade_selective_v2.py` in each repository. Consumer test-first replay against the old implementation uses `CASCADE_V2_MODULE=sdavl.cascade_selective` and `CASCADE_SEMANTIC_MODULE=sdavl.contextual_evidence_v6`; producer uses `CASCADE_PRODUCER_MODULE=cascade_selective`. These deliberately reproduce failures and do not change v1 history.

The live run claim is consumed. The fixed stopping point is reached, with 52 total calls and no retries or post-fresh tuning. This evidence does not authorize an additional run or any workload action. Repositories stay separate and agnostic; ARF and the public Cascade checkout were unchanged.
