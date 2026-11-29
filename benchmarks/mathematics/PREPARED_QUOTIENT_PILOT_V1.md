# Prepared characteristic-quotient pilot v1 (pre-registration)

2026-11-29. Parent engineering rubric ad0edda. This is a bounded internal
ablation, **not** A15/A16 qualification or a comparison against public FLINT.

Hypothesis: for an immutable represented base A, reuse the centered disk,
monic characteristic annihilator and quotient weights (producer); independently
validate disk and annihilation and reuse binomial modular weights (consumer).
The consumer must never import the producer's weight generation or trust the
producer's cache. For degree d, the weights are functions only of A, center
and the annihilator; coefficient binding, norm bounds and canonical proof
remain checked per request. Same v1 wire format and exact upper, no new theorem.
Use fixed-degree bounded prepared contexts, no global cache, independent
caller-owned immutable matrix snapshots, signed-zero identity, and new
copies of wire bindings. Reject other degree/base/witness, no unbounded fallback.
Construction failure is explicit, never a certificate.

Frozen pilot corpus: Python random.Random(20261129); base dimensions 1, 2, 3,
coefficient matrix dimensions 1, 2, 2 and degrees 8, 8, 6 respectively.
Generate complex dyadics with randint(-4,4)/8 real and imaginary, in
row-major order, base then 8 coefficient polynomials per cohort. Retain
all cases; each cohort uses the exact same base and 8 distinct polynomials.
Both methods produce, canonical JSON serialize/parse, and independently
verify each of 8 reports; prepared setup (including first producer report
used to establish independently checked base witness) is included in each
timed batch. Old one-shot producer+consumer is the ablation comparator;
outside timing each result is cross-checked against the old independent
verifier and canonical proof bytes must match exactly. 30 untrimmed batch
trials per method/cohort, separate first and 3 warmups, alternate order if
same process; if separate processes, run fixed independent lane invocations.
Record all raw times, p50/p95/p99, failures, total proof bytes, process peak
RSS (Linux ru_maxrss, separate processes per cohort/method; includes Python
runtime) and host, source/tree/hash and driver provenance. No cherry-picking.
Regression and adversarial tests: stale base signed zero, altered q/radius,
coefficient input mismatch, wrong degree, returned-wire mutation, immutable
caller snapshots, old verifier checks new proofs, concurrent calls.

The full 9.3 performance gate requires independent hosts, external optimized
baselines, N=32/128 and equal contract as frozen in rubric; this limited
internal ablation cannot award A15/A16. Preserve failed results.
