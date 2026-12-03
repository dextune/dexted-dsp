<p align="center">
  <img src="docs/project/assets/dexted-dsp-wordmark.svg" alt="Dexted DSP — Exact Filter Verification" width="720">
</p>

<h1 align="center">Dexted DSP</h1>

<p align="center">
  <strong>Exact whole-band $H_\infty$ verification, safe headroom calculation, and proof-carrying CI gates for IIR/SOS filters.</strong><br>
  Version 0.03 · Exact integer arithmetic · Python 3.10+ &amp; C++20
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <a href="src/python/pyproject.toml"><img src="https://img.shields.io/badge/python-3.10%2B-blue.svg" alt="Python 3.10+"></a>
  <img src="https://img.shields.io/badge/dependencies-zero-brightgreen.svg" alt="Zero Dependencies">
  <img src="https://img.shields.io/badge/C%2B%2B-20-00599C.svg" alt="C++20">
</p>

---

## Latest verified checkpoint

[0.03 EQ deployment-gate benchmark](validation/runs/deployment/20261203-020022-eq-gate-replacement/README.md) compares Dexted DSP, SciPy and python-control/Slycot on public EQ presets and designed boundary cases, then replays approved configurations in CamillaDSP and CMSIS-DSP. All methods agreed on 36 public cases. Dexted DSP matched the exact reference on all 42 cases, including two designed off-grid violations missed by the sampled gates. See the [rollout guide](examples/20261203-proof-gated-eq-rollout/proof-gated-eq-rollout.md) for integration and the [evidence index](validation/README.md) for earlier runs.

## The Problem: Frequency Grids Lie

When shipping IIR / biquad cascades (SOS), most teams verify gain limits by sampling `scipy.signal.sosfreqz` on a 512- or 1,024-point grid. **That check only proves the filter behaves at the points you sampled—not between them.**

A narrow high-$Q$ resonance or a `float64 → float32 / Q15` quantization shift can slip right between grid bins, causing silent **digital clipping**, **fixed-point intermediate overflow**, or **runaway feedback** in production firmware.

```bash
dexted-dsp demo hidden-peak
```

| Verification Method | Reported Max Gain ($\gamma = 1.0$) | Verdict |
| :--- | :---: | :---: |
| 1,024-point frequency grid (`0..π`) | `0.03974` | **FALSE PASS** |
| **Dexted DSP (Exact Integer Bernstein)** | **`[2.000000, 2.0000001]`** | **VIOLATION CAUGHT** |

Dexted DSP mathematically proves $|H(e^{j\omega})| \le \gamma$ across the **entire continuous frequency band** $\omega \in [0, \pi]$ using exact integer Bernstein subdivision—running **5–7× faster than exact FLINT Sturm checks** on multi-section EQ chains and emitting independently re-verifiable JSON proof certificates with **zero runtime dependencies**.

---

## Where Dexted DSP Fits Best

If your pipeline exports, quantizes, or ships IIR/SOS filter coefficients, Dexted DSP acts as an automated mathematical safety net:

| Domain | The Real-World Failure Mode | How Dexted DSP Solves It |
| :--- | :--- | :--- |
| **Embedded & Fixed-Point DSP**<br>*(ARM Cortex-M, CMSIS-DSP, Hearing Aids, Automotive)* | Filters designed in `float64` silently overflow or clip when exported to `float32` or `Q15`/`Q31` fixed-point—especially inside intermediate biquad stages. | Audits exact `float32` and **CMSIS-DSP `Q15`/`Q31`** coefficients, checks **every intermediate stage** (`--check-stages`), and bounds time-domain transients (`--bibo-l1`). |
| **Audio EQ & Room Correction**<br>*(AutoEq, Equalizer APO, CamillaDSP, miniDSP)* | User or automated EQ presets clip on specific frequencies because grid-based preamp calculators underestimate narrow peaks. | Directly reads **AutoEq `.txt`** and **CamillaDSP `.yml`** to compute the exact worst-case peak and minimum safe preamp attenuation in dB. |
| **CI/CD Firmware & Preset Gates**<br>*(GitHub Actions, Release Pipelines)* | A subtle filter-tuning PR passes unit tests but ships an unstable or over-gain cascade to devices. | Drops into CI as a **3-line GitHub Action** that fails the build unless an exact whole-band gain bound is mathematically proven. |
| **Regulated & Audited Systems**<br>*(WebRTC, Medical Audio, Aerospace/Control)* | "Our test script passed" is not auditable evidence for an external reviewer or compliance gate. | Emits **proof-carrying artifacts** binding exact coefficient bytes (SHA-256) to a portable JSON proof (`artifact-check` / `artifact-verify`). |

---

## Real-World Audit: What Breaks on Realistic EQ Chains?

Even on ordinary 4–6 band EQ designs (no adversarial tricks), grid checks and fixed-point exports silently fail. Measured directly with `python dev/tools/validation/audit_practical_eq.py` ([full audit report](docs/benchmarks/PRACTICAL_EQ_AUDIT.md)):

| Realistic Filter Chain | 1,024-pt Grid Error | CMSIS `Q15` Export | Internal Stage Overflow → After `optimize-stages` | BIBO $\ell_1$ Transient |
| :--- | :---: | :---: | :---: | :---: |
| **Studio Room-Mode EQ (48 kHz)** | **`-0.44 dB` missed** | **UNSTABLE (pole ≥ 1)** | `0.00 dB` (already optimal) | `+4.18 dB` |
| **Smart Speaker Bass + Subsonic (48 kHz)** | **`-0.52 dB` missed** | **UNSTABLE (pole ≥ 1)** | **`+12.63 dB` → `+6.96 dB` (`-5.68 dB` saved)** | `+11.40 dB` |
| **Boost-First Mastering Cascade (48 kHz)** | `-0.002 dB` | **`+2.29 dB` gain blowup** | **`+13.77 dB` → `+0.01 dB` (`-13.77 dB` saved)** | `+3.05 dB` |
| **Harman Over-Ear EQ (6-band, 48 kHz)** | `-0.002 dB` | **Crosses `0 dB` (`+0.01 dB`)** | `-0.20 dB` (already optimal) | `+3.52 dB` |

---

## Quick Start

### Installation

```bash
pip install ./src/python
pip install './src/python[camilladsp]'  # optional YAML support
```

The Python verification core uses only the standard library. CamillaDSP YAML support uses the optional PyYAML extra.

### 1. Compute Certified Preamp Headroom & Auto-Patch EQ Files

```bash
# AutoEq / Equalizer APO preset — verified attenuation, cumulative stage gain and BIBO L1 bound
dexted-dsp headroom my_preset.txt --sample-rate 48000 --check-stages --bibo-l1

# Automatically patch the certified safe Preamp into AutoEq (.txt) or CamillaDSP (.yml)
dexted-dsp headroom my_preset.txt --apply-output my_preset_safe.txt
dexted-dsp headroom camilladsp_eq.yml --apply-output camilladsp_eq_safe.yml
```

### 2. Check Inter-Stage Gain and Export CMSIS-DSP Headers

```bash
# Reorder SOS sections to minimize intermediate stage peaks (exact transfer function preserved)
dexted-dsp optimize-stages my_cascade.json --output optimized.json

# Optimize stages, quantize to CMSIS-DSP Q31 (auto postShift), re-verify, and emit a C header
dexted-dsp export-cmsis my_preset.txt --fmt q31 --symbol my_eq --safe-preamp --output my_eq.h
```

### 3. Strict CI Pass/Fail Gate with Portable Proof

```bash
# Produce an independently verifiable mathematical proof certificate
dexted-dsp check dev/examples/compensating_cascade.json --output proof.json

# Re-verify the certificate independently against the original coefficients
dexted-dsp verify dev/examples/compensating_cascade.json proof.json
```

### 4. Reproduce the Hidden-Peak Failure in 1 Second

```bash
dexted-dsp demo hidden-peak
```

---

## Python API

```python
from dexted_dsp import (
    check_sos,
    compute_headroom,
    from_cmsis_q,
    from_sos,
    optimize_stage_order,
    parse_autoeq_txt,
)

# 1. Verify a SciPy-layout 6-column SOS cascade across all ω ∈ [0, π]
sections = from_sos([[0.25, 0.125, 0.0625, 1.0, -0.125, 0.0625]])
result = check_sos(sections, max_gain=1.0)
assert result.verified

# 2. Compute certified headroom, inter-stage peaks, and time-domain BIBO L1 bound
parsed = parse_autoeq_txt(
    "Filter 1: ON PK Fc 100 Hz Gain +6.0 dB Q 1.41",
    sample_rate_hz=48000,
)
report = compute_headroom(
    parsed.sections,
    check_stages=True,
    include_bibo_l1=True,
)
print(f"Required preamp: {report.required_preamp_db:.2f} dB")

# 3. Reorder SOS sections to minimize worst-case internal stage overflow
opt = optimize_stage_order(parsed.sections)
print(f"Optimized order: {opt.optimized_order}, saved: {opt.improvement_db:.2f} dB")

# 4. Audit CMSIS-DSP Q31 fixed-point coefficients directly
q31_sections = from_cmsis_q([[536870912, 0, 0, 0, 0]], fmt="q31", post_shift=0)
assert check_sos(q31_sections, max_gain=1.0).verified
```

---

## Use the CLI as a CI gate

```bash
dexted-dsp check request.json --output certificate.json
dexted-dsp verify request.json certificate.json
```

Require exit code 0 for deployment decisions. The [testing guide](docs/guides/TESTING.md) documents the failure and UNKNOWN exit paths.

---

## Supported DSP Formats

| Format | CLI / API Support | Typical Ecosystem |
| :--- | :--- | :--- |
| **SciPy SOS** (6-column `[b0, b1, b2, a0, a1, a2]`) | `from_sos()` / JSON | SciPy, MATLAB, Python DSP pipelines |
| **AutoEq / Equalizer APO** (`.txt`) | `parse_autoeq_txt()` / `--format autoeq` | Headphone EQ, desktop audio, Peace EQ |
| **CamillaDSP** (`.yml` / `.yaml`) | `parse_camilladsp_yaml()` / `--format camilladsp` (YAML extra) | Raspberry Pi DSP, Linux/macOS room EQ |
| **CMSIS-DSP Fixed-Point & Float32** (`Q15` / `Q31` / `f32`) | `from_cmsis_q()`, `export_cmsis_c_header()`, `export-cmsis` | ARM Cortex-M microcontrollers |
| **Dexted JSON & Proof Bundles** | `check`, `verify`, `artifact-check`, `artifact-verify` | Audited CI/CD & release gates |

---

## Scope & Honest Guarantees

Dexted DSP is built with mathematical rigor and explicit boundaries—no hidden heuristics, no overstated claims:

| Capability | Guarantee | Notes |
| :--- | :---: | :--- |
| Ideal fixed-coefficient $H_\infty$ bound ($1$–$64$ sections) | **Exact** | Integer Bernstein / Sturm proofs; zero floating-point sign heuristics |
| Portable proof re-verification (`verify`, `artifact-verify`) | **Exact** | Independently rechecks serialized JSON proofs bound to coefficient hex/SHA-256 |
| Inter-stage cumulative gain (`--check-stages`) | **Exact** | Bounds whole-band gain for each prefix model $1 \dots k$ |
| Time-domain transient bound (`--bibo-l1`) | **Conservative** | Exact impulse prefix and [rigorous cascade tail](docs/research/proofs/bibo-l1.md) |
| Runtime hardware roundoff / DAC inter-sample overs | **Out of scope** | Certifies the mathematical filter model, not target silicon execution |

---

## End-to-End Workflows, Web Demo & C++20 Library

- **Practical Workflows:**
  - [CamillaDSP Headroom Verification](examples/20261201-camilladsp-headroom/camilladsp-headroom.md)
  - [miniDSP Precision Export Audit](examples/20261201-minidsp-precision-audit/minidsp-precision-audit.md)
  - [WebRTC Proof-Carrying Bundle](examples/20261201-webrtc-proof-bundle/webrtc-proof-bundle.md)
- **Zero-Install Browser Demo:** Static Pyodide web verifier in [`docs/web-demo/index.html`](docs/web-demo/index.html) (ready for GitHub Pages).
- **C++20 Native Library:** Build and test the native engine (requires Boost headers ≥ 1.74):
  ```bash
  cmake -S src/cpp -B build -DBUILD_TESTING=ON
  cmake --build build
  ctest --test-dir build --output-on-failure
  ```
- **Deep Dive:** [Documentation Index](docs/README.md) · [Mathematical Foundations](docs/research/MATHEMATICS.md) · [Benchmarks & Protocols](benchmarks/README.md) · [Examples](examples/README.md)

---

## License

MIT License — see [`LICENSE`](LICENSE).
