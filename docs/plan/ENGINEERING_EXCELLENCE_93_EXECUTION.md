# Engineering Excellence 9.3+ execution ledger

Scope and pass criteria: [frozen rubric](ENGINEERING_EXCELLENCE_93_RUBRIC.md).
Status: IN PROGRESS / NOT QUALIFIED. No numerical maturity score is asserted.
No adoption or public release performed.

## 2026-11-29 — prepared characteristic-quotient pilot (A07/A08)

Preregistered [protocol](../../benchmarks/mathematics/PREPARED_QUOTIENT_PILOT_V1.md),
commit ea46c7495289549007e841fe0a9bc43de51ccf7c. Baseline engine
83eaa22ca43f651ddabb8ebc3aaf843c70e7ab85. Immutable producer and separately
constructed independent consumer reuse exact base/degree weights. The
producer uses scaled Gaussian-integer recurrence; the consumer checks the
disk, independently evaluates annihilation by matrix Horner and constructs
binomial modular weights. Cached context is local, trusted in-process state,
never an input to a remote verifier or serialized proof; no global cache.
One-shot APIs and v1 schema unchanged. Setup is not approval. Each request
must independently check its coefficient identity and norm witnesses. Fixed
degree; reuse other degree/base/witness is rejected; signed-zero identity
retained. Wire bindings are fresh; caller must not concurrently mutate a
report during its verification. Arithmetic exhaustion does not certify.

Use:
```python
from dexted_dsp.experimental import (
    prepare_quotient_matrix, prepare_quotient_verifier,
)
a = [[0.75, 0.125], [0., 0.75]]
b = [[[0.125]], [[0.25]], [[0.5]]]
producer = prepare_quotient_matrix(a, degree=2)
report = producer.bound(b)
# The caller supplies its expected base, not the base read from the proof.
checker = prepare_quotient_verifier(a, report, degree=2)
assert checker.verify(report, b)
# Reuse for another degree-2 coefficient sequence.
```

Executed on Linux x86_64 Technobot, Python 3.12.3. Each batch includes 8
distinct polynomial requests, fresh preparation, serialization, parsing and
independent checking. 3 cohorts x 2 methods x 30 retained trials = 180 batch
times (1,440 timed requests). First call and 3 warmups separate. All 24
distinct input proofs match the frozen old source byte-for-byte, zero
observed failures. Process RSS includes runtime and untimed cross-checks.

| Base / coefficient dim / degree | Old p50 ms | Prepared p50 ms | p50 reduction | p95 reduction | p99 reduction | RSS KiB old/prepared | Batch proof bytes (both) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1/1/8 | 7.1095 | 3.5187 | 50.51% | 54.93% | 55.49% | 24064/22656 | 10102 |
| 2/2/8 | 22.7836 | 13.6230 | 40.21% | 40.45% | 39.58% | 22656/22528 | 24185 |
| 3/2/6 | 30.3339 | 15.7619 | 48.04% | 45.57% | 46.06% | 22528/22528 | 24967 |

[Raw trials, provenance and source hashes](../../validation/matrix_quotient/20261129-prepared-pilot.json).
[Matrix test log](../../validation/matrix_quotient/20261129-prepared-matrix-tests.log):
23 passed. [Python regression log](../../validation/matrix_quotient/20261129-prepared-regression.log):
258 discovered, 230 passed, 28 skipped, no failures. Missing native shared
library, optional SymPy and delegated cgroup prerequisites are not claimed
passed; see skip reasons in raw log. Native source not changed. Internal
tests cover distinct independent recurrence, concurrent calls, signed-zero
identity, stale/tampered witnesses, wrong degree and fresh returned wire.

Interpretation: supports a structural repeated-base reuse hypothesis. No
public-library performance claim (FLINT/SymPy not installed on this host),
no RSS reduction claim, no independent external validation, no A15/A16
qualification. N=8 pilot is not the required N=32/128 experiment. The prior
F03e unfavorable FLINT measurements remain intact. No minimal polynomial,
native matrix checker or hybrid matrix selector yet. Constant 2 remains off.

## Outstanding gates
- A: independent review, exact minimal-polynomial proof, native C++20 matrix
  producer/checker, hybrid selector; fair reduced/prepared public baselines
  and complete 30-trial N=32/128 evidence with equal upper quality.
- B: historical Linux delegated charged-memory proof retained; Windows Job
  Object, actual cross-platform faults, LeakSanitizer, broader adversarial
  fuzzing and 24h x3 / 72h x1 not yet established.
- C: historical clean three-OS installs retained; reproducible hashes,
  offline hashed lock, ABI migration, SBOM, provenance and independent
  rebuild qualification not yet established. No public distribution.
