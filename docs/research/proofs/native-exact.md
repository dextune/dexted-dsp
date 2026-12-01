# Native represented-coefficient arithmetic invariants

## Claim and scope

For finite IEEE binary32 or binary64 rows `[b0,b1,b2,a1,a2]` and a finite
binary64 `gamma > 0`, the native biquad predicate returns 1 exactly when the
original denominator is strictly Schur and the ideal fixed LTI frequency
response has strict maximum gain below `gamma`. The bounded SOS predicate
returns 1 only after proving the same statement for all original sections and
their cascade. Resource exhaustion may return UNKNOWN.

This is an implementation review note, not an external sign-off or a formal
verification of C++/Boost. The underlying proof obligations are
[biquad strict positivity](biquad.md) and [cascade positivity](cascade.md).

## Dependency and obligation checks

| Obligation | Argument / implementation |
|---|---|
| Exact input value | For normal IEEE values, signed significand times `2^(exponent-bias-fraction_bits)`; for subnormal values, exponent is `1-bias-fraction_bits`. Trailing zero removal is exact. Signed zero maps to mathematical zero. NaN/Inf are rejected by exponent bits. |
| Common coefficient scale | `scale_exp` is the largest necessary negative exponent, including zero for the implicit coefficient 1. Each signed significand is shifted as a positive magnitude, then its sign is restored. |
| Strict stability | Exact integer Jury expressions are checked for each original section. Algebraic pole cancellation never bypasses this check. |
| Strict gain | The integer polynomial is a positive rescaling of `gamma^2 D-N`. Endpoints and the interior convex-quadratic vertex are evaluated exactly. Equality is rejected. |
| Fixed-width equivalence | The width estimate chooses an implementation only. Checked Boost operations raise on overflow; the answer is recomputed using arbitrary precision. No saturated/wrapped result is accepted. |
| SOS normalization | Dividing both `N` and `D` by the same positive common content preserves `N/D` and the sign of `gamma^2 D-N`. Independently normalizing their contents without scale tracking would not preserve this claim and is not done. |
| Bernstein normalization | Dividing a Bernstein coefficient vector by a positive integer preserves every coefficient sign. Subdivision is linear, so subsequent child vectors represent a positive rescaling of the same restricted polynomial. |
| Limits | Input, degree, node and bit limits fail closed. They do not turn incomplete arithmetic into a negative mathematical conclusion. |

The checked types are Boost sign-magnitude integers with 64/128 magnitude bits,
not a claim of using built-in two's-complement integers. The fixed-width
operations avoid shifts of negative values. Boost documents checked arithmetic
and conversion behavior in its
[cpp_int contract](https://www.boost.org/doc/libs/1_83_0/libs/multiprecision/doc/html/boost_multiprecision/tut/ints/cpp_int.html).

## Executable checks

- `src/cpp/tests/test_native_precision.cpp`: raw IEEE boundaries, strict equality,
  subnormal thresholds, max finite, complete request validation, checked-path
  selection, deliberate checked-overflow fallback, 1,000 fixed/exact
  differentials, relative-scale preservation and C ABI buffer canaries.
- `dev/tests/integration/test_native_precision.py`: both wrapper precisions, refusal of implicit
  f32 rounding, signed-zero representation, invalid trailing rows and budgets.
- `dev/tools/validation/native_precision_audit.py`: a separately expanded rational SymPy gap
  with exact root counts, and Fraction comparison for biquads. Its seeded
  cases and results are emitted for audit. Sampling is not a universal proof.

The SymPy test uses the fact that a nonzero real polynomial with positive
endpoints and no root in `[-1,1]` has constant positive sign there. It checks
identically zero polynomials and original-section stability separately.

## Independent cover consumer

The additional `verify.hpp` contract is a sound acceptance of legacy dyadic
covers, conditional on exact Boost rational arithmetic and correct execution.
It does not claim completeness under finite operation/bit budgets.

1. The caller's finite represented coefficients and positive threshold are
   imported independently as rationals. Each original section is checked for
   strict Schur stability.
2. Direct cosine expansion forms the squared magnitudes. Independent rational
   convolution reconstructs `Q = gamma^2 product(D_j) - product(N_j)`, and the
   claimed trimmed degree must match.
3. Each leaf `(i,d)` maps to `[i/2^d,(i+1)/2^d]` in `t`. An exact common 2^128
   grid checks first endpoint zero, adjacent equality, and final endpoint one.
   Overlap, gaps, duplicates and out-of-range indices are rejected.
4. For each leaf, substitute `c = (2i/2^d-1) + (2/2^d)t`. Its exact rational
   power coefficients are converted directly to Bernstein coefficients on
   `[0,1]`. All coefficients must be strictly positive, so the Bernstein convex
   combination is strictly positive on the closed leaf. The complete cover
   implies `Q > 0` on `[-1,1]`.
5. The Python binding additionally checks the complete legacy metadata and
   ordered coefficient/threshold hex identity supplied by the caller. A native
   low-level cover call alone is not a serialized JSON metadata verifier.

The consumer does not include the integer producer's header or share its
polynomial/transform/IEEE decoder. Both use Boost, and both are maintained in
this repository. The recorded provenance remains internal implementation
review, not external independent review.

`src/cpp/tests/test_native_verifier.cpp` exercises a complete depth-128 cover,
malformed topology, metadata-independent degree checks, strict equality and
budget exhaustion. `dev/tests/integration/test_native_verifier.py` checks metadata binding,
unknown codes and independence from Python producer/oracle helpers.
`dev/tools/validation/native_certificate_audit.py` compares native and Python rational
consumers against a third exact root-count decision on a finite corpus.

## Portable proof production

The native export path attaches `(index,depth)` to each integer Bernstein node.
The initial interval is `(0,0)`, and subdivision assigns `(2i,d+1)` and
`(2i+1,d+1)` to the left and right children. Thus the topology is preserved
by induction. It emits a leaf only when all coefficients are strictly positive,
and emits a complete cover only after all pending nodes are discharged. Its
native integer positive-content reductions preserve these signs, so the
independent unscaled rational checker accepts the same mathematical cover.

A depth at most 128 permits every leaf index in 128 unsigned bits. A complete
binary subdivision tree with at most 100,000 visited nodes has at most 50,000
leaves; this is also an explicit export limit. Positive completion and buffer
completion are distinct. An insufficient buffer receives no partial leaves;
the caller must inspect the return code and completion flag. Failed or unknown
solves clear all accumulated leaves before export.

The native C interface is stateless and reruns a capacity query from the input
of each call. It does not attest caller-owned memory that changes between calls.
The Python wrapper creates an owning represented snapshot before export and
uses that same buffer for a retry and for the v1 coefficient/threshold binding.
Native/Python consumers then verify the produced cover against caller data.

`src/cpp/tests/test_native_proof.cpp` checks query and insufficient capacity,
canary preservation, failure/UNKNOWN clearing, ABI versioning, IEEE extremes
and a degree-two positive polynomial requiring more than 64 index bits.
`dev/tests/integration/test_native_proof.py` checks canonical bytes, Python Fraction/native
cross-verification, immutable capacity retries and malformed resource options.
Native v1 failure reports do not yet carry independently checked rejection
witnesses; the exact root-count/hybrid contract remains separate.

## Remaining gates

Review provenance is implementation self-review plus automated differential
checks. External mathematical review, all supported compiler/OS combinations,
independent hardware measurements, rejection certificates and hardened
process/resource integration remain separate requirements. No gain in performance, memory or real-world safety follows
from this document alone.
