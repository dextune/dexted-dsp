<div align="center">
  <img src="docs/project/assets/dexted-dsp-wordmark.svg" alt="Dexted DSP" width="640">

  <p>
    <strong>Exact whole-band IIR/SOS filter verification, stage-headroom optimization, and firmware export.</strong><br>
    Zero-dependency Python 3.10+ &amp; standard C++20 · Proof-carrying JSON certificates · SHA-256 bound CMSIS-DSP headers
  </p>

  <p>
    <a href="https://github.com/dextune/dexted-dsp/actions/workflows/ci.yml"><img src="https://github.com/dextune/dexted-dsp/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
    <a href="src/python/pyproject.toml"><img src="https://img.shields.io/badge/version-0.2.0-1d4ed8.svg" alt="Version 0.2.0"></a>
    <a href="src/python/pyproject.toml"><img src="https://img.shields.io/badge/python-3.10%2B%20(0%20deps)-0f766e.svg" alt="Python 3.10+"></a>
    <a href="src/cpp/CMakeLists.txt"><img src="https://img.shields.io/badge/C%2B%2B-20%20(0%20deps)-0f766e.svg" alt="C++20"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-475569.svg" alt="MIT License"></a>
  </p>

  <p>
    <a href="#quickstart">Quickstart</a> ·
    <a href="#how-it-works">Architecture &amp; Flow</a> ·
    <a href="#supported-dsp-ecosystems">Ecosystems</a> ·
    <a href="examples/README.md">Examples</a> ·
    <a href="docs/README.md">Docs</a> ·
    <a href="docs/research/MATHEMATICS.md">Mathematics</a>
  </p>
</div>

---

## Why Dexted DSP?

Standard DSP pipelines check IIR filters by sampling `scipy.signal.freqz_sos` on a 512- or 1,024-point grid in `float64` **before** target quantization. In production audio and embedded firmware, three failure modes routinely slip past sampled grids:

1. **Sub-grid high-Q resonances:** Narrow peaking or notch filters exceed your gain ceiling strictly between adjacent FFT bins.
2. **Low-frequency pole crowding (`Q15` / `float32`):** At 48–192 kHz, sub-bass poles sit near `z = 1`; rounding coefficients can collapse strict Schur stability or push peak gain over budget.
3. **Hidden internal stage clipping:** End-to-end gain stays below `0 dB`, yet Stage 1 peaks at `+18.5 dB` internally and saturates fixed-point state registers before a later cut restores the output level.

<p align="center">
  <img src="docs/project/assets/hidden-peak-vs-grid.svg" alt="Sampled frequency grid versus exact whole-band IIR verification" width="840">
</p>

Dexted DSP replaces grid guesswork with **exact integer and rational polynomial decisions** over the entire continuous frequency band `[0, π]`, paired with an **independently implemented second verifier** so every approval is backed by a portable, auditable proof.

---

## How It Works

<p align="center">
  <img src="docs/project/assets/dexted-workflow-and-stage-gain.svg" alt="Dexted DSP pipeline, stage reordering, and CMSIS-DSP quantization gate" width="840">
</p>

```mermaid
flowchart LR
    A["Design Export<br/>SciPy SOS / AutoEq / REW / CamillaDSP"] --> B["Quantize & Reorder<br/>float64 · float32 · Q31 · Q15"]
    B --> C{"Exact Producer<br/>Jury + Bernstein / Sturm"}
    C -- "Unstable or Gain >= Ceiling" --> R["Exit 1: Reject<br/>(or auto-patch Preamp)"]
    C -- "Budget Exceeded" --> U["Exit 3: Unknown<br/>(Fail-Closed)"]
    C -- "Candidate Proof" --> V{"Independent<br/>Rational Verifier"}
    V -- "Verified" --> S["Exit 0: Ship<br/>proof.json / CMSIS .h"]
    V -- "Mismatch" --> E["Exit 2: Block"]
```

---

## Quickstart

### 1. Install (Zero runtime dependencies)

```bash
python -m pip install "dexted-dsp @ https://github.com/dextune/dexted-dsp/archive/refs/heads/main.tar.gz#subdirectory=src/python"
python -m dexted_dsp demo hidden-peak
```

*(Add `[camilladsp]` for CamillaDSP YAML pipeline support.)*

### 2. Python API (5 lines with SciPy / NumPy SOS or preset files)

```python
from dexted_dsp import check_filter, compute_headroom, export_cmsis_c_header, optimize_stage_order

# Accepts 6-col SciPy/NumPy SOS arrays (1..64 sections), Biquads, or .json/.txt/.yml paths directly
sos = [
    [1.082476, -1.960831, 0.895275, 1.0, -1.960831, 0.977751],
    [0.910382, -1.784133, 0.889146, 1.0, -1.784133, 0.799528],
]

reordered = optimize_stage_order(sos).optimized_sections
decision = check_filter(reordered, max_gain=1.0, precision="float32")
assert decision.verified, decision.summary()

headroom = compute_headroom(reordered, target_db=0.0, check_stages=True, include_bibo_l1=True)
cmsis = export_cmsis_c_header(reordered, fmt="df2t_f32", symbol="main_eq", max_gain=1.0)
assert cmsis.verified  # Ready-to-compile C99/C++20 header in cmsis.header_text
```

### 3. CLI & Detached Proof Handoff

```bash
# Compute exact worst-case peak and patch a certified safe Preamp into AutoEq / REW / CamillaDSP:
dexted-dsp headroom preset.txt --sample-rate 48000 --target-db -0.5 --apply-output preset_safe.txt

# Quantize, reorder stages, re-verify, and emit an Arm CMSIS-DSP DF2T header:
dexted-dsp export-cmsis preset_safe.txt --sample-rate 48000 --fmt df2t_f32 --symbol main_eq --output main_eq.h

# Freeze a portable request, produce a proof (1..64 sections), and verify in a separate process:
dexted-dsp prepare preset_safe.txt --sample-rate 48000 --precision float32 --max-gain 1.0 --output request.json
dexted-dsp check request.json --output proof.json
dexted-dsp verify request.json proof.json
```

| Exit code | Meaning | Deployment action |
| :---: | --- | --- |
| **`0`** | Strictly Schur-stable, whole-band `< max_gain`, and independently proof-verified | **Approve** |
| **`1`** | Definite mathematical violation (unstable pole or gain `>= max_gain`) | **Reject / attenuate** |
| **`2`** | Malformed input, unsupported active command, or tampered proof/digest | **Block** |
| **`3`** | Inconclusive (node, depth, or worker budget exhausted) | **Block (fail-closed)** |

### 4. Zero-Dependency C++20 Library & GitHub Action

Build and test natively on Linux (GCC/Clang), macOS (AppleClang), or Windows (MSVC) with **no Boost or external packages**:

```bash
cmake -S src/cpp -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure
```

Or gate filter commits in downstream repositories using the built-in GitHub Composite Action:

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

| Ecosystem / Target | Supported formats & features | Runnable guide |
| --- | --- | --- |
| **SciPy & NumPy** | 1–64 section SOS arrays (`--engine auto`: `cascade/v1` for 1–32, `cascade-partitioned/v1` for 33–64); `float32`/`float64` rounding; detached JSON proofs. | [Portable SOS proof](examples/portable-sos-proof/portable-sos-proof.md) · [48-section room EQ](examples/high-order-room-eq/high-order-room-eq.md) |
| **AutoEq & Room EQ Wizard (REW)** | `Preamp` + `PK`/`PEQ`, `LS`/`LSC`, `HS`/`HSC`, `LP`/`LPQ`, `HP`/`HPQ`, `NO`/`NOTCH`, `AP`, `BP`; automatic certified `Preamp` patching. | [Quantization & ordering failures](examples/dsp-quantization-failures/dsp-quantization-failures.md) · [Proof-gated rollout](examples/proof-gated-eq-rollout/proof-gated-eq-rollout.md) |
| **CamillaDSP** | Static `.yml` pipelines, per-channel verification (`--channel`), `Gain` & `Free`/RBJ biquads, verified YAML `Preamp` insertion. | [Verified headphone EQ](examples/verified-headphone-eq/verified-headphone-eq.md) · [Stereo handoff](examples/verified-deployment-handoff/verified-deployment-handoff.md) |
| **Arm CMSIS-DSP (DF1 & DF2T)** | Direct Form I (`q15`, `q31`, `f32`, `4*N` state) and Direct Form II Transposed (`df2t_f32`, `df2t_f64`, `2*N` state) C headers with automatic `postShift`, stage reordering, and SHA-256 binding; `from_cmsis_q` / `from_cmsis_float` decoders. | [DSP & CI integration](docs/guides/DSP_INTEGRATION.md) |
| **Browser (WebAssembly)** | Client-side Pyodide verifier pinned by WebCrypto SHA-256 (`python dev/tools/build/stage_web_demo.py --out _build/web-demo`). | [Web demo source](docs/web-demo/index.html) |

---

## Verified Accuracy & Scope

| Benchmark / Validation Cohort | Sampled SciPy Grids (`512` / `16,384` pts) | Dexted DSP (`check` + `verify`) |
| --- | --- | --- |
| **60 public AutoEq headphone inputs** (15 presets) | 60 / 60 matched | **60 / 60 matched** + re-verifiable proof |
| **6 designed narrow-resonance cases** | **2 false passes** (missed off-grid peaks) | **6 / 6 exact** (0 false passes) |
| **64-case W3C EQ holdout vs SymPy rational oracle** | Grid-dependent | **64 / 64 exact** (25 pass, 39 reject, 0 unknown) |
| **Fresh CLI p95 latency** (Linux x86-64, 30 pairs) | — | **`65.5 ms`** (`13.4 MiB` peak child RSS) |

> **Scope boundary:** Frequency-domain certificates prove strict stability and continuous-band gain bounds for the **exact represented coefficients**; `bibo_l1_bound` bounds worst-case zero-state time-domain peak gain in exact linear arithmetic. Finite-precision state rounding, fixed-point accumulator overflow, saturation, and limit cycles on physical DSP targets require target-kernel validation ([evidence archive](validation/README.md)).

[Documentation Hub](docs/README.md) · [Architecture Overview](docs/project/OVERVIEW.md) · [User & API Guide](docs/guides/USER_GUIDE.md) · [Testing Guide](docs/guides/TESTING.md) · [Release Guide](docs/project/RELEASING.md) · [Changelog](docs/project/CHANGELOG.md)
