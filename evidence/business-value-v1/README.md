# Business-value evaluation v1 evidence (gate 3, offline synthetic)

Scope and interpretation: [protocol](../../docs/business-value-protocol-v1.md), [results](../../docs/business-value-results-v1.md). Everything here is authored synthetic data with zero model calls; no artifact authorizes execution.

- `red.txt`, `red.json`: pre-implementation RED — both modules missing, tests failing on import, with command, baseline revision and test/protocol digests. A first RED capture was refined (filler deadlines, ladder stub coverage, threshold-isolation denominators) and re-captured before any implementation existed; `red.json` records that sequence.
- `value-run-v1.json`: the complete retained measurement report — every level, arm, per-task row, counter, frozen threshold evaluation and computed status (RED). Produced by `.venv/bin/python -m sdavl.value_experiment --output evidence/business-value-v1/value-run-v1.json`; exit code 2 is the computed RED status, not a crash.
- `value-run-console-v1.txt`: console headline output of the same run.
- `green/`: fresh engineering matrix, full-suite test output and the unchanged frozen document experiment from `.venv/bin/python -m sdavl.validation --output-dir green --require engineering` at the final source state.
- `manifest.json`: hashes of all retained artifacts and verification that the RED source bindings match the committed RED-stage test file and protocol.

The measurement's RED status is a retained, honest result: the frozen cheap-first adaptive preference did not meet the benefit threshold and breached two harm thresholds in this authored world. It does not close, or close off, the gate 3 product stage, which requires live measured capability evidence. The frozen 20-case document experiment, fixtures, results and protocol are unchanged.
