# Frozen small-matrix transient comparison, version 1

This protocol and its exact fixtures are committed before measurements. It is
a finite research experiment for M4, not promotion of the experimental matrix
API or evidence of external mathematical review. Existing result archives and
the matrix implementation are unchanged.

## Population and exact contract

The fixture file is `matrix_transient_cases.json`, SHA-256
`9fb226a74192490c2443a914269c405ac7261ea75ac8079e83dfe158dd6a8e84`. Matrix source is pinned to public commit
`8b2a8961e7df27fdd19abc3400dd621aa34ed028`; the runner checks that the three
experimental implementation files match that revision before running.

The four real 2-by-2 matrices are the master-plan example
`[[0.5, 0.9], [0, 0.5]]`, the stable matrix `[[0.5, 4], [0, 0.5]]`, the normal
control `diag(0.5, -0.25)`, and the zero matrix. Entries are exact represented
binary64 values, serialized as hexadecimal floats. In particular, the first
off-diagonal entry is the represented binary64 value of `0.9`, not the rational
number `9/10`. Each matrix is evaluated at horizons 4, 16, and 64. All 12
matrix/horizon pairs and all 348 power points, including each power zero,
remain in the result.

The requested object is an upper bound on the Euclidean operator norm of
every fixed-matrix power from zero through the horizon. This is a zero-input
statement. It does not cover forced responses, time-varying matrices, DSP
roundoff, clipping, functional safety, or all matrices of the supported size.

## Compared verified pipelines

1. **Numerical range:** `bound_transient` with 12 support refinements, canonical
   JSON encoding, JSON decoding, and `verify_transient`. The unchanged engine
   uses its approved Crouzeix–Palencia constant, an exact rational upper bound
   on `1 + sqrt(2)`, and its verified polygon's enclosing radius. It does not
   use the conditional constant-two manuscript.
2. **Direct minimum:** generic exact Fraction matrix multiplication computes
   each power. For each power `P`, the two squared norm bounds are
   `sum(P[i,j]^2)` and `norm1(P)*normInf(P)`. Their minimum is rounded upward
   to a rational multiple of `2^-128` using integer square root. Power zero
   has its exact norm 1. The resulting bound vector, matrix identity, horizon
   and method are serialized, decoded, and verified by a separate consumer.

The direct consumer uses an independent closed formula for an upper triangular
matrix `[[a,b],[0,d]]`: its diagonal powers are `a^k,d^k`, and its off-diagonal
entry is `k*b*a^(k-1)` when `a=d`, or `b*(a^k-d^k)/(a-d)` otherwise. Power zero
is handled separately. The formula follows by summing the finite geometric
series in the recurrence for the off-diagonal entry. The producer never calls
this formula. The consumer never calls generic multiplication, producer norm
reductions, or the matrix experiment's arithmetic or solver helpers.

This baseline deliberately exploits the frozen triangular family in its
consumer and is not a general matrix certificate API. The numerical-range
engine supports a broader 1-to-4 dimensional complex profile. Results must
retain that difference in scope.

Both pipelines include producer work, serialization, parsing, and independent
certificate checking for the common finite-bound request. Their additional
outputs differ: the numerical-range result also provides an enclosure and a
sufficient all-future decay criterion; the direct result provides the finite
power-bound vector. Timings do not compare identical additional proof outputs.
Both enforce a 4 MiB serialized proof budget. The direct baseline applies a
32,768-bit cap to selected reduced rational results, not every intermediate
product, sum or square-root scaling. This is not a claim that its guarded
operations match every guard in the experimental arithmetic profile. The
external process limits bound the whole run. The JSON is produced inside the
experiment; this parser is not a new public untrusted-input boundary. No
preparation or proof cache is reused.

## Orthogonal exact checks and numerical diagnostics

Outside timing, every directly multiplied power must equal the closed-form
power exactly. Every reported upper bound from both methods must additionally
pass a real 2-by-2 Gram test: `u^2 I - P^T P` has nonnegative diagonal entries
and determinant. Those conditions are equivalent to positive semidefiniteness
for a symmetric 2-by-2 matrix, and directly establish `norm2(P) <= u` for each
tested power. This check is independent of the numerical-range theorem and
the producer's support factorization. Fraction arithmetic is the shared
standard-library trust base.

Each matrix/horizon/method also receives three metadata/bound mutations:
wrong horizon, zero identity bound, and changed matrix binding. Acceptance
of a mutation is an anomaly. The exact diagonal entries establish Schur
stability of these triangular cases. The Rayleigh quotient at `(1,1)` is
reported exactly; for the off-diagonal-4 case it is `5/2`, proving that the
numerical range extends outside the unit circle despite stability.

NumPy float64 SVD is applied to a floating conversion of each exact power.
It is a numerical diagnostic only: neither its values nor tolerances decide
certificate acceptance, oracle status, or exact inequalities. No verified-SVD
or external mathematics-review claim is made.

## Measurement and preservation

Imports precede timing. Record one initial invocation per case/method, then
30 untrimmed warm observations. The initial invocation is a cold case request
inside an already imported process, not a process-startup benchmark. Cases
are shuffled for each trial with Python `random.Random(20261129)`; method
order alternates. Timing uses `perf_counter_ns`. Record every raw observation,
verification result, proof digest and proof length. Medians use the ordinary
sample median; p95 and p99 use nearest-rank order statistics. With 30 samples,
the p99 is the sample maximum and has no tail-confidence interpretation.

The bound comparison retains the exact squared Frobenius and induced bounds,
the two serialized proofs, exact Gram outcomes, and numerical diagnostics for
every power. Terminal ratios in the summary are explicitly approximate display
values. Zero/zero ratios are undefined and recorded as null. A slower method,
looser bound, failure to establish decay, UNKNOWN, error or resource cap is
retained rather than excluded from the population.

The bounded provenance runner sets one CPU affinity slot, one requested
numerical-library thread, a 2 GiB address-space cap, a 120-second per-process
CPU cap, and a 180-second wall cap. This is still a shared virtual host, with no
exclusive core, frequency or ambient-load control. It does not establish a
multi-host performance claim. Whole-process peak resident memory, if available,
is distinguished from the virtual-memory cap and from per-method memory.

## Reproduction and interpretation

The standalone command is:

```sh
PYTHONPATH=src python tools/matrix_transient_audit.py --output validation/matrix_transient_v1/results.json
```

The recorded run uses the installed computation-audit bounded runner with
`matrix_transient_contract.json` and every `execution_artifacts` entry as a
repeated `--input`. The child command is the standalone command above; the
runner records it as an argv array, along with limits, software versions,
revision, dirty state, before/after input hashes, and the output digest.
The output path and run directory must be new. A v2 computation manifest is
validated against the worktree after completion.

An execution success or a finite bound check does not approve a theorem or
establish a universal advantage. Interpretation must identify whether the
numerical-range bound offers any tighter bound, lower pipeline time, or decay
coverage than the strong baseline on these exact cases. Adverse outcomes are
part of the M4 evidence and can show that the promotion gate remains open.
