# Local admission evidence

Scope and interpretation: [protocol](../../docs/admission-protocol-v1.md), [results](../../docs/admission-results-v1.md).

- `red.json`, `red.txt`: baseline revision, unchanged initial test/protocol digests and actual missing-module RED before implementation.
- `implementation-check.txt`: the first implementation's 21 passing component tests.
- `storage-red.json`, `storage-red.txt`: two subsequent runtime failures with command and test/source hashes.
- `implementation-before-storage-fixes.py.txt`: exact implementation exercised by the initial 21-test GREEN and the two storage regressions. It is historical evidence, not an importable runtime module.
- `green/matrix.json`, `green/tests.txt`, `green/document-experiment.json`: fresh 92-test engineering GREEN, unchanged 60-row authored experiment, all process/product unknowns and exact source/artifact hashes.
- `manifest.json`: hashes of retained evidence and verification of the RED source bindings.

The GREEN report's Git revision is the pre-commit HEAD; its source hashes identify the tested working files. These locally recorded artifacts are not independently attested. There were no live model calls, and no grade or record authorizes execution. Keep older evidence unchanged.
