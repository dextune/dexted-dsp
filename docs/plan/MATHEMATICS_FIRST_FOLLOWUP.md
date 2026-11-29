# Mathematics-first follow-up execution plan

Date: 2026-11-29. Starting revision: `b558961e4eb086f0775c2c10e5aa63234e441823`.
This is a continuation of the [master plan](MATHEMATICS_FIRST_95_MASTER_PLAN.md)
and [execution ledger](MATHEMATICS_FIRST_EXECUTION.md), not a release approval.
The prior conversational 68/100 assessment is informal; the official
qualification score remains unassigned. No gate is removed.

## Objectives and measured starting point

- Mathematical correctness is non-negotiable: strict whole-band gain,
  original denominator stability, represented coefficient identity, fail-closed
  resource and error paths, independent consumer verification.
- Published pilot: 1,200 synthetic inputs, five solver paths, no observed
  discrepancies; 1 million Python biquad fuzz attempts (984,565 finite
  comparisons). These do not cover all SOS or native inputs.
- 6-section Butterworth p50: Python 20.7375 ms, native 5.2411 ms;
  32-section attenuation: Python 16.0775 ms, hybrid 3.0837 ms.
  Single-section legacy implementation remains the stronger comparator.
- Compact proof transport: 48.5659% fewer wire bytes versus canonical JSON
  on 37 cases; all case p50 values were slower. Revised minimum 20%,
  preferred >=40%; no arbitrary 70% requirement. Keep the historical data.
- Matrix pilot: direct powers faster for all 12 tested matrix/horizon pairs;
  no practical advantage established. Use a different target contract only
  if motivated before measurement, not to hide this outcome.
- miniDSP, WebRTC and Beocreate are exploratory public-source reproductions;
  not independent downstream adoption or qualified production corpus.

## Work packages and exit criteria

| ID | Priority | Implementation | Evidence required |
|---|---|---|---|
| F01 | P0 | Independent rational checker: optimize exact interval extrema and/or polynomial arithmetic without importing producer decisions | Baseline/modified comparison with identical proofs and caller limits; differential tests, malformed proofs, high-Q/extreme dyadics |
| F02 | P0 | Prepared verification/threshold reuse, explicit caller-owned immutable data; profile crossover versus dedicated biquad and native engines | Warm/cold 1/2/4/8/16/32 SOS, p50/p95/p99, allocations/RSS; no weaker contract; old proof schemas continue working |
| F03 | P0 | Extend exact matrix research to reusable, rigorous long-horizon or infinite-tail claims and tighter symbol enclosures where justified | Compare same-contract block contraction/direct powers/Lyapunov where available; negative results retained; theorem constant 2 disabled until gate |
| F04 | P0 | Expand adversarial SOS/native/decoder cases; retain exact oracle outcomes, bit budgets, shrinking and reproducible seeds | Distinct cases by digest; distinguish attempts from unique and finite comparisons; sanitizer/fault injection |
| F05 | P1 | Certified frequency masks and peak regions (A09/A10), then represented-coefficient robustness (A11) | Exact/rational or directed rounding witnesses; endpoint/tangency/repeated-root tests; no runtime safety claims |
| F06 | P1 | Resource limits, controlled cross-host benchmarks, 24h/72h real wall-clock worker soaks | Hard RSS enforcement separate from address-space limits, host metadata, raw logs; do not simulate elapsed hours |
| F07 | P1 | Real-data adapters, integration examples, release/SBOM provenance and independent evaluation | Licensed data lineage, external reviewer and adoption artifacts; internal demos not counted as external approvals |

## Execution rules

1. Freeze source revision and fixtures before timing; for each performance change,
   retain all timed trials, comparator identity, environment and adverse results.
   Compare the same verification and serialization boundary. Prefer >=30 warm
   trials per case/method; exploratory microbenchmarks do not qualify release.
2. Prove the changed exact-arithmetic identity before implementation. Keep
   producer and verifier code independent; no new trust in producer witnesses,
   no unchecked limits, no relaxing strict inequality.
3. Test invalid input, equality, signed zero, malformed proofs, precision
   binding, resource exhaustion and compatibility as applicable. CI plus
   local test evidence is preferable; state if either is unavailable.
4. Push small checkpoints to main, never force-push, preserve concurrent
   changes. When possible preflight code changes on a temporary branch or
   isolated checkout; do not publish a known failing engine. Link commit and
   test records in this ledger. No changes to historical measured artifacts.
5. Preserve M0–M7 and G0–G7, revised proof-byte target, and independent
   review/data prerequisites. Record implementation separately from measurements.
   No score inflation based on internal tests or number of files.

## Checkpoint ledger

| ID | State | Evidence |
|---|---|---|
| F01 | EXECUTED (internal pilot) | [Raw 47-case CI measurements](../../validation/factorized_checker/20261129-a0e0e9b.json); 15 factorized cases all faster, median case p50 speedup 1.4106x |
| F02 | EXECUTED (internal warm-path pilot, factorized only) | [Raw 15-case threshold sweep](../../validation/prepared_factor_checker/20261129-1052016.json); median per-case warm p50 speedup 60.72x |
| F03a | EXECUTED (internal pilot) | [Raw 11-case measurements](../../validation/matrix_support/20261129-089a047.json); 9/9 small-matrix cases faster; median 1.3027x |
| F03b | EXECUTED (internal pilot; adverse for Crouzeix) | [Raw 17-case comparison](../../validation/matrix_decay_tail/20261129-0255de7.json); range 10/17, direct 13/17; direct faster on all joint approvals |
| F03c | EXECUTED (internal pilot; improved bound quality, adverse direct performance) | [Raw 9-case comparison](../../validation/matrix_centered/20261129-1bbc3e9.json); centered tighter than radial in 6/9, 27/27 exact Gram checks passed; FLINT faster in all nine |
| F04–F07 | PLANNED | Starting source and above criteria |

F01 targets the factorized proof path, not general Bernstein/Sturm or native timing. F03 remains a research track, separate from
product correctness. An externally qualified 9.5 score requires evidence beyond
this session and cannot be guaranteed by code edits alone.

## F01 result, 2026-11-29

Measured engine source: `a0e0e9b949bb22583097869104f2e1701a069f0d`, [CI run](https://github.com/dextune/dexted-dsp/actions/runs/46250139108), Ubuntu/Python 3.13 job 141306292950.
Same in-memory independent verifier, same producer proof and caller expectations;
only the exact factor extrema function changes. The 37 frozen hybrid cases
and ten analytic controls are all retained (2,820 timed calls, 30 per method
per case, five warmups). This is a shared CI runner, not dedicated-hardware
replication. All proof decisions matched the predeclared expected statuses.

| Cohort | Cases | Median of per-case p50 speedup |
|---|---:|---:|
| Factorized proofs | 15 | 1.4106x |
| Other proof kinds (unchanged calculation) | 32 | 1.0009x |

All 15 factorized case p50 values improved. Examples: attenuation-32
1.6168335 -> 1.0957925 ms; FP64 control-32 2.302192 -> 1.569707 ms.
Other-path timing fluctuations are not claimed as an improvement.
The new regression suite checks 1,010 rational quadratics against independent
point evaluation, strict equality, proof tampering and budget exhaustion.
This is a verification-only microbenchmark excluding proof generation,
serialization, parsing, I/O, worker supervision and RSS. No overall M2/M3
qualification or numeric score is awarded.

## F02 result, 2026-11-29

The first preflight ([run 46250658165](https://github.com/dextune/dexted-dsp/actions/runs/46250658165))
caught an undefined local variable on the existing Bernstein-cover path
during metadata refactoring. That source was never promoted to main.
The fix restored the validated resource metadata binding and was rerun.

Measured source: `10520167825166505092e81aa0156d3c49ca25d7`,
[corrected preflight](https://github.com/dextune/dexted-dsp/actions/runs/46250735254),
Ubuntu/Python 3.13 job 141308150528.
The 15 factorized inputs are the five frozen attenuation controls and ten
FP32/FP64 analytic controls. Four caller thresholds, 30 timed trials per
method and threshold, five warmups, 3,600 warm verification observations
and 450 separate preparation observations. The same proof and caller
expectations are used for both lanes. Preparation is charged separately;
the baseline is the **same-revision unprepared checker**, not a competing
external library.

| Example | Unprepared p50 (ms) | Warm prepared p50 (ms) | Preparation p50 (ms) |
|---|---:|---:|---:|
| attenuation-02 | 0.144955 | 0.010766 | 0.171875 |
| attenuation-32 | 2.020255 | 0.016695 | 2.648106 |
| FP64 control-32 | 2.978571 | 0.016585 | 3.454051 |

Median of case p50 speedups: 60.7214x; range 13.4641x–216.3377x.
All prepared and unprepared calls returned the expected strict PASS.
The preparation cost means this is not a single-call speedup. Summing the
reported p50 values suggests amortization at 2–2 checks for these cases,
but that is a descriptive calculation, not a measured break-even distribution.
The shared CI runner, fixed synthetic factorized cohort, and in-memory
verification boundary exclude producer, JSON parsing, serialization, I/O,
worker and RSS costs. Non-factorized witnesses are unsupported by this
optional API and still require the ordinary verifier. M2 overall, the
general prepared pipeline and external qualification remain unapproved.

Raw samples and source fingerprints are retained. No source or prior
benchmark artifacts are overwritten by this evidence commit.

## F03 experiment definition (before new timings)

The previous [finite-power counterevidence](../../validation/matrix_transient_v1/README.md)
remains binding: Crouzeix radial bounds were slower and never tighter on
that finite cohort. Do not hide it. Two separable changes are justified:

- F03a: for Hermitian 1x1/2x2 support matrices use the exact principal-minor
  criterion for positive semidefiniteness of h I-H during bisection.
  Preserve the same Gershgorin bracket, bisection count, final LDL*
  certificate and independent consumer; do not trust floating eigenvalues.
  Compare byte-identical proofs and producer+consumer timings against the
  old LDL-at-every-step search on the old four matrices plus fixed complex,
  degenerate, unstable-radius and dense 3x3/4x4 controls. Keep all outcomes.
- F03b: certify the distinct requested statement
  "for every integer k >= N, ||A^k||_2 < gamma", for fixed represented
  binary64 matrices. This answers a genuinely unbounded-time question,
  without claiming to simulate or test real elapsed time. Use the established
  Crouzeix-Palencia constant, strictly contractive numerical-range radius and
  outward fixed-point binary exponentiation, with bounded integer work.
  Include a strong exact direct-power block-contraction comparator for the
  *same* tail assertion: ||A^(qm+s)|| <= ||A^m||^q max_(0<=s<m)||A^s||.
  Compare coverage, bound tightness and full verification cost; neither
  failure to find a witness nor UNKNOWN means unstable. Retain unfavorable
  cases, compare with Lyapunov where practicable, and keep the feature
  experimental until independent review. No threshold relaxation or
  unverified constant-two theorem.

Use frozen deterministic fixtures, separate cold and warm measurements,
>=30 timed observations/case/method, complete raw logs and explicit proof
scope. A successful speedup in support construction is not by itself
evidence of a matrix-engine advantage over external baselines.

## F03a result, 2026-11-29

Measured source `089a0474da5351dd2148447be4702a463330deb4`;
[preflight CI](https://github.com/dextune/dexted-dsp/actions/runs/46253013813),
Ubuntu/Python 3.13 job 141315295301. Old four matrices plus seven frozen
controls, 30 timed calls per case and method, 660 retained warm
observations; 22 first calls and five warmups per lane were separate.
All canonical numerical-range proof bytes matched the baseline, including
the final LDL* factors, polygon and radius. Both independent consumers
accepted matching certificates. The tests also compare 50 matrices x
five refinement counts x sixteen directions (4,000 support witnesses);
these are not 4,000 distinct matrices.

| Case | Old pipeline p50 (ms) | F03a p50 (ms) |
|---|---:|---:|
| Jordan 0.9 | 20.742688 | 15.984482 |
| Jordan 4 | 17.971398 | 13.581334 |
| Normal diagonal | 19.851198 | 14.762911 |
| Dense 3x3 control | 35.728864 | 35.791623 |
| Dense 4x4 control | 64.016615 | 63.995949 |

All nine dimension <=2 cases improved, with median per-case speedup
1.3027118x (about 23.2% less time); dimensions 3/4 are unchanged controls
and their fluctuations are not claimed as gains. Timings include range
production, canonical JSON serialization, parsing and the same independent
consumer. This is a one-host internal measurement, not a comparison
against external libraries or a reversal of the earlier finite-power
counterevidence. The matrix performance and external review gates remain open.

## F03b result, 2026-11-29

Measured source `0255de7c13c778e0ee0eb08f10acd15f05871279`;
[preflight CI](https://github.com/dextune/dexted-dsp/actions/runs/46253593584),
Ubuntu/Python 3.13 job 141317117862. Seventeen preregistered requests;
30 retained warm calls per method, 1,020 observations, with first calls
and five warmups separated. Producer, canonical serialization, parsing
and independent consumer are timed together. All predeclared outcomes
matched, no UNKNOWN was accepted, and every repeated wire result matched.

| Method | Strict tail certificates | UNKNOWN |
|---|---:|---:|
| Crouzeix numerical range | 10/17 | 7 |
| Direct block contraction | 13/17 | 4 |

For the ten jointly certified requests, the direct pipeline was faster
in all ten. Median of case p50 range/direct time ratios: 43.5698x
(range 18.8354x–57.6385x). The direct bounds were
strictly tighter in 7 cases, the numerical-range bounds
were tighter in 2, and 1 tied, by exact rational comparison.
These are first sufficient certificates, not best possible norm bounds.

| Request | Range p50 (ms) | Direct p50 (ms) |
|---|---:|---:|
| Jordan 0.9, N=64 | 14.180473 | 0.752862 |
| Diagonal, N=10^12 | 10.438662 | 0.328625 |
| Near-unit scalar, N=10^9 | 11.223336 | 0.231360 |

The direct route additionally proved both Jordan-4 requests and the
nilpotent request; the range route returned UNKNOWN. Unstable and unitary
controls and strict equality controls are not approved by either route.
N=10^12 is a mathematically quantified index, not executed samples or
elapsed-time stability evidence. The directed exponentiation has at most
63 iterations and finite dyadic rounding; it may be too conservative for
arbitrarily small gamma. See the [proof contract](../research/proofs/matrix-enclosure.md).

Disposition: retain both experimental APIs; prefer testing direct block
contraction for this tail contract. Do not claim Crouzeix superiority or
a qualified M4 score. The previous adverse finite-power evidence remains
unchanged. Independent external review, stronger Lyapunov comparisons and
broader matrix applications remain open. Further Crouzeix research should
target cancellation-aware matrix-polynomial symbol bounds and reuse, rather
than trying to beat the direct method on this demonstrated unfavorable tail cohort.

## F03c preregistration — cancellation-aware matrix-polynomial bounds

For P(z)=sum B_k z^k on a certified numerical-range polygon, center a disk
at the midpoint of the polygon's exact coordinate bounds and bound its
radius using all vertices. Translate the polynomial exactly to
P(c+w)=sum C_j w^j, then apply the same complete Crouzeix-Palencia theorem
to sum ||C_j|| r^j. No change to K, represented inputs, tensor convention or
the old radial proof format. The independent consumer must check the disk
and reconstruct translated coefficients using a different exact formula.
The norm-upper witness contract is unchanged.

The [frozen fixture](../../benchmarks/mathematics/matrix_polynomial_centered_cases_v1.json)
includes cancellation, complex, nonnormal, non-cancellation, constant and
dense matrix-coefficient controls. Benchmark three lanes: existing
origin-centered radial proof, centered proof, and public python-flint
exact direct tensor-polynomial evaluation with a checked norm upper.
The direct producer uses exact rational matrix Horner; the independent
direct consumer reconstructs from exact base powers and checks norm
inequalities. Direct norm bounds use exact scalar/2x2 Gram checks where
applicable and Frobenius/induced 1-infinity bounds otherwise; no claim of
optimal spectral norm. Pin the FLINT binding version, retain all trials
and compare the same upper-bound contract, including producer,
serialization, parse and independent consumer. Record quality and latency
separately; a smaller upper bound is not a speedup. Thirty retained warm
trials per method and case, first call and five warmups separate. Preserve
UNKNOWN, resource failures and negative comparisons. External mathematical
review remains required even if internal comparisons are favorable.

## F03c result, 2026-11-29

Measured source `1bbc3e9ba2b4535840a4dcc501cad8ab3705e283`;
[corrected preflight CI](https://github.com/dextune/dexted-dsp/actions/runs/46254443642),
Ubuntu/Python 3.13 job 141319756444. The initial workflow
[46254386350](https://github.com/dextune/dexted-dsp/actions/runs/46254386350)
failed YAML validation before any test job started; the installation
command was corrected on the preflight branch, not on main.

The nine preregistered cases were executed on python-flint 0.9.0,
FLINT 3.6.0. Thirty warm calls per method per case = 810 retained timings;
27 first invocations and five warmups per lane were separated. All 27
case/method certificates were accepted by their matching consumers and
passed the additional exact Gram PSD check on the independently evaluated
tensor polynomial. Exact FLINT Horner and base-power sums matched on
all nine cases; all repeated canonical proof bytes were deterministic.
These are finite synthetic cases, not universal implementation proof.

| Case | Radial upper | Centered upper | FLINT direct upper |
|---|---:|---:|---:|
| Scalar point, degree 8 | 61.873653 | 0 | 0 |
| Diagonal, degree 8 | 85.770095 | 5.621029e-10 | 2.328306e-10 |
| Complex matrix, degree 6 | 4.588493 | 2.076070e-6 | 6.635191e-7 |
| Dense 16x16 tensor, degree 16 | 3156.625127 | 9.054339e-15 | 1.765333e-22 |

These are decimal display approximations; the archive contains exact
rational encodings. A lower valid upper is tighter, not a speedup.
Centered vs radial: 6 strictly tighter, 3 equal, 0 looser.
Centered vs direct: 0 strictly tighter, 2 equal, 7 looser.

| Case | Radial p50 ms | Centered p50 ms | FLINT direct p50 ms |
|---|---:|---:|---:|
| Diagonal, degree 8 | 20.160573 | 21.074254 | 0.734458 |
| Complex matrix, degree 6 | 19.942093 | 22.308432 | 1.753159 |
| Dense 16x16 tensor, degree 16 | 99.226136 | 167.325437 | 39.346611 |

The centered pipeline was slower than radial in all nine (median
centered/radial p50 ratio 1.0453x). FLINT direct was faster than
centered in all nine (median centered/direct ratio 24.3929x,
range 4.2526x–46.3916x). The timing boundary is producer,
canonical JSON serialization, parse and independent consumer. The direct
method uses exact public FLINT tensor evaluation; the Gram cross-check
was outside timing for all lanes. The norm inequalities are not an
optimal spectral norm algorithm for arbitrary dimensions. Results use
one shared CI runner and no external reproduction or RSS comparison.

Disposition: exact translation fixes a real bound-quality weakness of
the previous radial proof but has **not** established practical superiority
over FLINT. Keep centered symbols experimental. The original finite-power
and F03b adverse evidence is retained. F03 next research candidate is
verified range reuse across many coefficient polynomials, with both cold
and warm direct FLINT comparisons and no selective removal of cases.
M4 remains not approved; no numeric qualification score is assigned.

## Next qualification wave: competitiveness and stability (2026-11-29)

The owner requests continuing work until competitiveness and stability each
reach at least 9/10. Do not convert a pilot or internal review into an approved
score. The existing M2/M4/M5 and industrial gates remain binding.
Use the following preregistered engineering exit conditions, not a replacement
for the official qualification rubric:

| Track | Near-term engineering objective | Evidence still required for >=9/10 |
|---|---|---|
| F03d / competitiveness | Exact centered numerical-radius disk without the 16-support polygon, bounded coefficient translation, small certificate | Same tensor norm-bound contract vs pinned radial, centered and exact FLINT direct pipelines; report every case, tightness, latency, proof bytes, first/warm and resource failure; representative holdout, independent hosts and external theorem/application review |
| F06a / stability | Separate disposable verifier for worker PASS claims; caller-byte identity, exact proof cap and policy binding | Fault injections for forged/swapped proof, wrong digest/schema/precision, verifier crash/deadline, recovery; cross-platform CI |
| F04 / stability | Seeded multi-section exact-oracle and transport tamper campaigns | Retained unique cases, exact independent results, no false approvals, shrinkable failures, native/sanitizer and parser coverage |
| F06b / stability | Enforce available OS memory policies and run bounded long-duration recovery tests | Hard RSS/OS resource evidence with honest semantics, 24h x3 and 72h x1 actual wall-clock runs, independent hosts |

### F03d mathematical hypothesis

For c=tr(A)/n, B=A-cI is traceless. For each unit complex u, the
Hermitian H=(conj(u)B+u B*)/2 has trace zero. If lambda is one of its real
eigenvalues, Cauchy-Schwarz on the remaining n-1 gives
lambda^2 <= (n-1)/n tr(H^2). Also
tr(H^2)=(||B||_F^2+Re(conj(u)^2 tr(B^2)))/2.
Hence for n>=2 a centered numerical-range disk has radius squared at most
(n-1)/(2n) (||B||_F^2+|tr(B^2)|). For n=2 this bound is sharp in exact
arithmetic because a traceless Hermitian pair has eigenvalues +/-lambda
and a direction aligns the complex trace term. For n=1 radius is zero.
Use outward rational square roots, exact translation of P(c+w), the
published complete Crouzeix-Palencia constant, and a separately reconstructed
checker. Do not require or claim a full polygon from this disk-only schema.

Evaluate the nine already frozen F03c polynomial cases, including all
controls, against the existing radial and centered proofs and the same
python-flint 0.9.0 direct baseline. Predeclare one new lane, no case
selection after results. Compare full producer + serialization + parsing
+ independent checking with 30 untrimmed warm trials, first/warmup separate;
also report tightness/bytes, exact Gram PSD checks and any UNKNOWN.
Do not assume the direct baseline can be beaten on small matrices.

### F06a fault containment

The prior worker's terminal envelope validates a claimed PASS shape, but
trusts the first process's proof-status receipt. Recheck that proof in a
separate disposable process with the *same remaining whole-request deadline*
and the caller-owned memory policy. A positive second receipt must bind the
immutable caller request bytes, exact serialized proof bytes and mathematical
identity. Validate the expected schema and proof byte cap before approval.
On failure or timeout, block approval and retain diagnostics. This is fault
containment for trusted code and malformed results, not protection against
arbitrary malicious same-UID execution or a hard RSS claim.

F03d EXECUTED: direct trace-centered disk, integer Horner and independent binomial consumer. [All nine raw comparison cases](../../validation/matrix_disk/20261129-e23c9b3.json).

F06a EXECUTED: separate disposable proof checker; seven new fault/recovery tests, [preflight CI](https://github.com/dextune/dexted-dsp/actions/runs/46258976233) and [main CI](https://github.com/dextune/dexted-dsp/actions/runs/46259283622) 11/11. Existing hard-RSS and long-duration gates remain unmet.

## F03d evidence and scope

Pinned source `e23c9b3c452cc706c47d4c5349cb59cd55f14e18`;
[preflight CI](https://github.com/dextune/dexted-dsp/actions/runs/46258731671),
job 141333275975. All 36 case/method exact Gram audits passed. All 9 disk
cases were faster than the centered-polygon lane, median per-case p50
speedup 17.7949x. Aggregate disk proof bytes were 67.39%
smaller than the centered-polygon format. Against direct FLINT, the disk
lane was faster in 4/9, and its bounds were equal in 2/9, looser in 7/9.
Only the zero control was both faster and equal in that cohort.
Do not describe all four faster cases as equal-quality wins. The direct
comparison is a rigorous upper-bound contract, not a fixed-tightness
threshold, and all unfavorable cases are retained.

## Engineering-only 9+ scope (owner request)

Actual project adoption / M6 is excluded from the current engineering
improvement target, not from the original 9.5+ qualification or release
gate. This is a 90-point subtotal across the other six categories. Aim
for **more than 90% in each category**, not merely a high weighted average.
Do not change previous evidence or assign points for unexecuted tests.

| Category | 9+ evidence target |
|---|---|
| Mathematics / correctness | Exact oracles for broad SOS and matrices, extreme bit patterns, strict equality; no observed false approval/rejection and independent review |
| Core performance | Representative same-contract p95/p99 wins, repeated and one-shot paths, frozen controls and independent CPU-family reproduction |
| Crouzeix | Practical rigorous upper-bound advantage versus strong public direct baselines at comparable tightness or a predeclared strict threshold, with external theorem/application review |
| Proof engine | Backwards-compatible, bounded serialization and independent recheck, adversarial forgery/tamper, measured proof bytes and verification cost |
| Stability | Fail-closed quotas, cross-platform fault recovery, exact producer/checker stress, actual 24h/72h wall-clock soak; hard memory policy semantics verified |
| Productization | Clean install, stable documented contract, reproducible package artifacts, SBOM and source provenance; formal release signoff remains separate |

### Next bounded engineering checkpoints

F03e: Cayley-Hamilton reduction of matrix-polynomial symbols before
certification. Compute a monic annihilator using exact centered matrix
arithmetic and reduce the coefficient polynomial modulo it. Independently
check annihilation and reconstruct the reduction via a distinct recurrence.
Compare the same nine F03c cases against F03d and FLINT with full
producer/consumer cost, including quality. A constant reduced symbol may
use its direct coefficient norm (identity tensor), avoiding Crouzeix's
factor only in that mathematically justified case. Retain all results.

F04: broaden exact synthetic SOS and certificate transport fault campaigns;
publish unique-case and attempt counts separately, preserve invalid and
UNKNOWN outcomes. F06: improve resource-policy implementation and add a
reproducible soak harness with actual elapsed-time accounting. F07
engineering-only: deterministic package audit, build provenance and
compatibility evidence, not third-party adoption. No external gates are
waived and no automatic release is authorized by this amendment.

F03e EXECUTED: exact centered characteristic quotient and independent matrix annihilation/binomial verification. [All nine comparison cases](../../validation/matrix_quotient/20261129-9e70efb.json).

## F03e result, 2026-11-29

Pinned source `9e70efb503ef6625fc2620b5e016276782b55fd3`, [CI](https://github.com/dextune/dexted-dsp/actions/runs/46260371873),
Ubuntu/Python 3.13 job 141338420006. All 27 case/method certificates
passed their consumers and additional exact FLINT Gram PSD tests.
All 810 warm timings are retained, with first-call and warmup costs separate.
Same nine frozen cases and the same public direct comparator as F03d.

| Comparison | Quotient tighter | Equal | Looser | Faster | Faster and no looser |
|---|---:|---:|---:|---:|---:|
| Disk | 7 | 2 | 0 | 3 | 3 |
| FLINT direct | 2 | 4 | 3 | 3 | 2 |

For a degree-16 polynomial on a 4x4 base and 4x4 coefficient matrices,
the reduced degree was 3: disk 20.631312 ms, quotient 16.140408 ms,
FLINT 23.550248 ms; quotient upper approximately 1.1244e-21 vs
direct 1.7653e-22 (looser). Scalar and Jordan cancellation reduced to
zero exactly, and the 8th-power diagonal case became a constant with
the exact direct norm bound 2.3283064365386963e-10.
The complex degree-6 case and constant matrix case had tighter valid
bounds than the FLINT comparator's chosen Frobenius/induced upper.
This is not superiority over FLINT's exact arithmetic or an optimal
spectral norm solver. The direct baseline was still faster in some
cases. A constant remainder is a justified direct coefficient norm
case rather than a Crouzeix-dependent gain. No external review,
independent host reproduction or M4 approval is implied.

## F04 expanded correctness pilot protocol

Freeze seed 20261130, precisions FP32/FP64, section counts 1/2/4/8/16/32,
six families and eight generated distinct cases per cell, plus six
opposed-scale 32-section controls. Retain full outcomes, unique input
digests, method-specific UNKNOWN counts, and errors with actual failing
coefficients. Analytic aligned maxima and original-section instability
are independent of producer code; mixed chains have <=4 non-all-pass
sections checked by SymPy exact root count and stable unity all-pass
extensions. Cross-check first small-order cases with full SymPy oracle.
Do not claim all general degree-64 root-counts or 100,000-case qualification.
Both Python v2 and native v1 pipelines must agree with the oracle whenever
definitive, and every positive proof must be independently checked.
Re-seal altered JSON into compact transport, mutate framing and change
v1 node/depth/degree metadata; never accept a modified claim.
All 576 generated cells plus six scale controls are retained; no
post-measurement filtering. Also harden legacy proof canonical types and
resource metadata without changing the v1 schema or process digit policy.

## F04 results, 2026-11-29

Measured source `c0779355389ff93fbb36babdaefd6bb6c1dd62fe`, [preflight CI](https://github.com/dextune/dexted-dsp/actions/runs/46261160110),
native Linux job 141340938113. [Complete per-input ledger and summary](../../validation/extended_sos_transport/20261129-c077935.json).
All 582 request digests were distinct. The independent exact aligned-peak
oracle and mixed-core SymPy root counting produced 154 strict approvals,
332 gain-limit failures and 96 original-denominator stability failures.
Both hybrid v2 and native v1 matched every definitive verdict (1,164
solver outcomes; no UNKNOWN in this pilot). All positive hybrid reports
were checked through the independent checker, serialized JSON and compact
transport; all positive native reports through the native and Python
consumers. All 36 separate full-symbolic small-order crosschecks agreed.
None of 2,772 mutation verification attempts approved an altered claim.
The ledger counts attempts per consumer, not unique tampered packets.
The first preflight generator used an invariant canceled one-section row;
the corrected seed-driven marginal section varies its exact a1 before
the executed campaign to ensure distinct cases. No result was discarded
after the corrected run. Native and Python v1 proof receipts now enforce
the full-binary-tree node and maximum-depth identities, and biquad witness
serialization is invariant to the caller's CPython digit policy.

This is synthetic coverage, not a population failure-rate estimate;
larger mixed cases use an analytically unity all-pass extension of a
small exact core. It does not replace general high-degree independent
oracle coverage, sanitizer campaigns or external mathematical review.

## F06b charged-memory preflight

Add an opt-in Linux cgroup-v2 policy for both disposable worker stages
with caller-delegated memory/pids controllers, no swap, OOM-group kill,
per-request cleanup and typed measured peak/event receipts. Preserve
unsupported strict RSS semantics rather than renaming charged memory.
Verify unsupported/no-launch and actual kernel OOM, residual descendant,
normal PASS and recovery where a private delegated leaf is available.
Do not mutate root/ancestor controller policy or run OOM injection on
an unspecified user host. The hosted CI test creates its own ephemeral
subtree; unavailable kernel delegation must be printed as unsupported,
not as passed kernel testing.

## F06b kernel results, 2026-11-29

Pinned source `699ea0b83f5c00cbd8b7dad4c34335cec3a75cc2`,
[preflight CI](https://github.com/dextune/dexted-dsp/actions/runs/46261692073),
Ubuntu job 141342605570. The explicit delegated kernel test step ran
all five tests (no skips in that step); ordinary cross-platform unit tests
still skip the three kernel-only cases without a delegated parent.

The normal two-worker request verified with memory.max=67,108,864 bytes
(64 MiB), swap disabled, pids.max=8, observed charged peak 11,214,848 bytes
(10.695 MiB), no OOM or residual process. The allocation fault injected
256 MiB into its dedicated leaf. The kernel reported 37 memory-limit
events, one OOM event and two OOM kills, peak 67,108,864 bytes; approval
was blocked and a following request verified. A residual descendant
following an otherwise valid result was killed and approval blocked;
the next request recovered. All temporary leaves were removed.
[Typed kernel receipts](../../validation/cgroup_worker/20261129-699ea0b.json).
The first full CI had 11/11 successful jobs. This establishes the
stated Linux charged-memory and cleanup behavior on one CI host only.
It does not establish an exact RSS cap, macOS/Windows hard memory
enforcement, independent reproduction or 24/72-hour wall-clock stability.
