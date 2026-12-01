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

This is one intentionally constructed high-Q filter. A numerical frequency response is an estimate, **not a promised mathematical certificate**. [Reproduce the hidden peak](dev/examples/hidden_peak/README.md).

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

### Exact competitive verification (separate scopes)

On Intel N100, Dexted met the declared speed/quality gate on 5/14 matrix cases vs FLINT direct; strict matched targets: 2/14 speed wins, 8/14 proved vs FLINT's 14/14. On 32 valid SOS cases it met the speed gate on 30 vs SymPy, 7 vs FLINT, and 31 vs checked SymPy+FLINT. FLINT decision was usually faster; proof contracts differ. [Full results, protocols and limitations](benchmarks/competitive/README.md).

## 4. Reproduce the evidence

Use **Python 3.13** for this pinned third-party benchmark (the Dexted core supports Python 3.10+). Copy the commands below; installation and full benchmark execution take longer than 30 seconds:

```bash
git clone https://github.com/dextune/dexted-dsp.git
cd dexted-dsp
python -m pip install ./src/python 'numpy==2.3.5' 'scipy==1.17.0' 'control==0.10.2' 'sympy==1.14.0'
dexted-dsp demo hidden-peak
RUN=$(OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python dev/tools/benchmark/run_evidence.py --suite competitive --title reproduction -- --trials 30 --memory-trials 30)
python dev/tools/benchmark/audit_competitive.py "$RUN/artifacts/competitive.json"
```

New evidence goes in `validation/runs/<suite>/YYYYMMDD-HHMMSS-<title>/` using the UTC start time and a lowercase hyphenated title. The [benchmark launcher](dev/tools/benchmark/run_evidence.py) reserves a new folder and never overwrites one. See the [benchmark index](benchmarks/README.md) for recorded artifacts and legacy paths.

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
dexted-dsp inspect dev/examples/safe.json --output proof.json --report report.md
dexted-dsp verify dev/examples/safe.json proof.json
```

Only exit code **0** passes. Nonconforming inputs fail closed; resource-limited checks return `unknown` (exit **3**). Python has no required third-party runtime dependencies.

**Available in source:** exact real-coefficient biquad checks; prepared hybrid SOS proofs with exact boundary rejection; native FP32/FP64 predicates and portable proofs; independent Python/native consumers; bounded CLI/worker requests; coefficient artifact/policy binding; JSON/Markdown reports and optional compact proof transport. [Current API contracts](docs/reference/API.md).

**Not proved:** audio throughput, real-device quantization/runtime error, arbitrary MIMO/DNN graphs, certified SOS peak-frequency locations or general hardware safety.

### Latest VM research checkpoint

2026-12-01 11:15 KST checkpoint (tested `14c6738`): exact convolution matched direct DFT, FLINT and Dexted on all 15 admitted synthetic products; the remaining seven were refused and matched the exact baseline using fallback. No timing, new paper implementation or production change. [Run report](validation/runs/exact-dft/20261201-021400-integer-convolution-feasibility/README.md) · [Research roadmap](docs/plan/MATHEMATICS_FIRST_RESEARCH_PROGRAM.md) · [Evidence index](validation/README.md#dot-vm-research-checkpoints).

## 6. Project maturity and validation

**Research alpha, not a certified safety product or approved public package.** Historical multi-platform CI and a synthetic SymPy crosscheck are recorded. Current checks run on the Dot VM, not hosted CI. Real customer data, an external mathematics audit and independent cross-hardware replication are still required. [Implementation status and remaining gates](docs/product/implementation-status.md).

The [2026-11-29 mathematics-first execution ledger](docs/plan/MATHEMATICS_FIRST_EXECUTION.md)
records the integrated engine, 1,200-case actual-code oracle audit, native proof
mutations and untrimmed comparison data. Selected multi-SOS cases improved;
the dedicated biquad baseline remains faster for the tested single sections.
Compact transport saves bytes with added processing cost. The experimental
matrix bounds verified but showed no advantage over the tested direct-power
baseline. The 9.5 qualification gates remain open.

Earlier synthetic high-Q stress (separate archived experiment): **356 / 485** grid1024 and **213 / 485** grid16384 false accepts, versus **0 / 485** exact predicates. Not field prevalence. [Archived methodology](docs/benchmarks/BENCHMARKS.md).

[Documentation](docs/README.md) · [Repository rules](AGENTS.md) · [Citation](docs/project/CITATION.cff) · [Python/C++ API](docs/reference/README.md) · [Math proof](docs/research/proofs/biquad.md) · [EQ export integration](docs/product/eq-workflow.md) · [Independent review request](docs/research/review/INDEPENDENT_REVIEW_PACKET.md)
