# Public exact comparison: partial, workload-specific advantage (2026-11-30)

**Decision: retain benchmark and evidence; no production source adoption or general superiority claim.** Tested accepted production tree from `1b2ce29fe3938622e30a699a0bc48feb007839ed` (unchanged src/cpp/CMakeLists). One Intel N100, CPU0, one thread, CPython 3.12.3, python-flint 0.9.0 / FLINT 3.6.0. Wheels are pinned and hashed. SymPy 1.14.0 and mpmath 1.3.0 installed but not timed in this matrix scope.

[Protocol](../../../benchmarks/competitive/matrix-external-protocol-v1.md) · [Full summary and archive hashes](summary.json) · [Original scope raw gzip](legacy.raw.json.gz) · [Expanded raw gzip](expanded.raw.jsonl.gz).

## Frozen original scope (separate from expanded)

Nine cases × three methods × 30 measured repetitions = 810 observations, 27/27 exact external Gram PSD checks. Actual driver exit 0. On dense-tensor-power16, Quotient p50 7.575 ms vs FLINT direct 51.468 ms (6.79×), but the bound is looser. Do not count this as a matched-quality speed win. Original scope excludes fixture expansion and per-method CPU/RSS. The original driver embeds a generic scope string referring to CI; this actual run was on the local N100, not CI. Raw evidence unchanged.

## Expanded scope

14 synthetic cases × four methods × two blocks × 15 measured repetitions (1,680 planned); 1,620 observed, 1,732 including warmups. 112 children launched, 108 actual exit 0, four exit -9. Source identities unchanged, parent exit 0, which is not a complete qualification. 54/56 case/method lanes complete; 108 independent warmup audits pass for completed lanes, 68/68 separate corrected screening checks pass. Both blocks for Disk on dense-tensor-power16 and dense-dyadic-n4-m4-d16 reach the common 20 CPU-second child limit during the **external Gram audit after the first warmup**, not during a measured producer/consumer call. Warmup wall times ~32–46 ms; no 30-sample timing estimate for these lanes. Preserve their failure and warmup data; do not characterize as a 20-second production call or retry. No detected competing test/build overlap. A shared host lock was held during measurement, and other jobs were not stopped.

All three remaining methods complete 14/14. Quotient versus FLINT direct: p50 faster in 11/14; upper no looser in 8/14; passes predeclared dual-block median, aggregate p95 and no-looser upper gate in **5/14**. Against the independently checked FLINT workflow: p50 faster in 7/14, no-looser in 8/14, gate **2/14**. Median of the 14 case speed ratios: 1.842× and 0.998× respectively, not pooled per-call throughput. Disk passes the direct comparator gate in one case and the independent comparator gate in none (two incomplete lanes retained).

Speed ratio = competitor p50 / Quotient p50. Upper ratio = Quotient upper / competitor upper (smaller is tighter); both-zero shown as zero. An asterisk denotes the entire predeclared gate, not a statistical confidence result. The two FLINT workflows produce the same direct bound for these inputs. Per-case CPU, RSS, p50/p95/p99, phases, cold costs, exact upper rational pairs and block medians are in summary.json; RSS percentiles use two process peaks per lane and are descriptive only. No inferential confidence intervals claimed.

| Case | Quotient p50 ms | FLINT direct p50 ms | FLINT independent p50 ms | speed vs direct | speed vs independent | upper ratio |
|---|---:|---:|---:|---:|---:|---:|
| scalar-point-power8 | 0.826 | 0.828 | 0.735 | 1.00× | 0.89× | zero |
| diagonal-power8 | 1.321 | 1.206 | 1.077 | 0.91× | 0.82× | 1.000 |
| jordan-power8 | 1.190 | 1.121 | 0.921 | 0.94× | 0.77× | zero |
| complex-matrix-power6 | 1.921 | 3.128 | 2.019 | 1.63×* | 1.05×* | 0.805 |
| dense-tensor-power16 | 13.961 | 55.599 | 489.517 | 3.98× | 35.06× | 6.369 |
| origin-control | 0.802 | 0.634 | 0.471 | 0.79× | 0.59× | 2.381 |
| matrix-mixed-control | 0.856 | 1.649 | 2.412 | 1.93× | 2.82× | 1.772 |
| constant-control | 0.560 | 1.102 | 0.517 | 1.97×* | 0.92× | 0.805 |
| zero-control | 0.539 | 1.073 | 0.509 | 1.99×* | 0.94× | zero |
| dense-dyadic-n2-m2-d4 | 1.086 | 2.071 | 2.656 | 1.91× | 2.45× | 2.052 |
| dense-dyadic-n3-m3-d8 | 2.658 | 9.538 | 60.225 | 3.59× | 22.66× | 2.500 |
| dense-dyadic-n4-m4-d16 | 6.903 | 38.403 | 762.810 | 5.56× | 110.50× | 4.808 |
| signed-zero-control | 0.592 | 1.052 | 0.439 | 1.78×* | 0.74× | 1.000 |
| nonnormal-nilpotent-control | 1.260 | 2.015 | 1.344 | 1.60×* | 1.07×* | zero |

Complex-matrix-power6: direct / independent p95 3.869 / 2.179 ms, Quotient 2.005 ms; upper ~19.48% smaller. Per-block speed ratios vs direct 1.878 / 1.519 and vs independent 1.082 / 1.070. Nonnormal control: zero upper exact across methods, Quotient 1.260 ms vs independent 1.344 ms, p95 1.396 vs 1.372 ms (1.8% higher, within declared 5%); block ratios 1.059 / 1.066. These limited results establish evidence for particular workflows, not uniform superiority of Crouzeix or of Dexted over FLINT.

## Guarantees and limits

Same represented binary64 inputs and ideal tensor operator norm upper contract; portable certificate schemas, internal operation budgets and bound tightness differ. Direct adapter shares Dexted representation/norm helper; independent adapter uses separately implemented FLINT rational tensor evaluation, input binding and Gram PSD verifier. Neither is an upstream Crouzeix application API. Gram checking is mathematically independent of the Dexted producer; external review is still pending. Approximate SciPy/python-control historical frequency-grid results are different contracts, not part of this ranking. SageMath/Arb/MPFI and exact SOS SymPy comparisons N/A for this run. No actual audio processing or real-customer data; no general cross-host claim.

Initial screen failed (56 unsupported fmpq_mat.is_zero calls; 68 observations). The accidental same-source relaunch due to missing git author identity was interrupted (actual -15), with empty log and no report. Corrected source replaces the zero predicate with entrywise comparison and uses individual FLINT rational Schur entries to avoid denominator churn. One corrected screen passed; no timed expanded reruns. All raw bytes, failures, actual exits, source/driver/fixture identities, wheel hashes, and logs preserved. No old recursive ledger rewritten.

## Reproduce

On an otherwise idle Linux host with an available CPU0, use the frozen source `07340c680382e113c210c36c98885882150325b5`, CPython 3.12.3 and pinned wheels. Do not use the recorded output paths; create a separate directory. Do not pool new hardware results.

```bash
python3 -m venv .venv
.venv/bin/pip install --only-binary=:all: python-flint==0.9.0 sympy==1.14.0 mpmath==1.3.0
export PYTHONPATH="$PWD/src" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SYMPY_GROUND_TYPES=python
taskset -c 0 .venv/bin/python benchmarks/competitive/matrix_external_screen.py /tmp/matrix-screen-new.json
taskset -c 0 .venv/bin/python benchmarks/competitive/matrix_external_compare.py --out /tmp/matrix-expanded-new.jsonl
taskset -c 0 .venv/bin/python tools/benchmark_matrix_quotient.py --output /tmp/matrix-legacy-new.json
```

Use the tracked launcher scripts for durable receipts and host exclusion, adapting paths only. The summary archive audit consumes the raw original filenames and observed launcher/log pairs in a fresh evidence directory; it uses the repository's lossless archive functions and checks SHA256 after decompression. No replacement of frozen original evidence.

## Next

Prioritize **matched target upper** on dense cases: predeclare a fixed exact threshold grid independent of timing and compare certifier success, time, memory and upper gap against FLINT, preserving all existing scope and failures. Investigate the expensive external Gram audit separately (fraction-free PSD or exact congruence), not by changing the existing cap or removing unfavorable Disk cases. Then finish the independently predeclared exact SOS decision/checked workflow with SymPy and FLINT. No production optimization absent qualifying comparative evidence.

## Regression

Fresh Release CMake build and CTest 5/5 passed after supplying the existing
Boost include directory (initial configure exit 1 preserved). Full Python
3.12.3 unittest suite with newly built native library: 460 discovered, 456
passed, 4 skipped, exit 0. Production source and CMakeLists unchanged from
1b2ce29, whose CI and core specification audit passed. New evidence commit CI
must be checked separately; no local Python 3.10/3.13 qualification or
production adoption is claimed. See native-build*.log, regression.log and
launcher receipts in this directory.

Local skips: three delegated cgroup-v2 tests and one optional SciPy integration.
