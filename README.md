# Dexted DSP

**Zero-dependency exact $H_\infty$ verifier, headroom calculator, and proof-carrying CI gate for IIR/SOS filters.**

[![CI](https://github.com/dextune/dexted-dsp/actions/workflows/ci.yml/badge.svg)](https://github.com/dextune/dexted-dsp/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](src/python/pyproject.toml)

Dexted DSP proves exact whole-band gain bounds ($|H(e^{j\omega})| \le \gamma$ across all $\omega \in [0, \pi]$) for fixed real IIR/SOS cascades using integer Bernstein subdivision—catching narrow hidden peaks that `scipy.signal.sosfreqz` grid sampling misses, running **5–7× faster than exact FLINT Sturm checks** on multi-section EQ chains, and exporting independently verifiable JSON proof certificates with **zero runtime dependencies**.

## Why use Dexted DSP?

- **Catch coefficient quantization regressions in CI:** Detect hidden gain blowups introduced by `float64 → float32` or fixed-point `Q15/Q31` export before firmware or presets ship.
- **Compute exact safe preamp headroom:** `dexted-dsp headroom` returns the certified worst-case peak gain, the minimum preamp attenuation in dB, cumulative **inter-stage** peak bounds (`--check-stages`), and conservative **time-domain BIBO $L_1$** transient bounds (`--bibo-l1`).
- **Native DSP format support (zero dependencies):** Directly reads **SciPy 6-column SOS**, **AutoEq / Equalizer APO `.txt`**, **CamillaDSP `.yml`**, **CMSIS-DSP `Q15`/`Q31`**, and Dexted JSON.
- **Portable proof-carrying artifacts:** Bind exact coefficient bytes (SHA-256) to a separately checkable mathematical proof (`dexted-dsp artifact-check` / `artifact-verify`) for regulated or audited release gates.

## Quick start

```bash
pip install ./src/python   # or: pip install dexted-dsp (once published to PyPI)
```

### 1. Compute safe preamp headroom, inter-stage peaks, and BIBO $L_1$ bound

```bash
dexted-dsp headroom my_preset.txt --sample-rate 48000 --check-stages --bibo-l1
dexted-dsp headroom camilladsp_eq.yml --precision float32 --check-stages
```

### 2. Strict CI pass/fail gate with portable proof

```bash
dexted-dsp check dev/examples/compensating_cascade.json --output proof.json
dexted-dsp verify dev/examples/compensating_cascade.json proof.json
```

### 3. Reproduce a hidden peak missed by 1,024-point grid sampling

```bash
dexted-dsp demo hidden-peak
```

## Python API

```python
from dexted_dsp import check_sos, compute_headroom, from_sos, from_cmsis_q, parse_autoeq_txt

# 1. Verify a SciPy-layout SOS cascade
sections = from_sos([[0.25, 0.125, 0.0625, 1.0, -0.125, 0.0625]])
result = check_sos(sections, max_gain=1.0)
assert result.verified

# 2. Compute certified headroom + inter-stage peaks + time-domain BIBO L1 bound
parsed = parse_autoeq_txt("Filter 1: ON PK Fc 100 Hz Gain +6.0 dB Q 1.41", sample_rate_hz=48000)
report = compute_headroom(parsed.sections, check_stages=True, include_bibo_l1=True)
print(report.required_preamp_db)  # Safe attenuation in dB

# 3. Audit CMSIS-DSP Q31 fixed-point coefficients
q31_sections = from_cmsis_q([[536870912, 0, 0, 0, 0]], fmt="q31", post_shift=0)
assert check_sos(q31_sections, max_gain=1.0).verified
```

## GitHub Action (3-line CI gate)

Add Dexted DSP to any firmware, audio, or filter-design repository:

```yaml
- name: Verify IIR filter headroom & quantization
  uses: dextune/dexted-dsp@v0.1.0
  with:
    filter-file: presets/eq.yml
    mode: check
    precision: float32
    max-gain: "1.0"
```

## Scope and honest guarantees

| Capability | Status | Notes |
| :-- | :-- | :-- |
| Ideal fixed-coefficient $H_\infty$ bound ($1$–$64$ sections) | **Exact** | Integer Bernstein / Sturm proofs; zero floating-point sign heuristics |
| Portable proof re-verification (`verify`, `artifact-verify`) | **Exact** | Independently rechecks serialized JSON proofs bound to coefficient hex/SHA-256 |
| Inter-stage cumulative gain (`--check-stages`) | **Exact** | Checks prefix cascades $1 \dots k$ to catch intermediate overflow |
| Time-domain transient bound (`--bibo-l1`) | **Conservative** | Impulse-response $L_1$ sum + geometric pole-radius tail bound |
| Runtime hardware roundoff / DAC inter-sample overs | **Out of scope** | Certifies the mathematical filter model, not target silicon execution |

## Browser demo & C++20 native library

- **Zero-install browser demo:** Static Pyodide web verifier in [`docs/web-demo/index.html`](docs/web-demo/index.html) (ready for GitHub Pages).
- **C++20 native library:** Build via `cmake -S src/cpp -B build -DBUILD_TESTING=ON && cmake --build build && ctest --test-dir build` (requires Boost headers ≥ 1.74).
- **Documentation & benchmarks:** See [`docs/README.md`](docs/README.md), [`examples/README.md`](examples/README.md), and [`benchmarks/README.md`](benchmarks/README.md).

MIT License — see [`LICENSE`](LICENSE).
