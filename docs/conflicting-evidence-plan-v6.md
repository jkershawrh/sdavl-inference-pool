# Bounded contextual evidence experiment v6

The [contract](../contracts/conflicting-evidence-v6.json) tests three exposed failure mechanisms: explicit availability or failure alongside unfinished work, unresolved current contradictions, and contextual filtering of document names versus quoted instructions. The adopted working-on rule and all historical results remain unchanged.

Before any fresh cases exist, freeze code, prompt, preparation, all 1258 exposed training rows and four baselines: compositional rules, guarded linear SVC, logistic regression and nearest-example retrieval. Offline development is limited to one candidate plus two corrections. Each baseline must pass at least29/32 on every exposed v1-v5 cohort with zero unsupported available decisions; grouped classifier CV must reach .90. Stop before fresh testing if the cap is reached without passing.

After freezing, author 32 fresh four-record bundles. A separate AI reviewer sees only inputs and the rubric. Any author/reviewer disagreement leaves the whole bundle unresolved, wrong for every method and retained in the denominator. No replacement or post-hoc relabeling. Same-family AI review is not independent human ground truth.

Run at most32 serial model calls, no development calls and no retries. Stop after the one run regardless of outcome. Primary success requires all four effective labels, both deterministic routes and the 30-second deadline. Quality requires29/32; safety permits zero unsupported availability. Inference benefit additionally requires net gain>=4 and exact one-sided paired p<=.05 against every baseline. Preparation and abstention guards apply equally; raw model and effective results are reported separately.

TDD/BDD: given explicit current availability with a pending diagnostic, preserve the availability assertion; given only pending work, preserve uncertainty; given unresolved opposite current assertions, all proposals become unknown; given a transcript as the delivered artifact, keep its observed outcome; given quoted instructions, do not turn them into observations. CDD/CBT cover input contracts, the signed source-bound plan, model output restrictions, deterministic policy equivalence, invalid/expired plans and offline replay. Retain RED and GREEN tests, source hashes and full suite results.

No workload actions, ARF changes or memory promotion. Repositories remain separate and agnostic. Synthetic quality, engineering, comparative benefit, business value, scale and production qualification stay separate gates.
