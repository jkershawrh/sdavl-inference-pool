# Engineering and evaluation discipline

Use TDD, EDD, CDD, BDD and CBT together. EDD means **evaluation-driven development**. CBT follows the existing Fabric convention of independent component checks; its acronym expansion is not assumed. Contract boundary testing belongs under CDD as well as those component checks.

## Before changing behavior

1. State the business outcome and a falsifiable hypothesis. Define what result would contradict it. Declare baselines, measures, denominators, acceptance thresholds and stopping rules before evaluation. Separate development data from any fresh or held-out evaluation. This is EDD.
2. Define or revise the input/output contract, version, scope, invalid states and compatibility policy. Keep qualification, current availability, selection, authorization and verified completion distinct. This is CDD.
3. Describe observable behavior with Given/When/Then scenarios. Include success, refusal, missing evidence, stale/conflicting evidence, capacity shortage and failure recovery where relevant. Each scenario needs an executable assertion. This is BDD; a particular scenario framework is not required.
4. Add the meaningful failing test before implementation. Retain the command, initial failure, test-source digest and baseline revision. Confirm the failure concerns the intended missing behavior, then implement, retain the passing run and refactor under regression coverage. This is TDD. Do not manufacture historical RED evidence for existing code. Documentation-only changes need link/content checks, not artificial failing tests.
5. Identify affected components and test their boundaries independently: input adapter, selector, verifier, evidence handling and candidate memory. Add an integration scenario when their interaction changes. This is CBT. A full-suite pass alone does not demonstrate each component's external behavior.

## Complete a change

Run `python -m sdavl.validation --output-dir runs/NEW-RUN --require engineering` from the repository root using the pinned dependencies. The directory must not already exist. Inspect the full matrix, not only the exit code. CI runs the same command on pushes, including main.

Record the hypothesis, contract/version, scenario and test mapping, RED/GREEN artifacts where applicable, evaluation result, contrary cases and remaining AMBER gates. Preserve all planned cases, including refusals, errors, timeouts and review outcomes, in the denominator. Never edit frozen labels or thresholds to make a result pass; create an explicitly revised protocol and retain the previous result.

Business-value evaluations must include appropriate fixed or deterministic baselines under identical quality and authority boundaries. Measure acceptable completion within constraints, review effort and resources per accepted outcome. Numerical benefit and risk thresholds must be chosen before confirmatory runs; unset thresholds remain AMBER. Expected answer rejection can be GREEN for verifier correctness while the answer's task-quality result is RED.

## Color and scope rules

- **GREEN:** every required check has affirmative evidence for the declared scope and revision.
- **RED:** a required behavior, integrity check or declared safety bound demonstrably failed. One required RED vetoes the aggregate; do not average it away. The sole owner-approved original-selector legacy exception remains a visible RED row and never applies to subsequent changes or product gates.
- **AMBER:** missing, unrun, skipped, stale, uncertain, incompatible or insufficient evidence. AMBER is not a pass or permission to deploy.

Keep engineering correctness, process provenance and product validation separate. A synthetic GREEN does not qualify a model, workload population, live runtime, load level, business benefit or learning transfer. A stored report describes its recorded source hashes and time; rerun after relevant changes. Hashes bind files, not independent producer identity or truth. No grade authorizes execution.

See the [rubric and validation protocol](docs/engineering-validation.md). Keep operational captures, credentials and runtime memory out of Git; retain vendored licenses and source hashes. New workloads use the same generic selector and their own contracts and verifiers. No particular evidence producer or serving platform is required.

## Repository workflow

For this project, commit approved changes directly to `main` and push normally. Do not create PRs unless the owner asks. Fetch first, preserve concurrent changes, run relevant checks and never force-push main. Protected-branch rules still apply if configured later.
