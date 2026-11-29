# R32: independent integer Bernstein basis conversion

## Scope and hypothesis

This candidate starts at `69eabe91d9addfdf5b24f861bea049cb95928aca` and extracts
only the Bernstein basis transform from the rejected R23 composite. R22's
endpoint evaluator and polynomial remainder changes are excluded. The accepted
Horner, remainder, Sturm, producer, and subdivision implementations remain
unchanged. The checker reconstructs its own transform; it imports no producer
arithmetic or witness.

The two existing quadratic-size triangles perform a checked Fraction multiply
and add for every term. Clearing one input denominator and one binomial
denominator replaces those repeated rational reductions with integer
accumulations, followed by one canonical Fraction construction per output.
It does not cache caller data or share mutable work between requests.

The route is restricted to an exact list or tuple with degree 3 through 64,
ordinary arithmetic protocols, enough original operation allowance, and proved
integer sublimits. Every miss runs the literal original transform. In
particular, small-degree calls and insufficient-work prefixes retain the
original route. A conservative admission miss can add preflight overhead;
full frozen comparisons must measure that cost as well as successful routes.

## Exact identity and sufficient bounds

Write the degree as `n`, the common input denominator as positive `D`, and
`p[j] = A[j]/D`. Let `M = lcm(comb(n,k))`, `ell = bit_length(M)`, and
`c = n.bit_length() = ceil(log2(n+1))`. For a checker cap `bits`, compilation
requires:

- every scaled input numerator has at most `B = bits-2*n-ell-2*c` bits;
- `bit_length(D) <= floor((bits+1)/2)-ell`;
- the separately bounded construction of `M` succeeds, with
  `ell <= min(floor((bits+1)/2)-1, bits-2*n-2*c)`.

The first triangle uses the exact integer expression

`P[k] = sum(A[j]*comb(j,k)*2**k*(-1)**(j-k), j=k..n)`.

Each factor magnitude is bounded by `2**(2*n)`, and there are at most `n+1`
terms. Every prefix numerator therefore fits `B+2*n+c` bits. Its rational
denominator divides `D`. The admission also bounds the original nonzero
integer factors even when multiplied by zero; zero inputs cannot bypass an
old factor refusal.

The second triangle returns

`Fraction(sum(P[k]*comb(i,k)*(M//comb(n,k)), k=0..i), D*M)`.

For `k <= i <= n`, `comb(i,k) <= comb(n,k)`, so the nonnegative integer weight
`comb(i,k)*(M//comb(n,k))` is at most `M`. Every second-triangle prefix thus fits
`B+2*n+ell+2*c = bits` bits. Every denominator divides `D*M`. The denominator
admission gives `2*(bit_length(D)+ell) <= bits+1`, covering the original
addition estimates before cancellation. First-triangle operand/product bounds
and second-triangle numerator product estimates are no larger than the same
allowance. Thus every original checked arithmetic operation succeeds whenever
the compiler is admitted.

There are two triangles of `(n+1)*(n+2)/2` terms, each term charging one
multiply and one add. The exact original total is `2*(n+1)*(n+2)`. The wrapper
reserves this total only after successful pure compilation; insufficient work
or any bound miss preserves the literal per-operation debit/refusal order.
Final debit is outside the optional-allocation retry region.

Canonical input slot validation is necessary. A forged native Fraction with
internal ratio `2/4` can retain that representation under the old arithmetic.
The new compiler therefore requires positive exact-int denominators, exact-int
numerators, and coprime numerator/denominator pairs. Both scalar bit bounds
are checked before the additional gcd, so already oversized malformed inputs
do not trigger an unbounded speculative gcd.

## Callback and allocation preservation

The wrapper checks raw Fraction MRO descriptors and raw Budget class
descriptors before looking at caller values or the Budget instance dictionary.
Class attribute lookup itself is not used to inspect a changed descriptor.
Constructor, accessor, add/multiply, coprime-constructor, inherited missing-
attribute, finalizer, Budget method, and arithmetic-helper changes select the
literal original route. Budget instance overrides and nonstandard field/key
types also select that route.

An `AttributeError` from optional admission or compilation, such as a deleted
native Fraction slot, selects the original route. `MemoryError` from the same
optional region does likewise. The fallback and final original debit execute
outside that catch, preserving their actual exceptions and partial work state.

## Initial review failures are retained

The initial implementation passed its first 12 focused tests and 463-test
suite, but independent review found additional behavioral differences. Those
passing tests did not establish complete correctness. The exact initial source
is retained with SHA-256
`1a26810425d8a13cc65250b33c8e48ea277ddf9646f22b5acaa6d0c15109903c`.

`r32-initial-review-diagnostics.py` loads that snapshot only after asserting
its hash. Its actual execution reproduced all five differences:

1. A forged `2/4` input became `1/2`, changing raw output representation.
2. A later deleted Fraction slot raised before the original earlier bit-limit
   refusal and before its first debit.
3. A hooked `_from_coprime_ints` constructor was bypassed.
4. A Fraction finalizer observed 4 destructions instead of the original 68.
5. A changed class descriptor received an extra callback before the original
   first debit.

Raw observations, diagnostic source, immutable initial source/test snapshots,
launcher receipt, and logs are retained beside this note. The diagnostic exits
successfully only when these expected failures are reproduced; that exit is
not a correctness approval for the initial candidate. The corrected tests
cover these cases and the original independent polynomial identities, quota
boundaries, cap refusals, all 37 frozen roundtrips, tampering, and concurrent
request ownership. Actual corrected test outcomes are recorded separately in
the `r32-focused-v2` and `r32-python-suite-v2` receipts and logs.

Performance acceptance remains the responsibility of the predeclared frozen
comparisons; correctness receipts alone do not establish a speed improvement.
