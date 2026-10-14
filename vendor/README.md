# Cascade snapshot attribution

`cascade_compression/` contains 20 unchanged Python modules from the local Cascade proof implementation associated with [jkershawrh/cascade-production-proof](https://github.com/jkershawrh/cascade-production-proof). That work derives from [andrew-jones/cascade-compression](https://github.com/andrew-jones/cascade-compression).

The source working tree contained changes relative to its base commit. `provenance.json` records that fact, the base revision and SHA-256 hashes of the exact frozen modules. A base commit alone is therefore insufficient to reconstruct this snapshot. No claim is made that this tests or qualifies the current public Cascade release.

The included snapshot retains its Apache License, Version 2.0 in [CASCADE_LICENSE](CASCADE_LICENSE). Existing source notices are retained. This attribution does not select a license for the new SDAVL application code.

SDAVL imports this snapshot through `sdavl/__init__.py`. The offline demonstration uses memory retention and recall only; the presence of other vendored modules does not mean that their routing or infrastructure features are exercised or qualified here.
