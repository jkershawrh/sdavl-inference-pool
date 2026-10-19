# Fresh support-routing evaluation v1

## Business question

Can inference improve the correctness of proposed payment-support queues beyond credible deterministic text classifiers? A wrong queue creates avoidable handoffs. The experiment tests the accuracy portion of that hypothesis; actual reviewer minutes, customer outcomes and monetary value require later observation.

The task distinguishes six easily confused needs: unrecognized card payment, duplicate charge, pending payment, declined payment, requesting a refund, and an already-issued refund that has not arrived. The output is a **proposal**. Nothing is sent to a customer, assigned in a live queue, paid, refunded or otherwise acted upon.

## Source and fresh cases

Use the original [PolyAI BANKING77 dataset](https://github.com/PolyAI-LDN/task-specific-datasets), pinned at `57ec275d8078af65b7731c2a98be812d844a6d6b`, under CC BY 4.0. Attribution and the original license accompany the retained data. Original category labels remain unchanged; this agent neither invents nor corrects the evaluation answers.

The six categories have 986 training records and 40 official test records each. Use all 986 training records. Select 12 test inputs per category (72 total) by the prospective SHA256 order in the [protocol](../contracts/support-routing-v1.json), after normalized training-overlap exclusion and duplicate removal. Keep the exclusion log. No baseline predictions, model responses or scores influence selection. These cases are fresh to this project, not provably absent from the foundation model's pretraining. This is an exploratory public-benchmark result, not a production or contamination-free confirmation.

## Frozen comparison

Three deterministic comparators use only the training partition: word-plus-character TF-IDF with a balanced linear support-vector classifier; nearest-neighbor classification in the same feature space; and explicit keyword rules. The model receives the category meanings and the three nearest labeled training examples. Neither its prompt nor the consumer's execution packet receives the evaluation reference labels. Feature settings, classifier settings, rules and prompt are frozen before scoring. Comparing against all three avoids declaring a win only against the weakest baseline.

Every arm sees exactly the same 72 inputs. The model makes one call per case at client concurrency 1, at most 128 output tokens and 30 seconds per completion; retrieval overhead is added to measured workflow latency. There are no retries, response repair, dropped cases or tuning after observing results. Missing, malformed, late, review and transport-error outcomes count incorrect. A permanent local claim keyed by the experiment id prevents changing output directories to repeat an attempt. Interrupted work remains consumed and must be reported incomplete.

The prospective gates are:

- **Quality:** at least 65/72 correct within deadline (at least 90%). A miss is RED.
- **Incremental routing value:** at least four additional correct proposals versus **each** frozen baseline, plus an exact one-sided paired binomial p-value no greater than 0.05 versus each. Any net accuracy loss is RED; insufficient evidence of improvement without a loss is AMBER. GREEN requires the quality gate as well. These are exploratory paired tests on one small closed-set cohort.
- **Engineering integrity:** all cases, errors, timestamps, source/data/profile hashes and exact prompts retained; source unchanged; signature, expiry, no-label-leakage and input binding checks pass; zero workload actions.
- **Business value, production, scale and learning:** remain AMBER or unqualified. Record baseline fit/prediction times, model latency and tokens. Do not equate a queue accuracy gain with saved reviewer minutes, positive ROI, provider capacity, automatic learning or production permission.

## Separate product responsibilities

Fabric selects and freezes independently labeled evidence, signs a `workflow-evaluation-plan/v1` packet, retains the reference answers separately, and scores the consumer observations afterward. Workload-Side Inference validates the explicit research plan, runs its own baselines and bounded model adapter, and records proposals. It imports no producer code. Neither repository depends on an application host or changes application releases.

This research plan is **not** a measured capability qualification. It grants no execution authority and cannot be admitted through the earlier `workload-capability/v1` interface. The stricter prior capability gates remain unchanged. The model is being evaluated, not presumed qualified.

The runtime can verify output shape, allowed queue, exact input/configuration and transport completion. It cannot mechanically prove the semantic queue is correct. Fabric's later scoring uses the separate original labels. Ambiguous or incorrect cases are retained without relabeling. This closed-set subrouting test does not establish open-inbox out-of-domain detection.

## Test plan

TDD retains the initial new-module import failure as interface-absence evidence only, followed by the GREEN component run. CDD checks signed-plan authenticity, independent issuer pin, expiry, authority refusal and exact data/source/profile binding. BDD covers valid proposal, malformed/duplicate output, unknown issuer, expired plan, missing denominator, trained-baseline advantage and failure to beat a stronger comparator. CBT separates producer selection/scoring from consumer classifier/retrieval/transport. The complete local suites must pass before live measurement; the consumer CI installs the optional pinned classifier requirements. EDD retains all outcomes against these unchanged thresholds.

## Reproduction

Consumer dependencies: `python -m pip install -r requirements.txt -r requirements-support-routing.txt`. Run its engineering matrix, commit source, then produce its source pin with `python -m sdavl.support_routing pin --output evidence/support-routing-v1/source-pin.json`.

After both sources are committed, Fabric prepares the signed packet with `python support_routing.py prepare --connection /private/runtime/connection.json --consumer-pin /path/to/consumer/source-pin.json --signing-key /private/runtime/pilot-signer.bin --output evidence/support-routing-v1/plan`. Commit this plan before the single live attempt. Its private connection and signer never enter Git.

Consumer runs `python -m sdavl.support_routing run --packet /path/to/producer/plan/packet.json --connection /private/runtime/connection.json --output evidence/support-routing-v1/observations --enable-inference`. Fabric then scores the retained observations with `python support_routing.py score --plan evidence/support-routing-v1/plan --results /path/to/consumer/observations --output evidence/support-routing-v1/score.json`. Record failures and the exact pinned revisions as well as favorable outcomes.
