<picture>
  <source media="(max-width: 600px)" srcset="docs/project/assets/dexted-dsp-comparison-mobile.svg">
  <img src="docs/project/assets/dexted-dsp-comparison.svg" alt="Verify EQ before release. On 48 published AutoEq presets, median time was 3.6 ms to generate and recheck a Dexted proof, 7.85 ms for SciPy peak search, and 26.8 ms for the FLINT exact decision baseline. Check the full band; save a proof if it passes.">
</picture>

# Dexted DSP

**Check EQ presets before they ship.** Dexted checks the exact coefficients of fixed IIR filters across the full frequency band. Every pass can produce a portable proof tied to those coefficients and the gain limit.

[Try the CLI](#quick-start) · [See the benchmark](#scale-validation) · [Examples](examples/README.md) · [Python & C++ API](docs/reference/README.md)

The chart summarizes two offline Linux runs on 48 published AutoEq presets. FLINT's exact decision was faster on short synthetic filters. In a separate 768-check preset suite, SciPy's peak search missed one violation and Dexted missed none. [Full timing table and raw data](validation/runs/performance/20261201-113309-scale-and-preset-validation/README.md#fixed-panel-latency).

## Quick start

**Dexted DSP 0.01 · Python 3.10+ · No mandatory runtime dependencies.** From the repository root:

```bash
python -m pip install ./src/python
dexted-dsp check dev/examples/compensating_cascade.json --output proof.json
dexted-dsp verify dev/examples/compensating_cascade.json proof.json
```

The proof is tied to the represented coefficients and the strict gain cap. For a verification gate, accept only exit code `0`. A resource-limited result is not a pass.

### Python API

```python
from dexted_dsp import check_sos, from_sos

sections = from_sos([[0.25, 0.125, 0.0625, 1.0, -0.125, 0.0625]])
result = check_sos(sections, max_gain=1.0)
if not result.verified:
    raise SystemExit(result.reason)
```

For a bounded Linux CLI run, use a [supervised worker](docs/reference/API.md#resource-and-safety-boundaries) with a five-second deadline and a 256 MiB virtual address-space cap:

```bash
dexted-dsp check dev/examples/compensating_cascade.json --isolated --timeout 5 --address-space-mib 256
```

## Scale validation

The scale suite tests **96 published AutoEq presets** at two sample rates, two coefficient precisions and two gain caps, plus fresh synthetic and long-chain controls. A policy check is not a device. The longest supported chain has **32 sections**; larger inputs were rejected rather than silently truncated.

| Input family | Checks | Exact matches | Unresolved (ref / DSP) | Proofs rechecked |
| :-- | --: | --: | --: | --: |
| AutoEq presets | 768 | 768 | 0 / 0 | 499 |
| Synthetic EQ | 8,192 | 8,192 | 0 / 0 | 3,226 |
| High-Q stress | 256 | 256 | 0 / 0 | 128 |
| Analytic chains · 4–32 sections | 320 | 320 | 0 / 0 | 160 |
| Preset-derived chains · 16–32 sections | 144 | 144 | 0 / 0 | 72 |
| Total | 9,680 | 9,680 | 0 / 0 | 4,085 |

![False passes on 768 AutoEq checks: SciPy coarse 7, dense 1, grid plus peak search 1, Dexted zero.](validation/runs/performance/20261201-113309-scale-and-preset-validation/preset-accuracy.svg)

![Proof runtime as chain length grows from 4 to 32 sections, with median and p95.](validation/runs/performance/20261201-113309-scale-and-preset-validation/chain-scaling.svg)

At **32 sections**, the full Dexted workflow took **12.16–12.37 ms p50** and **23.18–23.78 ms p95** across the two pinned runs on the timed analytic panel. On the balanced AutoEq panel, Dexted took **3.56–3.61 ms p50**, versus **26.64–26.89 ms** for the exact decision-only FLINT benchmark and **7.84–7.85 ms** for SciPy with local peak search. These workflows return different artifacts: only Dexted exports a separately checkable positive proof.

[Full benchmark report and raw data](validation/runs/performance/20261201-113309-scale-and-preset-validation/README.md) · [Protocols](validation/runs/performance/20261201-113309-scale-and-preset-validation/protocol.md) · [Machine-readable summary](validation/runs/performance/20261201-113309-scale-and-preset-validation/summary.json)

## Benchmarks on current main

### Compared with other libraries

**Where it wins:** longer filter chains and proof reuse. **Where FLINT wins:** the overall median when only an exact decision is needed.

Use **SciPy** to explore and plot a response. Use an exact decision when a strict limit must hold across the whole band. Use **Dexted DSP** when that decision also needs a portable positive proof that a separate verifier can check.

| Workflow | False pass / false reject | Unresolved | p50 per check (ms) | Portable proof |
| :-- | --: | --: | --: | :-- |
| SciPy · 1,024 points | 7 / 0 | 0 | 0.268–0.281 | No |
| SciPy · 65,537 points | 4 / 0 | 0 | 4.45–4.63 | No |
| SciPy · grid + local peak search | 0 / 0 | 0 | 2.18–2.28 | No |
| python-flint · exact Sturm decision | 0 / 0 | 0 | 0.134–0.158 | No |
| Dexted DSP · export + recheck | 0 / 0 | 0 | 0.257–0.283 | Yes, for passes |

Two pinned Linux runs, **66 checks**: 25 published-input checks, nine historical controls and 32 fresh synthetic cases. p50 is the median of per-case medians; the range spans the two runs. Dexted’s full workflow was **5.19–5.41× faster** than the exact FLINT decision on the 17 longer Beocreate chains. On the verified-positive Beocreate subset, rechecking a saved Dexted proof was **7.72–8.09× faster** than recomputing the exact FLINT decision. Compare output contracts: FLINT returns a decision, while Dexted exports and rechecks a proof. Across all 66 cases, the FLINT decision-only workflow had the lower median. Peak search missed no violations here, but it still returns an estimate rather than a certificate.

[External comparison, full breakdown and reproduction](validation/runs/performance/20261201-112302-external-verifier-comparison/README.md) · [Method and fixtures](validation/runs/performance/20261201-112302-external-verifier-comparison/strong-protocol.md) · [SymPy short-case timing](validation/runs/performance/20261201-112302-external-verifier-comparison/README.md#additional-sympy-timing)

### Previous vs. current Dexted verifier

Across 20 published-source Beocreate and WebRTC chains, median proof workflow time fell from **857–862 ms to 51–52 ms** in two runs. [Comparison chart, raw timings and per-family breakdown](validation/runs/performance/20261201-110550-published-filter-comparison/README.md) · [Earlier memory measurements](validation/runs/performance/20261201-090959-integrated-sos-verifier/README.md)

### What sampling missed

The 1,024-point grid missed violations in [miniDSP FL12](validation/minidsp_fl12/README.md) and [WebRTC 32 kHz](validation/webrtc_highpass/README.md). The denser grid caught both in that cohort. The [hidden-peak demo](dev/examples/hidden_peak/README.md) reproduces the difference with a minimal filter.

## Scope and status

**Research alpha.** A proof applies to the fixed coefficient model. It does not certify runtime roundoff, hardware behavior, real-time throughput or deployment safety. The supervised worker is not a filesystem or network sandbox. Matrix and Exact DFT research are tracked separately from the supported filter checks.

[Implementation status](docs/product/implementation-status.md) · [EQ integration](docs/product/eq-workflow.md) · [Evidence index](validation/README.md#dot-vm-research-checkpoints) · [Citation](docs/project/CITATION.cff) · [MIT License](LICENSE)
