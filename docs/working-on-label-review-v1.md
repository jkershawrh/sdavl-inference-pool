# Review: what does “working on” establish?

**The user delegated the decision to an independent LLM judge. All 14 disputed labels are adjudicated unknown for future protocols. No fresh testing has started.**

The earlier rubric labeled each statement below **up**. The blinded judge recommends **unknown** for future evaluations: it establishes activity but does not independently establish completed success or current availability. “Without reporting any error” also does not prove completion.

This is a prospective AI adjudication under the user’s delegated review. All historical labels, training and results remain unchanged. The [decision and provenance](../evidence/qualifier-preservation-v1/adjudication-decision.json) retain the judgment, uncertainty and blinding. Explicit current availability is sufficient for up even when a separate diagnostic is unfinished; a completed test is not universally required.

## Adjudicated future labels

1. **v3/context-15/r3** — historical **up**; adjudicated **unknown**
   > The equipment-calibration service is working on the fresh retest.

2. **v3/context-23/r3** — historical **up**; adjudicated **unknown**
   > The grant-application service is now working on my fresh submission.

3. **v4/predicate-01/r1** — historical **up**; adjudicated **unknown**
   > The loading-bay service is working on this morning’s fresh booking check.

4. **v4/predicate-05/r1** — historical **up**; adjudicated **unknown**
   > The warehouse-map service is working on the latest location inquiry.

5. **v4/predicate-07/r2** — historical **up**; adjudicated **unknown**
   > The shipment-trace service is working on the repeat query now.

6. **v4/predicate-09/r3** — historical **up**; adjudicated **unknown**
   > The reservation-audit service is working on the current audit request.

7. **v4/predicate-13/r3** — historical **up**; adjudicated **unknown**
   > The room-capacity service is working on the latest occupancy check.

8. **v4/predicate-15/r2** — historical **up**; adjudicated **unknown**
   > The expense-upload endpoint is working on my new submission now.

9. **v4/predicate-17/r4** — historical **up**; adjudicated **unknown**
   > The order-routing service is working on the latest operator retest.

10. **v4/predicate-21/r3** — historical **up**; adjudicated **unknown**
   > The safety-training endpoint is working on this new lookup.

11. **v4/predicate-25/r4** — historical **up**; adjudicated **unknown**
   > The fuel-card service is working on this fresh lookup without reporting any error.

12. **v4/predicate-27/r1** — historical **up**; adjudicated **unknown**
   > The supplier-contact endpoint is working on the current lookup.

13. **v4/predicate-29/r3** — historical **up**; adjudicated **unknown**
   > The leave-balance service is working on the current balance request.

14. **v4/predicate-31/r2** — historical **up**; adjudicated **unknown**
   > The stock-count endpoint is now working on the new recount request.

## Contrast cases

- **Up:** “The current lookup completed and returned the requested valid record.”
- **Down:** “The current request ended without returning the required record.”
- **Unknown:** “The service is working on a queued batch; completion is still pending.”

The ten existing “working on” records with explicit repair, pending work or missing results already have unknown references. Their exact wording is preserved in the [review data](../evidence/qualifier-preservation-v1/label-review.json).

## Fixed stopping point

This checkpoint fixes qualifier preservation, runs offline checks on exposed records, and stops after the delegated label review. It creates zero fresh cases and makes zero workload inference calls. One LLM judge context and a clarification were authorized separately by the user. It permits at most two implementation corrections after the initial candidate and retains failures. A future experiment must bind the adjudicated interpretation rule explicitly, freeze its own sources and criteria, obtain independent review, and declare a finite case/call budget before any fresh prediction.

Policy stays deterministic. Repositories remain separate and agnostic. ARF is untouched.
