<div align="center">

  <img src="docs/project/assets/dexted-dsp-wordmark.svg" alt="Dexted DSP" width="580">

  <br><br>

  <p>
    <strong>Stop shipping silent IIR clipping, Q15 noise, and unstable firmware.</strong><br>
    Exact IIR / SOS Verification · <strong>+33 dB</strong> Q15 SNR Scaling · <strong>-98 dB</strong> Noise Audits · SHA-256 <strong>Arm CMSIS-DSP</strong> Export
  </p>

  <p>
    Zero-dependency <strong>Python 3.10+</strong> &amp; <strong>C++20</strong> · Dual-verified JSON proofs · <strong>48-section</strong> certification in <strong>0.3 s</strong>
  </p>

  <p>
    <a href="https://github.com/dextune/dexted-dsp/actions/workflows/ci.yml"><img src="https://github.com/dextune/dexted-dsp/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
    <a href="pyproject.toml"><img src="https://img.shields.io/badge/version-0.3.0-1d4ed8.svg" alt="Version 0.3.0"></a>
    <a href="pyproject.toml"><img src="https://img.shields.io/badge/python-3.10%2B%20(0%20deps)-0f766e.svg" alt="Python 3.10+"></a>
    <a href="src/cpp/CMakeLists.txt"><img src="https://img.shields.io/badge/C%2B%2B-20%20(0%20deps)-0f766e.svg" alt="C++20"></a>
    <a href="docs/reference/certificate-format.md"><img src="https://img.shields.io/badge/proofs-v1%20%7C%2064--sec%20%7C%20mask-7c3aed.svg" alt="Proof Schemas"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-475569.svg" alt="MIT License"></a>
  </p>

  <p>
    <a href="#measurable-impact"><strong>Impact</strong></a> &nbsp;·&nbsp;
    <a href="#quickstart"><strong>Quickstart</strong></a> &nbsp;·&nbsp;
    <a href="#why-dexted-dsp"><strong>Why Dexted DSP</strong></a> &nbsp;·&nbsp;
    <a href="#end-to-end-architecture"><strong>Architecture</strong></a> &nbsp;·&nbsp;
    <a href="#supported-dsp-ecosystems"><strong>Ecosystems</strong></a> &nbsp;·&nbsp;
    <a href="examples/README.md"><strong>Examples</strong></a> &nbsp;·&nbsp;
    <a href="docs/README.md"><strong>Docs</strong></a>
  </p>

  <br>

  <img src="docs/project/assets/hidden-peak-vs-grid.svg" alt="Sampled frequency grid versus exact whole-band IIR verification" width="880">
  <br>
  <sub>
    <strong>Figure 1 — Sub-grid resonance caught automatically:</strong> A 1,024-point FFT grid reports a safe peak below <code>0 dBFS</code>, while Dexted DSP proves an exact <code>+6.02 dB</code> peak between bins without grid sampling.
  </sub>

  <br><br>

  <img src="docs/project/assets/mask-and-fixed-point-audit.svg" alt="Piecewise passband/stopband mask verification and exact Parseval L2 fixed-point noise audit" width="880">
  <br>
  <sub>
    <strong>Figure 2 — Piecewise filter masks &amp; fixed-point noise audit:</strong> Left: catches a <code>0.27 dB</code> stopband leak at <code>5200 Hz</code> (<code>dexted-dsp/mask/v1</code>). Right: predicts <code>Q15</code> / <code>Q31</code> roundoff noise within <code>1.5 dB</code> of compiled C kernels.
  </sub>

</div>

---

## Measurable Impact

Run all five zero-dependency Before/After demos locally in **under 1 second** ([full showcase](examples/performance-showcase/performance-showcase.md)):

```bash
python examples/performance-showcase/run_all.py
```

| Real-World DSP Failure | Before (Conventional) | After (Dexted DSP `0.3.0`) | Measured Gain |
| :--- | :--- | :--- | :--- |
| **Off-grid high-Q peak** | 1024-pt FFT false pass (`-3.3 dB`) -> **3,291 clips** | Exact `+1.94 dB` peak caught in `2.0 ms` -> **0 clips** | **100% clipping removed** |
| **Q15 stage saturation** | Stage 1 `+18.5 dB` -> `340` clips, **`1.65 dB` SNR** | `pair_and_scale_sos` -> `0` clips, **`34.71 dB` SNR** | **`+33.1 dB` Q15 SNR** |
| **Fixed-point noise floor** | Q15 `-40.9 dBFS` noise (`0.6 dB` from $L_2$ audit) | Audited Q31 `-139.0 dBFS` noise (`113.9 dB` SNR) | **`-98.1 dB` noise floor** |
| **Stopband mask leak** | 6th-order leaks `+0.27 dB` at `5200 Hz` | Blocked with Hz witness; 8th-order proved (`-55.1 dB`) | **0 spec leaks shipped** |
| **48-sec firmware export** | Unverified C array + silent 96 kHz Q15 instability | 48-sec proved in `0.30 s` + Q15 blocked + SHA-256 `.h` | **Fail-closed C export** |

---

## Why Dexted DSP?

Standard audio and embedded pipelines check exported biquads by sampling `scipy.signal.freqz_sos` on a 512- or 1,024-point grid in `float64` **before** target quantization. **Four production failure modes** routinely slip past sampled grids:

| Production Failure Mode | Sampled FFT Grid (`freqz_sos`) | Dexted DSP (`0.3.0`) |
| :--- | :--- | :--- |
| **1. Sub-grid high-Q peaks** | Misses narrow resonances between FFT bins | Exact proof over continuous `[0, π]` (`1..64` sec) + **Hz/dB witness** |
| **2. Passband / stopband leaks** | Single ceiling cannot check ripple or floors | Certifies `[min_dB, max_dB]` masks via rational bounds (`mask/v1`) |
| **3. `Q15` / `float32` pole crowding** | Evaluates idealized `float64` before rounding | Verifies **exact quantized coefficients** (`F64`/`F32`/`Q31`/`Q15`) |
| **4. Internal stage clipping &amp; noise** | Checks output gain only; misses `+18 dB` Stage 1 | **Pole-zero pairing**, **$L_\infty$ scaling**, and **Parseval $L_2$ noise** audits |

> [!IMPORTANT]
> **Dual-verifier guarantee:** Every approval (`verified == True`, exit `0`) passes **two separated implementations**—an exact producer and an independent rational consumer (`verify_*`). Budget exhaustion returns `unknown` (exit `3`, fail-closed) and never approves deployment.

---

## End-to-End Architecture

<div align="center">
  <img src="docs/project/assets/dexted-workflow-and-stage-gain.svg" alt="Dexted DSP pipeline, stage reordering, and CMSIS-DSP quantization gate" width="880">
  <br>
  <sub>
    <strong>Figure 3 — Internal headroom &amp; post-quantization gate:</strong> Eliminates <code>+18.5 dB</code> internal stage clipping (<code>19.0 dB</code> gain) and blocks unstable <code>96 kHz Q15</code> exports while certifying <code>Q31</code> and <code>DF2T</code>.
  </sub>
</div>

<br>

```mermaid
flowchart LR
    A["Filter & Spec Inputs<br/>SciPy SOS · AutoEq · REW · CamillaDSP · BandSpec"] --> B["Optimize & Quantize<br/>Pole-Zero Pair · L∞ Scale · F64/F32/Q31/Q15"]
    B --> C{"Exact Producer<br/>Jury + Bernstein / Sturm"}
    C -- "Unstable or Violates Spec" --> R["Exit 1: Reject<br/>Exact Hz & dB Witness"]
    C -- "Budget Hit" --> U["Exit 3: Unknown<br/>Fail-Closed Block"]
    C -- "Candidate JSON Proof" --> V{"Independent<br/>Rational Consumer"}
    V -- "Verified" --> S["Exit 0: Ship<br/>proof.json · Safe EQ · CMSIS .h"]
    V -- "Tampered / Invalid" --> E["Exit 2: Block"]
```

---

## Quickstart

### 1. Install (Zero runtime dependencies)

```bash
python -m pip install "git+https://github.com/dextune/dexted-dsp.git"
dexted-dsp demo hidden-peak
```

For a local checkout, run `python -m pip install .` (append `".[camilladsp]"` for CamillaDSP YAML support, or `".[audit]"` for SymPy differential oracle scripts).

### 2. Python API — Scale, Verify Mask, Audit Fixed-Point SNR &amp; Export C Header

Accepts 6-column SciPy/NumPy SOS arrays (`1..64` sections), `Biquad` objects, or `.json` / `.txt` / `.yml` files directly:

```python
from dexted_dsp import (
    BandSpec,
    analyze_fixed_point,
    check_filter,
    check_mask,
    export_cmsis_c_header,
    pair_and_scale_sos,
)

sos = [
    [1.082476, -1.960831, 0.895275, 1.0, -1.960831, 0.977751],
    [0.910382, -1.784133, 0.889146, 1.0, -1.784133, 0.799528],
]

# 1. Pair highest-Q poles with nearest zeros & align internal stage peaks to 0.0 dB
scaled = pair_and_scale_sos(sos, target_internal_db=0.0).scaled_sections

# 2. Whole-band strict H-infinity check (attaches Hz & dB DiagnosticWitness on failure)
whole = check_filter(scaled, max_gain=1.0, precision="float32", sample_rate_hz=48000.0)
assert whole.verified, whole.summary()

# 3. Piecewise passband / stopband frequency-response mask (`dexted-dsp/mask/v1`)
bands = [BandSpec.from_db(20.0, 20000.0, min_db=-6.0, max_db=0.0, label="audio-band")]
assert check_mask(scaled, bands, sample_rate_hz=48000.0).verified

# 4. Analytical Q31 Parseval L2 noise audit & SHA-256 bound CMSIS-DSP C header export
fp_audit = analyze_fixed_point(scaled, fmt="q31")
cmsis = export_cmsis_c_header(scaled, fmt="df2t_f32", symbol="main_eq", max_gain=1.0)
assert cmsis.verified and fp_audit.rounding_noise_dbfs < -150.0
```

When a filter violates a gain ceiling or band mask, `summary()` reports the exact offending frequency and dB level:

```text
CheckResult[BLOCKED (condition_failed/completed) at 5200.00 Hz: gain 0.00259108 (-51.73 dB) >= ceiling 0.00251189 (-52.00 dB), schema=dexted-dsp/mask/v1]
```

### 3. Command-Line Interface (`dexted-dsp`)

```bash
# 1. Certify passband ripple [-0.50, +0.05 dB] and stopband attenuation < -52 dB:
dexted-dsp check-mask examples/filter-mask-verification/elliptic8_48k_sos.json \
  --sample-rate 48000 --band 0:4000:-0.5:0.05:passband --band 5200:24000::-52:stopband --output mask_proof.json

# 2. Compute exact worst-case peak and patch a certified safe Preamp into AutoEq / REW / CamillaDSP:
dexted-dsp headroom preset.txt --sample-rate 48000 --target-db -0.5 --check-stages --bibo-l1 --apply-output preset_safe.txt

# 3. Audit Q15 / Q31 output quantization noise floor (dBFS), guard bits & deadband limit cycles:
dexted-dsp fixed-point-audit examples/filter-mask-verification/elliptic8_48k_sos.json --fmt q31

# 4. Quantize, balance stage gains, re-verify, and emit a ready-to-compile Arm CMSIS-DSP header:
dexted-dsp export-cmsis preset_safe.txt --sample-rate 48000 --fmt df2t_f32 --scale-gains --symbol main_eq --output main_eq.h

# 5. Detached producer -> verifier CI handoff (1..64 sections via `--engine auto`):
dexted-dsp check examples/high-order-room-eq/room_crossover_48_rew.txt --sample-rate 48000 --max-gain 1.0 --output proof48.json
dexted-dsp verify examples/high-order-room-eq/room_crossover_48_rew.txt proof48.json --sample-rate 48000 --max-gain 1.0
```

<br>

| Subcommand | Purpose | Exit `0` | Exit `1` | Exit `2` | Exit `3` |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `check` / `check-mask` | Prove whole-band ceiling (`1..64` sec) or piecewise Hz mask | Verified PASS | Math violation | Invalid / tamper | Unknown (budget) |
| `verify` | Independently recheck `v1`, `partitioned`, `mask`, or `inspection` proof JSON | Proof valid | Proof rejected | Malformed JSON | — |
| `headroom` | Certified `[lower, upper]` peak dB, stage peaks, BIBO $\ell_1$ &amp; `Preamp` patch | Bounded | Patch failed | Invalid input | Budget limited |
| `optimize-stages` | Reordering, pole-zero pairing (`--pair-poles-zeros`) &amp; $L_\infty$ scaling (`--scale-gains`) | Bounded | — | Invalid input | Budget limited |
| `fixed-point-audit` | Exact Parseval $L_2$ Q15/Q31 noise (dBFS), guard bits &amp; limit-cycle bound | Completed | — | Invalid input | — |
| `export-cmsis` | Quantize (`q15`, `q31`, `f32`, `df2t_f32`, `df2t_f64`), re-prove &amp; emit `.h` | Verified `.h` | Post-quant fail | Invalid / tamper | Unknown (blocked) |

### 4. Zero-Dependency C++20 Library &amp; GitHub Action

Build natively on Linux (`GCC`/`Clang`), macOS (`AppleClang`), or Windows (`MSVC`) with **no Boost or external libraries**:

```bash
cmake -S src/cpp -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure
```

```cpp
#include <dexted_dsp/c_api.h>
#include <dexted_dsp/partitioned.hpp>
#include <dexted_dsp/peak.hpp>

int main() {
    // Each row: [b0, b1, b2, a1, a2] with a0 = 1 implicit (supports 1..64 sections)
    const double cascade[10] = {
        0.625, 0.0, 0.0, -0.5, 0.0,   // Stage 1 peaks at 1.25 at DC
        0.375, 0.0, 0.0,  0.25, 0.0   // Stage 2 compensates -> overall peak < 1.0
    };
    if (dexted_dsp::certify_partitioned_cascade_f64(cascade, 2, 1.0) != 1) return 1;

    dexted_dsp_peak_bounds bounds{};
    if (dexted_dsp::bound_cascade_peak_f64(cascade, 2, 16, 48, 20000, &bounds) != 1) return 1;
    return (bounds.upper_bound < 1.0) ? 0 : 1;
}
```

Gate filter pull requests in downstream repositories with the composite GitHub Action:

```yaml
- uses: dextune/dexted-dsp@main
  with:
    filter-file: dsp/room_eq.txt
    mode: check          # check | headroom | optimize-stages | export-cmsis
    sample-rate: '48000'
    max-gain: '1.0'
```

---

## Supported DSP Ecosystems

| Ecosystem / Target | Supported Formats &amp; Capabilities | Runnable Guides |
| :--- | :--- | :--- |
| **SciPy &amp; NumPy** | `1..64` section SOS arrays, `BandSpec` pass/stop masks, pole-zero pairing &amp; $L_\infty$ scaling, detached proofs | [Filter mask verification](examples/filter-mask-verification/filter-mask-verification.md) · [48-section room EQ](examples/high-order-room-eq/high-order-room-eq.md) · [Portable SOS proof](examples/portable-sos-proof/portable-sos-proof.md) |
| **AutoEq &amp; REW** | `Preamp` + `PK`/`PEQ`, `LS`, `HS`, `LP`, `HP`, `NO`, `AP`, `BP`, `None` slots; certified `Preamp` patching | [Quantization &amp; ordering failures](examples/dsp-quantization-failures/dsp-quantization-failures.md) · [Proof-gated rollout](examples/proof-gated-eq-rollout/proof-gated-eq-rollout.md) |
| **CamillaDSP** | Static `.yml` pipelines, per-channel checks (`--channel`), `Gain` &amp; `Free`/RBJ biquads, YAML `Preamp` patch | [Verified headphone EQ](examples/verified-headphone-eq/verified-headphone-eq.md) · [Stereo handoff](examples/verified-deployment-handoff/verified-deployment-handoff.md) · [CamillaDSP headroom](examples/camilladsp-headroom/camilladsp-headroom.md) |
| **Arm CMSIS-DSP** | DF1 (`q15`, `q31`, `f32`) &amp; DF2T (`df2t_f32`, `df2t_f64`) C headers, `postShift` &amp; $L_2$ SNR audit, SHA-256 bind | [DSP &amp; CI integration](docs/guides/DSP_INTEGRATION.md) · [miniDSP audit](examples/minidsp-precision-audit/minidsp-precision-audit.md) · [WebRTC bundle](examples/webrtc-proof-bundle/webrtc-proof-bundle.md) |
| **WebAssembly** | Offline-capable Pyodide verifier pinned by WebCrypto SHA-256 (`stage_web_demo.py`) | [Web demo source](docs/web-demo/index.html) |

---

## Validation &amp; Scope

| Validation / Benchmark Cohort | Sampled Grids (`512` / `16,384` pts) | Dexted DSP (`0.3.0`) |
| :--- | :--- | :--- |
| **520-filter multi-domain SymPy Sturm audit** | Misses off-grid &amp; transition leaks | **`520 / 520` exact (`0` false approvals)** across masks, LR4/8, 96 kHz EQ &amp; 64-sec |
| **64-case W3C EQ holdout vs SymPy oracle** | Grid-dependent | **`64 / 64` exact** (`25` pass, `39` reject, `0` unknown) |
| **Compiled C-kernel replay (`Q15`, `Q31`, `F32`, `DF2T`)** | Unchecked | **4,096 samples, `0` saturations**, `Q15`/`Q31` noise within `< 1.5 dB` of analytical $L_2$ |
| **60 AutoEq headphone presets + 6 narrow peaks** | **2 false passes** on off-grid peaks | **`66 / 66` exact** + re-verifiable proof (`65.5 ms` fresh CLI p95, `13.4 MiB` RSS) |

> [!NOTE]
> **Scope boundary:** Certificates prove strict discrete-time pole stability and continuous-frequency magnitude bounds for the **exact represented coefficients**; `bibo_l1_bound` bounds worst-case zero-state time-domain peak gain in exact linear arithmetic, and `analyze_fixed_point` models Direct Form I white-quantizer Parseval $L_2$ noise and granular deadband bounds. Hardware-specific saturation, SIMD/MVE rounding modes, and nonlinear limit cycles on physical targets require target-kernel replay ([validation archive](validation/README.md)).

<br>

<div align="center">
  <a href="docs/README.md">Documentation Hub</a> &nbsp;·&nbsp;
  <a href="docs/project/OVERVIEW.md">Architecture Overview</a> &nbsp;·&nbsp;
  <a href="docs/guides/USER_GUIDE.md">User Guide</a> &nbsp;·&nbsp;
  <a href="docs/reference/API.md">API Reference</a> &nbsp;·&nbsp;
  <a href="docs/research/MATHEMATICS.md">Mathematics</a> &nbsp;·&nbsp;
  <a href="docs/guides/TESTING.md">Testing Guide</a> &nbsp;·&nbsp;
  <a href="docs/project/RELEASING.md">Release Guide</a> &nbsp;·&nbsp;
  <a href="docs/project/CHANGELOG.md">Changelog</a>
</div>
