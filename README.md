![Dexted DSP | Exact filter verification](docs/project/assets/dexted-dsp-readme-banner.png)

# Your frequency plot says PASS. The filter can still fail.

**Dexted DSP verifies gain limits across the full frequency band**, including peaks between sample points. It checks the exact represented coefficients of fixed real IIR filters and second-order sections (SOS), and produces a proof that a separate verifier can check.

[Quick start](#quick-start) · [Benchmarks](benchmarks/README.md) · [Python & C++ API](docs/reference/README.md) · [Documentation](docs/README.md)

## One filter. Two verdicts.

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/competitive/figures/peak-gap-mobile.svg">
  <img src="benchmarks/competitive/figures/peak-gap.svg" alt="A 1,024-point frequency grid misses a narrow resonance. It observes gain 0.03974, below the limit of 1.0, while the exact whole-band peak is 2.0.">
</picture>

With the same float32 coefficients and a strict gain limit of **1.0**, the sampled grid observed **0.03974**. The exact whole-band check proved a peak of **2.0** and rejected the filter. [Reproduce the hidden peak](dev/examples/hidden_peak/README.md).

## Measured accuracy and cost

In a fixed **nine-filter synthetic test**, SciPy and python-control missed the **same one filter** on the 1,024-point grid. Adding Dexted reduced false passes from **1 to 0** for each baseline. Its decisions matched the independent SymPy exact-root reference on **9/9** cases.

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/competitive/figures/decision-mobile.svg">
  <img src="benchmarks/competitive/figures/decision.svg" alt="In nine synthetic filters, each sampling baseline falsely passes one case. With Dexted verification, neither does.">
</picture>

Verification increased median inspection time: **0.230 to 1.258 ms** with SciPy and **0.217 to 1.142 ms** with python-control. This test used **30 repetitions per case and method** on one shared Linux host.

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/competitive/figures/runtime-mobile.svg">
  <img src="benchmarks/competitive/figures/runtime.svg" alt="Median latency, before and after adding verification: SciPy 0.230 to 1.258 milliseconds; python-control 0.217 to 1.142 milliseconds.">
</picture>

These figures describe the tested inputs, not production failure rates or a speedup. [Raw data, p95 and environment](benchmarks/competitive/results/run-20261008.json) · [Protocol and reproduction](benchmarks/competitive/README.md).

**Published-coefficient example:** In the [miniDSP FL12 case](validation/minidsp_fl12/README.md), ordinary binary32 rounding raised a narrow peak to about **1.398×**. The coarse grid reported **1.050×** against a test limit of **1.10×**. See the response plot, exact verdicts and replay. No hardware was tested.

## What it verifies

- **Fixed filters:** Checks denominator stability and strict whole-band gain limits. It works alongside SciPy and python-control as an offline check, not as an audio-processing engine.
- **Proofs tied to coefficients:** Export a machine-readable result and recheck it against the represented coefficients and the same limit. Python and C++ verification paths are documented.
- **Explicit limits:** When a proof cannot be completed within its resource budget, the result is `unknown`, not a pass.

## Quick start

From a clone, using Python 3.10 or newer:

```bash
python -m pip install ./src/python
dexted-dsp check dev/examples/compensating_cascade.json --output proof.json
dexted-dsp verify dev/examples/compensating_cascade.json proof.json
```

To use the same whole-band gain check from Python:

    from dexted_dsp import check_sos, from_sos

    sections = from_sos([[0.25, 0.125, 0.0625, 1.0, -0.125, 0.0625]])
    result = check_sos(sections, max_gain=1.0)
    if not result.verified:
        raise SystemExit(result.reason)

For a CLI verification gate, accept only exit code 0. For untrusted input, use the [supervised worker](docs/guides/USER_GUIDE.md) with explicit resource limits; a mathematically valid proof does not grant deployment permission. The Python core has no mandatory third-party dependencies. [See the hidden-peak demo](dev/examples/hidden_peak/README.md) · [C++ integration](docs/reference/cpp-api.md).

## Research status

**Research alpha.** Verification covers the mathematical model of the specified fixed coefficients, not runtime quantization, audio-hardware behavior, or general system safety. Experimental matrix and Exact DFT work is tracked separately from the supported filter checks. [Implementation status and open gates](docs/product/implementation-status.md).

### Latest VM research checkpoint

2026-12-01: the bounded exact dyadic fast path is now part of the default Python v1 SOS verifier. Full proof workflow p50: **868.592 → 52.557 ms (16.53×); 894.727 → 52.691 ms (16.98×)** across two matched comparisons on the same 20-chain VM batch. v1 proof bytes are unchanged. A clean wheel install built from the source distribution exercised the Python API, CLI and isolated verification. [Integrated benchmark and install evidence](validation/runs/performance/20261201-090959-integrated-sos-verifier/README.md) · [Research roadmap](docs/plan/MATHEMATICS_FIRST_RESEARCH_PROGRAM.md) · [Evidence index](validation/README.md#dot-vm-research-checkpoints).

[Proof notes](docs/research/proofs/biquad.md) · [EQ integration example](docs/product/eq-workflow.md) · [Citation](docs/project/CITATION.cff) · [MIT License](LICENSE)
