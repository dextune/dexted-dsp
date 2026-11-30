# Dexted DSP

**Catch gain-limit violations that a frequency plot can miss.**

Offline mathematical verification for fixed IIR and SOS filters. Works **alongside** SciPy and python-control; it is not an audio-processing accelerator.

## 1. One filter. Two opposite verdicts.

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/competitive/figures/peak-gap-mobile.svg">
  <img src="benchmarks/competitive/figures/peak-gap.svg" alt="Same filter: 1,024 sampled frequencies report gain 0.03974 and falsely PASS a strict gain-1 limit; the analytically proven whole-band peak is exactly 2.0, so Dexted rejects it.">
</picture>

The **same float32 filter coefficients**, tested against the same **strict gain limit of 1.0**:

- **Before — sampled grid:** largest observed gain **0.03974** → *PASS* (incorrect).
- **After — exact whole-band check:** proven maximum **2.0** → **FAIL** (correct).

This is one intentionally constructed high-Q filter. A numerical frequency response is an estimate, **not a promised mathematical certificate**. [Reproduce the hidden peak](examples/hidden_peak/README.md).

## 2. Measured with two real DSP tools

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/competitive/figures/decision-mobile.svg">
  <img src="benchmarks/competitive/figures/decision.svg" alt="With 9 preselected synthetic filters, SciPy and python-control each falsely pass one same hidden-peak case; adding verified Dexted proof reduces false passes from 1 to 0 for each baseline.">
</picture>

| Actual library | Before: false PASS | With Dexted: false PASS |
|---|---:|---:|
| SciPy `signal.freqz_sos` | **1** | **0** |
| python-control `frequency_response` | **1** | **0** |

Both tools missed **the same single case** among **9 preselected synthetic filters**. Dexted's decisions matched an independent SymPy exact-root oracle on **9/9** cases. These are **not production failure rates**.

## 3. The price of certainty: higher latency

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/competitive/figures/runtime-mobile.svg">
  <img src="benchmarks/competitive/figures/runtime.svg" alt="Adding certified verification increases measured median inspection time: SciPy 0.230 to 1.258 ms, python-control 0.217 to 1.142 ms, with p95 reported.">
</picture>

- **SciPy** p50: **0.230 → 1.258 ms** (**+1.028 ms**).
- **python-control** p50: **0.217 → 1.142 ms** (**+0.925 ms**).

Dexted adds mathematical verification, **not speed**. Figures come from **30 timing repetitions per case and method** on one shared Linux host. The differences are *differences of medians*, not paired mean overhead.

[Raw observations, p95 and environment](benchmarks/competitive/results/run-20261008.json) · [Full protocol and limitations](benchmarks/competitive/README.md) · [Python-allocation chart](benchmarks/competitive/figures/memory.svg)

### Separate exact matrix-polynomial comparison (2026-11-30)

On one Intel N100 core, Python 3.12.3, FLINT 3.6.0 (python-flint 0.9.0),
the experimental Quotient certificate workflow met a predeclared latency
and no-looser-norm-upper gate on **5/14** synthetic cases against the
FLINT-direct adapter and **2/14** against an independently checked FLINT
adapter. For complex-matrix-power6, p50 was 1.921 ms vs 3.128 / 2.019 ms,
with a 19.48% smaller verified upper. Other cases were slower or gave looser
bounds; two Disk lanes did not finish external Gram audit within the CPU cap.
These are not uniform superiority, audio throughput or independently
reproduced claims. [Full matrix results and reproducible protocol](validation/competitive-exact/external-20261130-7fa2/decision.md).

### Fixed norm target feasibility (2026-12-01)

A separate single-core N100 comparison used 14 original matrix fixtures and
two fixed targets per fixture. Quotient proved 8/14 original FLINT upper
targets and all 14 relaxed targets; the custom FLINT checked decision
proved all 28. Quotient passed the predeclared speed/p95 gate on 2/14
original and 8/14 relaxed targets. Large relaxed-target speed ratios
do not establish equally tight bounds, general FLINT superiority, or
audio throughput. [Protocol, complete observations and limitations](validation/competitive-exact/matched-20261201-e91a/decision.md).

**Exact SOS decision comparison (separate scope):** on the same N100
single-core class, Dexted's portable proof plus independent verification
agreed with the exact SymPy and FLINT adapters on all 33 fixed cases
(including one invalid). On the 32 valid cases, Dexted met the predeclared
two-block speed/p95 gate on 30 versus SymPy Python-ground decision, 7
versus FLINT rational Sturm decision, and 31 versus a SymPy + independent
FLINT recomputation workflow. The median case speed ratios were 2.205x,
0.227x and 2.757x respectively; FLINT decision is usually faster.
These are different proof-transport contracts, locally composed external
adapters, and not audio throughput. [Full results and limitations](validation/competitive-exact/sos-20261201-b73c/decision.md).

## 4. Reproduce the evidence

Use **Python 3.13** for this pinned third-party benchmark (the Dexted core supports Python 3.10+). Copy the commands below; installation and full benchmark execution take longer than 30 seconds:

```bash
git clone https://github.com/dextune/dexted-dsp.git
cd dexted-dsp
python -m pip install . 'numpy==2.3.5' 'scipy==1.17.0' 'control==0.10.2' 'sympy==1.14.0'
dexted-dsp demo hidden-peak
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python benchmarks/competitive/run.py --out validation/my-competitive-run.json --trials 30 --memory-trials 30
python tools/audit_competitive.py validation/my-competitive-run.json
```

The output directory must be unused.

## 5. Verify your deployed filter

```python
from scipy.signal import butter
from dexted_dsp import inspect_sos, verify_inspection

sos = butter(8, 0.2, output="sos")
proof = inspect_sos(sos, precision="float32", fs=48_000, max_gain=1.01)
print(proof.status, proof.reason)
proof.save("proof.json")
assert verify_inspection(proof.as_dict(), sos, precision="float32", fs=48_000, max_gain=1.01)
```

Or enforce an offline deployment gate:

```bash
dexted-dsp inspect examples/safe.json --output proof.json --report report.md
dexted-dsp verify examples/safe.json proof.json
```

Only exit code **0** passes. Nonconforming inputs fail closed; resource-limited checks return `unknown` (exit **3**). Python has no required third-party runtime dependencies.

**Available in source:** exact real-coefficient biquad checks; prepared hybrid SOS proofs with exact boundary rejection; native FP32/FP64 predicates and portable proofs; independent Python/native consumers; bounded CLI/worker requests; coefficient artifact/policy binding; JSON/Markdown reports and optional compact proof transport. [Current API contracts](docs/reference/API.md).

**Not proved:** audio throughput, real-device quantization/runtime error, arbitrary MIMO/DNN graphs, certified SOS peak-frequency locations or general hardware safety.

## 6. Project maturity and validation

**Research alpha, not a certified safety product or approved public package.** Native Linux/macOS/Windows CI and the synthetic SymPy crosscheck pass, but real customer data, an external mathematics audit and independent cross-hardware replication are still required. [Implementation status and remaining gates](docs/product/implementation-status.md).

The [2026-11-29 mathematics-first execution ledger](docs/plan/MATHEMATICS_FIRST_EXECUTION.md)
records the integrated engine, 1,200-case actual-code oracle audit, native proof
mutations and untrimmed comparison data. Selected multi-SOS cases improved;
the dedicated biquad baseline remains faster for the tested single sections.
Compact transport saves bytes with added processing cost. The experimental
matrix bounds verified but showed no advantage over the tested direct-power
baseline. The 9.5 qualification gates remain open.

Earlier synthetic high-Q stress (separate archived experiment): **356 / 485** grid1024 and **213 / 485** grid16384 false accepts, versus **0 / 485** exact predicates. Not field prevalence. [Archived methodology](docs/en/benchmarks/BENCHMARKS.md).

[Documentation](docs/README.md) · [Python/C++ API](docs/reference/README.md) · [Math proof](docs/research/proofs/biquad.md) · [EQ export integration](docs/product/eq-workflow.md) · [Independent review request](docs/research/review/INDEPENDENT_REVIEW_PACKET.md) · [한국어](docs/ko/README.md) · [日本語](docs/ja/README.md) · [简体中文](docs/zh-CN/README.md)

[![CI](https://github.com/dextune/dexted-dsp/actions/workflows/ci.yml/badge.svg)](https://github.com/dextune/dexted-dsp/actions/workflows/ci.yml)

