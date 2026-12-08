# Minimal Lean 4 Proof-Carrying Consumer Kernel

Status: standalone formalization package located under
`dev/tools/validation/lean4_verifier/` with a zero-dependency Python certificate
exporter (`export_lean_vectors.py`). Runtime Python and C++20 packages retain
zero dependency on Lean 4 or Mathlib.

## 1. Design philosophy: formalize only the Consumer

Formalizing full floating-point search heuristics, subdivision schedulers, or
root finders in a proof assistant is unnecessary when certificates follow the
Proof-Carrying Code (PCC) pattern. Because Dexted DSP separates Producer and
Consumer via canonical rational certificates, machine-checking **only the
minimal Consumer kernel** suffices to establish mathematical soundness of any
accepted certificate:

$$\text{check\_certificate}(\text{cert}, H, \gamma) = \text{true}
\;\Longrightarrow\;
\text{SchurStable}(H) \;\land\; \forall c \in [-1, 1],\; Q_{H, \gamma}(c) > 0.$$

## 2. Formalized kernel obligations (`DextedVerifier.lean`)

The standalone Lean 4 module formalizes four core rational obligations over
exact integers / rationals (`Rat`) without external Mathlib dependencies:

1. **Exact Schur denominator stability (`schurStable`):**
   Proves that strict inequalities $|a_2| < 1$, $1 + a_1 + a_2 > 0$, and
   $1 - a_1 + a_2 > 0$ imply strictly positive denominator magnitude
   $D(c) = (1 - a_2)^2 + a_1^2 + 2 a_1 (1 + a_2) c + 4 a_2 c^2 > 0$ for all
   $c \in [-1, 1]$.
2. **Exact biquad quadratic positivity (`quadPositiveOnUnitInterval`):**
   Proves that $A - B + C > 0$, $A + B + C > 0$, and
   $(A > 0 \land -2A < B \land B < 2A \to 4AC - B^2 > 0)$ imply
   $A c^2 + B c + C > 0$ for every $c \in [-1, 1]$.
3. **Dyadic interval cover & Bernstein positivity (`verifyDyadicCover`):**
   Verifies gap-free, non-overlapping coverage of $[0, 1]$ and strict positivity
   of Bernstein control points on every leaf, implying pointwise positivity on
   the union $[-1, 1]$.
4. **Rational Sum-of-Squares soundness (`verifyRationalSos`):**
   Proves directly from ordered-field squaring nonnegativity ($x^2 \ge 0$) and
   $1 - c^2 \ge 0$ on $[-1, 1]$ that any exact identity
   $Q(c) = \sum_i w_i p_i(c)^2 + (1 - c^2) \sum_j v_j q_j(c)^2$ with
   $w_i > 0$, $v_j \ge 0$, and non-vanishing leading basis polynomial implies
   $Q(c) > 0$ for all $c \in [-1, 1]$.

## 3. Verification workflow and honest scope

- Use `python dev/tools/validation/lean4_verifier/export_lean_vectors.py` to
  convert live Dexted DSP certificates (`biquad/v1`, `cascade/v1`,
  `rational-sos/v1`) into deterministic Lean 4 test modules and validate them
  against the Python reference checker.
- On hosts with Lean 4 (`elan` / `lake`) installed, run `lake build` inside
  `dev/tools/validation/lean4_verifier/` to compile and machine-check all
  theorems and exported proof certificates.
- Verified under `leanprover/lean4:v4.14.0` (`lake build`, `lake exe dexted_verifier` passing all 5 golden checks, and `lake env lean` machine-checking all 4 live exported certificate vectors with zero `sorry`/`axiom`/`admit`).
- Scope boundary: on CI runners without Lean 4 installed, `export_lean_vectors.py --check` validates deterministic vector emission and Python consumer parity without re-running `lake build`.
