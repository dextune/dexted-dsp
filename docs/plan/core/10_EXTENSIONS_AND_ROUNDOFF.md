# 10. Detailed follow-up design: SOS peak location and device roundoff

[Core specification home](README.md) · [Mathematical invariants](02_ALGORITHMS_AND_INVARIANTS.md)

**Scope:** CW-22 and CW-23 are follow-up extensions; CW-24 is research. A design is not evidence that the algorithm has been implemented, proved, or approved for industrial use.

## 1. Stationary polynomial for the full SOS cascade

After checking Schur stability of the original sections, prepare exact N(c) and D(c). With D>0, `R=N/D` and `T=N'D-ND'`. If N and D have degree at most 2m each, T has degree at most 4m-2 (≤126 for m=32). Handle cancellation of the leading derivative terms exactly and remove trailing zeros. Recompute actual degrees when either polynomial has lower degree.

If T is identically zero, the rational ratio is constant on the band. Return all of [-1,1] as the maximizer region, including a flat response from a zero numerator. Otherwise the candidates are both endpoints ±1 and every distinct real root of T in the band. Do not use a sign-change grid to find repeated roots.

## 2. Exact root isolation

Determine the number of roots on the closed band by converting QQ to primitive ZZ polynomials, using square-free factorization, and exactly counting roots. Check the topology of rational endpoints and isolated intervals. Preserve a rational root as a singleton and deduplicate it against the endpoints. Show that each interval contains exactly one distinct root and provide a certificate that the complement contains none.

Choose a bounded pure exact implementation or an approved external exact arithmetic backend. Whether SymPy ships as a mandatory dependency is a separate ADR. Prefer an optional offline plugin and an independent consumer in the first implementation. The **proposed** interface is `localize_sos_peak(sections, isolation_bits, limits)`.

## 3. Candidate pruning and ties

On each candidate interval I, obtain conservative rational ranges for N and D. A Bernstein enclosure may have a nonpositive lower bound on D even though D is positive. Subdivide I rather than confusing a loose enclosure with the actual sign. When the budget is exhausted, keep the interval unresolved; do not declare the filter invalid. A separate proof that the squared numerator satisfies N≥0 allows replacing the lower bound with max(0,nlo).

When the lower bound on D is positive, `R(I)⊆[max(0,nlo)/dhi, nhi/dlo]`. Remove a candidate only if its upper bound is **strictly below** a valid lower bound elsewhere. Keep equal or overlapping bounds. The returned union therefore contains all global maximizers and may contain spurious candidates. Meeting isolation_bits does not settle global uniqueness or equality of peak values.

Return cosine_intervals, root counts, candidate_count, survivor_count, resolved/partial/flat status, a resource reason, and optional squared-gain brackets. On timeout, a fallback to all of [-1,1] can be a valid but coarse enclosure. Do not present it as an exact peak location.

## 4. Rigorous conversion to Hz

`f=fs*acos(c)/(2π)` decreases monotonically with c, so convert [cl,ch] to [f(ch),f(cl)]. The current display rounds rational endpoints to double and calls acos once; that does not give a certified Hz interval.

For a rigorous extension, use correctly rounded primitives such as MPFR and compose downward and upward rounding to account for every error in fs, acos, π, multiplication, and division ([S5](11_RUNBOOK_REVIEW_AND_SOURCES.md#s5)). Assume fs is the exact represented value; model clock tolerance as a separate interval. Increase precision or return a partial result if conditioning deteriorates near c≈±1. Calling one directed arithmetic function does not by itself enclose the full expression.

## 5. Starting point for the arithmetic model

For one transposed DF-II section, the recurrence is `y=b0*x+s1`, `s1'=b1*x-a1*y+s2`, `s2'=b2*x-a2*y`. Specify exactly where rounding occurs: after separate multiplication and addition or at an FMA, and at which points storage casts occur. Use [S2](11_RUNBOOK_REVIEW_AND_SOURCES.md#s2) for SciPy sosfilt's realization; do not assume the customer's DSP kernel issues instructions in the same order.

Inputs to the specification: represented coefficients, implementation hash, bounds on input amplitude and energy, initial-state set, arithmetic precision and rounding, policy for FMA/FTZ/DAZ/saturation, and a finite horizon or an invariant-set claim. Nonfinite inputs, overflow, and unsupported flags are outside the proof domain.

## 6. Two research stages

**Finite horizon:** Propagate per-operation local errors and state and output enclosures for N steps with rational or interval recurrences. Check state initialization, operation order, and channel sharing. Return undecided if the enclosure grows too wide. Random simulation staying inside the enclosure is a supporting test, not a proof.

**Infinite horizon:** In `e[k+1]=A e[k]+δ[k]`, bound local errors and state reachability together. Prove `||A^k||≤Cρ^k` in a suitable norm with ρ<1 and use geometric accumulation, or prove an invariant polytope or ellipsoid. A pole radius <1 alone does not justify dropping C or the transient. Nonlinear saturation and time-varying coefficients require separate models.

**Stop criteria:** Use `NOT_PROVED/UNSUPPORTED` if overflow cannot be ruled out or interval dependency makes the enclosure grow excessively. Do not promote a favorable empirical long run to a device safety proof. Save counterexamples with minimal arithmetic traces and exact inputs.

## 7. Conditions for promotion

Ship CW-22 as a versioned optional API only after passing CT-37/38/42 and independent verification of CR-16 and INV-09/11. Extend the claim scope for CW-24 only after CT-41, a list of model assumptions, review by a separate mathematics reviewer, and approval of the customer use case. Do not extend an existing strict frequency-gain certificate to device-output safety.
