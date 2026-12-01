<picture>
  <source media="(max-width: 600px)" srcset="docs/project/assets/dexted-dsp-hero-mobile.svg">
  <img src="docs/project/assets/dexted-dsp-hero.svg" alt="Dexted DSP. A published miniDSP filter crosses its gain limit between two frequency samples.">
</picture>

# Dexted DSP

**Prove the limit, not the plot.** Dexted DSP verifies denominator stability and strict gain limits for fixed IIR filters and second-order section (SOS) cascades. It works on the exact represented coefficients across the entire frequency band and produces a proof that can be checked independently.

[Quick start](#quick-start) · [Benchmarks](#benchmarks-on-current-main) · [Python & C++ API](docs/reference/README.md) · [Documentation](docs/README.md)

| Proof workflow speedup | Exact-reference agreement | Coarse-grid false passes found |
| :-- | :-- | :-- |
| **16.52–16.90×** vs. prior Dexted | **66/66** matched · **0** unresolved | **2** on published inputs |

## Quick start

**Python 3.10+ · No mandatory runtime dependencies.** From the repository root:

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

![Median full proof workflow on two pinned Linux runs: 856.61 to 51.84 ms, and 861.99 to 51.02 ms.](validation/runs/performance/20261201-110550-published-filter-comparison/latency.svg)

Median time in milliseconds, **previous verifier → current verifier**. Each run uses the same coefficients and proof producer, and includes proof generation, a JSON round-trip and verification of every positive proof.

| Workload | Run 1 p50 | Run 2 p50 |
| :-- | --: | --: |
| Beocreate + WebRTC · 20 chains | **856.61 → 51.84** | **861.99 → 51.02** |
| Beocreate · 17 speaker EQ banks | 836.70 → 48.94 | 836.52 → 49.99 |
| WebRTC · 3 high-pass filters | 17.44 → 1.44 | 18.24 → 1.50 |
| miniDSP + CamillaDSP · 5 preset checks | 4.79 → 0.812 | 5.10 → 0.820 |

[Protocol, p95 and raw timings](validation/runs/performance/20261201-110550-published-filter-comparison/README.md) · [Earlier integrated run and memory measurements](validation/runs/performance/20261201-090959-integrated-sos-verifier/README.md)

### What sampling missed

| Published coefficient case | 1,024-point SciPy grid | Dexted DSP |
| :-- | :-- | :-- |
| [miniDSP FL12](validation/minidsp_fl12/README.md) · ordinary float32, cap 1.10× | Pass · 1.050× estimate | **Reject** |
| [WebRTC high-pass](validation/webrtc_highpass/README.md) · 32 kHz, cap 1.0× | Pass · 0.999949× estimate | **Reject** |
| [CamillaDSP v4.1.0 Free biquad](validation/runs/performance/20261201-110550-published-filter-comparison/camilladsp.json) | Reject at 1.0×, pass at 1.125× | Same decisions; 1.125× proof rechecked from the installed CLI |

Across **25 published-input checks and nine synthetic controls**, every exact verdict matched a separate SymPy root-counting reference. A 65,537-point grid caught both published-input misses in this cohort; sampling still estimates the response rather than proving a bound. These are offline coefficient replays, not independent device tests; the caps are test policies, not vendor specifications.

[View the full miniDSP response plot](validation/minidsp_fl12/fl12-response.svg) · [Decision data and installed CLI replay](validation/runs/performance/20261201-110550-published-filter-comparison/README.md#decision-checks) · [Run the hidden-peak demo](dev/examples/hidden_peak/README.md)

## Scope and status

**Research alpha.** A proof applies to the fixed coefficient model. It does not certify runtime roundoff, hardware behavior, real-time throughput or deployment safety. The supervised worker is not a filesystem or network sandbox. Matrix and Exact DFT research are tracked separately from the supported filter checks.

[Implementation status](docs/product/implementation-status.md) · [EQ integration](docs/product/eq-workflow.md) · [Evidence index](validation/README.md#dot-vm-research-checkpoints) · [Citation](docs/project/CITATION.cff) · [MIT License](LICENSE)
