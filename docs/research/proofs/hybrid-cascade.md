# Prepared SOS products and exact hybrid positivity

Status: implemented opt-in Python reference/producer and a separate Fraction
consumer. Finite computational evidence is recorded by the commands below;
external mathematical review and native implementation remain open. This
document does not claim a release score or a new mathematical theorem.

## Exact claim and scope

For 1..32 fixed real normalized biquads with finite represented binary32 or
binary64 coefficients, and a positive finite binary64 threshold gamma, a
checked PASS asserts both original section Schur stability and
`sup_omega |H(exp(i*omega))| < gamma`. Original unstable denominator factors
remain a rejection even when the transfer function cancels them. The model
excludes runtime roundoff, clipping, nonlinearity and changing coefficients.

The [legacy cascade proof](cascade.md) defines squared numerator/denominator
polynomials and the equivalent gain gap. New code does not change the legacy
`certify_cascade`, `prove_positive` or `verify_cascade` contracts or v1 proofs.
The opt-in APIs live in `dexted_dsp.prepared`, `dexted_dsp.hybrid` and
`dexted_dsp.verify_hybrid`.

## A02/A03: factors, common content and immutable products

A section is first decoded to integer coefficients using one exact common
power-of-two denominator, including the normalized leading denominator 1.
Let `N_j,D_j` be its integer squared-magnitude pair. Dividing **both** by the
positive gcd of all coefficients preserves `N_j/D_j`. A product node
multiplies its children's numerator polynomials and their denominator
polynomials, then again removes only joint positive content. Induction over
the tree proves that the root quotient is the original cascade response
squared. Numerator and denominator are never independently made primitive.

For positive `gamma=u/v`, the prepared gap is a positive integer rescaling
of `u^2 D-v^2 N`. Its final gcd normalization also removes only positive
content. Zero polynomials remain `[0]`, and trailing zero coefficients only
remove redundant degree.

`PreparedCascade` owns immutable section values, precision, hexadecimal input
identity, positive-scale products and original Jury conditions. Threshold
changes reuse the numerator and denominator products. `with_section(i,s)`
returns a new object, rebuilds the changed leaf and its ancestors, and shares
unchanged immutable subtrees. It updates the digest even for `+0` to `-0`.
This updates O(log m) nodes, **not** O(log m) coefficient arithmetic; polynomial
degree and integer bit sizes still determine each node's cost. Tiny filters
may be faster with the legacy sequential product.

## A02: sufficient factor bound before cascade expansion

Each factor's quadratic extrema on `[-1,1]` are evaluated exactly at the
endpoints and, when interior, at `-b/(2a)`. Therefore the exact upper bounds
`U_j=max N_j` and positive lower bounds `L_j=min D_j` imply

`|H|^2 <= product(U_j/L_j)`.

Only a product strictly smaller than `gamma^2` yields the `factorized` proof.
This route does not expand the full cascade polynomial for raw input; the
prepared value caches the sufficient bound. No division occurs if a lower
denominator bound is nonpositive. This is a **whole-interval** sufficient
bound. It can be loose for compensating sections. Adaptive factor bounds on
subintervals remain unimplemented and are not counted as completed A02 work.

The independent consumer recomputes the extrema from Fraction-valued original
coefficients; it does not trust or consume the producer's cached upper bound.

F01 replaces redundant endpoint and vertex evaluations in that consumer.
For q(x)=a*x^2+b*x+c, its endpoint values are a+c-b and a+c+b.
If a<0, the only possible interior maximum is at -b/(2a); if a>0, the
only possible interior minimum is there. The strict interior condition is
abs(b)<abs(2a); equality is covered by the endpoints. At that point,
q=c-b^2/(4a), by completing the square. Affine and constant polynomials
need only endpoints. Thus calculating the required numerator maximum and
denominator minimum this way yields the same mathematical factor bound.
All rational additions, multiplications and divisions use the existing
checker-owned arithmetic budget. Resource-limit outcomes can differ as the
arithmetic intermediates change; no cap is bypassed. Strict gamma comparison,
input binding, stability check and proof schema are unchanged.

## A04: direct single-section quadratic, then normalized Bernstein

A one-section input goes directly to the exact quadratic gap, before factor
extrema or product-tree construction. The integer producer uses the same
common-scale squared factors, joint positive content and strict quadratic
criterion as the general construction. A prepared single section reuses its
exact factor pair. Gap construction and quadratic arithmetic check their
integer operations against the caller's bit cap. Input integer decoding and
original Jury preprocessing retain their inherited fixed-binary-format
behavior outside `WorkBudget`; this change does not add a stricter bound to
that preprocessing. No depth, node or Sturm work is needed for this degree.
Original Jury stability and precision/input identity remain mandatory.

The proof retains the existing v2 `quadratic` witness. Earlier v2 factorized
proofs remain valid; neither v1 schema nor legacy APIs change. Prepared values
also reuse their immutable precision validation and input digest; the consumer
independently validates the caller's precision and reconstructs that digest.

The independent consumer computes the rational single-section quadratic
directly when a static bound proves that all intermediate arithmetic fits its
allowance. It requires the host's `sys.float_info` fields
`radix=2, mant_dig=53, max_exp=1024, min_exp=-1021`, finite built-in float
coefficients and threshold, at least 32,768 allowed integer bits, and at least
64 remaining scalar work units. It reserves all 64 units before arithmetic.
If any guard fails, the original per-operation checked Fraction path runs.
The threshold positivity check still occurs before this dispatch.

Here is the conservative bound, including mixed largest/subnormal inputs.
Write every intermediate as a reduced rational. All denominators remain powers
of two: this direct path performs no division by a polynomial coefficient.
For finite binary64 input `x`, `|x| < 2^1024` and its denominator divides
`2^1074`. Thus the following strict magnitude and denominator bounds apply:

| Quantity | Absolute value below | Denominator divides | Numerator absolute value below |
|---|---:|---:|---:|
| Squared-factor coefficient `q` | `2^2051` | `2^2148` | `2^4199` |
| `gamma^2 q` | `2^4099` | `2^4296` | `2^8395` |
| Gap coefficient `p_i` | `2^4100` | `2^4296` | `2^8396` |
| Endpoint `a +/- b + c` | `2^4102` | `2^4296` | `2^8398` |
| `4ac` | `2^8202` | `2^8592` | `2^16794` |
| `4ac-b^2` | `2^8203` | `2^8592` | `2^16795` |

For example, `(x-z)^2+y^2` has magnitude less than
`2^2050+2^2048 < 2^2051`; the other two factor coefficients are smaller.
The final vertex subtraction has the largest conservative temporary bound:
even an unreduced rational addition forms numerator cross-products less than
`2^(16794+8592)` and `2^(16792+8592)`, so their sum has magnitude less than
`2^25387`. Its denominator product is at most `2^17184`. Earlier products and
cross-products have smaller bounds. Gcd cancellation only reduces these sizes.
Therefore 32,768 bits covers both reduced results and unreduced temporaries,
not only the final witness. At most 35 scalar rational arithmetic operations
occur (18 for two squared factors, one threshold square, six gap operations,
four endpoint operations, two vertex-location products and four vertex-gap
operations); reserving 64 is conservative. These are arithmetic bounds, not a
hard wall-clock or Python allocator/RSS guarantee.

Regression tests compare the fast and per-operation checked consumers at
32,768 and 32,767 bits on the same witnesses. They cover strict interior
tangency, endpoints, constant/affine gaps, zero transfer with the smallest
positive threshold, 15 explicit mixed-extreme cases, 120 seeded mixed-range
binary64 cases, smaller producer/consumer caps, exhausted work allowance,
non-float/nonfinite guard inputs, identity and witness tampering. This finite
evidence supports the implementation review; the symbolic bound above is the
reason the default fixed-degree path can omit repeated size checks.

## A04: normalized Bernstein and shared checking

If the factor route is insufficient, degree 0..2 gaps use exact endpoints
and the interior-vertex condition. Higher degrees use the existing exact
integer Bernstein transformation, removing positive content from every node.
Every accepted leaf has all positive Bernstein coefficients, and the cover
must cover the full interval. Mixed signs alone never reject the claim.

The v2 consumer forms its own rational Bernstein coefficients and follows the
cover as a binary tree. Shared prefixes are split once. It checks every leaf's
strict positivity, exact left-to-right interval coverage, node count and
maximum depth. It rejects missing, overlapping, duplicate or reordered leaves.
It does not call the producer's transformation or subdivision routines.

## A05: bounded primitive Sturm fallback

For a nonzero polynomial with nonroot endpoints, the classical Sturm sequence
`p,p',-rem(p,p'),...` gives the distinct real-root count on `(-1,1)` by the
difference in sign variations at the endpoints, deleting zero signs. This
also counts repeated roots once. The zero polynomial, constants and endpoint
zeros are handled before this root-count route. A nonzero interior root,
including a tangency, violates strict positivity. With no roots and positive
value at zero, continuity gives positivity on the entire closed interval.

The integer producer computes primitive pseudo-remainders. Locally negating
the divisor to give it a positive leading coefficient does not change the
ordinary remainder. Each elimination multiplies the dividend by a positive
integer `alpha` and subtracts a shifted multiple of the divisor. Subsequent
division by positive content preserves the remainder sign. The final negation
therefore gives a positive multiple of the negative rational remainder.
Positive scaling of any Sturm-chain member preserves endpoint variations.

The consumer reconstructs the gap from rational original inputs and performs
ordinary Fraction polynomial division, then divides each nonzero remainder
by the **absolute** value of its leading coefficient. It shares no producer
polynomial, pseudo-remainder, normalization or Sturm code. The compact proof
stores endpoint variation counts, the distinct-root count and the sign at
zero; the consumer recomputes these facts, rather than trusting them.

This implementation is a primitive pseudo-remainder sequence, not a
subresultant optimization or full root-isolation API. The fallback has scalar
operation and integer bit limits. Exceeding a limit returns UNKNOWN. The
checker has separately supplied limits and fails closed if they are exceeded.
No finite configured budget guarantees completion for every degree-64 input.

Primary source: George W. Reitwiesner, [Integer Arithmetic Determination of
Polynomial Real Roots](https://nvlpubs.nist.gov/nistpubs/jres/78B/jresv78Bn1p39_A1b.pdf),
*Journal of Research of the National Bureau of Standards*, 78B(1), 1974,
pp.39–43, Section 2 on p.40. The Sturm statement there counts multiple roots
once and permits positive rescaling of sequence members. Its endpoint
condition excludes roots of the terminal GCD; our stronger nonroot-endpoint
test for the original polynomial implies this condition. This source and
hypothesis mapping were examined during the separate internal project
review; that review is not an outside expert sign-off.

[FLINT's real-root algorithms](https://flintlib.org/doc/algorithms/polynomials/real-roots-integers.html)
also describes bounded primitive sequences, but its current documentation is
marked partly LLM-generated. [SymPy's exact polynomial API](https://docs.sympy.org/latest/modules/polys/reference.html)
is the executable differential oracle used in tests. These manuals do not
replace the primary theorem or independently audit this implementation.

## Decisive strict-equality example

Use sections `[b0,b1,b2,a1,a2]`:

```python
rows = [
    [-0.625, 0.0, 0.625, -0.625, -0.25],
    [0.125, 0.25, 1.0, 0.25, 0.125],
]
```

The second section is all-pass. At `gamma=1`, the first gap is proportional
to `(6*c-5)^2`, so the cascade has an exact nondyadic tangency at `c=5/6`.
Legacy subdivision at depth 6 returns UNKNOWN. The new fallback reports one
distinct interior root and a verified strict-limit rejection. At the adjacent
binary64 threshold above 1 it proves positivity; at the adjacent threshold
below 1 it finds two distinct interior roots. Both decisions are independently
rechecked. A floating grid is not used to establish any of these facts.

## Proof audit record

**Normalized claim:** the implemented methods never approve a nonpositive gap
or an original unstable section when their exact obligations are satisfied.
**Primary verdict:** computationally verified only in the stated test range.
The mathematical reductions above provide the design justification; finite
tests do not prove the absence of all implementation defects.

Dependency chain: represented coefficients -> original Jury conditions and
exact squared factors -> positive-scale gain gap or factor bound -> exact
positivity/root witness -> independently reconstructed consumer decision.

| Obligation | Evidence/state |
|---|---|
| Relative scale preserved by preparation/update | Positive common-content derivation; 80 generated cases x 3 thresholds compared to legacy exact polynomial |
| Strict endpoints, zero polynomial, repeated roots | Explicit regression cases and nondyadic SOS tangency |
| Primitive Sturm signs | Positive-multiplier derivation; 300 generated polynomials compared to SymPy squarefree distinct-root count |
| Full SOS decision | 80 generated 1..4-section cases compared to independent rational SymPy polynomial |
| Independent PASS/rejection consumer | Fraction implementation; tamper, identity, precision, cover and budget tests |
| Direct quadratic consumer arithmetic allowance | Binary64/dyadic bound above; guarded 64-unit reservation; fast/checked agreement on strict and extreme regressions |
| Legacy compatibility | Existing suite run unchanged; v1 and v2 cannot be confused |
| Whole supported input space and all hostile execution | Not established by these finite tests; process isolation required at untrusted boundaries |
| External mathematical sign-off | Not addressed; remains an external release prerequisite |

Review provenance: author self-review in this implementation task, using the
`mathbox:proof-audit` obligation checklist. It is not independent external
approval. The source revision and per-file hashes are recorded by the
benchmark runner and subsequent review reports; this note's scope is exactly
the new source files named below, without modifying the historical proof.

Commands:

```sh
PYTHONPATH=src/python python -m unittest discover -s dev/tests -p test_hybrid_engine.py -v
PYTHONPATH=src/python python -m unittest discover -s dev/tests -v
python benchmarks/suites/fixtures/generate_hybrid_fixtures.py --check
PYTHONPATH=src/python python dev/tools/benchmark/run_evidence.py --suite hybrid --title proof-reproduction -- --trials 30
```

Sources: `src/python/dexted_dsp/certification/_exact_poly.py`, `prepared.py`, `hybrid.py`,
`verify_hybrid.py`; tests: `dev/tests/computation/test_hybrid_engine.py` and
`dev/tests/computation/test_hybrid_quadratic.py`.

## Safe consumer contract and remaining work

`verify_hybrid_cascade` returns true only for a checked PASS.
`verify_hybrid_rejection` validates an exact rejection and never approves a
filter. An UNKNOWN has neither a verified PASS nor a verified rejection.
JSON transport integration is separate from these dictionary APIs. The
reported arithmetic counts are diagnostics, not a formal time/RSS guarantee.

Still open: externally reviewed proof obligations; adaptive factor intervals;
subresultant performance comparison; root isolation certificates; native
producer/checker parity; licensed field corpus; independent host reproduction.

## F02: independent reusable factor proof verification

The optional `prepare_factor_verifier` factory owns a bounded coefficient
snapshot and computes the rational whole-interval factor bound independently
of the producer. For an unchanged snapshot, gamma is not needed to compute
that bound. Every call to `verify(report, gamma)` checks the original schema,
scope, strict flag, precision, signed-zero-preserving coefficient hex,
digest, threshold, resource metadata, stable flag, status and the exact
factorized witness shape. It compares the cached rational upper bound with
the freshly checked exact square of caller gamma. The original Jury stability
check is completed during preparation; it is valid for every threshold for
this immutable snapshot. The preparation's consumed arithmetic steps are
debited before each threshold check, preserving the unprepared checker
work cap. The bit cap is also unchanged.

This object accepts only factorized PASS witnesses; use the general
independent verifier for other proof kinds. It is a trusted in-process
caller-owned context, not an externally supplied certificate, a global cache
or a hard RSS/wall-clock boundary. Construction can raise ValueError for
invalid inputs or unstable sections, and ArithmeticError on exact resource
exhaustion; `verify` fails closed. The coefficient snapshot must be replaced
when any deployed coefficient changes. No producer state is consumed.

```python
from dexted_dsp import Biquad, prepare_factor_verifier, certify_hybrid_cascade

rows = [Biquad.from_coefficients([.5, 0., 0., 0., 0.])]*8
checker = prepare_factor_verifier(rows)
for gamma in (1., 1.25):
    proof = certify_hybrid_cascade(rows, gamma)
    assert checker.verify(proof, gamma)
```
