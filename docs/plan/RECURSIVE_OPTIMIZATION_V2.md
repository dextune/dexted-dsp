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

### R27 repair dispatch fixed before requalification timing

The repaired exact integer path admits at least four native rows, amortizing
its complete protocol check. One to three rows take the literal arithmetic
without that check. The public fallback restores the original for-loop in
its original `_verify` scope, retaining a1/a2 lifetime and callback order.
Raw descriptor checks, conservative standard ABC capability, registration
generation and supported subclass topology preserve the examined constructor,
accessor, arithmetic, cached-classification and finalizer cases. Ambiguous
interpreter or third-party numeric configurations retain literal Fraction work.
This default-stdlib capability limits where a gain can be claimed.

Final repaired consumer source before timing is
`9ad2512bff0fa0bf2322570222c69b49ee6481459e573cc2659673a70d0f097b`.
The supported-version native-enabled suites both run 459 tests and exit 0
(Python 3.10.22: 12 explicit skips; Python 3.13: 3 cgroup skips). The native
Python 3.12.14 full-suite predecessor also passed 459/3skip; the final change
only handles the absence of co_exceptiontable on Python 3.10 and its 21
focused methods pass on Python 3.12.14. All earlier failed suites and actual
published-source counterexamples remain in `r27-published-*`/`r27-repair-*`.

## R27 repaired four-row admission: rejected, narrower revision declared

All four complete comparisons preserve proof bytes/statuses and exit 0.
Against pre-R27 source, attenuation08/16/32 improve 10.78%/13.09%,
15.54%/18.35%, and 19.53%/20.95% respectively. The compensating04 case
has repeated p95 increases 12.72%/6.60%, with median gains 2.84%/4.93%.
The four-row guard does not show a repeated material gain there, and the
adverse tail is unresolved. Reject this exact source without a favorable-run
search or an asserted GC/scheduler cause.

The two comparisons against the pre-repair R27 source retain median ranges
-10.83..2.65% and -13.59..0.95%. Its earlier gains cannot be treated as an
unconditional retained baseline: expanded correctness review invalidated that
source for named protocol states. Repair costs, withdrawn small-input gains
and original-source effects are distinct and all are reported. No global
nonregression statement follows from the earlier adoption.

A new large-request revision fixes admission at eight or more rows before
measurement. One to seven rows take the original public literal loop,
bypassing protocol scans and temporary dispatch tuples. Keep the exact same
integer formulas, fallback scope, fixtures, limits and timers. Update focused
native assertions to eight rows and add a one-to-seven-row bypass check.
The candidate receives exactly two complete hybrid37 comparisons against
pre-R27 d7013e0 and two against pre-repair R27. This directly addresses the
measured non-amortization; no observation from the rejected source can serve
as an adoption measurement for it.

Large-request revision source is frozen at
`44a04f024454f3c6aa8694ff810f6d17eb1bcfd85c943fad77b158e753dbb917`.
Native-enabled full suite: 460 methods, 457 pass, 3 cgroup skips. Focused
22 methods pass on Python 3.10.22, 3.12.14 and 3.13.5. AST checks preserve
all integer/protocol bodies and the original public literal loop.

If repeated adverse p95 remains only on the now-literal one-to-seven-row
paths, a conditional finite diagnostic consists of exactly one full37
R25-vs-R25 null and one full37 lane-reversed large-revision-vs-R25 run.
Normalize reversed effects by source trial by trial. Classify a >5% tail as
lane/noise only if comparable >5% null bias occurs for that case and it does
not follow candidate source when reversed. Source-linked or unresolved
adverse effects prevent adoption. Do not add further identical reruns.

## R27 large-request decision: rejected; original R27 withdrawn

The fixed four comparisons and exactly the declared full37 null and source
reversal are complete. All six preserve the recorded certificate bytes and
statuses and have observed launcher exit 0. The eight-row source
`44a04f024454f3c6aa8694ff810f6d17eb1bcfd85c943fad77b158e753dbb917`
improves attenuation08 by 12.13%/13.08%, attenuation16 by 15.44%/19.95%,
and attenuation32 by 20.98%/22.80% against the original R25 source. These
repeated median gains do not override the nonregression gate.

The now-literal one-section butter-lowpass-2-0.12 workload has p95 increases
of 5.184906%/7.936569%, with median reductions of 3.101526%/0.145048%.
Its identical-source null p95 bias is only 1.678094%. In the source-reversed
run, normalizing each matched trial by the actual source gives a median
reduction of -4.291813% and a p95 increase of 12.227682%. The adverse effect
follows the optimized source, and comparable >5% null bias is absent.
The predeclared noise exemption therefore fails. Reject this source and
stop identical reruns; no scheduler or GC explanation is asserted.

`r27-large-decision.json` and `r27-large-independent-audit.json` retain all
37 cases from all six runs, including every adverse median and tail and
the separate costs relative to pre-repair R27. The original four comparisons
and reversal are indexed as rejected; the R25-vs-R25 null is diagnostic.
The reversal decision concerns the optimized source in its baseline lane,
not R25 in its candidate lane. Each unchanged raw result has a lossless
gzip replica, a validated manifest, its actual launcher receipt and logs.
Proof equality/completion passing is not performance adoption.

Withdraw the original published R27 optimization as well as both repaired
performance candidates. The published source has preserved, reproducible
constructor/accessor/arithmetic/ABC/finalizer protocol mismatches, while the
four-row and eight-row repairs fail performance qualification. Restore all
39 production files byte-for-byte to R25 commit
`d7013e0e28a69d31ab535c82272d9486ade2c860`, as recorded in
`r27-withdrawal.json`. The restored native-enabled suite has 438 methods:
435 pass and 3 explicit cgroup skips, with actual launcher exit 0 in
`r27-withdrawal-python-suite.launcher.json`. The R27-only private helper test
is removed from the active suite and retained with the withdrawn sources,
patches and counterexamples. Earlier R27 acceptance and measured gains
remain historical evidence, superseded by this withdrawal; they are not
claimed as retained improvements. R29 is evaluated alone against restored
R25. Any later R27 composition requires a new, separately justified
experiment. This finite rejection does not establish global exhaustion.

## R29: two measurements complete, finite tail diagnosis declared

The exact reviewed R25-context candidate passes 467 native-enabled tests
(464 pass, three explicit cgroup skips). Two full hybrid37 comparisons
preserve proof bytes and decisions and exit 0. Twelve cases show paired
median gains of at least 5% in both runs. Three float64 controls nevertheless
have repeated p95 increases: attenuation08 +15.02%/+5.56%, tangent one ULP
below +14.97%/+9.22%, unstable canceled +46.13%/+20.39%. They remain adverse
observations and are not attributed to noise from unchanged branch logic.

Before further timing, declare exactly one complete R25-vs-R25 hybrid37 null
and one full lane-reversed R29-vs-R25 comparison, with unchanged fixtures,
limits, warmups and trials. Each repeated adverse case must show comparable
>5% null bias and no >5% source-normalized reversed adverse tail to classify
that effect as lane/noise. Any unresolved or source-linked effect rejects
this source. Normalize reversed paired trials individually. No additional
identical reruns are permitted. The exact contract is preserved in
`r29-finite-diagnosis-predeclared.json`.


## R29 decision: reject after the declared finite diagnosis

R29 is measured alone against byte-exact R25, with no withdrawn R27 source
or gain included. Both fixed hybrid37 comparisons and exactly the declared
full37 null and source reversal preserve all certificate bytes/statuses and
have observed launcher exit 0. Independent review recomputes every paired
median and p50/p95/p99, verifies all source/driver/receipt/log hashes, and
retains all 37 cases from each run in `r29-decision.json`.

Twelve float32 targets improve their paired median by at least 5% in both
primary runs. For example, compensating-two-sections improves 11.30%/10.97%,
and butter-lowpass-2-0.3 improves 6.45%/13.04%. These gains are retained as
observations, but three float64 controls have repeated adverse p95. The
complete finite diagnosis is:

| Workload | Initial p95 increase | Confirmation p95 increase | R25 null p95 increase | Source-reversed p95 increase | Source-reversed paired median reduction |
|---|---:|---:|---:|---:|---:|
| attenuation-08 | +15.024% | +5.556% | +1.542% | -6.183% | -1.259% |
| tangent-one-ulp-below | +14.973% | +9.219% | +2.779% | +12.725% | -0.271% |
| unstable-canceled | +46.132% | +20.390% | -3.798% | -6.177% | +0.431% |

Reversal percentages use matched source samples, not a negated aggregate:
the optimized-source p95 is divided by reference-source p95. None of these
three cases has comparable >5% identical-source null bias. Tangent-one-ulp-
below also retains a >5% adverse tail on the optimized source after reversal.
The rule required both conditions for each case; no case qualifies for the
declared noise exemption. Reject this unchanged R29 identity. The favorable
reversal tails of the other two controls do not erase the primary observations.
Do not run further identical comparisons or assert a scheduler/GC cause.

The two primary runs and source reversal are indexed as rejected; the
identical-source null is diagnostic. Raw reports remain unchanged alongside
lossless gzip replicas, validated manifests and actual launcher receipts.
`r29-initial-decision.json` and `r29-pending-decision.json` preserve the earlier
assessment and explicitly authorized diagnostic transition. The final
`r29-decision.json`, `r29-final-audit.py` and `r29-archival.json` retain the
complete audit and archival observations. In the reversed run, rejection
refers to R29 in the baseline lane, not R25 in the candidate lane.

Correctness evidence remains valid within its examined scope: the restored
native-enabled suite has 467 methods, 464 pass and 3 explicit cgroup skips,
with actual exit 0 and the native-library environment recorded in
`r29-restored-native-suite.launcher.json`. Focused/native-admission checks
cover Python 3.10/3.12/3.13. Native admission is limited to the examined
default stdlib numeric ABC configuration; foreign or later registrations,
including relevant third-party numeric configurations, keep literal
validation. No performance benefit is claimed for those fallback contexts.
Production remains R25. A different future strategy requires separate
justification and qualification; this rejection does not establish global
performance exhaustion.


## R32 decision: adopt the independent integer Bernstein transform

Adopt the exact restored-baseline consumer source
`de78c1e7f558c539eb97c8dde90d45b778432253f4e8218a9f021fb3c1839c99`
with focused test source
`cdd3da76d3f95e5e05798abfbe0f653c62fa16bc0e763decbc510861c2342a29`.
The baseline is commit `1293085`, whose production bytes equal R25
`d7013e0`. Neither withdrawn R27 nor rejected R29 is included.

The consumer clears canonical rational coefficients to an owned integer
representation and performs both Bernstein basis transforms without the old
per-term Fraction arithmetic. Sufficient bounds prove every original
intermediate estimate and logical work charge before admission; unsupported
protocols, inputs and budgets retain the original checked Fraction path.
The producer derivation is not imported. AST review confirms that only the
existing `_bernstein` definition changes, its literal fallback matches the
original exactly, and Horner/evaluation, remainder, Sturm and the public Jury
loop remain unchanged. This is the Bernstein-only candidate, not the earlier
R22/R23 combined bundle.

Both predeclared full37 comparisons preserve all certificate bytes/statuses
and have actual launcher exit 0. Independent review verifies source and
receipt hashes, the fixed first/three-warmup/thirty-pair cadence, and every
paired median and p50/p95/p99. Sixteen cases improve at least 5% in both
runs. Representative paired median reductions are:

| Workload | Initial | Confirmation |
|---|---:|---:|
| butter-lowpass-4-0.02 | +17.84% | +19.57% |
| butter-lowpass-8-0.3 | +29.54% | +30.31% |
| butter-lowpass-12-0.12 | +32.96% | +32.90% |
| butter-lowpass-12-0.3 | +36.73% | +35.65% |
| cheby1-lowpass-4-0.05 | +8.85% | +9.31% |
| cheby1-lowpass-8-0.2 | +19.21% | +20.52% |
| ellip-lowpass-8 | +17.95% | +17.47% |
| compensating-04 | +15.64% | +15.21% |

No case has a >5% p95 increase in both runs, satisfying the unchanged finite
adoption gate. Unfavorable observations remain part of the decision. Overall
paired median ranges are -2.456..36.727% and -4.885..35.648%. Four cases have
negative paired medians in both runs:

| Workload | Initial | Confirmation |
|---|---:|---:|
| iirpeak-0.49-100 | -1.220% | -0.389% |
| attenuation-08 | -1.458% | -3.497% |
| tangent-equality | -0.270% | -0.037% |
| unstable-canceled | -2.284% | -1.191% |

Initial-only >5% p95 increases occur for hidden-peak-adversarial (+9.221%),
tangent-equality (+10.267%) and exact-unity (+8.228%). Confirmation-only
increases occur for butter-lowpass-2-0.3 (+10.260%), iirpeak-0.01-100
(+22.361%), attenuation-01 (+8.237%), attenuation-08 (+5.471%) and
unstable-canceled (+14.174%). No noise cause or universal nonregression is
asserted. Every case, p99 and adverse median/tail is retained in
`r32-decision.json`, with the audit in `r32-independent-audit.py`.

The restored native-enabled full suite has 456 methods: 453 pass and 3
explicit cgroup skips, actual exit 0. The native library is recorded in the
launcher argv. The approved arithmetic helpers also retain the earlier
Python 3.10/3.12/3.13 focused validation; the absent coprime helper on 3.10
has its explicit instrumentation skip. Initial failed revisions, actual
protocol counterexamples and their corrections remain archived. Both final
runs are indexed as adopted with unchanged raw reports, lossless gzip
replicas, validated manifests and actual receipts. `r32-archival.json`
records the successful archival commands. No extra null, reversal or
favorable-run search was needed.

R32 becomes the production baseline for subsequent candidates. Its admission
is restricted to the examined native protocols, canonical coefficients,
bounded degree and sufficient budgets. These are internal exact-proof
roundtrip observations on the recorded host and finite corpus, not an
external comparator score, release qualification, universal speed guarantee
or evidence of global performance exhaustion.


## R30b decision: reject request-wide dyadic compilation

Reject the frozen R30b producer `bea0a8c2` and consumer `4ab15ecc` on
adopted R32 baseline `84d0fc5`. All four predeclared comparisons completed
with actual exit 0. Independent audit verified all 108 case observations,
source and driver identities, first/three-warmup/thirty-pair cadence, exact
proof bytes/statuses, launcher receipts and every p50/p95/p99 and paired
median. The native-enabled suite passed 474 of 477 methods, with only three
explicit cgroup skips and actual exit 0.

The original 18-case corpus has no repeated >=5% median gain and 17 repeated
negative medians. Five cases have >5% adverse p95 in both runs:

| Workload | Paired median reduction, initial / confirmation | p95 increase, initial / confirmation |
|---|---:|---:|
| scalar, one-shot 8 | -3.36% / -5.19% | +13.84% / +6.98% |
| dense2, prepared 32 | -10.17% / -14.07% | +18.60% / +20.90% |
| dense2, prepared 128 | -12.89% / -15.16% | +12.12% / +12.80% |
| dense3, prepared 32 | -11.41% / -16.00% | +32.56% / +21.09% |
| dense3, prepared 128 | -13.20% / -17.39% | +8.53% / +45.39% |

The separate 36-case supplement has nine repeated >=5% gains, all for
4-by-4 degree-eight variants, and no repeated >5% adverse p95. Its three
distinct-m2-d8 modes nevertheless have repeated negative medians. These
large-workload gains do not offset the original corpus's material repeated
regressions. No null, source reversal or additional retry is warranted or
authorized for this identity.

All four runs are indexed as rejected, retaining unchanged raw reports,
lossless gzip archives, validated manifests and actual launcher receipts.
`r30b-decision.json` retains every favorable and unfavorable observation;
`r30b-independent-audit.py` and `r30b-archival.json` record the checks.
Correctness qualification remains scoped to the examined native protocols
and sufficient exact bounds, with independent producer/consumer derivations
and literal fallbacks. R32 remains the production baseline. A separately
declared R30c large-workload dispatch needs fresh correctness and performance
qualification; none of these measurements qualifies that different identity
or establishes global performance exhaustion.

## R30c: large-request admission declared before implementation

R30b is rejected; none of its observations qualifies a replacement. The
separate policy in `r30c-predeclared-policy.json` admits only native 4x4
requests with degree at least eight (consumer coefficient count at least
nine), using already-read native locals before the costly protocol scan.
The supported upper degree, all integer formulas, protocol helpers, old-cap
proofs, and literal fallbacks are unchanged. Selection uses shape and degree,
not fixture identity or coefficient values. This tests whether the setup
cost amortizes only in the larger requests where R30b repeatedly benefited.

Independent review confirms exactly two public dispatch conditions changed.
The 22 focused tests pass on Python 3.10/3.12/3.13, including admitted degree
eight/sixteen, smaller-shape bypass, and named adversarial cases expanded to
the admitted shape. Pin the actual accepted baseline after R31, run the
native-enabled full suite, then exactly two original18 and two supplement36
comparisons with unchanged conditions and the existing gate. This source is
not yet a performance-qualified optimization.

The remaining structurally different, unmeasured routes and scope gaps are
in [the continuation backlog](RECURSIVE_OPTIMIZATION_NEXT.md). Their existence
prevents any claim of repository-wide performance exhaustion.


## R31 decision: reject bulk norm squares for insufficient gain

Reject frozen producer source `0a81047c` and test `e0ff6532` on R32
baseline `84d0fc5`. All four fixed comparisons completed with actual exit 0.
Independent audit verified all 108 case observations, source/driver identities,
launcher receipts, exact proof bytes/statuses, the first/three-warmup/thirty-pair
cadence, paired medians and p50/p95/p99. Native validation passed 480 of 483
methods with three explicit cgroup skips and actual exit 0.

Neither workload family has a repeated >=5% median improvement. Neither has
a repeated >5% adverse p95, but that alone cannot meet the material-gain gate.

| Corpus | Initial paired median reduction range | Confirmation range | Repeated negative medians | Isolated >5% p95 increases, initial / confirmation |
|---|---:|---:|---:|---:|
| Original 18 | -2.523% to +3.428% | -3.600% to +3.559% | 2 | 2 / 1 |
| Supplement 36 | -4.161% to +4.432% | -5.200% to +1.214% | 13 | 10 / 6 |

The untimed activation diagnostic also exits 0: the supplementary
`distinct-m4-d8/one-shot/8` input makes 16 bulk admission attempts, accepts
all 16 and returns 16 normal result pairs. Every selected proof matches the
previously timed first-call proof. Original `dense3`, `dense4` and `zero`
names describe the base matrix; their coefficient matrices have dimension 2
and correctly retain the unchanged Gram path. The optimization applies only
to producer coefficient norms of dimension 3/4; the independent consumer
remains unchanged.

Retained instrumented cumulative norm times of 0.118 s to 0.115 s are rounded
diagnostic observations, not additional end-to-end measurements or a causal
explanation. Actual activation supplies no ordinary-runtime admission failure
to repair. Keep the measured identity rejected and run no further identical
timing, null or reversal. All adverse observations remain in
`r31-decision.json`; `r31-independent-audit.py` and its actual exit-0 receipt
record the audit. The activation evidence and `r31-activation-analysis.md`
retain the diagnostic scope. The earlier post-suite audit path typo and
actual exit 2 remain preserved alongside the corrected exit-0 check.
R32 remains the production baseline; a different strategy requires separate
qualification.

## R30c primary comparisons and finite tail diagnosis

All four fixed comparisons preserve exact proofs/status/source and exit 0.
Nine m4d8 supplemental cases improve by at least 5% twice, while original18
has no repeated material gain. Five literal-path controls have repeated p95
increases: dense4/prepared32 +8.757%/+9.451%; distinct-m1-d1/one-shot8
+5.371%/+10.810%; distinct-m3-d4/one-shot8 +22.568%/+8.632%;
distinct-m3-d8/prepared128 +12.567%/+9.805%; distinct-m4-d4/prepared32
+14.540%/+12.235%. Near-zero or positive medians do not dismiss these tails.

Before additional timing, declare exactly one full original18 null and one
full source-reversed original18 comparison, plus exactly one full supplement36
null and one full source-reversed supplement36 comparison. Keep all conditions
and source hashes fixed. Every adverse case must show comparable >5% null
bias and no >5% source-normalized reversed adverse p95 to meet the declared
lane/noise criterion. Any unresolved or source-following case rejects R30c;
no further identical reruns are allowed. The exact pre-execution contract is
`r30c-finite-diagnosis-predeclared.json`. This source is not adopted.


## R30c final decision: reject after the declared finite diagnosis

Reject unchanged producer `6dd74787`, consumer `6d98280c` and test
`c71a2dc3` on R32 baseline `84d0fc5`. The fixed large-request admission
produces nine repeated >=5% paired median improvements, all supplementary
4-by-4 degree-eight variants, with reductions spanning 6.31% to 9.65%.
Those gains remain recorded. Five other cases have repeated >5% adverse
p95 and must satisfy both predeclared diagnostic conditions individually.

Exactly the four authorized controls completed: one full18 null and source
reversal, then one full36 null and source reversal. Independent audit checks
all eight reports and 216 case observations, source/driver/receipt hashes,
unchanged first/three-warmup/thirty-pair cadence, exact proof bytes/statuses,
paired medians and p50/p95/p99. Every launcher has actual exit 0.

| Workload | Primary p95 increase, initial / confirmation | Null p95 increase | Source-reversed p95 increase |
|---|---:|---:|---:|
| dense4, prepared 32 | +8.757% / +9.451% | -16.829% | +10.706% |
| distinct-m1-d1, one-shot 8 | +5.371% / +10.810% | -15.600% | -3.573% |
| distinct-m3-d4, one-shot 8 | +22.568% / +8.632% | +23.758% | +6.062% |
| distinct-m3-d8, prepared 128 | +12.567% / +9.805% | +2.133% | +4.498% |
| distinct-m4-d4, prepared 32 | +14.540% / +12.235% | +2.238% | -8.016% |

No case passes the required AND condition. Dense4 retains an adverse
optimized-source tail after reversal, with a -4.250% source-normalized paired
median reduction. Distinct-m3-d4 has >5% null bias but also a >5% reversed
optimized-source tail. The remaining cases lack comparable >5% null bias.
Reversal uses matched source samples and optimized-source p95 divided by
reference-source p95; it does not negate an aggregate. No scheduling, GC or
other noise cause is asserted. Run no further identical R30c comparisons.

`r30c-initial-decision.json` and `r30c-pending-decision.json` preserve their
original bytes. `r30c-decision.json` and the actual exit-0
`r30c-final-audit.py` receipt retain all gains, negative medians, isolated
tails and finite controls. Six comparisons are rejected; the two identical
source nulls are diagnostic. Native correctness remains 478 methods,
475 pass and three explicit cgroup skips, actual exit 0. R32 remains the
production baseline. Any further optimization must use a materially different
strategy with a new source identity and qualification; these finite results
do not establish global performance exhaustion.
