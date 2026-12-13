# Dexted DSP — architecture and capabilities overview

**0.7.0 release candidate** · Zero-dependency Python 3.10+ & C++20 · [MIT License](../../LICENSE)

[Get started](../../README.md#30-second-quickstart) · [User guide](../guides/USER_GUIDE.md) · [DSP & CI integration](../guides/DSP_INTEGRATION.md) · [Benchmarks](../benchmarks/BENCHMARKS.md) · [Mathematics](../research/MATHEMATICS.md)

---

## Why exact continuous-frequency verification matters

Standard DSP pipelines check exported IIR filters by sampling `scipy.signal.freqz_sos` on a 512- or 1,024-point grid in `float64` before quantizing coefficients for target deployment. Three real-world failure modes slip past that check:

1. **Sub-grid high-Q peaks:** High-Q notches, peaking bands, or acoustic resonators can exceed a 0 dBFS ceiling strictly between adjacent FFT bins.
2. **Quantization-induced instability (pole crowding):** Low-frequency filters at 48–192 kHz place poles close to `z = 1`. Rounding coefficients to `Q15` or `float32` can push poles onto or outside the unit circle (`denominator_not_schur`) or shift peak gain past the ceiling.
3. **Internal stage clipping:** Even when the overall cascade gain stays below 0 dB, an early boost stage can peak at +15 to +20 dB internally and clip fixed-point state registers before a later cut attenuates the signal.

Dexted DSP operates **offline, after coefficient quantization**, using exact integer and rational polynomial arithmetic to produce deterministic, independently verifiable proofs before coefficients ship to production.

## Core library architecture

| Component | Module / header | Role |
| --- | --- | --- |
| **High-level Python gate & CLI** | `dexted_dsp.check_filter`, `dexted_dsp.check_mask`, `dexted_dsp.io.cli` | Unified API and CLI (`prepare`, `check`, `check-mask`, `verify`, `headroom`, `optimize-stages`, `fixed-point-audit`, `export-cmsis`, `inspect`) with Hz/dB `DiagnosticWitness` reporting across 1–64 sections. |
| **Exact biquad & v1 cascade** | `filters/biquad.py`, `filters/cascade.py`, `certification/verify.py` | Exact Jury stability + integer Bernstein subdivision (`dexted-dsp/cascade/v1`) for 1–32 sections, paired with a scaled-integer / `Fraction` independent verifier. |
| **Piecewise frequency-mask verifier** | `certification/mask.py`, `certification/verify_mask.py` | Certified outward rational Taylor cosine enclosures + upper/lower quadratic Bernstein dyadic covers (`dexted-dsp/mask/v1`) proving passband ripple `[min_gain, max_gain]` and stopband attenuation `< max_gain`. |
| **High-order partitioned cascade** | `certification/partitioned.py`, `certification/verify_partitioned.py` | Shared dyadic cover with per-section quadratic Bernstein bounds (`dexted-dsp/cascade-partitioned/v1`) for 1–64 sections, preserving cross-section compensation without degree-128 expansion. |
| **Hybrid Sturm v2 engine** | `certification/hybrid.py`, `certification/verify_hybrid.py` | Prepared product trees, factorized upper bounds, and exact primitive Sturm root counting (`dexted-dsp/cascade/v2`). |
| **Headroom, pairing, $L_\infty$ scaling & fixed-point audit** | `certification/headroom.py`, `certification/scaling.py`, `filters/peak.py` | Certified rational gain enclosures, safe `Preamp` patching, pole-zero proximity pairing (`pair_and_scale_sos`), inter-stage $L_\infty$ scaling (`balance_cascade_gains`), exact Åström/Jury Parseval $L_2$ Q15/Q31 noise & limit-cycle analysis (`analyze_fixed_point`), and exact impulse $\ell_1$ bounds (`bibo_l1_bound`). |
| **External DSP & firmware I/O** | `io/formats.py`, `io/camilladsp.py`, `io/cmsis.py` | Parsers and verified exporters for SciPy SOS, AutoEq, Room EQ Wizard (REW), CamillaDSP YAML, and Arm CMSIS-DSP (`q15`, `q31`, `f32` DF1 and `df2t_f32`, `df2t_f64` DF2T). |
| **Scalar Q15/Q31 deployment** | `io/cmsis_manifest.py`, `certification/verify_cmsis_bounds.py`, `runtime/quality.py` | [Replay a bundle](../reference/cmsis-deployment.md) with a trusted policy and coefficient digest. [Measure quality](../reference/cmsis-deployment.md#quality-measurement) against a float64 reference separately. |
| **Zero-dependency C++20 & C ABI** | `src/cpp/include/dexted_dsp/` (`bigint.hpp`, `biquad.hpp`, `cascade.hpp`, `partitioned.hpp`, `peak.hpp`, `verify.hpp`, `c_api.h`) | Standalone standard C++20 implementation (1–32 section v1, 1–64 section partitioned producer/verifier, and peak-gain bounds) with exception-safe C ABI and `ctypes` bridge (`dexted_dsp.runtime.native`). |

## End-to-end Python usage

```python
from dexted_dsp import (
    check_filter,
    compute_headroom,
    export_cmsis_c_header,
    optimize_stage_order,
    parse_autoeq_txt,
    verify_serialized_certificate,
)
from dexted_dsp.io._wire import canonical_json_bytes

preset = """Filter Settings file
Room EQ V5.31.3
Preamp: -6.50 dB
Filter 1: ON PEQ Fc 28.0 Hz Gain -9.0 dB Q 8.00
Filter 2: ON PEQ Fc 45.0 Hz Gain  5.5 dB Q 4.50
Filter 3: ON NO  Fc 60.0 Hz Q 12.00
"""

sections = parse_autoeq_txt(preset, sample_rate_hz=96000.0).sections
ordered = optimize_stage_order(sections).optimized_sections

decision = check_filter(ordered, max_gain=1.0)
assert decision.verified
assert verify_serialized_certificate(canonical_json_bytes(decision.proof), ordered, max_gain=1.0)

headroom = compute_headroom(ordered, check_stages=True, include_bibo_l1=True)
cmsis = export_cmsis_c_header(ordered, fmt="df2t_f32", symbol="sub_eq", max_gain=1.0)
assert cmsis.verified
```

## Verification boundaries and mathematical provenance

- **What is proven:** Strict discrete-time denominator stability ($|z_p| < 1$ for every section) and strict continuous-frequency gain ceiling ($\sup_{\omega \in [0, \pi]} |H(e^{i\omega})| < \gamma$) for the **exact represented coefficients**, plus optional zero-state time-domain BIBO $\ell_1$ bounds in exact linear arithmetic.
- **Scalar Q15/Q31 deployment** also checks stage output and accumulator bounds for the approved coefficients, kernel, input interval and zero initial state. See the [runtime contract](../reference/cmsis-deployment.md#arithmetic-and-runtime-contract).
- **Target validation** covers the linked kernel implementation, application signal path and callback timing. Evaluate zero-input behavior with application-specific quality limits.
- **Provenance:** All shipped runtime verifiers use classical Jury/Schur stability, Bernstein polynomial positivity, and Sturm root-counting theorems. Exploratory notes inspired by external mathematical preprints (`openai/math`) are isolated from the runtime and documented in [Research provenance](../research/PROVENANCE.md).
