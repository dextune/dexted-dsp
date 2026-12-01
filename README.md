![Dexted DSP | Exact filter verification](docs/project/assets/dexted-dsp-readme-banner.png)

# Your frequency plot says PASS. The filter can still fail.

**Dexted DSP verifies gain limits across the full frequency band**, including peaks between sample points. It checks the exact represented coefficients of fixed real IIR filters and second-order sections (SOS), and produces a proof that a separate verifier can check.

[Quick start](#quick-start) · [Benchmarks](#benchmarks-on-current-main) · [Python & C++ API](docs/reference/README.md) · [Documentation](docs/README.md)

## Benchmarks on current main

**16.52–16.90× faster** on the 20-chain proof workflow · **34/34** decisions matched an exact reference · **2** coarse-grid false passes on published inputs

![Two pinned Linux runs comparing the previous and current Python v1 SOS verifier. Median full proof workflow: 856.61 → 51.84 ms and 861.99 → 51.02 ms.](validation/runs/performance/20261201-110550-published-filter-comparison/latency.svg)

Lower is better. These medians include proof generation, a JSON round-trip and rechecking positive proofs. Both lanes use the same producer and inputs; only the verifier changes. This measures offline verification, not real-time audio throughput.

| Workload | Run 1 p50 | Run 2 p50 |
| :-- | --: | --: |
| Beocreate + WebRTC · 20 chains | 856.61 → 51.84 ms | 861.99 → 51.02 ms |
| Beocreate · 17 speaker EQ banks | 836.70 → 48.94 ms | 836.52 → 49.99 ms |
| WebRTC · 3 high-pass filters | 17.44 → 1.44 ms | 18.24 → 1.50 ms |
| miniDSP + CamillaDSP · 5 preset checks | 4.79 → 0.812 ms | 5.10 → 0.820 ms |

[Full protocol, p95, controls and raw samples](validation/runs/performance/20261201-110550-published-filter-comparison/README.md) · [Previous integrated run (including RSS)](validation/runs/performance/20261201-090959-integrated-sos-verifier/README.md)

## What sampling missed

![Published miniDSP FL12 coefficient responses. Ordinary float32 rounding crosses the 1.10× cap between the first two coarse sample positions.](validation/minidsp_fl12/fl12-response.svg)

| Published coefficients | 1,024-point SciPy | Current exact check |
| :-- | :-- | :-- |
| [miniDSP FL12](validation/minidsp_fl12/README.md) · ordinary float32, cap 1.10× | **Pass** · estimated 1.050× | **Reject** · a finer grid estimates 1.392× |
| [WebRTC high-pass](validation/webrtc_highpass/README.md) · 32 kHz, cap 1.0× | **Pass** · estimated 0.999949× | **Reject** · a finer grid estimates 1.000031× |
| [CamillaDSP v4.1.0](validation/runs/performance/20261201-110550-published-filter-comparison/camilladsp.json) · Free biquad | Reject at 1.0×; pass at 1.125× | Same decisions; the 1.125× proof rechecked from the installed CLI |

The 65,537-point grid caught both published-input misses in this test; it remains an estimate, not a certificate. The 34 comparisons cover 25 published-input policy checks and nine synthetic controls. They are not independent devices, and the limits are test policies, not vendor specifications. [Hidden-peak demo](dev/examples/hidden_peak/README.md) · [Decision data and wheel receipts](validation/runs/performance/20261201-110550-published-filter-comparison/README.md#decision-checks).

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

For a bounded Linux CLI check, run proof generation and verification in a supervised subprocess:

```bash
dexted-dsp check dev/examples/compensating_cascade.json --isolated --timeout 5 --address-space-mib 256
```

Accept only exit code 0. The 256 MiB limit is for **virtual address space**, not RSS. The [worker](docs/reference/API.md#resource-and-safety-boundaries) is not a filesystem or network sandbox, and a verified proof does not grant deployment permission. Python has no mandatory third-party dependencies.

## Research status

**Research alpha.** Verification covers the mathematical model of the specified fixed coefficients, not runtime quantization, audio-hardware behavior, or general system safety. Experimental matrix and Exact DFT work is tracked separately from the supported filter checks. [Implementation status and open gates](docs/product/implementation-status.md).

[Proof notes](docs/research/proofs/biquad.md) · [EQ integration example](docs/product/eq-workflow.md) · [Evidence index](validation/README.md#dot-vm-research-checkpoints) · [Citation](docs/project/CITATION.cff) · [MIT License](LICENSE)
