# Experimental matrix enclosure contract

## Claim and status

For a fixed finite real/complex binary64 matrix A of dimension 1..4,
`verify_numerical_range(proof, A)` accepts only an exact rational polygon
containing W(A). For square coefficient matrices B_k of a common dimension
1..4 and degree at most 16, `verify_matrix_certificate` additionally checks
an upper bound for the Euclidean operator norm of `sum A^k tensor B_k`.
The base space is the first tensor factor.

**Mathematical dependency:** Crouzeix--Palencia, arXiv:1702.00668v1,
Theorem 6 and its complete extension, with K=1+sqrt(2). The source statement
and the finite-dimensional polynomial specialization were checked on
2026-11-29. This is an application of an existing theorem, not a new theorem.
[Primary text](https://arxiv.org/html/1702.00668v1).

**Implementation status:** experimental, tested in the finite regression
population. No Lean kernel check, formal verification of executable code,
external mathematical signoff, or performance advantage is claimed.
The pinned constant-two manuscript remains an unapproved dependency. Passing
`theorem='complete-crouzeix-2'` does not enable it.

## Dependency graph and obligations

| Implication | Evidence | Status |
|---|---|---|
| Input values to exact complex rationals | IEEE values converted with Fraction; signed zeros retained in identity | implemented and tested |
| Support bound h to half-plane containment | exact h I - H = L D L*, D >= 0 | checked without the producer's LDL solver |
| Half-planes to bounded outer polygon | four cardinal normals, exact feasible pair intersections | internal argument and independent reconstruction |
| Polygon to origin-centered disk | all vertices satisfy x²+y² <= r² | exact checker inequality |
| Coefficient matrix to norm upper | Frobenius and induced 1/infinity inequalities | exact scalar witnesses checked |
| Disk and coefficient norms to symbol upper | triangle inequality, r >= 0 | exact polynomial inequality |
| Symbol upper to matrix-polynomial norm | complete Crouzeix--Palencia theorem | published external theorem; application reviewed internally |
| Fixed-matrix transient bound | polynomial z^k, with k=0 handled as the identity | internal consequence under the same theorem |

## Support certificates

For an integer direction `(nx,ny)`, write u=nx+i ny. The Hermitian matrix
`H=(conj(u) A + u A*)/2` satisfies
`nx Re(v*Av)+ny Im(v*Av)=v*Hv` for every unit vector v. If the exact
factorization `h I-H=L D L*` has real nonnegative diagonal D, then
`v*Hv <= h`. The normal need not be a unit vector. No trigonometric rounding
or sampled eigenvalue estimate is used.

The producer starts with a conservative Gershgorin support upper bound and
bisects using exact PSD decisions. A zero LDL pivot is accepted only when
the remaining residual column is zero. The consumer never runs that search:
it multiplies the supplied factors and checks every entry of the identity.
This distinction prevents the producer's PSD decision from serving as its
own independent proof check.

F03a specializes only the support search for dimension <=2. For a Hermitian
2x2 matrix B with real diagonals d0,d1 and complex off-diagonal w, B is PSD
iff d0>=0, d1>=0 and d0*d1>=|w|^2 (the nonnegative principal-minor
criterion). Apply this to B=hI-H at each old bisection midpoint. The
Gershgorin bracket and midpoint decisions are mathematically identical
where both resource-bounded searches finish; one final deterministic LDL*
factorization still generates the same wire witness. In dimension one
the initial lower and upper coincide. Equal brackets need no search.
Larger dimensions keep the original LDL search. Bounded intermediate
rational sizes are checked; a resource failure cannot certify a matrix.
The independent consumer and schema remain unchanged. This is an exact
algebraic optimization, not a new Crouzeix theorem or a change to K.

Sixteen fixed integer directions include all four cardinal directions, so
the intersection is bounded. Every feasible intersection of two nonparallel
boundary lines is computed exactly. W(A) is nonempty and is contained in the
intersection; every extreme point of this bounded planar polyhedron appears
among those intersections, including point and line degeneracies. A convex
norm reaches its maximum on the extreme points. The checker reconstructs
the intersections and checks the squared radius inequality at all of them.

## Symbol and theorem binding

Each entry-magnitude witness a_ij is nonnegative with
`a_ij² >= Re(B_ij)²+Im(B_ij)²`. Consequently the row/column sums bound the
induced infinity/one norms. A coefficient norm bound t is accepted only if
`t >= 0` and its square bounds either the exact squared Frobenius norm or
the product of those induced-norm upper bounds.

For z in the outer disk, triangle inequality gives
`||sum B_k z^k|| <= sum t_k r^k`. The complete theorem therefore gives
`||sum A^k tensor B_k|| <= K sum t_k r^k`. A tensor-order reversal in a
source convention is unitarily equivalent and preserves the norm; the
certificate nevertheless pins one explicit order. K is encoded as a rational
upper bound and checked with `K >= 1` and `(K-1)² >= 2`.

The current radial triangle bound can be loose, particularly with polynomial
cancellation. It is not the adaptive complex subdivision or verified SVD
engine envisioned in the full B03 work package. The fixed direction set is
not the full adaptive B01 design. These work packages remain partial.

For a fixed zero-input state transition, `||A^k|| <= K r^k`; k=0 has the exact
upper bound 1. `r<1` is a sufficient decay condition, not a necessary stability
test. Inputs, time-varying bases, runtime arithmetic, arbitrary rational
transfer functions and nonlinear filters are outside this API.

## Representation and resource checks

Proof rationals are canonical signed hexadecimal numerator/positive
denominator pairs. Python's global integer-string limit is unchanged.
Stored rational numerators/denominators and checked arithmetic results are
capped at 32,768 bits (bounded temporaries inside Fraction operations can be
larger before reduction and checking);
dimension, degree, refinement count and transient horizon have explicit
caps. Resource exhaustion returns UNKNOWN and every checker rejects it.
The object APIs accept trusted in-process data and are not a replacement
for the separate byte-request worker boundary.

Producer and consumer share only exact arithmetic and input primitives.
They do not share support search, factorization verification, or polygon
construction code. Shared primitives remain in the trusted computing base.
Internal code review is not the master plan's external-review gate.

## Reproduction

```sh
PYTHONPATH=src/python python -m unittest discover -s dev/tests -p test_experimental_matrix.py -v
PYTHONPATH=src/python python dev/examples/experimental_matrix.py
```

Tests include zero/point/line ranges, complex entries, exact Rayleigh-quotient
containment on fixed seeded cases, zero-pivot PSD boundaries, signed-zero
identity, scalar and matrix coefficients, finite-horizon scope, and tampered
factorizations, vertices, radii, theorem constants and coefficient identities.
Those tests are finite evidence, not a universal implementation proof.

## F03b: strict all-future decay tails

`certify_decay_tail(A, N, gamma, method=...)` and
`verify_decay_tail(proof,A,N,gamma)` have the distinct contract
`||A^k||_2 < gamma for every integer k >= N`, for fixed represented
binary64 complex matrices (dimension 1..4). N is bounded by 2^63-1 and
gamma is strictly positive and finite. This is not a runtime soak or
a bound on forced, nonlinear, rounded or time-varying dynamics.

**Numerical-range route:** given the independently checked disk enclosure
of W(A) with r<1, Crouzeix-Palencia gives ||A^k||<=K r^k for k>=1
(and the same loose bound at k=0 because K>=1). Monotonicity yields
||A^k||<=K r^N for all k>=N. K is the existing outward bound on
1+sqrt(2); the conditional constant-two theorem is disabled.

**Direct block comparator:** compute exact powers up to m<=32; let
beta bound ||A^m||_2 and be strictly below one, and let M>=1 bound the
norms of A^s for 0<=s<m. For k=qm+s, submultiplicativity gives
||A^k||<=M beta^q<=M beta^floor(N/m) for k>=N. The producer tries blocks
in increasing order and stops at the first sufficient proof. For 2x2
powers the direct norm bound uses the largest eigenvalue formula of P*P,
with outward square roots; the consumer independently checks the two
diagonal and determinant inequalities of upper^2 I-P*P. For 1x1 it
checks squared magnitude; for 3x3/4x4 it checks Frobenius or induced
one/infinity bounds with outward entry magnitudes. This is a strong
small-matrix comparator, not an exact spectral norm solver for every n.

**Bounded power:** round the contractive base upward to a multiple of
2^-b (b in 32..2048), and require the rounded base <1. Starting at one,
scan the binary exponent left-to-right, squaring and optionally multiplying
by the rounded base, rounding each product upward to the same grid.
By induction every rounded intermediate majorizes the exact nonnegative
product. At most 63 iterations are needed; intermediate integer products
are at most 4097 bits before rounding. The checker reconstructs the
recurrence using exact Fraction ceiling rather than the producer's
integer shifts. Rounding floors may prevent very small targets from
being certified; raising b is optional, not a completeness guarantee.
All other exact matrix/rational operations retain the existing bit profile.
An upper bound strictly below gamma is required, including at equality.
No sufficient contraction witness or resource exhaustion returns UNKNOWN;
this is not a diagnosis of instability.

The certificate binds all represented input hex values (including signed
zero), N, gamma and method. The direct consumer does not import the
producer's matrix-power or norm routines. The range consumer rechecks the
existing independent LDL* range proof. All supplied objects are trusted
ordinary in-process data as with the existing experimental API.

```python
from dexted_dsp.experimental import certify_decay_tail, verify_decay_tail

A = [[.5, 4.], [0., .5]]
p = certify_decay_tail(A, 64, 1e-6, method='block-contraction')
assert verify_decay_tail(p, A, 64, 1e-6)
```

F03b compares both methods on the same strict tail request, including
noncontractive and equality controls. It is a separate experiment from the
historical finite-power benchmark, which remains unmodified. Failure to beat
direct block contraction is retained as counterevidence. External
mathematical review and Lyapunov comparison remain open.

## F03c: exact centered symbol enclosure

For the same certified polygon, choose its coordinate bounding-box midpoint
c as a complex rational and R >= max over vertices |v-c|. The closed disk
is convex, so it contains the polygon and W(A). Exact translation gives
P(c+w)=sum C_j w^j, with C_j=sum_{k>=j} binom(k,j) B_k c^(k-j).
The producer obtains C_j by Horner in the polynomial ring: starting at B_d,
repeatedly multiply by (w+c) and add the next coefficient. The consumer
uses the binomial formula independently and checks the disk inequality at
every verified vertex. Therefore, for z in W(A),
||P(z)|| <= sum ||C_j|| R^j, and the same complete Crouzeix-Palencia
constant bounds ||sum A^k tensor B_k||. The expression being certified
is unchanged; no numerical polynomial cancellation or alternative theorem
constant is used. A point enclosure (R=0) simply leaves the constant
translated coefficient. For complex and matrix coefficients the scalar
c commutes with each B_k and does not change their order.

The new experimental API
`bound_centered_matrix_polynomial(A, B)` /
`verify_centered_matrix_certificate(proof, A, B)`
uses a separate v1 schema; original radial certificates remain unchanged.
Coefficient norms use the same outward Frobenius/induced inequalities
as the original radial proof, now on exact translated coefficients.
The independent consumer may accept another valid disk/upper bound rather
than requiring the producer's particular midpoint. It checks the full
represented input identity and approved theorem. Resource exhaustion stays
UNKNOWN. This is an application of the published theorem; it is not a
general optimized direct norm solver, a new theorem, or a claim of universal
tightness. For some inputs the centered bound can be looser than the radial
or direct bound. The frozen comparison retains both favorable and adverse
cases, using exact public FLINT arithmetic for direct tensor evaluation.

```python
from dexted_dsp.experimental import (bound_centered_matrix_polynomial,
                                    verify_centered_matrix_certificate)
A = [[.75]]
B = [[[.5625]], [[-1.5]], [[1.]]]
p = bound_centered_matrix_polynomial(A, B)
assert verify_centered_matrix_certificate(p, A, B)
```

Direct comparison dependency: [python-flint fmpq_mat](https://python-flint.readthedocs.io/en/latest/fmpq_mat.html).
It is benchmark-only; the package retains no runtime dependency on FLINT.

## F03d: trace-centered numerical-radius disk

Let c=tr(A)/n and B=A-cI. For n>=2 and |u|=1,
H=(conj(u)B+u B*)/2 is traceless Hermitian. Its eigenvalues sum to zero,
so lambda^2 <= (n-1)/n tr(H^2) by Cauchy-Schwarz. Expansion of tr(H^2)
gives (||B||_F^2+Re(conj(u)^2 tr(B^2)))/2. Maximizing over directions
proves W(A) is contained in the disk at c with squared radius at most
(n-1)/(2n)(||B||_F^2+|tr(B^2)|). For n=2 the exact expression gives the
numerical radius of B: the two eigenvalues are +/-lambda and a direction
attains the absolute trace term. Dimension one is a point. This argument
is elementary and does not rely on an unverified new theorem.

The producer uses 128-bit fractional outward square roots. The consumer
checks c directly, and verifies that
r^2*2n/(n-1)-||B||_F^2 >= 0 and its square is >= |tr(B^2)|^2.
It does not use the producer's computed radius or polygon. It reconstructs
P(c+w) via binomial coefficients, independently of the producer's Gaussian
integer Horner. The latter keeps a positive common denominator for each
entry and multiplies its scale by the center denominator on each step;
the recurrence is exactly multiplication by (w+c) plus the next original
coefficient. Integer products and outputs retain the 32,768-bit cap.
Coefficient norm bounds are independently checked against Frobenius or
induced one/infinity bounds. The complete Crouzeix-Palencia constant
and exact tensor-polynomial contract are unchanged; no full polygon is
claimed. No producer range search or coefficient witness is trusted.
The new schema is separate from radial and centered polygon schemas.

```python
from dexted_dsp.experimental import (bound_disk_matrix_polynomial,
                                    verify_disk_matrix_certificate)
A = [[.75, .125], [0., .75]]
B = [[[.5625]], [[-1.5]], [[1.]]]
p = bound_disk_matrix_polynomial(A, B)
assert verify_disk_matrix_certificate(p, A, B)
```

The fixed fractional grid and larger-dimensional Frobenius-based disk can
be conservative. Exhaustion stays UNKNOWN. No universal speed or tighter
bound versus direct evaluation is claimed.

## F03e: exact characteristic quotient before the disk bound

For a fixed n-dimensional A, c=trace(A)/n and H=S(A-cI), choose a
positive integer S clearing every represented denominator, including c.
Newton's trace identities compute the monic Gaussian-integer characteristic
polynomial q_H of H. Cayley-Hamilton gives q_H(H)=0. Reduce (S*c+x)^k
modulo q_H(x); these n-dimensional integer weight vectors are generated
once and reused across coefficient entries. With a common coefficient
denominator T and original degree d, a weighted sum with denominator
T*S^d gives the exact remainder in x. Converting x=S*w yields a matrix
polynomial R(w), degree < n, such that
P[A]=sum R_j tensor powers of (A-cI), in the original base-space-first
convention (the actual expression is sum (A-cI)^j tensor R_j).
No approximation or numerical rank decision is involved.

The consumer accepts a monic degree-n polynomial q(w) only after exact
matrix Horner confirms q(A-cI)=0. It uses independent binomial weights
and powers of w modulo q to reconstruct R. It checks the trace-centered
disk, each reduced coefficient's norm witness, and the final bound.
For a constant remainder, P[A]=I tensor R_0, so its norm equals the
coefficient norm and the factor is exactly one. Otherwise the complete
Crouzeix-Palencia constant remains 1+sqrt(2), rounded outward.
Norm bounds use the direct 1x1/2x2 Gram check or Frobenius/induced bounds
for larger coefficient matrices. This is exact quotient algebra, not a
new theorem or a claim to solve arbitrary eigenproblems.

```python
from dexted_dsp.experimental import (bound_quotient_matrix_polynomial,
                                    verify_quotient_matrix_certificate)
A = [[.75, .125], [0., .75]]
B = [[[.5625]], [[-1.5]], [[1.]]]
p = bound_quotient_matrix_polynomial(A, B)
assert verify_quotient_matrix_certificate(p, A, B)
```

All intermediate Gaussian integer products and stored rationals retain
the existing bit cap. Exhaustion remains UNKNOWN. The independent
consumer checks annihilation, not a supplied claim about eigenvalues.
The comparison against FLINT must include its stronger direct upper
bound and all unfavorable cases; no universal speed claim is made.
