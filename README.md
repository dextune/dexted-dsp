<div align="center">
  <img src="docs/project/assets/dexted-dsp-wordmark.svg" alt="Dexted DSP" width="640">

  <p>
    <strong>Exact continuous-frequency IIR/SOS &amp; piecewise mask verifier, stage-gain scaler, fixed-point noise auditor, and firmware exporter.</strong><br>
    Zero-dependency Python 3.10+ &amp; standard C++20 · Proof-carrying JSON certificates · SHA-256 bound Arm CMSIS-DSP headers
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
    <a href="#why-dexted-dsp">Why Dexted DSP</a> ·
    <a href="#architecture--visual-proofs">Visual Proofs</a> ·
    <a href="#quickstart">Quickstart (Python · CLI · C++20)</a> ·
    <a href="#supported-dsp-ecosystems">Ecosystems</a> ·
    <a href="#validation--scope">Validation</a> ·
    <a href="examples/README.md">Examples</a> ·
    <a href="docs/README.md">Docs</a>
  </p>
</div>

---

## Why Dexted DSP?

Production audio pipelines and embedded DSP builds routinely validate exported biquad cascades by sampling `scipy.signal.freqz_sos` on a 512- or 1,024-point grid in `float64` **before** target quantization. Four failure modes slip past sampled-grid checks in real deployments:

| Failure mode in production DSP | Why sampled FFT grids miss it | How Dexted DSP eliminates it |
| --- | --- | --- |
| **1. Sub-grid high-Q resonances** | Narrow peaking, notch, or room-mode filters exceed `0 dBFS` strictly between adjacent FFT bins. | Exact integer Bernstein &amp; Sturm positivity over the continuous band `[0, π]` (`1..64` sections), reporting exact **Hz &amp; dB witnesses** on failure. |
| **2. Passband droop &amp; stopband edge leaks** | Single ceiling checks cannot enforce passband ripple `[min_dB, max_dB]` or stopband attenuation `&lt; stop_dB`. | Certified 19-digit outward rational Taylor cosine enclosures + upper/lower quadratic Bernstein covers (`BandSpec`, `dexted-dsp/mask/v1`). |
| **3. Pole crowding after `Q15` / `float32` quantization** | Sub-bass filters at 48–192 kHz place poles near `z = 1`; rounding collapses Schur stability or inflates gain. | Certifies the **exact quantized coefficients** that will actually run (`float64`, `float32`, `Q31`, `Q15`), blocking unstable or clipping headers before C emission. |
| **4. Internal stage clipping &amp; fixed-point roundoff** | Overall gain stays below `0 dB` while Stage 1 clips at `+18.5 dB` internally or `Q15` feedback amplifies noise. | Jackson/Oppenheim **pole-zero pairing**, inter-stage **$L_\infty$ dynamic-range scaling** (`0 dBFS` per node), and exact rational **Åström/Jury Parseval $L_2$ noise &amp; limit-cycle audits**. |

<p align="center">
  <img src="docs/project/assets/hidden-peak-vs-grid.svg" alt="Sampled frequency grid versus exact whole-band IIR verification" width="860">
</p>

Every positive approval (`verified == True`, CLI exit `0`) must pass **two separated implementations**: an exact producer and an independent rational serialized-proof consumer (`verify_*`). Resource exhaustion never silently approves a filter—it returns `unknown` (exit `3`, fail-closed).

---

## Architecture &amp; Visual Proofs

<p align="center">
  <img src="docs/project/assets/mask-and-fixed-point-audit.svg" alt="Piecewise passband/stopband mask verification and exact Parseval L2 fixed-point noise audit" width="860">
</p>

<p align="center">
  <img src="docs/project/assets/dexted-workflow-and-stage-gain.svg" alt="Dexted DSP pipeline, stage reordering, and CMSIS-DSP quantization gate" width="860">
</p>

```mermaid
flowchart LR
    A["Filter & Spec Inputs<br/>SciPy SOS · AutoEq · REW · CamillaDSP · BandSpec"] --> B["Optimize & Quantize<br/>Pole-Zero Pair · L∞ Scale · F64/F32/Q31/Q15"]
    B --> C{"Exact Producer<br/>Jury + Bernstein / Sturm"}
    C -- "Unstable or Violates Mask/Gain" --> R["Exit 1: Reject<br/>Exact Hz & dB Witness"]
    C -- "Depth / Node Budget Hit" --> U["Exit 3: Unknown<br/>Fail-Closed Block"]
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

From a local clone, run `python -m pip install .` (add `".[camilladsp]"` for CamillaDSP YAML pipelines, or `".[audit]"` for SymPy differential oracle scripts).

### 2. Python API — Scale, Verify Mask, Audit Fixed-Point SNR &amp; Export Firmware

```python
from dexted_dsp import (
    BandSpec,
    analyze_fixed_point,
    check_filter,
    check_mask,
    export_cmsis_c_header,
    pair_and_scale_sos,
)

# Accepts 6-col SciPy/NumPy SOS arrays (1..64 sections), Biquads, or .json/.txt/.yml files directly
sos = [
    [1.082476, -1.960831, 0.895275, 1.0, -1.960831, 0.977751],
    [0.910382, -1.784133, 0.889146, 1.0, -1.784133, 0.799528],
]

# 1. Pair highest-Q poles with nearest zeros & align internal stage peaks to 0.0 dB (L-infinity scaling)
scaled = pair_and_scale_sos(sos, target_internal_db=0.0).scaled_sections

# 2. Whole-band strict H-infinity check (returns exact Hz & dB DiagnosticWitness if violated)
whole = check_filter(scaled, max_gain=1.0, precision="float32", sample_rate_hz=48000.0)
assert whole.verified, whole.summary()

# 3. Piecewise frequency-response mask (`dexted-dsp/mask/v1`)
bands = [BandSpec.from_db(20.0, 20000.0, min_db=-6.0, max_db=0.0, label="audio-band")]
assert check_mask(scaled, bands, sample_rate_hz=48000.0).verified

# 4. Analytical Q31 Parseval L2 roundoff-noise audit & SHA-256 bound CMSIS-DSP C header export
fp_audit = analyze_fixed_point(scaled, fmt="q31")
cmsis = export_cmsis_c_header(scaled, fmt="df2t_f32", symbol="main_eq", max_gain=1.0)
assert cmsis.verified and fp_audit.rounding_noise_dbfs < -150.0
```

When a filter violates its ceiling or mask, `decision.summary()` pinpoints the exact offending frequency and magnitude instead of opaque internal coordinates:

```text
CheckResult[BLOCKED (condition_failed/completed) at 5200.00 Hz: gain 0.00259108 (-51.73 dB) >= ceiling 0.00251189 (-52.00 dB), schema=dexted-dsp/mask/v1]
```

### 3. Command-Line Interface (`dexted-dsp`)

```bash
# 1. Certify passband ripple [-0.50, +0.05 dB] and stopband attenuation < -52 dB (`mask/v1`):
dexted-dsp check-mask examples/filter-mask-verification/elliptic8_48k_sos.json \
  --sample-rate 48000 --band 0:4000:-0.5:0.05:passband --band 5200:24000::-52:stopband --output mask_proof.json

# 2. Compute exact worst-case peak and patch a certified safe Preamp into AutoEq / REW / CamillaDSP:
dexted-dsp headroom preset.txt --sample-rate 48000 --target-db -0.5 --check-stages --bibo-l1 --apply-output preset_safe.txt

# 3. Audit Q15 / Q31 output quantization noise floor (dBFS), accumulator guard bits & limit cycles:
dexted-dsp fixed-point-audit examples/filter-mask-verification/elliptic8_48k_sos.json --fmt q31

# 4. Quantize, balance stage gains, re-verify, and emit a ready-to-compile Arm CMSIS-DSP header:
dexted-dsp export-cmsis preset_safe.txt --sample-rate 48000 --fmt df2t_f32 --scale-gains --symbol main_eq --output main_eq.h

# 5. Detached producer -> verifier CI handoff (1..64 sections via `--engine auto`):
dexted-dsp check examples/high-order-room-eq/room_crossover_48_rew.txt --sample-rate 48000 --max-gain 1.0 --output proof48.json
dexted-dsp verify examples/high-order-room-eq/room_crossover_48_rew.txt proof48.json --sample-rate 48000 --max-gain 1.0
```

| CLI Subcommand | Purpose | Exit `0` | Exit `1` | Exit `2` | Exit `3` |
| --- | --- | :---: | :---: | :---: | :---: |
| `check` / `check-mask` | Prove whole-band ceiling (`1..64` sec) or piecewise Hz mask | Verified PASS | Math violation | Invalid / tamper | Unknown (budget) |
| `verify` | Independently recheck `biquad`, `cascade`, `partitioned`, `mask`, or `inspection` JSON | Proof valid | Proof rejected | Malformed JSON | — |
| `headroom` | Certified `[lower, upper]` peak dB, stage peaks, BIBO $\ell_1$ &amp; safe `Preamp` patch | Bounded | Patch failed | Invalid input | Budget limited |
| `optimize-stages` | Section reordering, pole-zero pairing (`--pair-poles-zeros`) &amp; $L_\infty$ scaling (`--scale-gains`) | Bounded | — | Invalid input | Budget limited |
| `fixed-point-audit` | Exact Parseval $L_2$ Q15/Q31 noise (dBFS), guard bits &amp; deadband limit-cycle bound | Completed | — | Invalid input | — |
| `export-cmsis` | Quantize (`q15`, `q31`, `f32`, `df2t_f32`, `df2t_f64`), re-prove &amp; emit C header | Verified `.h` | Post-quant fail | Invalid / tamper | Unknown (blocked) |

### 4. Zero-Dependency C++20 Library, C ABI &amp; GitHub Action

Build natively on Linux (`GCC`/`Clang`), macOS (`AppleClang`), or Windows (`MSVC`) with **zero external packages** (no Boost):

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

Or gate filter pull requests in downstream repositories with the composite GitHub Action:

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

| Ecosystem / Target | Supported formats &amp; capabilities | Runnable workflow guide |
| --- | --- | --- |
| **SciPy &amp; NumPy** | `1..64` section SOS arrays (`--engine auto`), piecewise passband/stopband masks (`BandSpec`), pole-zero pairing &amp; $L_\infty$ stage scaling, detached JSON proofs. | [Filter mask verification](examples/filter-mask-verification/filter-mask-verification.md) · [48-section room EQ](examples/high-order-room-eq/high-order-room-eq.md) · [Portable SOS proof](examples/portable-sos-proof/portable-sos-proof.md) |
| **AutoEq &amp; Room EQ Wizard (REW)** | `Preamp` + `PK`/`PEQ`, `LS`/`LSC`, `HS`/`HSC`, `LP`/`LPQ`, `HP`/`HPQ`, `NO`/`NOTCH`, `AP`, `BP`, unused `None` slots; certified `Preamp` patching. | [Quantization &amp; ordering failures](examples/dsp-quantization-failures/dsp-quantization-failures.md) · [Proof-gated rollout](examples/proof-gated-eq-rollout/proof-gated-eq-rollout.md) |
| **CamillaDSP** | Static `.yml` pipelines, per-channel verification (`--channel`), `Gain` &amp; `Free`/RBJ biquads, verified YAML `Preamp` insertion. | [Verified headphone EQ](examples/verified-headphone-eq/verified-headphone-eq.md) · [Stereo deployment handoff](examples/verified-deployment-handoff/verified-deployment-handoff.md) · [CamillaDSP headroom](examples/camilladsp-headroom/camilladsp-headroom.md) |
| **Arm CMSIS-DSP (DF1 &amp; DF2T)** | Direct Form I (`q15`, `q31`, `f32`, `4*N` state) &amp; Direct Form II Transposed (`df2t_f32`, `df2t_f64`, `2*N` state) C headers, `postShift` &amp; Parseval $L_2$ SNR audit, SHA-256 binding. | [DSP &amp; CI integration](docs/guides/DSP_INTEGRATION.md) · [miniDSP precision audit](examples/minidsp-precision-audit/minidsp-precision-audit.md) · [WebRTC proof bundle](examples/webrtc-proof-bundle/webrtc-proof-bundle.md) |
| **Browser (WebAssembly)** | Offline-capable Pyodide verifier pinned by WebCrypto SHA-256 (`python dev/tools/build/stage_web_demo.py --out _build/web-demo`). | [Web demo source](docs/web-demo/index.html) |

---

## Validation &amp; Scope

| Validation / Benchmark Cohort | Sampled Grids (`512` / `16,384` pts) | Dexted DSP (`0.3.0`) |
| --- | --- | --- |
| **520-filter multi-domain audit vs SymPy Sturm oracle** | Misses off-grid &amp; transition leaks | **`520 / 520` exact (`0` false approvals)** across masks, LR4/8, 96 kHz EQ &amp; 64-sec cascades |
| **64-case W3C EQ holdout vs SymPy rational oracle** | Grid-dependent | **`64 / 64` exact** (`25` pass, `39` reject, `0` unknown) |
| **Compiled C-kernel replay (`Q15`, `Q31`, `F32`, `DF2T`)** | Unchecked | **4,096 samples, `0` saturations**, measured `Q15`/`Q31` noise within `&lt; 1.5 dB` of analytical $L_2$ |
| **60 public AutoEq headphone inputs + 6 narrow resonances** | **2 false passes** on off-grid peaks | **`66 / 66` exact** + detached re-verifiable proof (`65.5 ms` fresh CLI p95, `13.4 MiB` RSS) |

> **Honest engineering scope:** Certificates prove strict discrete-time pole stability and continuous-frequency magnitude bounds for the **exact represented coefficients**; `bibo_l1_bound` bounds worst-case zero-state time-domain peak gain in exact linear arithmetic, and `analyze_fixed_point` models Direct Form I white-quantizer Parseval $L_2$ noise and granular deadband bounds. Hardware-specific saturation, SIMD/MVE rounding modes, and nonlinear limit cycles on physical targets require target-kernel replay ([validation archive](validation/README.md)).

[Documentation Hub](docs/README.md) · [Architecture Overview](docs/project/OVERVIEW.md) · [User Guide](docs/guides/USER_GUIDE.md) · [API Reference](docs/reference/API.md) · [Mathematics](docs/research/MATHEMATICS.md) · [Testing Guide](docs/guides/TESTING.md) · [Release Guide](docs/project/RELEASING.md) · [Changelog](docs/project/CHANGELOG.md)
