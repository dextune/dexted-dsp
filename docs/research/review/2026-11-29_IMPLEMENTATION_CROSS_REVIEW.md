# Internal implementation cross-review, 2026-11-29

## Verdict and provenance

**Primary verdict: computationally verified in the stated ranges.** Raw code
and mathematical reductions were independently reconstructed for the three
revisions below. No false-approval defect was found in their mathematical
acceptance paths. This is an internal project review by a separate assistant
from the component authors, using the `mathbox:proof-audit` checklist. It is
not an external human audit, a formal verification of Python/C++/Boost, or a
release-score assessment. Finite passing tests do not establish correctness
for every supported input.

| Component | Exact reviewed revision |
|---|---|
| Native represented IEEE predicates | `ec515095b6f1544a0d8c62820b79a3bc14d91367` |
| Experimental matrix certificates, including budget fix | `ce7cef258024f313566146a5447a9e9c0c4239bf` |
| Prepared products and hybrid positivity consumer | `f1bc2f4f322df17a24e0679c647f8ed859f12a7d` |

The source manifest (archived path `../../../validation/reviews/2026-11-29-crossreview-manifest.json`)
records per-file SHA-256 digests and native library digests. Detached review
worktrees, rather than moving author branches, were used for these tests.
The native precision implementation was also integrated under another commit
name by the parent workflow; this record identifies the source actually read
and compiled. No historical validation artifact was overwritten.

## 1. Native represented binary32/binary64 predicates

### Claim and dependency chain

For finite represented binary32 or binary64 section coefficients and positive
finite binary64 gamma, a native PASS claims strict original-section Schur
stability and strict gain below gamma for the fixed real LTI transfer function.
Runtime rounding, clipping, time variation and deployment approval are outside
this claim. A C caller must supply valid buffers of the documented lengths.

The audited chain was raw IEEE bits -> exact dyadic values -> common-scale
integers -> Jury conditions and squared-magnitude polynomials -> exact
quadratic positivity or a complete Bernstein cover -> typed C status.

### Reconstructed obligations

* Normal and subnormal exponent formulas, hidden mantissa bits, sign handling,
  zero handling and trailing-zero reduction preserve represented values.
  Decoded mantissas fit their signed carrier. Positive gamma is checked from
  finite raw bits; negative zero cannot satisfy positivity.
* The common denominator includes the normalized leading denominator 1.
  Every shift is applied to a nonnegative magnitude before restoring its sign.
  The strict Jury expressions are equivalent to the original real quadratic
  denominator conditions, including the boundary cases.
* For real x,y,z and c=cos(omega), the squared magnitude has increasing-power
  coefficients `((x-z)^2+y^2, 2*y*(x+z), 4*x*z)`. The gain-gap scale is
  positive. Endpoint tests plus `4*a*c-b^2 > 0` when the convex vertex is
  strictly interior are necessary and sufficient for degree at most two.
* If scaled coefficient magnitudes are below `2^W` and threshold numerator
  and denominator magnitudes below `2^G`, the implemented conservative gap
  width is `2*(W+G)+4`; the vertex expression fits below the further bound
  `2*gap_width+3`. Fixed-width selection is only an optimization. Checked
  overflow recomputes the original inputs using arbitrary-precision integers.
* Boost's checked fixed integers use signed magnitude. The examined
  [Boost 1.83 documentation](https://www.boost.org/doc/libs/1_83_0/libs/multiprecision/doc/html/boost_multiprecision/tut/ints/cpp_int.html)
  distinguishes arithmetic overflow from nonrepresentable construction and
  negative bitwise operations. The latter paths are excluded here by the
  actual decoded input widths and nonnegative-shift discipline. The local
  checked-shift implementation was also inspected.
* Each factor and accumulated SOS product removes one **common positive**
  content from numerator and denominator. Independent content removal would
  change gain; it is not performed. Zero numerators and reduced degrees retain
  the same ratio. Every original row is checked for finite coefficients before
  stability rejection, and original unstable denominators cannot be canceled
  into approval.
* Bernstein conversion and subdivision have positive scale. Every accepted
  leaf is strictly positive, and the producer must complete the full tree.
  Depth, node or integer exhaustion is UNKNOWN, never PASS. C entry points
  translate unexpected exceptions to an error code rather than approval.

### Finite evidence and limits

Fresh GNU/Linux Release builds passed all **3/3 CTest tests**, both normally
and with `-U__SIZEOF_INT128__`. The latter exercises the portable Boost path;
it is not evidence of an actual MSVC or macOS build. The C++ tests use explicit
failure counters/exit status, so Release does not disable their checks.
The Python native precision suite passed **5/5 tests**.

An independent rerun of the native exact audit used seed `31415926`, 64
generated cases per precision plus analytic cases: **156 cases, zero
mismatches, zero UNKNOWN**. The full inputs/results are preserved in the
native cross-review record (archived path `../../../validation/reviews/2026-11-29-native-precision-crossreview.json`).
An additional exploratory raw-bit run compared 500 finite biquads per
precision with the Fraction reference and found zero mismatches; that run is
not promoted to a reproducible release gate because its original inline
generator was not preserved.

The archived run can be reproduced from the reviewed revision with:

```sh
cmake -S . -B build-review -DCMAKE_BUILD_TYPE=Release -DBoost_NO_BOOST_CMAKE=ON -DBOOST_ROOT=/path/to/boost
cmake --build build-review --parallel 2
ctest --test-dir build-review --output-on-failure
PYTHONPATH=src python dev/tools/native_precision_audit.py build-review/libdexted_dsp.so --count 64 --seed 31415926 --output native-review.json
```

Compiler portability beyond the executed host, hard process-resource
enforcement and an external implementation audit remain separate obligations.

## 2. Experimental numerical-range and matrix bounds

### Claim and dependency chain

The supported profile is fixed finite represented real/complex matrices of
dimension 1..4, matrix-polynomial degree at most 16, and the documented
rational bit budget. The consumer checks a numerical-range enclosure, a
matrix-polynomial norm bound, or an autonomous transient bound according to
the specific schema. It does not prove forced, nonlinear or changing-system
behavior and does not authorize deployment.

The audited chain was original matrix identity -> Hermitian support matrices
-> exact positive-semidefinite factorizations -> bounded half-plane polygon
-> enclosing disk -> established complete spectral-set inequality -> checked
coefficient norm and transient inequalities.

### Reconstructed obligations

For direction u, the implementation uses
`H_u=(conj(u)*A+u*A*)/2`. Its independent real/imaginary reconstruction in the
consumer has the correct conjugation and signs. Checking every entry of
`h*I-H_u=L*D*L*`, with unit lower-triangular L and nonnegative real diagonal D,
establishes positive semidefiniteness, including singular cases. A zero pivot
in the producer is allowed only when its residual column is zero. The
consumer verifies the factorization identity and does not trust that pivot
procedure.

Each validated support contains all unit-vector Rayleigh quotients. Cardinal
directions make the intersection bounded. The consumer enumerates feasible
pairwise boundary intersections itself and requires exactly the canonical
vertex set. For a nonempty bounded planar polyhedron, every extreme point is
an intersection of independent active constraints; this also covers segment
and point degeneracies. A disk containing all vertices contains their convex
hull and hence the numerical range.

The [Crouzeix-Palencia paper, arXiv:1702.00668v1](https://arxiv.org/html/1702.00668v1)
was checked at Theorem 6 and its stated complete matrix-valued extension.
The established constant is `1+sqrt(2)`. Polynomials satisfy its analytic
hypotheses; the tensor-order convention used here is related by a unitary
flip. The checker requires a rational constant at least this large. It does
not substitute the conjectural constant 2.

Entrywise magnitude upper bounds imply both Frobenius and induced
one/infinity norm upper bounds for each coefficient matrix. Taking the
smaller of those two valid bounds remains valid. The consumer independently
checks these inequalities and the radial polynomial sum. For autonomous
powers, k=0 is checked as 1 and k>=1 uses the proved disk bound. A radius below
1 is a sufficient decay condition; failure of that sufficient condition is
not a claim of instability.

### Finding and resolution

At initial revision `3bbb38f`, an in-cap encoded radius `2**32767` could pass
verification after its unchecked square exceeded the stated stored-value bit
cap. This was a resource-contract defect, not a false matrix norm bound.
Revision `ce7cef2` bounds checked radius/coordinate squares, entry-magnitude
squares, coefficient-bound squares and the Frobenius sum, and documents that
bounded Fraction temporaries can be larger than stored/checked values. The
reported case now fails closed. The final revision passed **9/9 matrix tests**,
including this regression; no wider optional testing followed the fix.

No remaining mathematical acceptance defect was found in this profile.
Shared exact-arithmetic/input primitives remain part of the consumer's trust
base; implementation separation is not a separate arithmetic foundation.

## 3. Prepared products and exact hybrid positivity

### Claim and dependency chain

The v2 PASS claim is strict original-section Schur stability and
`sup_omega |H(exp(i*omega))| < gamma` for 1..32 fixed represented binary32 or
binary64 real biquads and a positive finite binary64 threshold. Exact
rejections are checked through a separate function and never approve a
filter. UNKNOWN has no approving interpretation.

The audited chain was owned input/precision identity -> common-scale exact
factors -> joint-content product tree or whole-interval factor bound -> strict
quadratic/Bernstein/Sturm decision -> separately reconstructed Fraction
consumer, with caller-owned expected inputs.

### Reconstructed obligations

Balanced product-tree construction and replacement preserve the numerator to
denominator ratio by induction: each leaf has the exact ratio, multiplication
preserves it, and removing one common positive integer from the pair leaves
it unchanged. Changed ancestors are rebuilt from the new child and immutable
unchanged siblings. Threshold changes form `u^2*D-v^2*N`, and its final
primitive normalization is positive. Zero polynomials are retained as zero.

The factorized route independently bounds every quadratic numerator maximum
and denominator minimum using endpoints and any interior stationary point.
With positive denominator minima, the product of these ratios bounds gain
squared on the whole interval. Approval uses a strict comparison. The
consumer recomputes this sufficient bound from original rational coefficients
and does not trust cached producer values.

The primitive pseudo-division step uses a divisor with positive leading
coefficient. Each elimination multiplies the dividend by positive alpha,
subtracts a divisor multiple, and removes only positive content. Its final
negative remainder is therefore a positive multiple of the ordinary negative
rational remainder. Inductively, Sturm signs are preserved. The independent
consumer instead performs Fraction Euclidean division and normalizes by the
absolute leading coefficient, which likewise preserves signs.

The archival primary source
[Reitwiesner, J. Res. NBS 78B(1), 1974, pp.39–43](https://nvlpubs.nist.gov/nistpubs/jres/78B/jresv78Bn1p39_A1b.pdf)
was checked, especially Section 2 on p.40. It states distinct-root counting
for repeated as well as simple roots and permits positive scaling. Its
endpoint restriction on the terminal GCD follows here from requiring
nonroot endpoints of the original polynomial. With no roots and a positive
value at zero, continuity gives strict positivity throughout the interval.
Endpoint zeros, an identically zero polynomial and any interior root,
including an even-multiplicity tangency, forbid strict approval.

The cover checker follows the binary tree in left-to-right order, checking
each leaf's rational Bernstein coefficients and requiring complete coverage,
matching node count and matching maximum depth. Missing, duplicate,
overlapping and reordered intervals fail. Degree, schema, method, exact input
hex values, input digest, precision, threshold, strictness and model scope are
bound to caller expectations. JSON booleans cannot impersonate integer proof
fields. A v1 report cannot be accepted as v2, and a rejection cannot be
relabelled as PASS without the independently reconstructed condition failing.

### Finite evidence and limits

The frozen revision passed **18/18 hybrid tests**. These include 300 generated
polynomial comparisons with SymPy, 80 SOS decisions against an independent
rational symbolic polynomial, scale preservation, signed zero, incremental
updates, repeated roots, endpoints, one-ULP threshold neighbors, exact
nondyadic tangency, malformed covers and resource exhaustion.

The separate [constructed-factor generator](https://github.com/dextune/dexted-dsp/blob/43f2bf1938d4126df1abbc87d2019722ef8dd6c8/dev/tools/audit_hybrid_constructed.py)
uses known real roots and strictly positive quadratic factors to establish
expected answers without a root solver. The preserved
result (archived path `../../../validation/reviews/2026-11-29-hybrid-crossreview.json`) covers
**251 polynomials of degree at most 18**: 20 strictly positive cases, 231
nonpositive cases, and 81 endpoint/zero cases. For the other 170 cases it
checks distinct-root counts in both the primitive producer and Fraction
consumer. Results: **zero mismatches, zero UNKNOWN**. Both leading signs,
repeated rational roots, irrational repeated roots, endpoints and roots
outside the interval occur in this finite family.

```sh
PYTHONPATH=/path/to/frozen-revision/src python dev/tools/audit_hybrid_constructed.py --output hybrid-review.json
```

Scalar work and bit budgets are not wall-clock or RSS guarantees. Conservative
estimates may refuse valid proofs. Dictionary/object APIs assume ordinary
trusted objects; arbitrary Python behavior belongs behind the separate bytes
and process boundary. This review does not establish completion for every
degree-64 input or certify benchmark speedups.

## 4. Follow-up native consumer observation

A subsequent code read of native consumer revision
`d2be054381f041d24e8a0e9ee89000c3ae284541` found a metadata gap outside the three
completed revision reviews above. `NativeCascadeVerifier.verify` allowed a
missing or changed `scope` field, as did the pre-existing Python
`verify_cascade`. A valid gain proof could therefore carry unsupported prose
about its model scope while still receiving True. The mathematical gain
predicate remained unchanged and sound; the metadata contract needed
tightening. Both owners were notified, and the native author committed to a
canonical-scope check and regression tests. This record does not claim review
of a later fix or native proof-export implementation.

## Remaining acceptance obligations

The examined mathematical reductions pass this internal review subject to
their explicit input models and arithmetic dependencies. Remaining release
obligations include external human mathematical review, independent host and
compiler reproduction, licensed field data, hard-bound execution where
requested, and scope-specific deployment integration. None is replaced by
the finite computational results recorded here.
