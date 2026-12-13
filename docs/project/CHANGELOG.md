# Changelog

## 0.7.0 · 2026-12-13

This candidate consolidates the deployment, performance and quality milestones in one package.

- Reject conflicting canonical sample rates and explicit gain caps before publishing. Route mask and phase-delay Action modes to their own checks. Reject unknown modes and missing specifications.
- Distinguish floor truncation and nearest rounding in fixed-point audits. Bound simultaneous quantizer contributions at the final output.
- Add a Q31 integer simple-pole bound consumer and paired Bernstein ratios for long cascades. Preserve the earlier disk and product consumers. Try the input order first for plain Q31 deployments. Expose explicit radius and peak strategies and pin coefficients at export.
- Add `measure_cmsis_quality` and `measure-quality` for sampled response error, SNR with and without DC, silent-tail RMS and repeated internal states. Quality limits are optional and independent of the deployment proof.
- Add hash-pinned practical benchmarks, a ten-band stereo example, an upstream C kernel host test and a board timer interface. Physical board timing is still pending.
- Fix freestanding linkage of long reference arrays in the Cortex-M test harness. Add [stereo firmware replay](../../validation/runs/release/20261213-124000-cortex-m-070/README.md) on QEMU and optional model timing on Corstone-300.
- Add an optional fixed Q31 adapter for verified ten-stage and 48-stage stereo filters. Compare compiler options, vector input validation and upstream DSP/MVE kernels. Keep the scalar deployment profiles and wire format unchanged.

## 0.5.1 · 2026-12-08

- Tightened exact scalar DF1 impulse and tail bounds for repeated and nearby poles. Kept the existing enclosing fallback and bundle format.
- Added optional external coefficient SHA-256 checking to `verify_cmsis_deployment` and `verify-deployment --expected-coefficients-sha256`.
- Added a separate decision field for resource limits, insufficient bounds, and exact violations. Scalar refusals include a concrete integer witness when the zero-state probe identifies the first fault.
- Made descriptive CLI headroom scans opt-in via `export-cmsis --diagnostics`. Python callers can use `diagnostics=False` to skip descriptive scans.
- Added pinned application and synthetic qualification cases, detached proof timings, linked Cortex-M firmware receipts, and the [runnable scalar deployment workflow](../../examples/cmsis-scalar-release/cmsis-scalar-release.md).

## 0.5.0 · 2026-12-08

- Fixed the CMSIS feedback endpoint sign check and integer witness quantization for Q15/Q31. Lean now connects the rational cosine denominator polynomial to its Schur proof, and live cascade vectors check dyadic tiling without placeholder Bernstein values.
- Fixed-point exports default to the pinned scalar DF1 profiles with independently replayed transfer and exact partial-MAC/register proofs. Q31 retries a bounded set of larger automatic shifts, verifying every new coefficient image. An explicitly pinned shift is preserved.
- Added `CmsisDeploymentPolicy`, `verify_cmsis_deployment`, and `verify-deployment`. Publish one verified `deployment/v1` bundle with `export-cmsis --manifest` and recheck it against trusted policy to extract its canonical header.
- Existing mathematical and noise-comparison workflows can explicitly use `transfer_only`. Floating-point headers retain their transfer-only scope. See the [deployment and migration guide](../reference/cmsis-deployment.md).
- Added the three-board Cortex-M QEMU scalar regression and a frozen 1,000-case synthetic scalar qualification corpus. They report model-specific outcomes and compiler/upstream identities.

## 0.4.0 · 2026-12-08

- **Minimum-phase & additive group-delay verifier (`dexted-dsp/phase-delay/v1`):** Add `check_minimum_phase` (`strict` and `weak` numerator root classification), `PhaseDelayBandSpec`, `certify_phase_delay`, `check_phase_delay`, independent consumer `verify_phase_delay_certificate`, and CLI `check-phase-delay` / `verify --delay-band` using the exact affine-over-quadratic reduction across 1–64 sections with outward $2^{-96}$/$2^{-128}$ dyadic enclosures.
- **Interval Sturm fallback for `dexted-dsp/mask/v1`:** Add homogeneous integer Sturm root counting on arbitrary rational cosine brackets `[c_lo, c_hi]` in `_exact_poly.py` / `mask.py` with independent `Fraction` Euclidean verification in `verify_mask.py`, resolving tight equiripple and nondyadic tangency masks without external dependencies.
- **Multi-topology State-Space WCPG verifier (`dexted-dsp/wcpg/v1`), bit-true witnesses & CMSIS gate:** Add `certify_wcpg`, `check_wcpg`, independent explicit-difference-equation consumer `verify_wcpg_certificate`, bit-true `Q15`/`Q31` overflow and granular limit-cycle counterexample synthesis (`synthesize_fixed_point_witness`), CLI `check-wcpg`, and `export_cmsis_c_header(..., verify_wcpg=True)` / `export-cmsis --verify-wcpg`.
- **Feedback Delay Network (`dexted-dsp/fdn/v1`) & Time-Varying TPT-SVF (`dexted-dsp/tv-svf/v1`) stability gates:** Add exact rational `LDL*` mixing-matrix norm + per-channel Small-Gain FDN verification (`certify_fdn`, `check_fdn`, `verify_fdn_certificate`, CLI `check-fdn`), and Cytomic/Zavalishin time-varying SVF verification over finite modulation trajectories and continuous 2D `(g, k)` parameter-box common quadratic Lyapunov quadtrees (`certify_tv_svf_trajectory`, `certify_tv_svf_box`, `verify_tv_svf_certificate`, CLI `check-tv-svf`).
- **Zero-dependency Chebyshev `LDL*` Rational Sum-of-Squares certificates (`dexted-dsp/rational-sos/v1`):** Add `certify_rational_sos`, `check_rational_sos`, independent monomial-basis consumer `verify_rational_sos_certificate`, and CLI `check-rational-sos`.
- **C++20 frequency-mask, minimum-phase, group-delay & certified Hz enclosure parity:** Add `dexted_dsp/mask.hpp` and `dexted_dsp/phase_delay.hpp` (`dexted_dsp_mask_band_*`, `dexted_dsp_minimum_phase_*`, `dexted_dsp_delay_band_*`, `dexted_dsp_cos_to_hz_enclosure`, `dexted_dsp_biquad_peak_hz_*`), Python `cos_to_hz_enclosure`, `NativeMaskCertifier` / `NativeMaskVerifier`, and runnable showcase `examples/phase-wcpg-and-fdn/`.
- **Minimal Lean 4 Consumer kernel & 1,024-filter public-standard corpus:** Add standalone zero-Mathlib Lean 4 (`v4.14.0`) formalization compiled and executed via `lake build && lake exe dexted_verifier` (zero `sorry`/`axiom`/`admit`, exported live Python certificate vectors machine-checked via `lake env lean`) under `dev/tools/validation/lean4_verifier/` and provenance-pinned 1,024-filter multi-domain auditor `dev/tools/validation/build_standard_filter_corpus.py`.
- **Tiered `dexted_dsp.advanced` API, official Arm CMSIS-DSP `v1.16.2` link verification, hardware-exact WCPG defaults & end-to-end Lean 4 soundness:** Group specialized verifiers under `dexted_dsp.advanced`, default `export_cmsis_c_header(..., verify_wcpg=True)` to Arm `'truncate'` quantization and enforce hardware accumulator guard bits (`33b` for Q15 `34.30`; `1b` for Q31 `2.62` including sequential 5-MAC partial-sum non-wraparound), prove end-to-end `quadPositiveCheck_eval_pos` and `verifyRationalSos_sound` in zero-Mathlib Lean 4 (`v4.14.0`, 0 `sorry`/`axiom`/`admit`), compile and execute all 5 exported formats directly against upstream `ARM-software/CMSIS-DSP v1.16.2` in CI (`dev/tools/validation/verify_official_cmsis_dsp.py`), and add OIDC Trusted Publishing release workflow (`.github/workflows/publish.yml`).

## 0.3.0 · 2026-12-06

- **Piecewise frequency-mask verifier (`dexted-dsp/mask/v1`):** Add `BandSpec`, `certify_mask`, `check_mask`, `hz_to_cos_enclosure`, CLI `check-mask` / `verify --mask`, and an independent consumer (`verify_mask_certificate`) using certified outward rational Taylor cosine enclosures and upper/lower quadratic Bernstein bounds over 1–64 sections.
- **Pole-zero pairing, $L_\infty$ inter-stage scaling & fixed-point audit:** Add Jackson/Oppenheim pole-zero proximity pairing (`pair_and_scale_sos`), inter-stage $L_\infty$ dynamic-range scaling (`balance_cascade_gains`, `--scale-gains`), and exact rational Åström/Jury Parseval $L_2$ quantization noise, accumulator guard-bit, and granular limit-cycle analysis (`analyze_fixed_point`, CLI `fixed-point-audit`).
- **Actionable Hz/dB failure diagnostics (`DiagnosticWitness`):** Report exact rational cosine, radian frequency, Hz frequency, and linear/dB magnitude witnesses in `CheckResult.diagnostic`, `CheckResult.summary()`, and CLI rejection JSON across all gates.
- **First-class C++20 native parity (1–64 sections & peak bounds):** Add `dexted_dsp/partitioned.hpp` (`dexted_dsp_partitioned_*`, `dexted_dsp_verify_partitioned_cover_*`) and `dexted_dsp/peak.hpp` (`dexted_dsp_biquad_peak_*`, `dexted_dsp_cascade_peak_*`), strict `/W4` / `-Wall -Wextra -Wpedantic` builds, and Python `ctypes` wrappers (`NativePartitionedCascade`, `NativePartitionedVerifier`, `NativePeakBounder`).
- **Root `pyproject.toml`, CI hardening & 520-filter + compiled C-kernel validation:** Support standard `pip install .` and `pip install git+https://...` from the repository root, fix cross-OS `shell: bash` steps in `ci.yml`, prune 2.78 MiB of unreferenced historical run logs, validate exported `Q15`/`Q31`/`F32`/`DF2T` headers in compiled C++ kernels, and verify 520 multi-domain filters against SymPy Sturm root isolation with zero false approvals.

## 0.2.0 · 2026-12-06

- **Zero-dependency C++20 native library:** Replace `Boost.Multiprecision` with a standalone standard C++20 exact integer and rational implementation (`dexted_dsp/bigint.hpp`), enabling out-of-the-box CMake builds and CTest execution across Linux (GCC/Clang), macOS (AppleClang), and Windows (MSVC).
- **1–64 section automatic verification (`--engine auto`) & `check_filter` API:** Add `dexted-dsp/cascade-partitioned/v1` (`partitioned.py` / `verify_partitioned.py`) using per-section quadratic Bernstein bounds over a shared dyadic cover, make `--engine auto` the CLI and `export-cmsis` default, and add `check_filter` / `coerce_sos` accepting SciPy/NumPy 6-column SOS arrays, 5-column rows, `Biquad` instances, or `.json`/`.txt`/`.yml` files directly.
- **Pinned WebAssembly browser demo:** Replace unpinned registry lookups in `docs/web-demo/index.html` with a WebCrypto SHA-256 verified local wheel staged via `dev/tools/build/stage_web_demo.py`.
- **Standard Semantic Versioning & repository modernization:** Adopt standard SemVer (`0.2.0`) so `dexted_dsp.__version__` matches installed PEP-440 distribution metadata, enable 3-OS Python + C++20 GitHub Actions CI, rename `examples/` to clean topic slugs, and rewrite `AGENTS.md` and `OVERVIEW.md` for practical library adoption.

## 0.08 · 2026-12-06

- Add CMSIS-DSP Direct Form II Transposed (`df2t_f32` and `df2t_f64`) C header export, `*_STATE_LEN` macros, and `from_cmsis_float` round-trip decoding.
- Extend Equalizer APO / AutoEq `.txt` parsing to accept Room EQ Wizard (REW) export metadata, unused `None` filter slots, comma-formatted frequencies, and `PEQ`, `NO`, `AP`, and `BP` biquad types.
- Add a deterministic hidden-peak versus sampled-grid SVG figure, a public failure-corpus walkthrough covering off-grid resonance, 96 kHz Q15 pole crowding, and internal stage clipping, and downstream CMake/Makefile/pre-commit build-gate recipes.
- Align version `0.08` across Python, CMake, README, project overview, release guide, and citation metadata.

## 0.07 · 2026-12-04

- Verify distinct CamillaDSP channel paths and replay an F32 deployment with coefficient, policy, and header identities bound before compiler staging.
- Separate inconclusive or resource-limited CMSIS-DSP exports from mathematical failures.
- Load advanced Python features on demand to reduce fresh CLI startup work.
- Reconcile repository layout, documentation metadata and references to absent archival material.

## 0.06 · 2026-12-03

- Add completed headphone EQ deployment examples with independent CamillaDSP proof verification and public Q31, F32 and Q15 CMSIS-DSP execution.
- Reduce repeated v1 certificate-production work with bounded degree-only Bernstein factors and exact integer midpoint additions. Preserve proof bytes, validation limits, and independent verification.
- Publish same-host benchmark comparisons, false approvals on designed resonances, and raw test and replay evidence.

## 0.05 · 2026-12-03

- Accelerate independent v1 SOS proof verification by reconstructing bounded binary-rational inputs with scaled integers and speeding up exact midpoint subdivision. Retain the Fraction fallback for wider arithmetic and proof covers.
- Add paired verifier and gate benchmarks, same-version controls, and differential tests for the exact arithmetic. Preserve prior certificate bytes and supported proof scope.
- Include the MIT license and third-party notice in both Python distributions. Document installation without a clone and record a standalone release-candidate proof check.

## 0.04 · 2026-12-03

- Support the same format and caller policy options for check and verify. Add prepare for portable canonical requests with represented coefficient precision and optional sample rate.
- Accept raw SciPy SOS JSON arrays in the default CLI path. Report unsupported expanded hybrid polynomial degrees as UNKNOWN.
- Add a runnable first-use example and an adoption benchmark with the pinned public cohort, analytic tiers, and approval-path profiling.

## 0.03 · 2026-12-03

- Add a reproducible EQ rollout workflow with a matched strict-gain comparison against SciPy grids and python-control/Slycot, checked with an exact SymPy oracle.
- Record public AutoEq preset decisions and offline CamillaDSP and CMSIS-DSP executions with source pins, raw trials, and licensing provenance.

## 0.02 · 2026-12-03

- Emit CMSIS-DSP Direct Form I headers with the native coefficient layout and types. Reject unrepresentable shifts or coefficients and suppress headers that fail the serialized-proof check.
- Enclose exact zero-state impulse L1 using a dyadic prefix and a state response bound covering repeated poles and cascades.
- Resolve CamillaDSP channel pipelines and preserve static Gain ordering with the optional YAML extra. Reject unsupported AutoEq and CamillaDSP commands and verify patched text before publishing.
- Align Python and CMake versions. Preserve the C ABI and record upstream integration, failing attempts, and scoped Crouzeix/DFT research in the [evidence index](../../validation/README.md).

## 0.01 · 2026-12-01

- Start the project version counter at 0.01; Python distribution metadata normalizes this to 0.1.
- Add three installed-package workflows for preset checking, coefficient precision and independently rechecking an artifact bundle.
- No numerical, proof schema or native ABI changes. This is a source revision, not an uploaded package release.

## Unreleased — Python v1 SOS verification

- Reuse exact Bernstein controls across bounded dyadic covers in the default Python v1 consumer. Wider work retains the existing rational path.
- Preserve proof bytes, public imports, strict limits and the separate producer/consumer contract. No changes to the native ABI or the optional v2 verifier.

## Unreleased — 9.5-plan implementation

See [the source implementation changelog](HOOK_CHANGELOG.md). Historical v0.1.0 benchmarks remain frozen and do not measure this unreleased code revision.

## 0.1.0 — Dexted DSP source import

- Adopt Dexted DSP as the maintained project name at `dextune/dexted-dsp`.
- Rename the Python distribution/import, CLI, CMake package, C++ namespace and C symbols.
- Give the four-language READMEs a repository-first landing page and real project links.
- Retain measured benchmark data verbatim and archive the corresponding original source.
- Recheck all 4,096 saved fixtures after the rename; no algebraic algorithm change.
- Keep general Crouzeix extensions conditional and out of the runtime.


## 0.1.0 documentation revision 1 — 2026-10-07

- English default README plus complete Korean, Simplified Chinese and Japanese sets.
- Per-language provenance, benchmarks, usage, testing and mathematical derivations.
- Pinned OpenAI sources; explicit separation of classical runtime and conditional extensions.
- Raw-data-derived CSV, benchmark artifact audit, 12 runnable documentation checks.
- Original runtime source hashes and published timing artifacts retained unchanged.
- Rebuilt unpublished wheel/sdist README metadata; version remains 0.1.0.
- Local validation evidence kept separately in `validation/docs_refresh/`.


## 0.1.0 — 2026-10-07

Research alpha prepared for publication, not uploaded to PyPI or GitHub.

- Exact integer strict-gain decision for fixed real biquads, Python and C++20.
- Explicit binary32 coefficient conversion and SciPy SOS-layout input helper.
- Integer Bernstein cascade certificates with separately expressed rational rechecking.
- JSON CLI, fail-closed exit codes, type annotations, optional C ABI/ctypes loader.
- Elementary derivations and a separate conditional Crouzeix research note.
- Re-executed native and Python benchmarks, raw timings and source hashes.
- Unit tests, native tests, examples, packaging and CI definitions.

Not included: arbitrary graph parsing, automatic filter repair, Crouzeix runtime
certification, GPU/WASM, real-time audio processing, runtime-roundoff proof or perceptual-quality evaluation.


## Unreleased — next proof-and-integration milestone (2026-10-08)

- Exact rational cosine-domain localization for every global peak of stable fixed real biquads; tied/flat peaks and explicit non-certified Hz display.
- Version new inspection wrappers to `dexted-dsp/inspection/v2`; verify legacy inspection/v1 envelopes.
- Add CMake consumer dependency discovery, independent compile/link/run smoke, Linux/macOS/Windows native CI proposal.
- Freeze a separate 25-case designed synthetic SOS pilot with 30 trials, raw p50/p95 data and integrity audit, without overwriting the v0.1.0 historical benchmark.

See [source changelog](HOOK_CHANGELOG.md) and [unmet 9.5 gates](../product/implementation-status.md).

## Unreleased — G3 exact-oracle and W3C EQ adopter workflow (2026-10-08)

- Add original deterministic W3C-inspired, application-shaped 1,200-case binary32
  EQ catalog with predeclared SHA holdout and frozen exact 64-case oracle verdicts.
- Add SymPy exact rational polynomial real-root-count comparator; explicitly
  separate a standalone independent reference run from producer/verifier agreement.
- Add Python 3-band EQ deployment-style walkthrough, boundary tests, a standalone
  math reviewer checklist, and optional `.[audit]` dependency.
- CI generates artifacts for all 1,200 reference decisions and 64 producer
  comparisons; do not rewrite the archived v0.1.0 or 25-case timing evidence.
- All data generated from mathematical design formulas, **not actual device
  telemetry or quality/performance benchmarks**.
