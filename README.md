<div align="center">

  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/project/assets/dexted-dsp-wordmark-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/project/assets/dexted-dsp-wordmark.svg">
    <img src="docs/project/assets/dexted-dsp-wordmark.svg" alt="Dexted DSP" width="540">
  </picture>

  <br><br>

  <p>
    <strong>Catch silent IIR clipping, Q15 distortion, and unstable firmware before shipping.</strong><br>
    Zero-dependency <strong>Python 3.10+</strong> &amp; <strong>C++20</strong> · Dual-verified proofs · <strong>+33 dB</strong> Q15 SNR · <strong>Lean 4</strong> audited kernel
  </p>

  <p>
    <a href="https://github.com/dextune/dexted-dsp/actions/workflows/ci.yml"><img src="https://github.com/dextune/dexted-dsp/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
    <a href="pyproject.toml"><img src="docs/project/assets/badges/version.svg" alt="Version 0.4.0"></a>
    <a href="pyproject.toml"><img src="docs/project/assets/badges/python.svg" alt="Python 3.10+ (0 deps)"></a>
    <a href="src/cpp/CMakeLists.txt"><img src="docs/project/assets/badges/cpp.svg" alt="C++20 (0 deps)"></a>
    <a href="dev/tools/validation/lean4_verifier/README.md"><img src="docs/project/assets/badges/lean4.svg" alt="Lean 4 v4.14 verified"></a>
    <a href="LICENSE"><img src="docs/project/assets/badges/license.svg" alt="MIT License"></a>
  </p>

  <p>
    <a href="#see-and-hear-the-difference"><strong>Demo &amp; Audio</strong></a> &nbsp;·&nbsp;
    <a href="#impact-at-a-glance"><strong>Impact</strong></a> &nbsp;·&nbsp;
    <a href="#30-second-quickstart"><strong>Quickstart</strong></a> &nbsp;·&nbsp;
    <a href="examples/README.md"><strong>Examples</strong></a> &nbsp;·&nbsp;
    <a href="docs/README.md"><strong>Docs</strong></a>
  </p>

  <br>

  <img src="docs/project/assets/dexted-before-after-demo.gif" alt="Live Before vs After DSP oscilloscope demo: off-grid resonance clipping and Q15 stage-1 overflow eliminated by Dexted DSP" width="880">
  <br>
  <sub>
    <strong>Live DSP output (real filters, zero mockups):</strong>
    Left fails silently under conventional FFT checks; right is mathematically verified by Dexted DSP.
  </sub>

</div>

---

## See and Hear the Difference

Sampled `freqz` grids miss narrow resonances between FFT bins and ignore internal fixed-point overflow. Below is the **actual bit-true Q15 output** of a 3-stage 48 kHz EQ before and after `pair_and_scale_sos`:

<div align="center">
  <img src="docs/project/assets/before-after-audio-visual.png" alt="Real Q15 EQ waveform and FFT harmonic distortion before vs after Dexted DSP scaling" width="880">
</div>

<br>

| Demo (48 kHz Real Filter Output) | Before (Conventional) | After (Dexted DSP `0.4.0`) | Audio / Video Files |
| :--- | :--- | :--- | :--- |
| **Q15 3-Stage EQ Scaling** | `1.9 dB` SNR · severe Stage-1 crunch | **`34.9 dB` SNR (`+32.9 dB`)** · `0` clips | [Before WAV](docs/project/assets/audio/q15_before_clipped.wav) · [After WAV](docs/project/assets/audio/q15_after_dexted_clean.wav) · [A/B Video + Audio (MP4)](docs/project/assets/dexted-audio-demo.mp4) |
| **Off-Grid 6011.7 Hz Resonance** | 1024-pt FFT false pass → `26,705` clips | Exact `+1.94 dB` caught → **`0` clips** | [Before WAV](docs/project/assets/audio/resonance_before_clipped.wav) · [After WAV](docs/project/assets/audio/resonance_after_dexted_clean.wav) |

---

## Impact at a Glance

Reproduce all five Before/After DSP benchmarks locally in **under 1 second** (`python examples/performance-showcase/run_all.py`) or run the `0.4.0` phase/WCPG/FDN/TV-SVF/Rational-SOS showcase (`python examples/phase-wcpg-and-fdn/run_demo.py`):

| DSP Failure Mode | Before (Conventional) | After (Dexted DSP `0.4.0`) | Result |
| :--- | :--- | :--- | :--- |
| **Off-grid high-Q peak** | 1024-pt FFT false pass (`-3.3 dB`) → clipping | Exact `+1.94 dB` peak caught in `2 ms` | **0 clipped samples** |
| **Q15 internal overflow** | Stage 1 `+18.5 dB` → `1.65 dB` SNR | `pair_and_scale_sos` + WCPG register proof | **`+33.1 dB` Q15 SNR** |
| **Fixed-point noise floor** | Unaudited Q15 (`-40.9 dBFS`) | Audited Q31 (`-139.0 dBFS`, exact Parseval $L_2$) | **`-98.1 dB` noise** |
| **Stopband / phase leak** | Unchecked band floor & group-delay ripple | `mask/v1` (with Sturm fallback) + `phase-delay/v1` | **0 spec leaks** |
| **Embedded firmware gate** | Unverified C array + silent Q15 instability | WCPG-gated `export-cmsis` + SHA-256 `.h` | **Fail-closed C export** |

> [!IMPORTANT]
> **Dual-verifier guarantee:** Every approval (`verified == True`, exit `0`) passes **two separated implementations**—an exact producer and an independent rational consumer (`verify_*`). Budget exhaustion returns `unknown` (exit `3`, fail-closed) and never approves deployment.

---

## 30-Second Quickstart

```bash
python -m pip install "git+https://github.com/dextune/dexted-dsp.git"
dexted-dsp demo hidden-peak
```

### Python (Zero runtime dependencies)

```python
from dexted_dsp import (
    BandSpec,
    PhaseDelayBandSpec,
    check_filter,
    check_mask,
    check_phase_delay,
    export_cmsis_c_header,
    pair_and_scale_sos,
)

sos = [
    [1.082476, -1.960831, 0.895275, 1.0, -1.960831, 0.977751],
    [0.910382, -1.784133, 0.889146, 1.0, -1.784133, 0.799528],
]

scaled = pair_and_scale_sos(sos, target_internal_db=0.0).scaled_sections
assert check_filter(scaled, max_gain=1.0, precision="float32", sample_rate_hz=48000.0).verified
assert check_mask(scaled, [BandSpec.from_db(20.0, 20000.0, min_db=-6.0, max_db=0.0)], sample_rate_hz=48000.0).verified
assert check_phase_delay(scaled, [PhaseDelayBandSpec(20.0, 10000.0, max_group_delay_samples=20.0)], sample_rate_hz=48000.0, minimum_phase="strict").verified

# Fail-closed Arm CMSIS-DSP C header export (transfer + WCPG fixed-point non-overflow)
cmsis = export_cmsis_c_header(scaled, fmt="df2t_f32", symbol="main_eq", max_gain=1.0)
assert cmsis.verified
```

### CLI

```bash
# 1. Certify whole-band gain (1..64 sections) or piecewise Hz mask & save proof JSON:
dexted-dsp check examples/high-order-room-eq/room_crossover_48_rew.txt --sample-rate 48000 --max-gain 1.0 --output proof.json

# 2. Compute exact worst-case peak, BIBO l1 bound, and patch a safe Preamp:
dexted-dsp headroom preset.txt --sample-rate 48000 --target-db -0.5 --check-stages --bibo-l1 --apply-output preset_safe.txt

# 3. Quantize, verify WCPG non-overflow, and emit a SHA-256 bound Arm CMSIS-DSP header:
dexted-dsp export-cmsis preset_safe.txt --sample-rate 48000 --fmt q15 --verify-wcpg --wcpg-max-input 0.5 --output main_eq.h
```

---

## More Capabilities (Click to Expand)

<details>
<summary><strong>1. Architecture, Frequency Masks &amp; Dual-Verifier Pipeline</strong></summary>
<br>

```mermaid
flowchart LR
    A["Filter & Spec Inputs<br/>SciPy · AutoEq · REW · CamillaDSP · FDN · SVF"] --> B["Optimize & Quantize<br/>Pole-Zero Pair · L∞ Scale · F64/F32/Q31/Q15"]
    B --> C{"Exact Producer<br/>Bernstein / Sturm / Rational SOS / WCPG"}
    C -- "Violates Spec" --> R["Exit 1: Reject<br/>Exact Hz, dB, or Bit-True Q15 Witness"]
    C -- "Budget Hit" --> U["Exit 3: Unknown<br/>Fail-Closed Block"]
    C -- "JSON Certificate" --> V{"Independent<br/>Rational Consumer"}
    V -- "Verified" --> S["Exit 0: Ship<br/>proof.json · Safe EQ · CMSIS .h"]
```

<div align="center">
  <img src="docs/project/assets/hidden-peak-vs-grid.svg" alt="Sub-grid resonance caught automatically" width="840"><br><br>
  <img src="docs/project/assets/mask-and-fixed-point-audit.svg" alt="Piecewise filter mask and Parseval L2 fixed-point noise audit" width="840"><br><br>
  <img src="docs/project/assets/dexted-workflow-and-stage-gain.svg" alt="Stage reordering and CMSIS-DSP quantization gate" width="840">
</div>

</details>

<details>
<summary><strong>2. Zero-Dependency C++20 Library, Lean 4 Kernel &amp; GitHub Action</strong></summary>
<br>

```bash
cmake -S src/cpp -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure   # 8/8 native suites (f32/f64, mask, phase-delay, peak Hz)
```

```yaml
# Downstream CI filter gate (.github/workflows/dsp-gate.yml)
- uses: dextune/dexted-dsp@main
  with:
    filter-file: dsp/room_eq.txt
    mode: check   # check | check-mask | check-phase-delay | check-wcpg | headroom | export-cmsis
    sample-rate: '48000'
    max-gain: '1.0'
```

- **Lean 4 (`v4.14.0`) standalone Consumer kernel:** Machine-checked zero-Mathlib formalization with `0` `sorry`/`axiom`/`admit` under [dev/tools/validation/lean4_verifier/](dev/tools/validation/lean4_verifier/README.md).
- **New `0.4.0` Proof Schemas:** `phase-delay/v1`, `wcpg/v1` (with bit-true `Q15`/`Q31` overflow witnesses), `fdn/v1` (Feedback Delay Networks), `tv-svf/v1` (Time-Varying TPT-SVF), and `rational-sos/v1` (Chebyshev Rational SOS).

</details>

<details>
<summary><strong>3. Supported Ecosystems &amp; Validation Scorecard (1,024+ Filters)</strong></summary>
<br>

| Ecosystem / Target | Capabilities | Guides |
| :--- | :--- | :--- |
| **SciPy &amp; NumPy** | `1..64` SOS, masks, phase/delay, Rational SOS, FDN, TV-SVF | [Mask verification](examples/filter-mask-verification/filter-mask-verification.md) · [Phase/WCPG/FDN](examples/phase-wcpg-and-fdn/phase-wcpg-and-fdn.md) |
| **AutoEq &amp; REW** | `Preamp` + `PK`/`PEQ`/`LS`/`HS`/`LP`/`HP`/`NO`/`AP`/`BP` patching | [Quantization failures](examples/dsp-quantization-failures/dsp-quantization-failures.md) · [48-sec room EQ](examples/high-order-room-eq/high-order-room-eq.md) |
| **CamillaDSP** | Multi-channel `.yml` pipelines &amp; certified `Preamp` patching | [Verified headphone EQ](examples/verified-headphone-eq/verified-headphone-eq.md) · [Headroom](examples/camilladsp-headroom/camilladsp-headroom.md) |
| **Arm CMSIS-DSP** | DF1 (`q15`/`q31`/`f32`) &amp; DF2T (`f32`/`f64`) `.h` + WCPG gate | [DSP &amp; CI integration](docs/guides/DSP_INTEGRATION.md) · [WebRTC bundle](examples/webrtc-proof-bundle/webrtc-proof-bundle.md) |

- **1,024-filter public-standard corpus** (W3C Audio EQ, Butterworth, Linkwitz-Riley, ITU-R BS.1770, IEC 60098 RIAA, AutoEq): **`0` false approvals**, **`0` Rational-SOS disagreements**.
- **64-case SymPy holdout oracle &amp; 520-filter Sturm audit:** **`100%` exact agreement** (`0` false approvals).
- **Scope boundary:** Certificates prove strict discrete-time mathematical properties for exact represented coefficients; physical SIMD/hardware saturation requires target-kernel replay ([validation archive](validation/README.md)).

</details>

<br>

<div align="center">
  <a href="docs/README.md">Docs Hub</a> &nbsp;·&nbsp;
  <a href="docs/guides/USER_GUIDE.md">User Guide</a> &nbsp;·&nbsp;
  <a href="docs/reference/API.md">API Reference</a> &nbsp;·&nbsp;
  <a href="docs/research/MATHEMATICS.md">Mathematics</a> &nbsp;·&nbsp;
  <a href="docs/project/CHANGELOG.md">Changelog</a>
</div>
