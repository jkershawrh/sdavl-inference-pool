# Learning-transfer evidence (gate 4, offline synthetic stage)

Scope and interpretation: [protocol](../../docs/learning-transfer-protocol-v1.md), [results](../../docs/learning-transfer-results-v1.md).

- `red.txt`, `red.json`: baseline revision, command, digests and the actual missing-module RED before implementation (`sdavl.transfer_experiment` did not exist).
- `green.txt`: the 27 harness tests passing after implementation, with the retained result present.
- `result.json`: the retained frozen three-arm run (21 cases × 3 arms) with per-case decisions, lesson-level analysis, mechanism-integrity checks, overhead and the threshold-computed stage status (GREEN for this synthetic stage).
- `ledger.jsonl`: tamper-evident append-only ledger of all 63 arm decisions, written through `sdavl.loop.append` and chain-verified in the run.
- `full-suite.txt`: the complete repository suite (139 tests) passing with the new harness included.
- `validation/`: a fresh `sdavl.validation` run — engineering and process categories GREEN (the owner-approved legacy exception row remains visible), all four product gates including learning-transfer honestly AMBER.
- `manifest.json`: hashes of the retained artifacts.

The run's Git revision is the pre-commit HEAD; `result.json` `source_sha256` binds the exact implementation files exercised. All fixtures are authored synthetic data with zero model calls and zero workload actions; no grade authorizes execution or promotion. Keep older evidence unchanged.
