# Portable document pilot v1: qualification failed

Measured October 19, 2026. **RED: 18/24 responses correct (9/12 at each client load of 1 and 2), against the frozen requirement of 12/12 at each load.** No retry, response repair or denominator change occurred. The deterministic baseline passed 12/12 unique documents.

At both load levels, the model wrongly extracted a document missing its date, selected one of two order identifiers, and copied an impossible calendar date. Those six responses remain in the evidence. The measured sample p95 was 5,984 ms at concurrency 1 and 8,664 ms at concurrency 2; the failed quality gate makes neither point eligible for consumer selection.

The consumer independently authenticated the signed failed packet and **abstained without any model call**. All 12 execution documents remain unsent to the target model. Offline controls refused altered evidence, an unknown issuer, expiry and revocation. [Retained audit](../evidence/portable-workflow-v1/failed-qualification-audit.json).

This falsifies the v1 proposal that this model/procedure can reliably both validate and extract this authored grammar under the declared gate. It demonstrates the evidence boundary refusing a failed qualification; it does not establish successful end-to-end onboarding. No production data, workload actions or application-host integration occurred.

## Next experiment

A separately preregistered v2 will route exact malformed-input conditions to deterministic review before model access. Its model qualification will cover the narrower valid-input extraction task, with a new rubric/procedure and new fictional cases. The workflow must still handle all planned valid and invalid inputs correctly, retain explicit answer origin and zero calls on invalid inputs, and reject fabricated model answers. This is a changed system and scope, not a correction or passing regrade of v1. Broad model quality, hardware sizing, provider capacity and business value remain unestablished. The deterministic parser already suffices for this grammar.

The v1 producer code is pinned at `ea4b20ae8d0f9284ec1a8191a685e5b89a281989`, its committed freeze at `fd287cbc1888ac61d71f7e8ebc1b2c6cbe34a02a`, and the consumer refusal implementation at `b182e5c0dfd2664a93b687591ba8b302e21be7ff`. Use those revisions to inspect the historical procedure. Later code must not rerun or reinterpret this claimed attempt.
