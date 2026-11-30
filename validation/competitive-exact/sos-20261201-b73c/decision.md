# Exact SOS competitive benchmark — 2026-12-01

Decision: retain this separate preregistered benchmark, not a production change.
Frozen main `83b47a303b2f6e88798bf1a0527b0005350821e9`; existing [protocol](../../../benchmarks/competitive/exact-protocol-v1.md) and driver unchanged before/during timing.
Intel N100 CPU0, CPython 3.12.3, SymPy 1.14.0 (Python ground types), python-flint 0.9.0 / FLINT 3.6.0, one thread. Actual wheel hashes matched the existing pinned wheel records. 1 GiB address space, 20 CPU seconds and 25 wall seconds per child, same frozen fixture, no overlapping known build/test/benchmark; host exclusion lock held through timing and subsequent regression.

## Exact outcomes and latency

33 cases, four methods, two child blocks, 15 measured calls and one warmup per block. 264/264 child exits zero, 3,960/3,960 timed observations, 264 warmups. All methods agree on 26 certified, five condition_failed, one denominator_not_schur, one invalid. All 32 valid Dexted proof/rejection cases independently verified; no unknown, contradictory or unverified valid result. All eight analytic controls agree. Invalid is not a proof and is excluded from speed ratios. The audit checks complete child streams, input/proof hashes, represented coefficient binding, canonical bytes, per-lane consistency, analytic outcomes and cross-implementation agreement. This is software cross-checking, not formal verification.

| Comparator (Dexted portable proof vs) | Eligible cases | Gate wins | Median of case speed ratios (comparator/Dexted) | Max ratio |
|---|---:|---:|---:|---:|
| SymPy exact decision | 32 | 30 | 2.205x | 56.803x |
| FLINT exact decision | 32 | 7 | 0.227x | 12.463x |
| SymPy + independent FLINT checked decision | 32 | 31 | 2.757x | 67.045x |

Gate: both block medians >=5% faster and aggregate sampled p95 no >5% worse. The case-ratio median is not the ratio of median case latencies. Dexted is slower by aggregate p50 in 24/32 FLINT decision cases, 1/32 SymPy and 1/32 checked decision cases; isolated p50 improvements that miss the gate are not wins.

| Fixture | Dexted proof p50 ms | SymPy decision | FLINT decision | Checked decision |
|---|---:|---:|---:|---:|
| butter-lowpass-12-0.3 | 2.763 | 156.964 | 34.439 | 185.264 |
| butter-lowpass-12-0.12 | 3.072 | 129.316 | 27.548 | 164.677 |
| butter-lowpass-8-0.3 | 1.894 | 14.835 | 3.435 | 18.921 |
| butter-lowpass-2-0.3 | 0.455 | 1.050 | 0.103 | 1.200 |
| analytic-unity-32 | 15.871 | 22.447 | 0.712 | 22.644 |

Median across the 32 case p50s/p95s and child peak RSS case medians (descriptive, not pooled trial quantiles):

| Method | p50 ms | p95 ms | peak RSS KiB |
|---|---:|---:|---:|
| Dexted proof | 1.350 | 1.624 | 25038 |
| SymPy decision | 2.054 | 2.528 | 57177 |
| FLINT decision | 0.241 | 0.297 | 34931 |
| Checked decision | 2.552 | 3.457 | 68379 |

The complete [summary](summary.json) retains per-case p50/p95/p99, CPU, RSS, throughput, cold process cost, block variation and Dexted proof-phase timing. [Lossless raw data](timing.raw.jsonl.gz) and observed launchers preserve every result. Initial post-run audit exit 1 was caused by reading its own still-in-progress launcher receipt; corrected audit restricts that receipt check to completed timing and regression launchers, passes exit 0, and does not repeat measurements. Both audit receipts/logs are retained.

## Contract limitations

The strict ideal full-band SOS gain and per-section Schur predicates match on this corpus; Dexted supplies an independently checked portable witness, whereas SymPy and FLINT single lanes produce decisions only. The checked lane recomputes the exact decision via two arithmetic implementations, not an equivalent portable witness. FLINT is a locally composed classical rational Sturm adapter, not an upstream SOS checker or the fastest possible exact algorithm. SymPy explicitly uses its Python ground backend, not a FLINT-accelerated backend. These differences limit claims to measured implementations. No general FLINT superiority, portable external witness equivalence, physical runtime audio speed, customer-workload representativeness, or population-tail significance. Arb, SageMath, MPFI and approximate baselines N/A for this distinct exact scope; previous Crouzeix matrix cohorts preserved. External internal resource-debit equivalence N/A; common external limits only.

## Regression and reproduction

Fresh Python 3.12.3 unittest: 460 discovered, 456 pass, four explicit environment skips (three delegated cgroup-v2 and optional SciPy), observed exit 0; native library reused from the previous validated build with unchanged source/test/CMake hashes and recorded library SHA. No new native build/CTest; exact starting commit CI [46462426509](https://github.com/dextune/dexted-dsp/actions/runs/46462426509) 11/11 passed including Python 3.10/3.13 and native platform jobs. New evidence commit CI must be checked separately. No production adoption.

Use a fresh output directory, pinned wheels and same otherwise idle CPU class; preserve raw outputs, use the host lock and durable launcher. Example (after installing pinned dependencies per protocol):

```bash
export PYTHONPATH="$PWD/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SYMPY_GROUND_TYPES=python
taskset -c 0 python benchmarks/competitive/exact_compare.py --out /tmp/exact-sos-new.jsonl
```

The archive audit consumes the original raw JSONL plus observed timing/regression receipts and logs under the same fresh evidence directory. No favorable-seeking rerun.

Next: prioritize the six strict matched-target Crouzeix unknowns with target-aware quotient or tighter independent norm certificate, and separately compare a stronger fraction-free FLINT SOS decision baseline and SymPy FLINT backend. Predeclare scope and resource/accuracy gates; do not overwrite or pool this cohort.
