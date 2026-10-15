# Approved original-selector legacy exception

The owner approved both prepared decisions with “yes let's do both” on 2026-10-14 (America/Chicago). `decision.json` records the scope without changing the recovered history. Six new component tests failed before implementation (`red.txt`, `red.json`); the full validation now passes 102 tests.

Matrix v2 keeps the historical RED row visible and explicitly excepted from required aggregation only when the approval and contrary history both validate. Product gates are unchanged and remain AMBER. Missing or changed evidence restores the blocking history. The process GREEN covers this exception boundary, not all historical or future development. CONTRIBUTING requires retained test-first evidence for each subsequent behavior change. No execution authority is granted.

`green/` retains the complete matrix, test output and original 60-row authored comparison. Old matrices are unchanged.
