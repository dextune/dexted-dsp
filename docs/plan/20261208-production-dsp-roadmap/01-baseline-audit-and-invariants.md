# 01 — Baseline Audit, Blocking Findings, and Engineering Invariants

- **Part of:** [20261208-production-dsp-roadmap](README.md)
- **Reviewed Baseline:** Commit [`50f4ed4aff7e125f7b60758d0f3cf967e4685f99`](https://github.com/dextune/dexted-dsp/commit/50f4ed4aff7e125f7b60758d0f3cf967e4685f99) (`dexted-dsp 0.4.0`), cross-checked via live source inspection and empirical probes on 2026-12-08.
- **Next:** [02-day0-and-phase1-hardware-safety.md](02-day0-and-phase1-hardware-safety.md)

---

## 1. Baseline Assessment (`0.4.0` at `50f4ed4`)

Between `0.3.0` and `0.4.0` (`50f4ed4`), Dexted DSP added substantial capabilities: Arm two's-complement truncation defaults and 64-bit accumulator guard-bit caps (`33` for Q15 `34.30`, `1` for Q31 `2.62`), a conservative DF1 partial-MAC bound in `cmsis.py`, an integer MAC demonstration, an official `ARM-software/CMSIS-DSP v1.16.2` C-kernel replay harness (`verify_official_cmsis_dsp.py`), a tiered Python API (`dexted_dsp` core vs `dexted_dsp.advanced`), multi-topology WCPG/FDN/TV-SVF/Rational-SOS verifiers, and an executable Lean 4 Rational-SOS soundness theorem (`verifyRationalSos_sound`).

However, a source-level and empirical adversarial audit at `50f4ed4` shows critical gaps in four areas:
1. **Deployment hardware safety:** opt-in WCPG, overridable physical limits, unbound policy/input/state manifests, unescalated Q31 `postShift` causing Q31 < Q15 rejection inversions, a live `INT_MIN` feedback sign-asymmetry bug in `wcpg.py`, and missing 32-bit pre-`__SSAT` modeling for Q15.
2. **Formal verification integrity:** missing `biquadDenEval = biquadDenSosForm` bridge in Lean, misnamed theorem citations in public docs, a dummy `[Q.one]` Bernstein stub in `export_lean_vectors.py`, rational-only (non-`ℝ`) soundness, and no mandatory Lean CI job.
3. **Performance & competitive positioning:** unoptimized `O(M^2)` `Fraction.gcd()` loops in `wcpg.py` (~1.25 s/call even on 3–5 stage filters), absence of real DSP verification peers (`WCPG` C library, Slycot, Gappa/FPTaylor) in benchmarks, and a mathematically dominated Crouzeix `z^L` proposal in the earlier draft (`afaa398`).
4. **Public claim alignment:** `README.md` advertises `pip install dexted-dsp` while `RELEASING.md` explicitly notes the package is unpublished, and uses unqualified safety headlines.

### 1.1 Diagnostic Baseline Scorecard (Informative Only — Not a Release Gate)

> [!NOTE]
> **Why numerical scores are demoted from release gates:** In [20261206-roadmap-to-93-library](../20261206-roadmap-to-93-library/ROADMAP_TO_93_LIBRARY.md), `0.3.0` was self-scored `9.43 / 10`; under the expanded 8-dimension rubric in draft `afaa398`, `0.4.0` dropped to `7.4 / 10`, and the draft's target column summed to `76.0 / 8 = 9.500` with **zero margin** across externally controlled dimensions. Self-scored rubrics invite goalpost drift. Accordingly, **binary pass/fail gates (`G0`–`G6`) in [Document 06](06-phase6-release-backlog-and-gates.md) are the sole normative `1.0.0` release authority**; the table below is retained only as an honest diagnostic map of remaining gaps.

| Dimension | `0.4.0` Diagnostic | Concrete Remaining Gap at `50f4ed4` |
| --- | ---: | --- |
| Mathematical rigor | 8.2 | Rational-only Lean theorems; `biquadDenEval` unlinked from `biquadDenSosForm`; dummy `[Q.one]` cascade stub; real-domain Bernstein reconstruction and fixed-point induction remain open. |
| Software architecture | 8.4 | Core/advanced split exists, and `io/artifact.py` already handles canonical policy bundles, yet `cmsis.py` does not unify with `artifact.py` and discards `gate.proof`/`wcpg_res.proof`. |
| Verification and tests | 8.1 | Official C harness runs small deterministic traces; `wcpg.py` has live `INT_MIN` feedback bug; Lean CI and adversarial tamper/resource matrices are missing. |
| Hardware safety | 6.8 | WCPG opt-in, overridable guard bits, Q31 `postShift` escalation gap (causing Q31 < Q15 inversion), missing Q15 `__SSAT` 32-bit narrowing model, unbounded simulator MACs. |
| Performance & native parity | 6.5 | `wcpg.py` repeats `O(M^2)` `Fraction.gcd` paths (~1.25 s/call on small filters); no C++20 WCPG/fixed-point engine; no benchmark against DSP verification peers (`WCPG` C lib, Gappa, Slycot). |
| Product readiness | 7.3 | `README.md` advertises unpublished `pip install dexted-dsp` and misnamed Lean theorem; fail-closed defaults and migration path are unshipped. |
| External validation & ecosystem | 5.2 | No independent third-party reproduction, no physical Cortex-M board trace receipts, and no documented external adoption. |

---

## 2. Complete Blocking Findings Register

### 2.1 Day-0 Immediate Correctness & Credibility Findings (Uncovered 2026-12-08)

| ID | Severity | Source Anchor | Concrete Finding | Required Closure |
| --- | --- | --- | --- | --- |
| `D0-01` | **P0** | `src/python/dexted_dsp/certification/wcpg.py:179-187, 577-589` vs `io/formats.py:46-55` | **Sign-asymmetry bug at `INT_MIN` feedback coefficients:** CMSIS-DSP stores `-a1, -a2` in `[-2^F, 2^F - 1]`. A valid, strictly Schur-stable CMSIS Q15 section with `a1_cmsis = -32768` (`a1_std = +1.0, a2_std = +0.5`) returns `coefficients_grid_aligned == False` in `certify_wcpg` and gets silently clamped to `32767` (1 LSB corruption) in `_quantize_coeff_rows`, while unrepresentable `a1_cmsis = +32768` (`a1_std = -1.0`) passes `_is_grid_aligned`. | Check and quantize feedback coefficients in CMSIS stored-sign coordinates (`-a1, -a2 in [-2^F, 2^F - 1]`) and retain exact signed raw integer rows for witness replay. |
| `D0-02` | **P0** | `dev/tools/validation/lean4_verifier/DextedVerifier.lean:359-376`, `README.md:177`, `lean4_verifier/README.md:48` | **Broken Lean theorem name & unlinked `biquadDenEval`:** Public docs cite nonexistent theorem `schurStable_den_pos` (actual theorem: `schur_denominator_sos_pos`), and `DextedVerifier.lean` defines `biquadDenEval` (the cosine denominator polynomial) as dead code without proving `Q.eqv (biquadDenEval a1 a2 c) (biquadDenSosForm a1 a2 c)`. | Prove `biquadDenEval_eq_sosForm` and `schurStable_den_pos` (directly concluding `Q.lt Q.zero (biquadDenEval a1 a2 c)`), and align all doc references. |
| `D0-03` | **P0** | `dev/tools/validation/lean4_verifier/export_lean_vectors.py:135-137` | **Fabricated `[Q.one]` Bernstein witness stub:** `export_lean_vectors.py` emits `⟨idx, depth, [Q.one]⟩` placeholder control points for `cascade/v1` while docs advertise that live exported `cascade/v1` certificates are machine-checked by Lean 4. | Explicitly separate cover-tiling checks from Bernstein-value verification until Phase 2A reconstructs exact Bernstein control points inside Lean; never emit `[Q.one]` placeholders disguised as verified filter certificates. |
| `D0-04` | **P0** | `README.md:12, 21, 83` vs `docs/project/RELEASING.md:71-77` | **Unpublished package & overstated headlines:** `README.md` leads with `python -m pip install dexted-dsp`, `"zero silent clipping, zero Q15 blowups"`, and `Lean 4 v4.14 verified` while `RELEASING.md` explicitly states the package is unpublished and forbids advertising `pip install dexted-dsp` prior to release. | Replace install snippet with source/wheel install until PyPI publication is authorized; qualify safety and Lean 4 scope accurately on the landing page. |

### 2.2 Hardware Safety Findings (`HW-01`..`HW-07`)

| ID | Severity | Source Anchor | Concrete Finding | Required Closure |
| --- | --- | --- | --- | --- |
| `HW-01` | **P0** | `src/python/dexted_dsp/io/cmsis.py:243`, `action.yml:35-38` | `export_cmsis_c_header` defaults `verify_wcpg=False`; `action.yml` defaults `cmsis-verify-wcpg: 'false'`. Fixed-point exports emit `#define *_VERIFIED (1)` under a transfer-only contract. | Make strict hardware-safe deployment the default for fixed-point export with an explicit, non-deployable `transfer_only` opt-in and documented `0.4.x -> 0.5.0` migration path. |
| `HW-02` | **P0** | `src/python/dexted_dsp/io/cmsis.py:245-246, 329-333` | `wcpg_quantization` and `wcpg_accumulator_guard_bits` accept arbitrary overrides (e.g., `round` for truncating Arm scalar kernels, or Q31 guard bits `> 1`). | Lock physical parameters inside an immutable `HardwareProfile` registry; reject weaker or mismatched settings before invoking any solver. |
| `HW-03` | **P0** | `src/python/dexted_dsp/io/cmsis.py:104-116, 189-227, 309-386` | Coefficient digest covers format/shift/raw bytes only; header does not bind input amplitude, initial-state contract, target profile, or policy; `export_cmsis_c_header` discards `gate.proof` and `wcpg_res.proof`. | Retain all proofs and bind externally supplied policy, represented coefficients, profile, proofs, and header bytes in a unified `dexted-dsp/deployment/v1` manifest built on `io/artifact.py`. |
| `HW-04` | **P0** | `src/python/dexted_dsp/certification/wcpg.py:521, 592-642`, `examples/performance-showcase/common.py:202` | Simulators use unbounded Python integer MACs (output clamp alone cannot reproduce Q31 `2.62` accumulator wraparound or narrowing); `coefficients_grid_aligned` is diagnostic-only and unchecked by `verify_wcpg.py`. | Build a profile-exact finite-word integer engine (`runtime/fixed_point.py`, later `fixed_point.hpp`), enforce grid alignment for physical approval, and independently replay failure witnesses. |
| `HW-05` | **P0** | `src/python/dexted_dsp/io/cmsis.py:347-366` | The DF1 sequential partial-MAC triangle bound is computed ad-hoc after `check_wcpg` with no serialized proof or independent consumer check. | Move partial-MAC and pre-narrowing obligations into a versioned producer/consumer proof contract (`wcpg/v2` or dedicated accumulator proof) checked independently before approval. |
| `HW-06` | **P0** | `src/python/dexted_dsp/io/cmsis.py:85-101, 351-366` (empirical probe on `eq_scaled`) | **Q31 < Q15 rejection inversion:** At `max_input=0.5`, flagship fixture `eq_scaled` passes Q15 WCPG (`peak=0.765`) but **fails Q31** (`wcpg_accumulator_wraparound_risk`, `peak=0.634`) because `_quantize_fixed` locks to minimal `postShift=1` and never escalates `postShift` (e.g., `1 -> 2`) or checks tighter per-partial-sum impulse bounds. | Implement automatic `postShift` escalation (when caller leaves `post_shift=None`) and exact per-partial-MAC WCPG bounds (`acc_1..acc_5`) before making strict Q31 gating the default. |
| `HW-07` | **P0** | Arm CMSIS-DSP `arm_biquad_cascade_df1_q15.c` & `src/python/dexted_dsp/io/artifact.py` | Two architectural/hardware gaps in draft `afaa398`: (a) Q15 `__SSAT((acc >> shift), 16)` truncates `acc >> shift` to signed 32-bit `int32_t` before saturating (wrapping at `postShift=15` if `\|acc\| >= 2^31`); (b) draft proposed a brand-new manifest system ignoring existing `io/artifact.py`. | Explicitly enforce the 32-bit pre-`__SSAT` boundary in the Q15 profile/simulator, and build `deployment/v1` directly on `io/artifact.py` canonical JSON, digest, and atomic publication primitives. |

### 2.3 Formal, Performance, Benchmark, Research, and Release Findings

| ID | Severity | Source Anchor | Concrete Finding | Required Closure |
| --- | --- | --- | --- | --- |
| `FM-01` | **P1** | `dev/tools/validation/lean4_verifier/DextedVerifier.lean` | Current theorems prove positivity over rationals `Q`, not `ℝ`; `verifyDyadicCover` does not reconstruct Bernstein coefficients from the target polynomial; WCPG/fixed-point induction is unformalized. | Deliver staged Lean formalization: Tier 2A (Core real-domain positivity + Bernstein reconstruction) in `0.5.x`, Tier 2B (scalar DF1 WCPG & finite-word induction) in `0.7.x`–`0.9.0`, Tier 2C (FDN/TV-SVF/parser) post-`1.0.0`. |
| `FM-02` | **P1** | `.github/workflows/ci.yml` | CI runs Python, C++20, and official CMSIS-DSP replay, but has **no mandatory Lean 4 build or axiom-audit job**. | Add pinned Lean 4 CI job executing `lake build`, `lake exe dexted_verifier`, live vector verification, and programmatic `#print axioms` allowlist checks. |
| `PERF-01` | **P1** | `src/python/dexted_dsp/certification/wcpg.py:198-239, 411-428` | Producer repeats `O(M^2)` separate impulse simulations using `Fraction` (`gcd()` on every multiply/add); 12 calls on 3–5 stage filters took ~15 s (~1.25 s/call), blocking both interactive UX and large-corpus validation. | Share single-source impulse propagation across downstream stages, adopt gcd-free fixed-scale integer recurrences (as in `headroom.py`), and port WCPG producer/consumer to C++20. |
| `RES-01` | **P1** | `docs/research/proofs/crouzeix.md`, `wcpg.py` | Crouzeix–Palencia `(1 + √2)` for `p(z) = z^L` is strictly dominated by Berger's 1965 inequality (`2 w(A)^L`) and Lyapunov similarity (`κ_2(S) q^L`); companion `W(A)` exits the unit disk on ordinary audio filters (`w(A) >= 1.9776` at `r=0.99`). Meanwhile, WCPG tails on repeated/clustered near-unit poles still need tighter bounds. | Formally retire Crouzeix `z^L` from production roadmap gates. Focus research strictly on outward-rounded dyadic/ball Adaptive Block WCPG compared against the accelerated baseline and Volkova/Hilaire `WCPG`. |
| `BEN-01` | **P1** | `dev/tools/validation/verify_official_cmsis_dsp.py` | Official C harness tests a small synthetic fixture set with 4,096-sample deterministic signals; Q31 `+91.7 dB` headline uses transfer-only export; endpoint-equality counting does not detect Q31 wraparound. | Separate measurement claims from proof claims; add integer-oracle differential checks, stage/accumulator instrumentation, input-level sweeps, and held-out diverse filters. |
| `BEN-02` | **P1** | `benchmarks/competitive/README.md`, `src/cpp/include/dexted_dsp/bigint.hpp` | Historical FLINT (`0.227x`) and SymPy comparisons use differing proof-transport contracts; Q15 vs Q31 noise comparisons change bit width; zero-dep schoolbook `BigInt` cannot realistically beat FLINT-GMP on generic Sturm; real DSP verification peers are missing. | Benchmark against real DSP peers (`WCPG` C library, Slycot, Gappa/FPTaylor) plus equal-contract FLINT factored-SOS vs Sturm lanes; publish all competitor losses and resource counters. |
| `PROD-01` | **P1** | `.github/workflows/publish.yml`, `docs/project/RELEASING.md` | OIDC publish workflow exists, but package remains unpublished and current-revision reproducible wheel/sdist/CMake release receipts are pending. | Require clean multi-OS CI, isolated wheel/sdist & CMake consumer verification, SBOM/provenance, and explicit maintainer authorization before publication. |

---

## 3. Non-Negotiable Engineering Invariants

Every phase and pull request must preserve these seven invariants without exception:

1. **Exact Represented-Coefficient Semantics & Strict Stability:** Preserve strict Jury/Schur denominator stability on every section (even under exact pole-zero cancellation) and strict whole-band inequalities (`< max_gain`, never `<=`). Never silently round coefficients inside core verification primitives. All deployment approvals apply strictly to the deployed binary/fixed-point coefficient image.
2. **Honest Scope Separation:** Distinguish (a) mathematical transfer-function bounds ($H_\infty$, mask, phase/delay), (b) zero-state BIBO $\ell_1$ bounds, (c) bounded-input finite-word non-overflow proofs, (d) finite-trace hardware/host replay, and (e) regulatory/safety certification. An $H_\infty$ ceiling never guarantees sample-wise clipping freedom; a finite replay is evidence only for its tested inputs.
3. **Producer/Consumer Separation Against External Policy:** Every positive deployment approval must pass an independently implemented serialized-proof consumer checked against an **externally supplied expected policy**. Never trust a producer boolean, header macro, or certificate-embedded policy as authority.
4. **Fail-Closed Everywhere:** Resource exhaustion, unknown profile, malformed input, invalid proof, unsupported execution mode, or unresolved sufficient condition must never approve deployment (returning `UNKNOWN` / CLI exit `3` / native `-3` on resource exhaustion). Failed or inconclusive runs must preserve the last approved artifact. No relaxed tolerance or silent fallback may convert `UNKNOWN` into `PASS`.
5. **Zero Runtime Dependencies & Versioned Compatibility:** Keep Python 3.10+ (`dexted_dsp`) and standard C++20 (`src/cpp/`) runtime dependencies strictly at **zero**. Lean/Mathlib, SymPy, FLINT, MPFR, target compilers, and benchmark packages are development/validation dependencies only. Preserve documented C ABI and existing imports unless an explicit versioned migration guide accompanies a release.
6. **Prospective Protocols & No Fabricated Evidence:** Lock benchmark protocols, fixture hashes, failure/timeout/unknown rules, resource limits, and code/target revisions *before* running trials. Never tune on held-out sets, hide losing comparator lanes, or fabricate successful runs or external endorsements.
7. **Repository Discipline & Publication Authorization:** Maintain canonical English docs, comments, and commit messages; enforce repository root hygiene and `docs/plan/YYYYMMDD-<title>/` layout; follow SemVer (`MAJOR.MINOR.PATCH`); never publish to PyPI, create public releases, or alter deployment infrastructure without explicit maintainer authorization.

---

## 4. Reference Contracts

- Repository governance: [AGENTS.md](../../../AGENTS.md)
- Mathematical boundaries: [MATHEMATICS.md](../../research/MATHEMATICS.md) · [wcpg.md](../../research/proofs/wcpg.md) · [lean4-kernel.md](../../research/proofs/lean4-kernel.md) · [crouzeix.md](../../research/proofs/crouzeix.md)
- Existing canonical artifact binding: [artifact.py](../../../src/python/dexted_dsp/io/artifact.py)
- Competitive benchmark archive: [benchmarks/competitive/README.md](../../../benchmarks/competitive/README.md)
- Validation index: [validation/README.md](../../../validation/README.md)
- Release policy: [RELEASING.md](../../project/RELEASING.md)
