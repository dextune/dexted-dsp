<div align="center">

  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/dexted-dsp-wordmark-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/dexted-dsp-wordmark.svg">
    <img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/dexted-dsp-wordmark.svg" alt="Dexted DSP" width="540">
  </picture>

  <br><br>

  <p>
    <strong>Ship safe Arm CMSIS-DSP firmware &amp; CI-verified IIR filters — checked whole-band gain and scalar fixed-point headroom.</strong><br>
    Zero-dependency <strong>Python 3.10+</strong> &amp; <strong>C++20</strong> · <strong>+91.7 dB</strong> Arm Q31 / <strong>+33 dB</strong> Q15 SNR · Linked against official <strong>Arm CMSIS-DSP v1.16.2</strong>
  </p>

  <p>
    <a href="https://github.com/dextune/dexted-dsp/actions/workflows/ci.yml"><img src="https://github.com/dextune/dexted-dsp/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
    <a href="https://github.com/dextune/dexted-dsp/blob/main/pyproject.toml"><img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/badges/version.svg" alt="Version 0.5.0"></a>
    <a href="https://github.com/dextune/dexted-dsp/blob/main/pyproject.toml"><img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/badges/python.svg" alt="Python 3.10+ (0 deps)"></a>
    <a href="https://github.com/dextune/dexted-dsp/blob/main/src/cpp/CMakeLists.txt"><img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/badges/cpp.svg" alt="C++20 (0 deps)"></a>
    <a href="https://github.com/dextune/dexted-dsp/blob/main/dev/tools/validation/lean4_verifier/README.md"><img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/badges/lean4.svg" alt="Lean 4 rational proofs"></a>
    <a href="https://github.com/dextune/dexted-dsp/blob/main/LICENSE"><img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/badges/license.svg" alt="MIT License"></a>
  </p>

  <p>
    <a href="#see-and-hear-the-difference"><strong>Demo &amp; Audio</strong></a> &nbsp;·&nbsp;
    <a href="#impact-at-a-glance"><strong>Impact</strong></a> &nbsp;·&nbsp;
    <a href="#30-second-quickstart"><strong>Quickstart</strong></a> &nbsp;·&nbsp;
    <a href="examples/README.md"><strong>Examples</strong></a> &nbsp;·&nbsp;
    <a href="docs/README.md"><strong>Docs</strong></a>
  </p>

  <br>

  <img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/dexted-before-after-demo.gif" alt="Live Before vs After DSP oscilloscope demo: off-grid resonance clipping and Q15 stage-1 overflow eliminated by Dexted DSP" width="880">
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
  <img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/before-after-audio-visual.png" alt="Real Q15 EQ waveform and FFT harmonic distortion before vs after Dexted DSP scaling" width="880">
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
| **Arm CMSIS-DSP Q31 overflow** | Stage 1 saturation (`15.7 dB` SNR) | `pair_and_scale_sos` + official `arm_biquad_cascade_df1_q31` | **`+91.7 dB` SNR (`107.4 dB`)** |
| **Q15 internal overflow** | Stage 1 `+18.5 dB` → `1.65 dB` SNR | `pair_and_scale_sos` + WCPG register proof | **`+33.1 dB` Q15 SNR (`0` clips)** |
| **Off-grid high-Q peak** | 1024-pt FFT false pass (`-3.3 dB`) → clipping | Exact `+1.94 dB` peak caught in `2 ms` | **0 clipped samples** |
| **Fixed-point noise floor** | Official Arm Q15 (`-37.9 dBFS` AC) | Official Arm Q31 (`-135.5 dBFS` AC, Parseval $L_2$) | **`-97.6 dB` noise floor** |
| **Embedded firmware gate** | Unverified C array + silent Q15 instability | WCPG-gated `export-cmsis` + SHA-256 `.h` | **Upstream kernel replay** |

> [!IMPORTANT]
> **Dual-verifier guarantee:** Every approval (`verified == True`, exit `0`) passes **two separated implementations**—an exact producer and an independent rational consumer (`verify_*`). Budget exhaustion returns `unknown` (exit `3`, fail-closed) and never approves deployment.

---

## 30-Second Quickstart

```bash
git clone https://github.com/dextune/dexted-dsp.git
cd dexted-dsp
python -m pip install .
dexted-dsp demo hidden-peak
```

### Python — 6-Function Core API (`dexted_dsp`)

**0.5.0 fixed-point deployments** use a single verified bundle containing the C header and exact proofs. The firmware consumer checks it against a separately controlled policy. Cortex-M4, M7, and M55 scalar QEMU regression covers output samples, state across block boundaries, input refusals, and shifted Q31 exports. [Policy and migration guide](docs/reference/cmsis-deployment.md).

Start with the core embedded &amp; CI front door (`pair_and_scale_sos`, `check_filter`, `check_mask`, `compute_headroom`, `analyze_fixed_point`, `export_cmsis_c_header`). Specialized verifiers (`check_phase_delay`, `check_wcpg`, `check_fdn`, `check_tv_svf_box`, `check_rational_sos`) live cleanly under `dexted_dsp.advanced`:

```python
from dexted_dsp import (
    BandSpec,
    analyze_fixed_point,
    check_filter,
    check_mask,
    export_cmsis_c_header,
    pair_and_scale_sos,
)
from dexted_dsp.advanced import PhaseDelayBandSpec, check_phase_delay

sos = [
    [1.082476, -1.960831, 0.895275, 1.0, -1.960831, 0.977751],
    [0.910382, -1.784133, 0.889146, 1.0, -1.784133, 0.799528],
]

scaled = pair_and_scale_sos(sos, target_internal_db=0.0).scaled_sections
assert check_filter(scaled, max_gain=1.0, precision="float32", sample_rate_hz=48000.0).verified
assert check_mask(scaled, [BandSpec.from_db(20.0, 20000.0, min_db=-6.0, max_db=0.0)], sample_rate_hz=48000.0).verified
assert check_phase_delay(scaled, [PhaseDelayBandSpec(20.0, 10000.0, max_group_delay_samples=20.0)], sample_rate_hz=48000.0, minimum_phase="strict").verified

# Parseval L2 noise audit & fail-closed Arm CMSIS-DSP C header export
assert analyze_fixed_point(scaled, fmt="q31").rounding_noise_dbfs < -150.0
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
dexted-dsp export-cmsis preset_safe.txt --sample-rate 48000 --fmt q15 --wcpg-max-input 0.5 --manifest main_eq.deployment.json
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
  <img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/hidden-peak-vs-grid.svg" alt="Sub-grid resonance caught automatically" width="840"><br><br>
  <img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/mask-and-fixed-point-audit.svg" alt="Piecewise filter mask and Parseval L2 fixed-point noise audit" width="840"><br><br>
  <img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/dexted-workflow-and-stage-gain.svg" alt="Stage reordering and CMSIS-DSP quantization gate" width="840">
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

- **Lean 4 (`v4.14.0`) standalone Consumer kernel:** Machine-checked zero-Mathlib end-to-end proofs (`schurStable_den_pos`, `quadPositiveCheck_eval_pos`, and `verifyRationalSos_sound`: `verifyRationalSos target cert = true -> forall c in [-1, 1], target(c) > 0`) with `0` `sorry`/`axiom`/`admit` under [dev/tools/validation/lean4_verifier/](dev/tools/validation/lean4_verifier/README.md).
- **Proof schemas:** `phase-delay/v1`, `wcpg/v1`, `fdn/v1`, `tv-svf/v1`, and `rational-sos/v1` remain available. Q15/Q31 firmware now uses the detached `deployment/v1` bundle and scalar arithmetic witness.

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

- **Official upstream `ARM-software/CMSIS-DSP v1.16.2` C-kernel link verification (`verify_official_cmsis_dsp.py`):** All 5 exported header formats (`df1_q15`, `df1_q31`, `df1_f32`, `df2T_f32`, `df2T_f64`) compiled and linked directly against official Arm C kernels (`+91.7 dB` Q31 SNR boost, `48.2 dB` Q15 AC SNR with documented Arm `-0.5 LSB` truncation DC bias, `0` clips on WCPG-certified Q15, `2.05e-12` max error on `df2T_f64`).
- **1,024-filter public-standard corpus** (W3C Audio EQ, Butterworth, Linkwitz-Riley, ITU-R BS.1770, IEC 60098 RIAA, AutoEq): **`0` false approvals**, **`0` Rational-SOS disagreements**.
- **64-case SymPy holdout oracle &amp; 520-filter Sturm audit:** **`100%` exact agreement** (`0` false approvals).
- **Scalar deployment scope:** Fixed-point export defaults to independently checked Q15/Q31 DF1 deployment. The bundle binds the represented coefficients and chosen shift to the caller's input cap, zero-state requirement, and pinned scalar CMSIS-DSP profile. Transfer bounds and QEMU functional replay have separate evidence.

</details>

<br>

<div align="center">
  <a href="docs/README.md">Docs Hub</a> &nbsp;·&nbsp;
  <a href="docs/guides/USER_GUIDE.md">User Guide</a> &nbsp;·&nbsp;
  <a href="docs/reference/API.md">API Reference</a> &nbsp;·&nbsp;
  <a href="docs/research/MATHEMATICS.md">Mathematics</a> &nbsp;·&nbsp;
  <a href="docs/project/CHANGELOG.md">Changelog</a>
</div>
