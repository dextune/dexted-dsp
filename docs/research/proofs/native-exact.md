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

- `cpp/tests/test_native_precision.cpp`: raw IEEE boundaries, strict equality,
  subnormal thresholds, max finite, complete request validation, checked-path
  selection, deliberate checked-overflow fallback, 1,000 fixed/exact
  differentials, relative-scale preservation and C ABI buffer canaries.
- `tests/test_native_precision.py`: both wrapper precisions, refusal of implicit
  f32 rounding, signed-zero representation, invalid trailing rows and budgets.
- `tools/native_precision_audit.py`: a separately expanded rational SymPy gap
  with exact root counts, and Fraction comparison for biquads. Its seeded
  cases and results are emitted for audit. Sampling is not a universal proof.

The SymPy test uses the fact that a nonzero real polynomial with positive
endpoints and no root in `[-1,1]` has constant positive sign there. It checks
identically zero polynomials and original-section stability separately.

## Remaining gates

Review provenance is implementation self-review plus automated differential
checks. External mathematical review, all supported compiler/OS combinations,
independent hardware measurements and native proof generation remain separate
requirements. No gain in performance, memory or real-world safety follows
from this document alone.
