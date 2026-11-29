# Mathematics-first execution ledger

This ledger tracks execution of [the master plan](MATHEMATICS_FIRST_95_MASTER_PLAN.md).
Implementation status and qualification status are separate. No achieved 9.5/10
score is asserted.

## 2026-11-29 — baseline freeze

Baseline source: `712ec90dbb44acfda116c9c209e784963b21adbc`.
The [measurement protocol](../../benchmarks/mathematics/PROTOCOL.md) is frozen
before optimization measurements. Original historical evidence is preserved.

Executed on the baseline:

- `PYTHONPATH=src python -m unittest discover -s tests -v`: 104 tests passed.
- The unchanged 64-case exact SymPy holdout: 25 verified passes, 39 exact gain
  failures, zero UNKNOWN and zero mismatches. This is synthetic data.

Evidence: [baseline manifest](../../validation/mathematics_first_20261129/baseline/manifest.json),
[unit-test log](../../validation/mathematics_first_20261129/baseline/python_tests.log),
[holdout results](../../validation/mathematics_first_20261129/baseline/oracle_holdout64.json).

## Work in progress

| Area | Current state | Required next evidence |
|---|---|---|
| A01/A08 native arithmetic and FP64 | Implementing | exact differential, fallback and sanitizer runs |
| A02/A03 prepared factor/product tree | Implementing | exact scale preservation, cache identity, update tests |
| A04/A05 hybrid exact positivity | Implementing | boundary witnesses, independent checker, symbolic oracle |
| A06/A07 portable proof and native checker | Planned | schema fixtures, tamper tests, independent consumers |
| Operational P0 | Implementing | bounded CLI snapshot, timeout cleanup and recovery |
| B01-B04 matrix engine | Research | certified enclosures and pinned theorem review |

## Qualification gates

M0 is partially executed for the local synthetic development protocol. The
full representative corpus, external host matrix and scoring rubric remain
open. M1-M7 and the existing industrial G0-G7 are not approved. In particular,
external mathematical review, authorized production coefficients, three
independent external integrations, independent hardware reproduction, and
24/72-hour soak evidence are not available in this baseline run.

An AI-authored implementation or review cannot approve those external gates.
