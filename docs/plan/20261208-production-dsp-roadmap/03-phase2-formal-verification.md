# 03 — Phase 2: Staged Formal Verification & Trusted Computing Base (`0.5.x` -> `0.9.0`)

- **Part of:** [20261208-production-dsp-roadmap](README.md)
- **Previous:** [02-day0-and-phase1-hardware-safety.md](02-day0-and-phase1-hardware-safety.md)
- **Next:** [04-phase3-wcpg-and-performance.md](04-phase3-wcpg-and-performance.md)
- **Closes:** `FM-01`, `FM-02` (following `D0-02`, `D0-03`)

---

## 1. Realistic Three-Tier Formalization Strategy

At baseline `50f4ed4`, [DextedVerifier.lean](../../../dev/tools/validation/lean4_verifier/DextedVerifier.lean) is 1,561 lines of zero-Mathlib Lean 4 (`v4.14.0`) proving rational-domain (`Q`) positivity for Schur stability (via `biquadDenSosForm`, currently unlinked from `biquadDenEval`), quadratic positivity (`quadPositiveCheck_eval_pos`), cover-tiling (`verifyDyadicCover` without polynomial reconstruction), and Rational SOS (`verifyRationalSos_sound`).

Attempting to formalize 12 modules across real analysis, complex-pole BIBO tails, finite-word induction, FDN matrix small-gain, TV-SVF Lyapunov parameter boxes, and verified parsers in a single `0.5.x` release is unrealistic and creates high risk of schedule collapse or shallow "checkbox theorems." Instead, formal verification is explicitly staged into **three dependency-ordered tiers** with strict honesty about what is machine-checked vs. differentially tested at every stage:

| Tier | Target Milestone | Modules under `Dexted/` | Scope & Dependency Policy | Blocks `1.0.0`? |
| --- | --- | --- | --- | --- |
| **Tier 2A — Core Transfer Soundness over `ℝ` + Lean CI** | `0.5.x` | `Rational.lean`, `Polynomial.lean`, `Schur.lean`, `Bernstein.lean`, `DyadicCover.lean`, `RationalSOS.lean` | Repair baseline gaps (`biquadDenEval`, remove `[Q.one]` stub), prove exact Bernstein reconstruction from SOS polynomials, lift positivity from `Q` to all real `c ∈ [-1, 1]` via quantitative lower margins `ε > 0` (zero-Mathlib preferred; pinned Mathlib optional only if justified by CI budget), enforce Lean CI + `#print axioms`. | **Yes (Tier-1 Gate G1)** |
| **Tier 2B — Scalar DF1 WCPG & Finite-Word Induction** | `0.7.x`–`0.9.0` | `BIBO.lean`, `FixedPoint.lean`, `WCPG.lean`, `Deployment.lean` | Formalize rational modal tail bounds, DF1 scalar fixed-point step relation (`cmsis-v1.16.2-df1-q15-scalar`, `cmsis-v1.16.2-df1-q31-scalar`), non-circular finite-word induction, and coefficient/policy binding. | **Yes (for `1.0.0` `HARDWARE_SAFE` formal claim)** |
| **Tier 2C — Extended Domains & Verified Parsing** | Post-`1.0.0` Research | `FDN.lean`, `TVSVF.lean`, `ParserBridge.lean` | Exact LDL/PSD FDN small-gain, continuous parameter-box TV-SVF Lyapunov contraction, and verified JSON/header decoding. Until completed, these domains are verified by independent Python/C++ consumers + SymPy/FLINT differential audits (explicitly labeled non-Lean). | **No (non-blocking research track)** |

**Zero runtime dependency invariant:** Lean 4 and any pinned Mathlib dependency live strictly under `dev/tools/validation/lean4_verifier/`. Shipping Python (`src/python/`) and C++20 (`src/cpp/`) runtime packages retain **zero** external dependencies.

---

## 2. Module Refactoring & Proof Obligation Matrix

Refactor `dev/tools/validation/lean4_verifier/DextedVerifier.lean` into `Dexted/` modules **only after** Day-0 fixes (`D0-02`, `D0-03`) are merged and all existing theorems and executable golden vectors pass identically. Retain `lake exe dexted_verifier` as the stable CLI entrypoint.

| Tier | Proof Obligation | Required Theorem / Algebraic Bridge | Mandatory Negative / Tamper Tests |
| --- | --- | --- | --- |
| **2A** | Exact coefficients & Schur (`Schur.lean`) | `biquadDenEval_eq_sosForm` + `schurStable_den_pos`: strict Jury inequalities imply `D(c) >= ε > 0` for all `c ∈ [-1, 1]`, connected directly to decoded SOS coefficients and transfer polynomial construction. | Unit-circle pole (`\|a2\| = 1`), zero denominator at `z = ±1`, unstable pole canceled by identical numerator zero. |
| **2A** | Quadratic & Rational SOS over `ℝ` (`RationalSOS.lean`) | Connect executable `quadPositiveCheck` and `verifyRationalSos` acceptance to strict positivity over **all real points** `c ∈ [-1, 1]`: prove an explicit computable positive rational lower margin `m > 0` such that `target(c) >= m > 0` for all `c` in any ordered field extending `Q` (including `ℝ`), avoiding rational-only density blind spots. | Rational-positive polynomial with an irrational real root (e.g., `(c^2 - 2)^2` scaled into `[-1, 1]`, `(2 c^2 - 1)^2`); altered target polynomial; negative or zero `D0` entry; non-unit-lower `L0`. |
| **2A** | Complete Bernstein cover (`Bernstein.lean`, `DyadicCover.lean`) | Reconstruct exact Bernstein control points inside Lean directly from the represented cascade gap polynomial $Q(c) = \gamma^2 \prod D_j(c) - \prod N_j(c)$ on each dyadic leaf `[idx/2^d, (idx+1)/2^d]`, prove exact polynomial identity $\sum_i b_i \binom{n}{i} u^i (1-u)^{n-i} = Q(2t-1)$, prove gap-free non-overlapping cover of `[0, 1]`, and prove positive minimum control point `min_i b_i > 0` implies `Q(c) >= min_i b_i > 0` on all of `ℝ ∩ [-1, 1]`. | Leaf gap, leaf overlap, out-of-order/duplicated leaf, fabricated positive control points not matching target polynomial, degree mismatch. |
| **2B** | BIBO & cascade tail (`BIBO.lean`) | Prove rational pole-disk containment (`r^2 > \|a2\|` and `r^2 + a2 > \|a1\| r`) implies exact $\ell_1$ natural-response tail bounds (including repeated/clustered poles via divided-difference `1/(1-r)^2` and discriminant bounds) and cascade zero-input superposition. | Invalid radius `r >= 1`, radius failing scaled Schur inequality, wrong repeated-pole weight, truncated downstream chain. |
| **2B** | WCPG & finite-word scalar induction (`FixedPoint.lean`, `WCPG.lean`, `Deployment.lean`) | Prove the non-circular induction theorem linking the unbounded integer recurrence (`floor` truncation error `(-2^-F, 0]`) to the finite-width scalar DF1 execution model (`cmsis-v1.16.2-df1-q15-scalar` including 32-bit pre-`__SSAT` check, and `cmsis-v1.16.2-df1-q31-scalar` 2.62 accumulator + 32-bit narrowing). | Missing error source, wrong `postShift`, Q31 accumulator wrap at intermediate MAC step `m < 5`, Q15 `postShift=15` 32-bit wrap, nonzero initial state, out-of-policy input integer. |
| **2C** | FDN & TV-SVF (Post-`1.0.0`) | Exact rational `L D L^T` PSD witness + small-gain theorem for LTI FDN (`FDN.lean`); common SPD Lyapunov witness over continuous `(g, k)` box (`TVSVF.lean`). | Non-PSD mixing witness, violating absorption channel, uncovered parameter cell, unstable corner. |

### 2.1 Why Rational-Domain Positivity Alone Is Insufficient

A polynomial with rational coefficients such as $p(c) = (2c^2 - 1)^2$ is **strictly positive at every rational point** $c \in [-1, 1] \cap \mathbb{Q}$ (because $\pm 1/\sqrt{2} \notin \mathbb{Q}$), yet vanishes on the real interval $[-1, 1]$! Therefore, a theorem stating `∀ c : Q, -1 <= c <= 1 -> target(c) > 0` does **not** prove strict $H_\infty$ compliance on $\omega \in [0, \pi]$.

**Required Lean 4 bridge (Tier 2A):**
- **Zero-Mathlib ordered-field margin approach (recommended for fast, zero-dependency Lean CI):** Prove for every accepted certificate that there exists an explicit rational margin $\varepsilon > 0$ such that the reconstructed identity satisfies $Q(c) \ge \varepsilon$ as a sum of nonnegative squares / Bernstein terms over **any** linearly ordered commutative ring extending $\mathbb{Q}$ (which specializes immediately to $\mathbb{R}$ without requiring full Mathlib real-number construction in CI).
  - For **Bernstein covers:** $\min_i b_i > 0$ and $\sum_i B_{i,n}(u) = 1$ with $B_{i,n}(u) \ge 0$ directly yields $Q(c) \ge \min_i b_i > 0$ for all $u \in [0, 1]$ in any ordered ring!
  - For **Rational SOS:** Since $L_0$ is unit-lower-triangular and $D_0 > 0$, show explicitly that $T_0(c) = 1$ yields a computable uniform positive lower bound $\varepsilon(L_0, D_0) > 0$ (e.g., via Cauchy–Schwarz / smallest eigenvalue lower bound of $L_0 D_0 L_0^\top$ evaluated on the Chebyshev vector whose first entry is `1`!) proving $S_0(c) \ge \varepsilon > 0$ for all $c \in \mathbb{R}$.
- **Alternative (pinned Mathlib):** If Mathlib is adopted for Tier 2B complex roots (`BIBO.lean`), pin an exact Mathlib revision matching `lean-toolchain` and cache `.lake/packages` in CI with explicit build-time budgets.

### 2.2 Core Scalar Deployment Theorem Shape (Tier 2B)

The Tier 2B `Deployment.lean` theorem must establish:

$$
\operatorname{Verify}(C, P, H) = \mathrm{true}
\;\land\;
\forall n \ge 0,\; |u_{\text{int}}[n]| \le U_{\text{int}}
\;\land\;
x_0 = 0
\;\Longrightarrow\;
\forall n \ge 0,\; \operatorname{SafeStep}(P, H, u_{\text{int}}, n),
$$

where $\operatorname{SafeStep}$ proves:
1. Every intermediate sequential MAC partial sum $a_{k,m}[n]$ ($m = 1 \dots 5$) lies strictly within the signed 64-bit accumulator interval $[-2^{63}, 2^{63}-1]$.
2. Every post-shift pre-narrowing value lies within the signed 32-bit interval $[-2^{31}, 2^{31}-1]$ (preventing both Q31 wrapping narrowing and Q15 pre-`__SSAT` 32-bit wrap).
3. Every stage output register lies within $[-2^F, 2^F - 1]$ with zero saturation/wrap, and the finite-bit transition equals the ideal unbounded quantized recurrence bit-for-bit.

---

## 3. Trusted Computing Base (TCB) & Runtime Bridge Honesty

Never claim a formal theorem about the Python interpreter, C++20 binary, or compiled ARM Thumb-2 instructions merely because an analogous Lean checker is proved sound. Document the TCB boundary explicitly in `docs/research/proofs/lean4-kernel.md`:

| Component | Assurance Mechanism | Honest Classification |
| --- | --- | --- |
| Lean 4 Consumer kernel (`Dexted/`) | Machine-checked Lean 4 proofs + `#print axioms` audit | **Formally verified (within Lean 4 kernel axioms)** |
| Lean <-> Python/C++ certificate parity | Live vector export (`export_lean_vectors.py`), tamper vectors, and differential corpus replay | **Differential evidence (not an extracted verified compiler)** |
| JSON/header parsing & serialization | Bounded canonical parsers (`envelope.py`, `artifact.py`), fuzzing, tamper matrix | **Audited engineering TCB (formal parser deferred to Tier 2C)** |
| C compiler & physical ARM silicon | Official CMSIS-DSP `v1.16.2` host + board differential replay | **Empirical target evidence (outside Lean TCB)** |

---

## 4. Mandatory Lean 4 CI Job & Axiom Audit (`FM-02`)

Add a dedicated, non-optional `lean4` job in `.github/workflows/ci.yml`:

1. Install the exact pinned toolchain from `dev/tools/validation/lean4_verifier/lean-toolchain` via `elan` (and pinned Mathlib cache only if Tier 2B requires it).
2. Run `lake build` and `lake exe dexted_verifier` (failing on any warning/error or failing golden/tamper vector).
3. Regenerate live vectors from the current repository commit with `python dev/tools/validation/lean4_verifier/export_lean_vectors.py --output ExportedVectors.lean`, compile with `lake env lean`, and assert every positive vector returns `true` and every negative tamper vector returns `false`.
4. Run a **programmatic axiom audit** (`dev/tools/validation/lean4_verifier/audit_axioms.lean` or script invoking `#print axioms` on every exported soundness theorem: `schurStable_den_pos`, `quadPositiveCheck_eval_pos`, `verifyDyadicCover_sound`, `verifyRationalSos_sound`, and later `scalarDeployment_sound`):
   - **Allowlist:** standard Lean core axioms only (`propext`, `Quot.sound`, `Classical.choice` if classical logic is used; zero `Lean.ofReduceBool` unless explicitly documented and justified).
   - **Hard reject:** `sorryAx`, custom `axiom` declarations, or any unlisted axiom. Textual grep for `sorry` alone is insufficient.
5. **No silent skip:** A missing Lean toolchain fails the CI job (or marks Gate `G1` `BLOCKED`), never passing silently. Archive Lean toolchain version, theorem list, axiom output, and vector digests in release validation manifests.
