# Exact SOS stronger SymPy ground comparison

Separate scope, Intel N100 CPU0, Python 3.12.3, fixed 33 cases and 15 calls in each of two blocks. See [protocol](../../../benchmarks/competitive/ground-protocol-v1.md). Production unchanged. Prior preparation failed before timing because the new clone lacked a local git author; original log and script retained, local author configured from previous repository commit. No timing rerun.

Measured 3960 calls; 264/264 children; exits {'0': 264}; source integrity True; 0 evidence/lane failures, 0 disagreements.

| Comparator | Eligible cases | Gate wins | Median comparator/Dexted speed ratio |
|---|---:|---:|---:|
| sympy_decision | 32 | 30 | 2.207x |
| flint_decision | 32 | 7 | 0.221x |
| sympy_flint_ground | 32 | 27 | 1.959x |

| Case | Dexted p50 ms | SymPy Python | FLINT rational | SymPy FLINT |
|---|---:|---:|---:|---:|
| butter-lowpass-2-0.02 | 0.441 | 0.944 | 0.097 | 0.863 |
| butter-lowpass-2-0.12 | 0.378 | 0.911 | 0.088 | 0.855 |
| butter-lowpass-2-0.3 | 0.435 | 0.869 | 0.091 | 0.853 |
| butter-lowpass-4-0.02 | 0.976 | 1.604 | 0.215 | 1.475 |
| butter-lowpass-4-0.12 | 0.881 | 1.900 | 0.217 | 1.541 |
| butter-lowpass-4-0.3 | 0.876 | 1.647 | 0.210 | 1.437 |
| butter-lowpass-8-0.02 | 2.493 | 10.652 | 2.517 | 5.889 |
| butter-lowpass-8-0.12 | 1.779 | 10.898 | 2.708 | 6.038 |
| butter-lowpass-8-0.3 | 1.885 | 14.130 | 3.028 | 7.104 |
| butter-lowpass-12-0.02 | 4.324 | 116.911 | 25.939 | 43.114 |
| butter-lowpass-12-0.12 | 2.905 | 123.126 | 27.302 | 42.713 |
| butter-lowpass-12-0.3 | 3.030 | 141.327 | 31.650 | 48.240 |
| cheby1-lowpass-4-0.05 | 1.411 | 1.677 | 0.208 | 1.476 |
| cheby1-lowpass-4-0.2 | 1.214 | 1.956 | 0.211 | 1.450 |
| cheby1-lowpass-8-0.05 | 2.809 | 10.974 | 2.882 | 6.045 |
| cheby1-lowpass-8-0.2 | 2.467 | 11.659 | 2.667 | 6.540 |
| ellip-lowpass-4 | 1.194 | 1.702 | 0.251 | 1.522 |
| ellip-lowpass-8 | 2.726 | 13.871 | 3.216 | 7.032 |
| iirpeak-0.01-100 | 0.442 | 1.011 | 0.101 | 0.847 |
| iirpeak-0.49-100 | 0.394 | 0.880 | 0.087 | 0.862 |
| iirpeak-0.01-10000 | 0.385 | 0.901 | 0.104 | 0.916 |
| iirpeak-0.49-10000 | 0.394 | 0.858 | 0.092 | 0.851 |
| hidden-peak-adversarial | 0.359 | 0.714 | 0.066 | 0.656 |
| compensating-two-sections | 0.724 | 0.986 | 0.080 | 1.088 |
| strict-unity-boundary | 0.381 | 0.383 | 0.036 | 0.428 |
| analytic-half-8 | 1.642 | 4.249 | 0.234 | 3.105 |
| analytic-unity-8 | 2.158 | 3.044 | 0.166 | 2.640 |
| analytic-half-16 | 2.338 | 9.891 | 0.406 | 6.073 |
| analytic-unity-16 | 4.917 | 8.596 | 0.338 | 4.542 |
| analytic-half-32 | 4.266 | 28.970 | 0.825 | 13.653 |
| analytic-unity-32 | 13.621 | 21.976 | 0.732 | 8.841 |
| analytic-unstable-cancellation | 0.293 | 0.123 | 0.022 | 0.149 |
| analytic-invalid-a0 | 0.011 | 0.010 | 0.012 | 0.010 |

Regression launcher receipt: see receipt; see [full log](regression.log). Reused prior native library with unchanged source/test/CMake; no new native build. New CI not yet qualified.

[Summary](summary.json) and [raw archive](timing.raw.jsonl.gz) retain exact outcomes, wall/CPU/RSS p50/p95/p99, throughput, block variation, child exits, hashes, and failures. SymPy FLINT ground shares arithmetic with FLINT; external decision lanes are not portable proof equivalents. No audio acceleration or Crouzeix matrix claim. No independent hardware reproduction.

Next: fraction-free FLINT comparator and six strict Crouzeix targets; keep original cohorts separate. No exhaustion.
