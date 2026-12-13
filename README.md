<div align="center">

  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/dexted-dsp-wordmark-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/dexted-dsp-wordmark.svg">
    <img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/dexted-dsp-wordmark.svg" alt="Dexted DSP" width="540">
  </picture>

  <br><br>

  <p>
    <strong>Verify exact whole-band IIR gain and scalar Arm CMSIS-DSP Q15/Q31 deployment bounds.</strong><br>
    Zero-dependency <strong>Python 3.10+</strong> &amp; <strong>C++20</strong> · Pinned scalar <strong>Arm CMSIS-DSP v1.16.2</strong>
  </p>

  <p>
    <a href="validation/runs/release/20261213-120939-practical-070/README.md"><strong>0.7.0 host results</strong></a>
    <a href="validation/runs/release/20261213-130044-cortex-m-q31-070/README.md"><strong>Cortex-M results</strong></a>
    <a href="https://github.com/dextune/dexted-dsp/blob/main/pyproject.toml"><img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/badges/version.svg" alt="Version 0.7.0"></a>
    <a href="https://github.com/dextune/dexted-dsp/blob/main/pyproject.toml"><img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/badges/python.svg" alt="Python 3.10+ (0 deps)"></a>
    <a href="https://github.com/dextune/dexted-dsp/blob/main/src/cpp/CMakeLists.txt"><img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/badges/cpp.svg" alt="C++20 (0 deps)"></a>
    <a href="https://github.com/dextune/dexted-dsp/blob/main/dev/tools/validation/lean4_verifier/README.md"><img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/badges/lean4.svg" alt="Lean 4 rational proofs"></a>
    <a href="https://github.com/dextune/dexted-dsp/blob/main/LICENSE"><img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/badges/license.svg" alt="MIT License"></a>
  </p>

  <p>
    <a href="#stereo-q31-on-cortex-m"><strong>Stereo Q31</strong></a> &nbsp;·&nbsp;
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

## Dexted DSP 0.7.0 release candidate

Export a scalar Q15 or Q31 filter, verify its deployment bundle against an independent policy, and measure the selected coefficients. The [host run](validation/runs/release/20261213-120939-practical-070/README.md) covered 87 deployments and 1,000 synthetic cases. On the same 11 application presets, Q31 approvals rose from 3 to 11. The secondary reference remained inconclusive on all 11. Q15 had four refusals and seven inconclusive results.

### Stereo Q31 on Cortex-M

The [48-stage room EQ](examples/cmsis-realtime/cmsis-realtime.md#run-the-48-stage-room-filter) uses the same verified header and scalar CMSIS-DSP kernel throughout. The optional [fixed Q31 adapter](examples/cmsis-realtime/fixed_q31.h) exposes the selected shift and stage count to the compiler. All 131,072 outputs and 2,048 channel states per run matched the integer reference on QEMU M4, M7 and M55 and on the M55 FVP.

| 48 stages, stereo | Baseline p95 | Compiler flags only | Fixed adapter p95 | Late blocks, baseline → fixed |
| --- | ---: | ---: | ---: | ---: |
| M55 model at 100 MHz | 1.757 ms | 1.270 ms | **0.963 ms** | 1,024 → 0 |
| M55 model at 160 MHz | 1.098 ms | 0.794 ms | **0.602 ms** | 0 → 0 |

At 48 kHz, each 64-frame block has 1.333 ms. The 100 MHz model used **45.2% less time** at p95 with the adapter and compiler flags. These simulated intervals exclude audio I/O, DMA and interrupts. Physical board timing remains open. Host export and detached verification took 3.18 s at p95 across 30 trials, outside the audio callback.

**Kernel selection matters.** The upstream Q31 Helium filter diverged from scalar arithmetic on the room filter and a rounding boundary. Keep the scalar recurrence for verified deployments. The [comparison and reproduction steps](validation/runs/release/20261213-130044-cortex-m-q31-070/README.md) cover the compiler flags, Q15 DSP and Helium tests, and the optional vector input check.

## See and Hear the Difference

Sampled `freqz` grids can miss narrow resonances between FFT bins. The media below was recorded with `0.4.0`. The current [0.7.0 examples](#impact-at-a-glance) use separate inputs and sample counts.

<div align="center">
  <img src="https://raw.githubusercontent.com/dextune/dexted-dsp/main/docs/project/assets/before-after-audio-visual.png" alt="Real Q15 EQ waveform and FFT harmonic distortion before vs after Dexted DSP scaling" width="880">
</div>

<br>

| Demo (48 kHz Real Filter Output) | Before (Conventional) | After (recorded with `0.4.0`) | Audio / Video Files |
| :--- | :--- | :--- | :--- |
| **Q15 3-Stage EQ Scaling** | `1.9 dB` SNR · severe Stage-1 crunch | **`34.9 dB` SNR (`+32.9 dB`)** · `0` clips | [Before WAV](docs/project/assets/audio/q15_before_clipped.wav) · [After WAV](docs/project/assets/audio/q15_after_dexted_clean.wav) · [A/B Video + Audio (MP4)](docs/project/assets/dexted-audio-demo.mp4) |
| **Off-Grid 6011.7 Hz Resonance** | 1024-pt FFT false pass → `26,705` clips | Exact `+1.94 dB` caught → **`0` clips** | [Before WAV](docs/project/assets/audio/resonance_before_clipped.wav) · [After WAV](docs/project/assets/audio/resonance_after_dexted_clean.wav) |

---

## Impact at a Glance

Run `python examples/performance-showcase/run_all.py` with the installed `0.7.0` checkout. These [five examples](examples/performance-showcase/performance-showcase.md) exercise different failure modes. The noise figures come from sample simulations.

| Test | Starting point | 0.7.0 result |
| --- | --- | --- |
| Off-grid resonance | 1,024-bin grid reports −3.31 dB | +1.94 dB peak detected, clips fall from 3,291 to 0 in 16,384 samples |
| Q15 stage scaling | 1.65 dB SNR, 340 internal clips | 34.71 dB SNR, 0 internal clips |
| Fixed-point noise | Q15 at −40.93 dBFS | Q31 at −139.01 dBFS |
| −52 dB stopband mask | Sixth order misses at −51.73 dB | Eighth order passes at −55.09 dB |
| High-order proof and firmware export | 48-section room response and a separate 96 kHz export | Room response verified, unstable Q15 export blocked, F32 header generated |

> [!IMPORTANT]
> **Proof replay:** Transfer certificates have a separate consumer. The scalar DF1 producer selects a witness and the canonical bundle consumer recomputes the same exact bound obligations against trusted policy. A budget-limited check withholds approval.

---

## 30-Second Quickstart

```bash
git clone https://github.com/dextune/dexted-dsp.git
cd dexted-dsp
python -m pip install .
dexted-dsp demo hidden-peak
```

### Python — 6-Function Core API (`dexted_dsp`)

**0.7.0 fixed-point deployments** bind the represented coefficients to a trusted policy and optional external coefficient SHA-256. The [deployment guide](docs/reference/cmsis-deployment.md) explains order selection, proof compatibility and separate quality thresholds. The [Cortex-M simulation report](validation/runs/release/20261213-124000-cortex-m-070/README.md) covers Q15/Q31 firmware checks and 10- and 48-stage stereo Q31 replay.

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

### CLI — verify and extract a scalar Q31 header

```bash
example=examples/cmsis-scalar-release
work=$(mktemp -d)
expected=$(cat "$example/expected-coefficients.sha256")

dexted-dsp export-cmsis "$example/preset.json" --policy "$example/policy.json" \
  --expected-coefficients-sha256 "$expected" --manifest "$work/release.json"
dexted-dsp verify-deployment "$work/release.json" --policy "$example/policy.json" \
  --expected-coefficients-sha256 "$expected" --output "$work/release.h"
```

The [firmware example](examples/cmsis-scalar-release/cmsis-scalar-release.md) continues with kernel linking and Cortex-M QEMU replay.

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
    V -- "Verified" --> S["Exit 0: Requested check passed<br/>Proof or verified bundle"]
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

- **Lean 4 (`v4.14.0`) standalone Consumer kernel:** Machine-checked zero-Mathlib rational-domain theorems (`schurStable_den_pos`, `quadPositiveCheck_eval_pos`, and `verifyRationalSos_sound`: `verifyRationalSos target cert = true -> forall c in [-1, 1], target(c) > 0`) with `0` `sorry`/`axiom`/`admit` under [dev/tools/validation/lean4_verifier/](dev/tools/validation/lean4_verifier/README.md).
- **Proof schemas:** `phase-delay/v1`, `wcpg/v1`, `fdn/v1`, `tv-svf/v1`, and `rational-sos/v1` remain available. Q15/Q31 firmware now uses the detached `deployment/v1` bundle and scalar arithmetic witness.

</details>

<details>
<summary><strong>3. Supported Ecosystems &amp; Validation Evidence</strong></summary>
<br>

| Ecosystem / Target | Capabilities | Guides |
| :--- | :--- | :--- |
| **SciPy &amp; NumPy** | `1..64` SOS, masks, phase/delay, Rational SOS, FDN, TV-SVF | [Mask verification](examples/filter-mask-verification/filter-mask-verification.md) · [Phase/WCPG/FDN](examples/phase-wcpg-and-fdn/phase-wcpg-and-fdn.md) |
| **AutoEq &amp; REW** | `Preamp` + `PK`/`PEQ`/`LS`/`HS`/`LP`/`HP`/`NO`/`AP`/`BP` patching | [Quantization failures](examples/dsp-quantization-failures/dsp-quantization-failures.md) · [48-sec room EQ](examples/high-order-room-eq/high-order-room-eq.md) |
| **CamillaDSP** | Multi-channel `.yml` pipelines &amp; certified `Preamp` patching | [Verified headphone EQ](examples/verified-headphone-eq/verified-headphone-eq.md) · [Headroom](examples/camilladsp-headroom/camilladsp-headroom.md) |
| **Arm CMSIS-DSP** | DF1 (`q15`/`q31`/`f32`) &amp; DF2T (`f32`/`f64`) `.h` + WCPG gate | [DSP &amp; CI integration](docs/guides/DSP_INTEGRATION.md) · [WebRTC bundle](examples/webrtc-proof-bundle/webrtc-proof-bundle.md) |

- **Historical upstream `ARM-software/CMSIS-DSP v1.16.2` C-kernel comparison (transfer-only noise fixtures):** All 5 exported header formats (`df1_q15`, `df1_q31`, `df1_f32`, `df2T_f32`, `df2T_f64`) compiled and linked directly against official Arm C kernels (`+91.7 dB` Q31 SNR boost, `48.2 dB` Q15 AC SNR with documented Arm `-0.5 LSB` truncation DC bias, `0` clips on WCPG-certified Q15, `2.05e-12` max error on `df2T_f64`).
- **1,024-filter public-standard corpus** (W3C Audio EQ, Butterworth, Linkwitz-Riley, ITU-R BS.1770, IEC 60098 RIAA, AutoEq): **`0` false approvals**, **`0` Rational-SOS disagreements**.
- **64-case SymPy holdout oracle &amp; 520-filter Sturm audit:** **`100%` exact agreement** (`0` false approvals).
- **Scalar deployment scope:** Q15/Q31 fixed-point export defaults to the pinned scalar DF1 contract for bounded input and zero initial state. See [0.7.0 deployment results](validation/runs/release/20261213-120939-practical-070/README.md) and [firmware comparisons](validation/runs/release/20261213-130044-cortex-m-q31-070/README.md). The deployment approval is specific to the arithmetic profile.

</details>

<br>

<div align="center">
  <a href="docs/README.md">Docs Hub</a> &nbsp;·&nbsp;
  <a href="docs/guides/USER_GUIDE.md">User Guide</a> &nbsp;·&nbsp;
  <a href="docs/reference/API.md">API Reference</a> &nbsp;·&nbsp;
  <a href="docs/research/MATHEMATICS.md">Mathematics</a> &nbsp;·&nbsp;
  <a href="docs/project/CHANGELOG.md">Changelog</a>
</div>
