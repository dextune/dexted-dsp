# Benchmark reports

[0.05 v1 verifier performance](../validation/runs/performance/20261203-031959-v1-proof-verifier/README.md) pairs the 0.04 and 0.05 gate and detached verifier on 136 identical requests.

[0.04 adoption benchmark](../validation/runs/adoption/20261203-024323-portable-proof/README.md) compares checked approvals, resource limits, and startup costs across 136 inputs.

## Public EQ deployment-gate replacement (2026-12-03)

[Decision and runtime results](../validation/runs/deployment/20261203-020022-eq-gate-replacement/README.md) · [protocol](competitive/deployment-replacement-protocol.md) · [rollout example](../examples/20261203-proof-gated-eq-rollout/proof-gated-eq-rollout.md).

## Historical SciPy and python-control comparison (2026-10-08)

**[9-case synthetic competitive protocol](competitive/README.md)** ·
[untrimmed time/memory results](competitive/results/run-20261008.json) ·
[replication script](competitive/runners/run.py) ·
[archive integrity auditor](../dev/tools/benchmark/audit_competitive.py).

The two actual competitors incorrectly passed the **same** constructed high-Q
case on the 1,024-point grid; adding verified Dexted proof yielded **zero**
false PASS on these nine fixtures, at **higher latency**. The new evidence is
separate from the historical v0.1.0 study and is not evidence of field prevalence.

The [canonical benchmark guide](../docs/benchmarks/BENCHMARKS.md) covers distributions, exact comparator implementations, all repeat
statistics, excluded costs, input precision, confusion counts, host caveats and full
reproduction commands. Numbers refer to the unchanged original v0.1.0 run.

[Raw result JSON](results/benchmark.json) · [CSV summary](results/summary.csv) ·
[Exact binary32 fixtures](../dev/tools/benchmark/restore_fixtures.py) · [Recorded protocol](results/protocol.json) ·
[Environment](results/environment.json) · Original run log (archived path `../validation/runs/v0.1.0/benchmark_run.log`)

```bash
python -m pip install './src/python[bench]'
python -m pip install -r benchmarks/biquad/requirements-bench-tested.txt
python dev/tools/benchmark/restore_fixtures.py
python dev/tools/benchmark/audit_benchmark.py --recheck-fixtures
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python dev/tools/benchmark/run_evidence.py --suite biquad --title reproduction --figures -- --n 1024 --trials 9
```

Use a separate output directory. Do not overwrite old timing evidence or select only
favorable repeats. The C++ grid/algebra comparators are project-local kernels; the
Python SciPy comparison calls `signal.freqz`. That historical run covers sampled responses. The public EQ replacement run above adds the python-control/Slycot numerical comparator.

Native batch overhead and Python per-call overhead are different experiments.
Python filter objects are created before timing; certificate allocation and Python
calls/loops remain inside. Whiskers are observed min/max, not confidence intervals.

## New mathematically independent decision comparison (no timing speedup claim)

[W3C EQ catalog and SymPy root-count protocol](suites/EQ_CATALOG_PROTOCOL.md) · [frozen holdout verdicts](../validation/oracle/reference_holdout_64.json) · [independent review request](../docs/research/review/INDEPENDENT_REVIEW_PACKET.md). All 1,200 cases are application-shaped synthetic designs, NOT real product exports. This experimental evidence is separate from the historical v0.1.0 and 25-case pilot timing data.

## Executing current tools versus replaying old artifacts

Protocol documents retain original commands and paths from the revisions that produced the evidence. For exact historical reproduction, use that source revision in a full Git checkout. For new runs from the current checkout, use the [component paths](../docs/project/REPOSITORY_LAYOUT.md): `python -m pip install './src/python[bench]'`, `PYTHONPATH=src/python` where needed, and the [grouped benchmark tools](../dev/tools/benchmark). The independent root-count [oracle](../dev/tools/validation/sympy_oracle_audit.py) is in validation tooling. Use a new evidence location; do not overwrite protocol-pinned results.

## Layout and new evidence

| Path | Role |
| --- | --- |
| `biquad/` | General native/Python timing harness, C++ kernels, chart generator and pinned Python dependencies. |
| `competitive/runners/`, `competitive/audits/` | Comparative harnesses, screens, plotter and independent evidence accounting. |
| `numerical/runners/` | Extended numerical comparator, its tests and optional requirements. The locked report stays in `numerical/`. |
| `suites/runners/`, `suites/audits/`, `suites/fixtures/` | Named suite drivers, separate auditors, and fixture catalog tools. |
| `shared/`, `mathematics/` | Common validation dependencies and source-pin checker; mathematical protocols and exact fixed inputs. |
| `archive/`, `results/`, `figures/` | Historical materials and published figures, not new output destinations. |

New report paths use `validation/runs/<suite>/YYYYMMDD-HHMMSS-<title>/`, with the actual UTC start and a lowercase hyphenated title. The [launcher](../dev/tools/benchmark/run_evidence.py) prints the new path; it records outcomes, raw command logs, tools and source hashes, and artifact hashes without overwriting a folder. A failed attempt remains failed; an incomplete or interrupted attempt with a manifest and report remains evidence of an attempt, not a passing result. Direct runners are for external scratch paths or custom managed runs with the same repository evidence contract.

Benchmark protocols, stored raw results, and source snapshots did not move. The original [pilot fixture generator](suites/generate_design_fixtures.py) remains at its linked path so the frozen [protocol](suites/PROTOCOL_V2.md) still resolves; do not regenerate tracked fixtures in place. See the [validation index](../validation/README.md#legacy-benchmark-paths) for legacy exceptions.
