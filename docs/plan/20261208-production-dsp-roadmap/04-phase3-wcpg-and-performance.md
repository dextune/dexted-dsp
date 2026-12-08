# 04 — Phase 3 & 4: WCPG Engineering Acceleration, Research Disposition, and Competitive Benchmarks (`0.6.0` -> `0.6.x`)

- **Part of:** [20261208-production-dsp-roadmap](README.md)
- **Previous:** [03-phase2-formal-verification.md](03-phase2-formal-verification.md)
- **Next:** [05-phase5-validation-and-targets.md](05-phase5-validation-and-targets.md)
- **Closes:** `PERF-01`, `RES-01`, `BEN-01`, `BEN-02`

---

## 1. Engineering-First WCPG Acceleration (`PERF-01`, `0.6.0` Critical Path)

### 1.1 Root-Cause Diagnosis of Current WCPG Latency

Empirical probing at baseline `50f4ed4` measured **~15 seconds for 12 calls (~1.25 s/call)** on small 3-to-5-stage filters (`eq_scaled`, `room_eq`). The root cause is algorithmic waste inside [wcpg.py](../../../src/python/dexted_dsp/certification/wcpg.py), **not** an inherent mathematical bottleneck:

1. **Redundant $O(M^2)$ path recomputation (`wcpg.py:411-428`):** For DF1 stage $t$ and error source $s \le t$, the producer calls `_cascade_l1_upper_rational` separately for every $(s, t)$ pair — repeating identical upstream prefix simulations $O(M)$ times (for 64 sections, $2,080$ separate impulse runs!). By contrast, [verify_wcpg.py](../../../src/python/dexted_dsp/certification/verify_wcpg.py#L79-L132) already runs one simulation per source $s$ and reads all downstream stages $t \ge s$ simultaneously.
2. **Per-MAC `Fraction.gcd()` overhead (`wcpg.py:212-221`):** Every multiply and add in `_cascade_l1_upper_rational` constructs a reduced `Fraction`, invoking arbitrary-precision `gcd()` thousands of times per prefix. By contrast, [headroom.py](../../../src/python/dexted_dsp/certification/headroom.py#L138-L165) (`_impulse_prefix`) already computes exact dyadic prefixes using fixed-scale integer shifts with **zero `gcd()` calls**.
3. **Pure-Python bottleneck:** No native C++20 WCPG producer, consumer, or integer fixed-point oracle exists yet under `src/cpp/`.

### 1.2 Mandatory Engineering Cleanup (Before Any Research Algorithm)

Execute in order and measure each step on a frozen baseline WCPG cohort:
1. **Single-sweep multi-stage propagation:** Refactor `wcpg.py` so each source impulse (`u` and each stage error `e_s`) is simulated once across all downstream stages $t \ge s$ (including sequential partial-MAC nodes $a_{t,1} \dots a_{t,5}$), cutting DF1 work from $O(M^3 K)$ to $O(M^2 K)$.
2. **Fixed-scale integer prefix recurrence:** Adopt `headroom.py`'s exact integer-shift recurrence for exact dyadic fixed-point/binary-float coefficients (zero `gcd()` inside the inner loop; exact integer bit-budget checks via `WorkBudget`).
3. **One-sided truncation bound option:** For `quantization='truncate'`, support decomposing impulse responses into $h^+[m] = \max(h[m], 0)$ and $h^-[m] = \max(-h[m], 0)$ to exploit $e_p[n] \in (-2^{-F}, 0]$ soundly, reducing error-bound conservatism by up to 2x on low-frequency cascades.
4. **Native C++20 parity (`0.6.0` / `0.6.x`):** Once `wcpg/v2` / accumulator schemas freeze, implement `src/cpp/include/dexted_dsp/wcpg.hpp` and `fixed_point.hpp` with separate C++ producer and independent C++ consumer tests, versioned C ABI additions in `c_api.h` (strictly additive, preserving ABI v1 compatibility), and cross-language Python <-> C++ certificate interchange tests.

**Acceptance target for `PERF-01`:** >= 10x median end-to-end WCPG speedup on 3–32 section cascades relative to a pinned, unoptimized implementation of the same scalar deployment proof contract. Also report absolute end-to-end bundle verification p95 and compare legacy `0.4.0` WCPG on its own contract. Require zero observed false approvals and no unexplained loss of resolved decisions.

---

## 2. Research Candidate A: Outward-Rounded Adaptive Block WCPG (`RES-01A`)

**Research goal:** Determine whether a block state-space tail enclosure achieves strictly tighter upper bounds or lower runtime on **difficult near-unit-pole, repeated-pole, clustered-pole, and high-order cascades** *compared against the already-accelerated `PERF-01` baseline* and against published WCPG software (Volkova, Hilaire, Lauter, *IEEE Trans. Computers* 2020). This is a prospective engineering investigation, not a novelty claim prior to literature review and held-out evidence.

**Proposed files (research-gated until verified):** `certification/state_space.py`, `certification/wcpg_block.py`, `certification/verify_wcpg_block.py`, `docs/research/proofs/adaptive-block-wcpg.md`.

### 2.1 Mathematical Formulation & Bit-Growth Mitigation

For an LTI state-space realization $x_{n+1} = A x_n + B u_n$, $y_n = C x_n + D u_n$, let $x_K$ be the exact post-prefix state after step $K - 1$ (with $D$ included in the $n = 0$ prefix term; test $K = 0, 1$ boundaries explicitly). For a chosen vector norm $\|\cdot\|$, induced operator norm, dual row norm $\|\cdot\|_*$, block length $L \ge 1$, and certified rational contraction factor $q$ satisfying $\|A^L\| \le q < 1$:

$$
\sum_{n=K}^{\infty} |h[n]|
\;\le\;
\frac{\|x_K\|}{1 - q}
\sum_{j=0}^{L-1} \|C A^j\|_*.
$$

For an invertible similarity $S$, evaluate $\tilde{A} = S A S^{-1}$, $\tilde{x}_K = S x_K$, $\tilde{C} = C S^{-1}$ consistently and verify $S$ invertibility exactly (starting with positive rational diagonal scaling before dense transforms).

**Critical engineering correction (defeating rational bit-length explosion):**
On audio filters at 96–192 kHz with pole radius $r \in [0.999, 0.9999]$, achieving $\|A^L\| < 1$ on a nonnormal cascade requires $L \in [10^2, 10^3+]$. Computing $A^L$ and $\sum_{j=0}^{L-1}\|C A^j\|_*$ in unrounded `Fraction` arithmetic causes $O(L)$-bit coefficient growth and $O(L \cdot M^2)$ consumer bloat. Therefore, any viable implementation **must**:
1. Use **outward-rounded dyadic ball arithmetic** $(M_{\text{mid}}, M_{\text{rad}})$ with fixed mantissa budget $P$ bits at each matrix squaring/multiplication step (e.g., binary exponentiation for $A^L$ in $O(\log L)$ rounded matrix multiplications, rigorously adding rounding-error radii outward into $M_{\text{rad}}$).
2. Avoid dense $(2M) \times (2M)$ matrices when block-lower-triangular cascade sparsity is cheaper.
3. Bound the consumer verification work explicitly (e.g., verify $A^L$ via $O(\log L)$ ball-squaring checkpoints and bound $\sum_{j=0}^{L-1} \|C A^j\|_*$ via block-grouped norms rather than serializing $L = 1000$ dense matrices).
4. Always retain the accelerated modal/superposition bound (`PERF-01`) as an independent fallback: the minimum of two independently verified upper bounds is valid; never combine an unchecked heuristic with a verified bound.

### 2.2 Candidate A Acceptance Criteria (Measured Against Accelerated `PERF-01` Baseline)

- **Proposed schema:** `dexted-dsp/wcpg-block/v1` binding input digest, realization ID, path IDs, prefix $(K, x_K, \text{prefix sum})$, block length $L$, norm/scaling witness, ball precision $P$, certified $q < 1$, row-norm bounds, and total upper bound.
- **Promotion criteria (must beat the accelerated `PERF-01` baseline, not slow `0.4.0`):**
  - >= 20% smaller median upper bound on a predeclared frozen difficult cohort (repeated/clustered near-unit poles, nonnormal cascades, 8–64 sections), **OR** >= 2x faster end-to-end verified runtime on that cohort;
  - zero observed false approvals against independent high-precision/outward-interval and direct-recurrence oracles;
  - zero loss of baseline approvals when combined with safe fallback;
  - all losing cases, certificate byte sizes, consumer verification times, peak RSS, and `UNKNOWN` rates published transparently.
- If Candidate A fails to beat the accelerated `PERF-01` baseline on the frozen holdout, record the negative result and keep it research-only.

---

## 3. Mathematical Disposition of Candidate B (Crouzeix–Palencia): Retired from Production Roadmap (`RES-01B`)

The earlier monolithic draft (`afaa398`) proposed Crouzeix–Palencia numerical-range bounds $\|p(A)\|_2 \le (1 + \sqrt{2}) \max_{z \in W(A)} |p(z)|$ for matrix power tails `p(z) = z^L`. **Adversarial mathematical review on 2026-12-08 formally retires Crouzeix `z^L` from the production roadmap** for two decisive reasons:

1. **Strict dominance by classical 1965 operator theory:** For monomials $p(z) = z^L$, Berger's power inequality ($w(A^L) \le w(A)^L$) combined with $\|T\|_2 \le 2 w(T)$ immediately yields
   $$\|A^L\|_2 \le 2\,w(A)^L < (1 + \sqrt{2})\,w(A)^L.$$
   Crouzeix–Palencia `(1 + √2 ≈ 2.414)` is strictly worse than classical constant `2` for `p(z) = z^L` without requiring either Crouzeix–Palencia or the unverified constant-2 complete Crouzeix conjecture.
2. **Numerical range exits the unit disk on ordinary audio filters:** For a standard stable 2×2 companion biquad matrix $A = \begin{bmatrix} 0 & 1 \\ -a_2 & -a_1 \end{bmatrix}$ with ordinary audio pole $(r = 0.99, \theta = 0.05)$, the numerical radius satisfies $w(A) \ge 1.9776 \gg 1$. Contracting $W(S A S^{-1})$ inside the unit disk requires first constructing a similarity $S$ (equivalently a quadratic Lyapunov matrix $P = S^\top S$); once $\|S A S^{-1}\|_2 \le q < 1$ is certified, direct Lyapunov contraction yields $\|A^L\|_2 \le \kappa_2(S) q^L$ with **constant `1`**, strictly dominating both `2` and `1 + √2`.

**Policy:** Preserve [docs/research/proofs/crouzeix.md](../../research/proofs/crouzeix.md) and [MATHEMATICS.md](../../research/MATHEMATICS.md#L62-L76) intact as historical/conditional research notes. Do **not** spend `0.6.0`–`1.0.0` engineering budget or gate `1.0.0` qualification on Crouzeix bounds. Reopen only as a separate post-`1.0.0` research note if a concrete non-monomial matrix-polynomial workload ($p(A)$ with $W(A)$ naturally bounded) demonstrates verified superiority over direct Lyapunov/LDL enclosures.

---

## 4. Exact Polynomial Arithmetic & C++20 Optimization (`BEN-02`, `0.6.x`)

Profile before optimizing; keep Python as a clear exact reference and C++20 as the independently tested accelerated engine.

**High-leverage optimization focus (exploit DSP structure rather than racing FLINT on generic Sturm):**
- **Factored SOS & quadratic Bernstein specialization:** Prioritize `certification/partitioned.py`, `verify_partitioned.py`, `src/cpp/include/dexted_dsp/partitioned.hpp`, and `mask.hpp` — exploiting the factored product structure $\prod_j N_j(c), \prod_j D_j(c)$ so high-order cascades avoid ever expanding dense degree-$2M$ monomial polynomials (where generic CAS Sturm algorithms pay heavy polynomial-expansion and pseudo-remainder costs).
- **Exact dyadic paths & Bernstein caching:** Delay GCD normalization where safe, cache degree-dependent Bernstein transform matrices, and use outward floating/modular screening **only** to guide search (never to issue an exact approval).
- **Zero-dependency `bigint.hpp` evaluation:** Benchmark whether upgrading [bigint.hpp](../../../src/cpp/include/dexted_dsp/bigint.hpp) from 32-bit limbs (`uint32_t`) to 64-bit limbs (using `__uint128_t` / MSVC `_umul128` portable fallback) and adding a Karatsuba threshold materially improves 16–64 section verification latency without inflating code complexity or breaking zero-dependency C++20 portability.
- **Cache discipline:** Any incremental verification cache must bind the complete input bytes, policy digest, schema/algorithm version, and bounded cache capacity (preventing cross-request contamination).

---

## 5. Equal-Contract Competitive Benchmarks (`BEN-02`)

Keep historical archives in [benchmarks/competitive/README.md](../../../benchmarks/competitive/README.md) untouched. Do not compare Dexted's zero-dependency schoolbook arithmetic against FLINT's assembly-tuned GMP Sturm solver as a primary "must beat by 3x" KPI; instead benchmark Dexted against **actual DSP verification peers** alongside honestly scoped exact-CAS lanes.

### 5.1 Pre-Registered Benchmark Lanes & Comparators

| Lane | Required Work Contract | Primary Comparators |
| --- | --- | --- |
| **L1 — Fixed-Point WCPG & Error Bounds** | Same quantized Q15/Q31 DF1/DF2/DF2T SOS coefficients, input cap, truncation/rounding contract, and exact non-overflow verdict. | **Volkova/Hilaire `WCPG` C library** (MPFR/MPFI reference), **Gappa / FPTaylor / Daisy** (where supported), Dexted `0.4.0` vs accelerated `0.6.x`. |
| **L2 — Whole-Band $H_\infty$ Decision (Factored SOS)** | Same binary32/binary64 coefficient bits, strict `< max_gain`, strict per-section Schur stability, identical CPU/memory caps. | **SciPy `freqz_sos`** (accuracy/false-pass baseline), **python-control / Slycot `linfnorm`**, **FLINT 3.6** rational & primitive Sturm, **SymPy** (Python & FLINT grounds). |
| **L3 — Proof Production & Independent Verification** | Produce portable proof, serialize canonical JSON/binary, independently parse & verify against external policy, return final verdict. | Dexted Python vs Dexted C++20; explicitly report proof-transport overhead vs non-proof-carrying comparators (never construct strawman comparators without declaring them locally authored adapters). |
| **L4 — Fixed-Point Stage Optimization & Scaling** | Same target Q15/Q31 format, mask/gain spec, input corpus, and official Arm CMSIS-DSP `v1.16.2` kernel replay. | Unordered/unscaled SOS, conventional Jackson/Oppenheim baselines, Dexted `pair_and_scale_sos` + `postShift` escalation. |

### 5.2 Statistical & Reporting Protocol

- Lock train and holdout fixtures by SHA-256 and originating preset family before optimization trials.
- Run pinned single-core trials with fixed thread env vars (`OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`), documented CPU governor/frequency, compiler flags, and RSS instrumentation.
- Collect >= 30 untrimmed repetitions per fixture in deterministic randomized paired order (both cold and warm runs).
- Report outcome-stratified (`PASS`, `FAIL`, `UNKNOWN`, `TIMEOUT`) `p50 / p95 / p99`, paired bootstrap confidence intervals, peak RSS, proof bytes, and solver operation counts. Never pool unknowns or report best-of-N.
- **Realistic acceptance targets:**
  - **L1 (WCPG):** >= 10x speedup on identical proof obligations; competitive bound tightness and runtime vs Volkova/Hilaire `WCPG` on 1–32 section audio cascades (publishing all losses).
  - **L2/L3 (SOS Gate):** Meet [adoption plan](../20261203-adoption-readiness-plan/ADOPTION_READINESS_PLAN.md) targets on comparable x86-64: verified 10-section approval `p95 <= 10 ms`, starter CLI `p95 <= 0.5 s`, parity (`>= 1x`) or advantage on factored high-order SOS cascades; disclose FLINT Sturm wins honestly where generic Sturm dominates.
  - Any > 5% regression in a protected, statistically stable lane requires root-cause justification or revert; correctness regressions are never accepted.

---

## 6. Honest Audio & Fixed-Point Quantization Benchmarks (`BEN-01`)

Replace ad-hoc showcase comparisons with a reproducible, methodologically sound quantization benchmark:
- **Never pool Q15 and Q31** in one noise-floor comparison without clearly labeling bit-width change (16-bit vs 32-bit).
- Compare before/after optimization under the **exact same** target format, reference transfer function, mask constraints, input signal, and pinned upstream Arm kernel.
- Separate **coefficient quantization error** from **runtime MAC/truncation roundoff**; report DC truncation bias (`-0.5 LSB` on Arm arithmetic shift) separately from AC RMS error, raw SNR, AC SNR, output gain delta, and **per-stage peak & wrap/saturation instrumentation** (retiring endpoint-equality `x == INT32_MAX || x == INT32_MIN` as a "clip/wrap counter").
- Sweep input amplitudes (`-24 dBFS` to `0 dBFS`) across broadband noise, multitone, step/impulse, matched-sign WCPG worst-case sequences, and low-frequency/high-Q signals. Frame the historical `+91.7 dB` Q31 result strictly as one specific upstream C replay under `transfer_only`, never as a universal safety or speed guarantee.
