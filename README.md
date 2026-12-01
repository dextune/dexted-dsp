![Dexted DSP | Exact filter verification](docs/project/assets/dexted-dsp-wordmark.svg)

# Your frequency plot says PASS. The filter can still fail.

**Dexted DSP verifies gain limits across the full frequency band**, including peaks between sample points. It checks the exact represented coefficients of fixed real IIR filters and second-order sections (SOS), and produces a proof that a separate verifier can check.

[Quick start](#quick-start) · [Benchmarks](benchmarks/README.md) · [Python & C++ API](docs/reference/README.md) · [Documentation](docs/README.md)

## One filter. Two verdicts.

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/competitive/figures/peak-gap-mobile.svg">
  <img src="benchmarks/competitive/figures/peak-gap.svg" alt="A 1,024-point frequency grid misses a narrow resonance. It observes gain 0.03974, below the limit of 1.0, while the exact whole-band peak is 2.0.">
</picture>

With the same float32 coefficients and a strict gain limit of **1.0**, the sampled grid observed **0.03974**. The exact whole-band check proved a peak of **2.0** and rejected the filter. [Reproduce the hidden peak](dev/examples/hidden_peak/README.md).

Both SciPy and python-control missed that same case in a nine-filter synthetic benchmark. Dexted matched an independent exact-root oracle on all nine. Verification added about **1 ms to median inspection time** in this comparison. These results describe the tested fixtures, not production failure rates. [Protocol and exact timing results](benchmarks/competitive/README.md).

## What it verifies

- **Fixed filters:** Checks denominator stability and strict whole-band gain limits. It works alongside SciPy and python-control as an offline check, not as an audio-processing engine.
- **Proofs tied to coefficients:** Export a machine-readable result and recheck it against the represented coefficients and the same limit. Python and C++ verification paths are documented.
- **Explicit limits:** When a proof cannot be completed within its resource budget, the result is `unknown`, not a pass.

## Quick start

From a clone, using Python 3.10 or newer:

```bash
python -m pip install ./src/python
dexted-dsp demo hidden-peak
dexted-dsp inspect dev/examples/safe.json --output proof.json
dexted-dsp verify dev/examples/safe.json proof.json
```

For a verification gate, accept only exit code `0`. The Python core has no mandatory third-party dependencies. [Install and verify your own filter](docs/guides/USER_GUIDE.md) · [C++ integration](docs/reference/cpp-api.md).

## Research status

**Research alpha.** Verification covers the mathematical model of the specified fixed coefficients, not runtime quantization, audio-hardware behavior, or general system safety. Experimental matrix and Exact DFT work is tracked separately from the supported filter checks. [Implementation status and open gates](docs/product/implementation-status.md).

### Latest VM research checkpoint

2026-12-01 11:15 KST checkpoint (tested `14c6738`): exact convolution matched direct DFT, FLINT and Dexted on all 15 admitted synthetic products; the remaining seven were refused and matched the exact baseline using fallback. No timing, new paper implementation or production change. [Run report](validation/runs/exact-dft/20261201-021400-integer-convolution-feasibility/README.md) · [Research roadmap](docs/plan/MATHEMATICS_FIRST_RESEARCH_PROGRAM.md) · [Evidence index](validation/README.md#dot-vm-research-checkpoints).

[Proof notes](docs/research/proofs/biquad.md) · [EQ integration example](docs/product/eq-workflow.md) · [Citation](docs/project/CITATION.cff) · [MIT License](LICENSE)
