# 02. Mathematical algorithms and invariants

[Core specification home](README.md) · [Existing biquad proof](../../research/proofs/biquad.md) · [Existing cascade proof](../../research/proofs/cascade.md)

## 1. Domain and decision predicate

Each section is `Hj(z)=(b0+b1 z^-1+b2 z^-2)/(1+a1 z^-1+a2 z^-2)`. Interpret every finite represented f32/f64 input as an exact dyadic. Let `H=∏Hj`, `1≤m≤32`, and `γ>0`. CERTIFIED requires each section to be stable and `sup |H(e^iω)|<γ`. Apply the stability test to the denominators before cancellation.

Distinguish the energy gain of a stable LTI system initially at rest from sample-peak clipping. A frequency-domain gain bound alone does not imply `max|y[n]| ≤ γ max|x[n]|`. Output sample peaks, internal states, and finite-precision arithmetic require separate models.

## 2. Exact polynomial transformation

Let `c=cos(ω)` and `Q(x,y,z;c)=(x-z)^2+y^2+2y(x+z)c+4xz c²`. In each section, clear denominators for all coefficients, including a0=1, using the same positive binary denominator `sj`. Let `Nj=Q(B0,B1,B2)` and `Dj=Q(sj,A1,A2)`. The scale cancels in the ratio, giving `|H|²=N/D`, where `N=∏Nj` and `D=∏Dj`.

For `γ=u/v` with positive integers u and v, construct `P(c)=u²D(c)-v²N(c)`. Establish `D>0` from section stability before using positivity as an equivalent gain condition. Do not use different scales for the numerator and denominator of any section. Trailing zero coefficients may reduce the degree; preserve the zero polynomial as `[0]`.

## 3. Invariant register

| ID | Proposition | Implementation requirement |
|---|---|---|
| INV-01 | Represented input is unchanged | Round to f32 exactly once; round-trip raw bits and float.hex |
| INV-02 | Schur inequalities are strict | `sj-abs(A2)>0`, `sj+A1+A2>0`, `sj-A1+A2>0`; reject equality |
| INV-03 | P has the sign of the actual gain gap | Exact integer expansion, recorded scale, and exact division |
| INV-04 | The biquad decision is complete | Test positivity at the endpoints and, when required, at the interior vertex |
| INV-05 | A CERTIFIED cover proves the result globally | Every leaf coefficient is >0; leaves cover exactly t=[0,1] |
| INV-06 | REJECTED_GAIN has nonpositive evidence | An exact point or verifiable algebraic zero; distinguish from resource exhaustion |
| INV-07 | UNKNOWN is not a decision about truth | Do not promote it to a bound or a proof; retain only previously valid evidence |
| INV-08 | The bound bracket contains the true peak | `0≤L≤peak≤U`; width never increases under refinement |
| INV-09 | Include every maximizer | Completeness of stationary-point/root counts; retain ties |
| INV-10 | The consumer is bound to caller input | Independent inputs for threshold, precision, section order, and deployment bytes |
| INV-11 | Numeric display cannot affect the proof | Hz and decimal plots cannot be inputs to the mathematical decision |
| INV-12 | Optimizations use positive equivalence transformations | Remove only positive gcd content; no sign reversal or arbitrary ε |

## 4. Biquad decision procedure (CR-02)

Write `P(c)=a c²+b c+d`. Both `P(-1)=a-b+d` and `P(1)=a+b+d` must be positive. If `a>0` and `-2a<b<2a`, an interior minimum exists, so also require `4ad-b²>0`. Otherwise the endpoints suffice. Keep separate golden cases for constant, linear, and zero polynomials and for a vertex at an endpoint.

A REJECTED witness is the rational value at an endpoint `c=±1` or at the interior vertex `c=-b/(2a)`. If a stability failure takes precedence, record the section index and failed Jury expression. Do not accept the equality γ=peak by introducing an arbitrary tolerance.

## 5. SOS Bernstein decision (CR-03)

Set `t=(c+1)/2` with `0≤t≤1` and convert the degree n polynomial exactly to the Bernstein basis. Multiply by the positive LCM of the binomial denominators as a common scale to keep the coefficients integral. A de Casteljau split represents the same function on each child interval, scaled by the **positive** factor `2^n`.

The worker maintains a DFS frontier of `(coeffs,index,depth)`. Default traversal is fixed left-first. If every leaf coefficient is positive, approve that closed interval. If an endpoint coefficient is nonpositive, return the dyadic t and `c=2t-1` as a counterexample. Return certified only after the entire frontier is consumed. Return unknown if a frontier remains or even one leaf is unresolved at the depth, node, time, or bit limit.

Do not grant a fresh budget to each child. Estimate bit growth before generating a child and check the actual bit length afterward. The same request budget also covers the initial polynomial expansion, basis conversion, and proof assembly. Do not assume a Python signal can interrupt a single C bigint operation; provide an external hard kill.

**Completeness limit:** `P(c)=(3c-1)^2` fails strict positivity at the tangency point c=1/3, but it is never zero at a dyadic sample. It may return UNKNOWN under a finite Bernstein budget. Do not treat this as "no violation." An independent root oracle can determine the exact failure. If the release does not include the algebraic rejection extension, allow and explicitly report this UNKNOWN.

## 6. Oracle rules

The independent implementation expands each SOS separately using rational arithmetic to form Q; it does not import the producer's `gap_polynomial`. For P as a QQ Poly, the zero polynomial fails strict positivity; any root in the closed interval [-1,1] also fails it. If there are no roots and P(0)>0, it passes. Handle constants and endpoints explicitly. See [S1](11_RUNBOOK_REVIEW_AND_SOURCES.md#s1) for SymPy's root-count API; timeouts are `ORACLE_UNRESOLVED`.

A producer unknown and an oracle fail do not conflict. Mathematical disagreements are producer certified versus oracle fail, or producer gain fail versus oracle pass. Never equate an unresolved oracle with PASS.

## 7. Gain enclosure and performance optimization

Obtain the lower bound by rounding the square root of an exact rational witness ratio downward. Set the upper bound only on the strength of an actual `Pγ>0` proof. If the decision at a midpoint γ is unknown, neither increase L nor decrease U. Return an existing valid bracket with `budget_limited`; report unavailable if no upper bound can be established.

Do not assume that `relative_width_target_bits` means the current number of bisection steps. New reports distinguish requested width, achieved rational width, refinements, and termination reason. The bracket can remain valid even when it misses the target.

Optimization candidates include removing common positive gcd content, caching immutable prepared coefficients, caching binomial tables, and reusing numerator and denominator products. Do not make N and D primitive separately, which would change the ratio. Before cancelling common factors, check the original per-section stability. The consumer must still be able to recheck the proof with the original coefficients. Float-derived ordering is advisory and never a criterion for accepting a proof.

## 8. Documentation and implementation approval artifacts

Link each INV to its CR requirements, CT tests, and CW work items. Review the rational derivative identity, the scaled Bernstein identity, all proved rejection witnesses, and metamorphic invariance alongside the source diff. A correct proof formula does not make a finite parser, overflow handling, or an allocator safe; the contracts in chapters 03–06 must pass separately.
