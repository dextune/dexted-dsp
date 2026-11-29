# Recursive optimization continuation: R26 and later

Date: 2026-11-30 (Asia/Seoul). Starting production revision:
`d7013e0e28a69d31ab535c82272d9486ade2c860` (accepted R25).

This continuation inherits the exactness, independence, boundedness, ownership,
proof-byte and nonregression contract in [the frozen v1 protocol](RECURSIVE_OPTIMIZATION_V1.md).
The [earlier results](RECURSIVE_OPTIMIZATION_RESULTS.md), including rejected R20,
R21, R22, R23 and R24 candidates and all adverse observations, remain evidence.
Accepted R25 is the comparator; old gains are not counted again.

## Starting evidence and hypotheses

The retained R25 matrix confirmation profile identifies repeated ratio scaling
as a remaining cost. Dense4/prepared128 spends 0.088 s in the producer ratio
reducer and 0.034 s in the consumer input-vector construction in a 0.307 s
instrumented batch. These are profiler observations, not uninstrumented speedup
estimates. The positive-degree input parser has already been optimized in R25.

R26 investigates independent dyadic scaling admissions in the producer and
consumer. Exact built-in binary64 ratios have power-of-two denominators.
A sufficient bound may replace repeated LCM and checked integer multiplication
with a single admitted transformation. The original checked route remains for
tight or changed caps, unsupported values, instrumentation and failed admission.
Producer weights do not certify consumer arithmetic. Input ownership and all
historical refusal boundaries must be preserved.

R27 investigates the hybrid consumer's repeated Fraction-based Jury stability
test. Only three exact signs are required. Independently deriving those signs
from represented input ratios can remove Fraction objects without relying on
producer witness values. A separate candidate may remove native float32
validation object reconstruction if the original error order, signed-zero
identity, callbacks and subclass behavior can be retained.

After each accepted change, reprofile the actual new baseline before selecting
the next candidate. Structural alternatives include new arithmetic
representations, repeated-work removal, bounded preparation, and batching.
Rejected candidates may be revisited only as a materially changed algorithm or
composite addressing their failure mechanism, with new evidence and identity.

## Measurements declared before candidate timing

Use the unchanged `tools/benchmark_recursive_optimization.py` and, for changes
to matrix arithmetic, `tools/benchmark_recursive_supplement.py`. Preserve all
18 original matrix, 36 supplementary matrix and 37 hybrid cases applicable to
each changed path; do not change fixtures, bounds, repeats or timers.

Each comparison retains the first call, three warmups, and 30 AB/BA paired
trials. It includes fresh prepared setup, canonical wire encoding/decoding and
independent verification. Both worker processes use the same recorded logical
CPU, single-thread numerical-library settings and 2 GiB address-space limits.
Old consumers check candidate proofs. Source, fixture and driver hashes are
recorded before and after execution.

One complete identical-source run of all 55 original cases establishes the
new host's baseline behavior (`r26-baseline-null`). It is diagnostic, not an
optimization. R26 has exactly two original18 comparisons and two supplement36
comparisons. R27 has exactly two hybrid37 comparisons. Meaningful future
candidates receive an explicit contract and finite comparison count before
their measurements. No concurrent test or benchmark workload is intentionally
run on this host during timed comparisons.

Keep the inherited adoption rule: no proof/decision or required-test mismatch;
at least 5% repeatable median paired reduction on a target workload; inspect
every protected p95 regression over 5%, including values close to the boundary.
Two complete comparisons are required. Repeated adverse tails block adoption
until fixed or resolved by a separately declared finite null/reversal
diagnostic. All unfavorable measurements remain. An inconclusive candidate is
not a production optimization. No favorable-result stopping or unbounded
identical reruns are allowed.

Use the existing durable launcher to retain actual child exit status:

```bash
python3 tools/launch_recursive_benchmark.py \
  --receipt validation/performance/recursive-v1/NAME.launcher.json \
  --log validation/performance/recursive-v1/NAME.log -- \
  python3 tools/benchmark_recursive_optimization.py \
  --baseline /absolute/baseline --candidate /absolute/candidate \
  --family matrix --output validation/performance/recursive-v1/NAME.json
```

The supplementary driver uses the same arguments with `--family matrix`.
Hybrid comparisons use the base driver and `--family hybrid`. Every actual
command, software version and hardware identity is recorded in its report and
launcher receipt. Archive raw JSON losslessly, preserve stdout/stderr and
validate a provenance manifest against the actual input trees before changing
the candidate source. Reports are finite assertions on these inputs, not
proofs of universal nonregression or a new mathematical theorem.

## Correctness and publication

Before performance adoption, compare with an independent exact implementation
or the unchanged previous implementation. Cover represented-value extremes,
strict equality, signed zero, cancellation, caps around admission boundaries,
changed caps, invalid types, caller mutation and instrumented helpers where
relevant. Run focused tests, then the complete Python suite and repository
checks. Preserve environment-dependent skips. Native changes require native
tests; unchanged native code is still covered by the existing CI gate.

Record the actual candidate patch and source hashes, the review findings,
tests and all performance observations. Commit validated production changes
to main and push without force; reconcile any concurrent main movement first.
Each adoption resets the baseline for subsequent comparisons.

## Stopping claims

The search is iterative. A finite unsuccessful experiment does not establish
global optimality. A practical stop decision must name its bounded candidate
set, measured remaining bottlenecks, rejected mechanisms and residual routes.
An unresolved promising candidate is remaining work, not exhaustion. Changes
to public APIs, proof schemas, exactness, interpreter/dependencies or benchmark
workloads are separate projects and cannot silently supply this task's gains.

Results and decisions are appended below as they are observed.

## Initial baseline, observed 2026-11-30

`r26-baseline-null` completes all 55 original workloads with identical R25
source in both lanes. All decisions and canonical proof hashes agree; actual
child exit is 0. The current host is AMD EPYC 9V74, Python 3.12.14, logical
CPU 0. This is a new matched host experiment; older EPYC 9V45 or Intel N100
measurements are not pooled with it.

The identical-source control itself contains p95 variability: constant
prepared32 +18.06% and attenuation02 +95.76%, with median paired effects
-0.77% and +0.14% respectively. These observations do not excuse a new
candidate's regression; they require the already declared finite diagnosis
when an adverse effect repeats. The 55-case raw report and observed-exit
receipt are retained losslessly.

Baseline Python regression: 438 methods, 417 pass and 21 environment-dependent
skips, actual exit 0. Candidate-specific tests are additional, not a replacement
for this suite.

## Further structural candidates, declared before timing

### R28: exact common-denominator norm square

The R25 supplementary profile shows material Fraction work in larger
coefficient-matrix norms. When native real and imaginary Fraction components
have the same denominator, compute `(r*r+i*i)/(d*d)` with one Fraction
construction instead of two products and an addition. Keep the final bounded
check and literal fallback for different denominators, subclasses and patched
constructors/operators/accessors. This is a shared arithmetic primitive,
not a shared certificate solver. The guard's cost on scalar and constant
controls is a specific risk. Use two complete original18 and two complete
supplement36 comparisons against the latest accepted production baseline.

### R29: represented float32 membership without object reconstruction

Investigate eliminating the producer and consumer's repeated Biquad
reconstruction solely to confirm float32 identity. The producer can perform
the original struct conversion; the consumer can independently inspect exact
binary64 ratio precision and exponent constraints. Signed-zero wire binding,
failure order and generic/instrumented construction remain unchanged. A native
input-only capability check may be shared, as the original input model already
is; the mathematical membership derivations remain independent. Use exactly
two complete hybrid37 comparisons after correctness review.

### R30: request-wide raw integer compilation

R26's first original18 run shows no material repeatable gain yet. Its repeated
per-column admission and power/shape scans are a concrete overhead hypothesis.
The full declared R26 comparisons will finish and remain in the record.

A materially different R30 candidate may admit the complete owned ratio input
once, construct a request-wide dyadic common denominator and flat scaled input
arrays, then reuse them in each output contraction. A conservative bound must
prove all old per-column checks, including tight-cap refusals, before this
representation change. Keep independent producer/consumer derivations and
call-local ownership. Scalar coefficient blocks can retain the old compiler
because a request-wide admission cannot amortize across multiple entries.
Use two original18 and two supplement36 comparisons; no R26 observation
qualifies R30. Exact candidate sources and admission policies must be frozen
and reviewed before timing.

### R31: producer-only bulk norm squares

Investigate request-local admission and direct rational square construction
only inside the producer's 3x3/4x4 coefficient norm path. Scalar and 2x2
dispatch, the common Q primitive, and every consumer function remain unchanged.
Admit native immutable matrices and original Fraction/Q protocols once, then
construct one exact Fraction per cell using a common real/imaginary denominator.
Retain each cell's original bound, accumulation order, final Frobenius bound,
all roots and the induced-product check even when the Frobenius bound wins.
The independent consumer retains its original arithmetic. Use two original18
and two supplement36 comparisons after correctness review.

## R26 decision: rejected after four complete comparisons

All 108 workload observations (18+18+36+36), source/proof equality checks and
actual exit statuses pass. No original workload has a median paired reduction
of at least 5% in both runs. Original zero/prepared128 median reductions are
-2.56% and -5.20%; zero/prepared32 is -3.24% and -4.46%. These repeated losses
prevent adoption. Four supplementary workloads do improve by more than 5%
in both runs, including distinct-m2-d16/prepared32 at 7.27%/8.41%; those gains
are retained and do not override the nonregression contract.

Reject R26. The per-column admission is a measured overhead hypothesis for
R30, which is a separate representation and experiment. The full candidate
patch, 448-method regression receipt (427 pass, 21 skip), all measurements,
lossless archives, validated manifests and all-case decision summary are in
`validation/performance/recursive-v1/r26-*`.

Native validation initially fails configuration because the host lacks Boost;
the failure receipt and log are retained. With temporary Boost 1.74 headers
and CMake 4.4.5, the unchanged native source builds under GCC 14.2 and all five
CTest entries pass. This environment repair changes no library source or
benchmark worker settings.

## Pre-timing compatibility review correction

Further adversarial review finds that an added `__getattr__` on a native class
can observe a deleted slot during speculative preflight. R27 and R28 initially
checked `__getattribute__` and descriptors but did not exclude this hook. Their
initial review identities and suites remain in the archive as earlier
versions. Add explicit missing-attribute-hook fallback and regression tests
before any performance measurement of either candidate. No measured source is
silently replaced and no timing run is attributed to those earlier identities.

## R27 decision: independent integer Jury adopted

Two complete 37-case comparisons pass all proof-byte, old-consumer, source and
actual-exit checks. No case has a negative paired median in both runs; no
case has p95 above 5% in both runs. Attenuation08/16/32 confirmation reductions
are 13.28/19.15/22.21%; strict unity boundary 7.09%, exact unity 12.84%, and the
unstable canceled case 21.78%. Smaller polynomial-heavy improvements are also
reported, including one confirmation median -0.052%.

Retain every isolated adverse tail: initial butter2/.12+5.93%, cheby4/.2
+17.71%, cheby8/.05+5.57%, attenuation04+13.01%; confirmation butter12/.3
+10.39%, hidden-peak+8.22%, attenuation01+31.09%, attenuation08+13.37%,
tangent equality+7.31%. Butter12/.3 is +3.50/+10.39%; butter8/.12 is
+3.80/+3.72%. These are finite observations, not a guarantee about population
p95 or an asserted scheduler/GC cause. Under the unchanged finite gate there
is material target gain and no repeated >5% adverse tail. Adopt the exact
reviewed v3 source 3159c792a30ec4b2343518288cb0bf2ca79125c8484e09f30d2f361102f282ca.

The final native-enabled suite runs 451 methods: 448 pass, 3 explicit delegated
cgroup skips, observed exit 0. Earlier review versions and the actual deleted-slot
failure remain recorded. Each performance run checks 10,064 canonical roundtrips
per lane (including first/warmups), plus untimed independent audits/profiles.
Full rows are in `r27-decision.json` and lossless original reports. R27 becomes
the baseline for subsequent candidates.

## R32: isolated integer Bernstein basis transform, declared before timing

R23 combined an integer Bernstein transform with the rejected R22 endpoint
and remainder bundle. This candidate isolates the basis transform: keep
Horner evaluation, remainder computation, Sturm construction and every
producer unchanged. The independent consumer may scale native rational
coefficients once, perform the two basis changes with integers, and restore
exact Bernstein coefficients. Preserve the original logical operation debit,
all coefficient checks, failure and callback ordering. Patched Fraction or
budget protocols and non-native inputs must use the complete literal path.

Use exactly two complete hybrid37 comparisons against the latest accepted
source after independent correctness review and regression validation. R23's
measurements supply a hypothesis only and cannot count as R32 evidence.
Keep the candidate immutable across both runs, record all tails, and retain
any implementation failures encountered before timing.

## R28 decision: shared norm primitive rejected

All four planned comparisons finish with equal proof bytes, statuses and
source snapshots, actual exit 0. There is no workload with a paired median
improvement of at least 5% in both original runs or both supplementary runs.
Original median ranges are -1.53..2.04% and -2.67..5.09%; supplementary ranges
are -1.94..2.40% and -2.53..3.35%. The isolated 5.09% control observation is
not repeated and does not qualify as a gain.

Original zero/prepared128 p95 worsens 19.42%/9.90%, with paired medians
-0.93%/-1.85%. Supplementary distinct-m1-d1/one-shot p95 worsens
5.61%/7.62%, and repeat-first-m2-d16/prepared128 p95 worsens 7.10%/5.53%.
All 108 workload observations remain in the lossless archives and complete
`r28-decision.json`. Reject R28 without another favorable-run search.

The shared per-call protocol guard does not amortize into a material gain on
this workload set. R31 instead admits the complete larger coefficient matrix
once and changes only the producer. This is a separate experiment. R28's
pre-R27 native-enabled suite records 446 methods (443 pass, 3 cgroup skips);
the final measured candidate adds unchanged accepted R27 to that context.
No combined-suite claim is made for this rejected source. Earlier source
versions and review corrections remain archived.

## R30 decision: measured gains retained, correctness rejects this source

The four complete comparisons preserve all proof bytes/statuses and exit 0.
Two original and 24 supplementary workloads improve at least 5% in both
runs. Zero/prepared32 improves 9.01%/8.72%; zero/prepared128 improves
11.85%/9.24%. Every case, including all adverse medians and tails, is retained
in `r30-decision.json` and lossless archives.

The scalar supplementary control distinct-m1-d1/prepared128 has repeated
p95 increases of 46.50%/5.25%, with paired medians -1.12%/-0.47%. This
remains an unresolved observation, not an asserted noise cause. More
seriously, a post-timing adversarial test finds an actual mismatch: a
Fraction.numerator descriptor that raises only on class lookup is harmless
to the literal calculation but is invoked by the proposed admission guard
before arithmetic. Producer and consumer both raise ValueError instead of
returning the original value. The source-asserting diagnostic and actual
child exit 1 are retained. The earlier source review is superseded.

Reject this R30 identity. Do not run a tail diagnosis to rescue an incorrect
source. R30b is a separately reviewed revision that must inspect raw class
descriptors without invoking them. It receives two full original18 and two
full supplement36 comparisons against the latest accepted baseline after
focused and complete regression checks. No R30 observation counts as an
R30b adoption measurement.

## R27 qualification reopened by expanded instrumentation review

After the initial adoption, expanded review identifies omitted Fraction
protocols that may make the skipped construction observable. Preserve the
original R27 timing and published decision as historical evidence; they do
not establish correctness for those newly examined hooks. A separate repair
will add side-effect-free raw protocol admission and conservative numeric
ABC capability, plus actual counterexample and regression evidence.

Requalify the exact repaired source using two full hybrid37 comparisons with
the original pre-R27 d7013e0 source, and two complete comparisons with the
accepted pre-repair R27 source. The former evaluates the corrected mechanism;
the latter exposes any added admission cost. Do not pool them or count the
original R27 timings as validation of a different source identity.
