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


## 2026-11-29 — reproducible Python package builds (C05/C07/C12/C13/C15)

[Protocol and lock](PYTHON_DISTRIBUTION_REPRODUCIBILITY_V1.md);
[adverse result and preregistered fix](PYTHON_DISTRIBUTION_REPRODUCIBILITY_FIX_V1.md).
Initial raw sdist hashes differed and rebuilt wheels had mode metadata
differences; this failure remains archived. In-tree PEP 517 backend
canonicalizes archive metadata only when SOURCE_DATE_EPOCH is explicitly
supplied, preserving files/content and executable intent. Ordinary build
mode otherwise delegates to setuptools unchanged. Six hashed build-tool
wheels are locked. No registry publishing.

Intermediate candidate a3dc08a7c4c7e238f6844905741f718f6c2b99b0:
two clean builds and sdist rebuilds passed byte equality, both installed
smokes passed. Repository layout allowed the in-tree backend in follow-up
18e1e4680f568b6ff943d2fdd173682113a7a3f4. The layout checker rejects a
linked worktree's .git file; clean ordinary clone passed. Repeated the full
protocol on that exact final source. Both wheel hashes and both sdist
hashes identical; both sdist-rebuilt wheels equal to both direct wheels.
Two clean offline installs, installed API/CLI checks passed. Archive
canonicalization tests 5/5, repository layout passed, 860 local links checked
with zero missing. [Cross-platform CI](https://github.com/dextune/dexted-dsp/actions/runs/46264091222)
11/11 jobs successful; this is not independent reproducible builds on all OSes.

Final source artifact SHA-256:
- wheel: `79374d6885996e57406cdd99d15849576731abbc82c71a40e8b7dfe9fe115237`
- sdist: `9b6d602afd15fc1b9a5385988bb423a3fb40f44e94be4c24dcf8ab468115f246`

[Intermediate report](../../validation/reproducible_distribution/20261129-package-fixed-pilot/report.json.gz)
(decompressed SHA-256 7b4d0b231551cd11804e79779d4c4deef00eb40f1da2846257763b3e2a32688e);
[intermediate logs](../../validation/reproducible_distribution/20261129-package-fixed-pilot/logs.json.gz).
[Final report](../../validation/reproducible_distribution/20261129-package-final-pilot/report.json.gz)
(decompressed SHA-256 3c90e8fd712e987aa07ab855776b6e34192de3686f2d8da15920c3df62366e3d);
[final logs](../../validation/reproducible_distribution/20261129-package-final-pilot/logs.json.gz).
All 24 final subprocess logs retained.
[Archive tests](../../validation/reproducible_distribution/20261129-package-final-pilot/package-final-tests.log).

Scope: CPython 3.12 Linux Python-only distribution, same host/toolchain,
six hashed build tools, offline pip resolution, not OS network isolation.
Native binary reproducibility, independently reproduced multi-host builds,
complete SBOM/license/ABI evidence, release CI automation and other
architectures are still open. This does not approve C12/C13/C15/C20 at
their full rubric scope or authorize a release. No final score.

## Current stability checkpoint

Existing delegated cgroup evidence remains unchanged. Conservative receipt
hardening has been predeclared on a separate preflight branch
`engineering93/cgroup-receipt-preflight-20261129`; actual delegated kernel
testing on the changed source remains required. Long soak not started:
no explicitly delegated cgroup parent was supplied on Technobot and the
host had substantial swap occupancy. Do not reinterpret short tests as
24h/72h completion. Windows Job Object implementation and actual Windows
quota testing remain uncompleted. No numeric maturity claim.


## 2026-11-29 — branch integration audit

The cgroup receipt preflight initially failed on two Windows CI jobs because
the mocked path was POSIX-only (run 46264579644). Corrected the test to use
a platform-native absolute path, then all 11 CI jobs passed on source
`f0c351eb875a9c939043ea82dae2b9d37796b79a`
([CI](https://github.com/dextune/dexted-dsp/actions/runs/46266247364)).
The Ubuntu 3.13 job 141356750687 executed all three delegated kernel cases:
OOM block/recovery, residual-descendant cleanup and valid receipt. OOM
receipt recorded 37 limit events, one OOM event and two kills at 64 MiB;
normal receipt recorded 11,264,000 peak charged bytes, zero events.
Mock fault injection remains distinct from real kernel evidence.
[PR #2](https://github.com/dextune/dexted-dsp/pull/2) merged as
`dae45b8ef261e8196319615f1d611bbf785f93fd`. No Windows Job Object
qualification, long soak or new RSS guarantee.

Selectively restore historical, previously unmerged comparison tools and
data from `dot/dsp-reproducibility` (commits 4ff810a, b0c0a58 and associated
runner documentation) without replacing the hardened main CLI, request
parser, worker or current documentation. The [numerical comparison
archive](../../benchmarks/numerical/README.md) preserves its original nine
cases and 30 warm trials per available method, comparator and fixture
SHA-256 verified against the archived metadata. The [validation
runner](../product/validation-runner.md) provides checkpointed synthetic
validation, not a replacement for current engineering qualification.
In isolated Linux CPython 3.12 with optional comparator dependencies
installed, all three validation-runner unit tests and all three numerical
comparator tests passed. These tests exercise catalog selection, checkpoint
integrity, verdict classification, SLICOT realization and off-grid peak
refinement. The first invocation timed out after successful runner tests;
a separate comparator invocation passed all three tests. The full pinned
CPython 3.13 benchmark and 1,200-case profile were not rerun in this
integration; original measured results remain historical. Local link
check: 869 links, zero missing. No new numerical speed claim or release.
Older temporary CI branches and superseded competitive/CLI changes are
intentionally not merged wholesale.
