# Mathematics-first engineering protocol, version 1

Frozen before optimization measurements on 2026-11-29. This is a local
engineering protocol, not a replacement for the master plan's field-data,
external-review, three-host, or release gates.

## Source and population

- Baseline: `712ec90dbb44acfda116c9c209e784963b21adbc`.
- Legacy test suite, unchanged: 104 tests at the baseline.
- Exact reference: the existing 1,200-case synthetic EQ catalog with SHA-256
  `873ce092e2fe7fa7e8d16c8fd50b251f377c05c4a02ed267e6917d7599a69120`.
- Frozen 64-case holdout and its expected decisions remain unchanged.
- Performance: the existing 25-case designed-SOS fixture, supplemented by
  explicitly labelled scaling and boundary cases. All supplemental inputs
  must be serialized and hashed before measurements, without discarding failures.
- Native precision/extreme-value tests and matrix experiments are separate
  populations. Neither is counted as field-collected DSP data.

## Measurement contract

The main comparable Python task is caller-bound strict SOS certification,
canonical JSON serialization, and an independent checker on every PASS.
Report producer-only, checker-only, prepared-object construction, and full
verified-pipeline costs separately. A native predicate without a portable
proof and independent verification is a different contract and cannot meet
the master plan's native verified-pipeline gate by itself.

Measure at least 30 untrimmed warm observations per completed case/method,
with one separately reported cold observation. Preserve every raw observation.
Report p50, p95, p99, proof bytes, UNKNOWN, timeout, errors, and oracle mismatch
counts. Peak resident memory is observed in an isolated process; Python traced
allocations and POSIX virtual address-space limits are different metrics.
Budgeted-out methods retain an explicit row. Never interpret absence of a
counterexample as a universal correctness proof.

Source commit, source-file hashes, fixture digest, compiler/flags, versions,
random seed, OS, CPU and the timing boundary belong in each result. This
workspace is a shared virtual host, with no frequency, affinity, or ambient
load control. Its measurements are engineering observations and require
independent reproduction before performance claims.

## Correctness and compatibility

Every original section must be Schur stable, even with pole cancellation.
Gain thresholds are finite, strictly positive represented binary64 values.
The target is a strict inequality on the closed cosine interval [-1,1].
Endpoints, repeated roots, identically-zero polynomials, signed zero input
identity, subnormals, overflow fallback, and exhausted budgets are required
tests. Existing v1 producer/checker contracts and golden data stay available;
new proof methods use an explicit version and fail closed in older consumers.

For the same exact inputs, compare definitive results with an independent
Fraction construction and/or SymPy exact closed-interval root count. Keep
UNKNOWN separate from false accepts and false rejects. Algorithmic cross-checks
inside this repository are not an external mathematical audit.

## Promotion

Each implementation milestone is tested and committed before updating `main`.
Existing historical benchmark outputs are immutable. New output paths are
append-only. Scoring remains unassessed until the master plan's evidence rubric
and all mandatory gates can be satisfied. External adoption, reviewer approval,
three hardware families, and 24/72-hour soak are reported as outstanding when
not actually executed; no local test count substitutes for them.
