# Primitive integer Sturm SOS comparison

Separate exact decision cohort; production unchanged. See [protocol](../../../benchmarks/competitive/primitive-protocol-v1.md).
Measured 3960 calls; 264/264 children; exits {'0': 264}; source integrity True; 0 evidence/lane failures, 0 disagreements.

| Comparator | Eligible | Gate wins | Median comparator/Dexted speed |
|---|---:|---:|---:|
| sympy_decision | 32 | 31 | 2.128x |
| flint_decision | 32 | 8 | 0.223x |
| flint_primitive | 32 | 2 | 0.397x |

| Case | Dexted p50 ms | SymPy Python | FLINT rational | FLINT primitive |
|---|---:|---:|---:|---:|
| butter-lowpass-2-0.02 | 0.409 | 0.866 | 0.091 | 0.174 |
| butter-lowpass-2-0.12 | 0.406 | 0.868 | 0.087 | 0.169 |
| butter-lowpass-2-0.3 | 0.408 | 0.858 | 0.091 | 0.171 |
| butter-lowpass-4-0.02 | 0.890 | 1.615 | 0.205 | 0.357 |
| butter-lowpass-4-0.12 | 0.875 | 1.616 | 0.208 | 0.313 |
| butter-lowpass-4-0.3 | 0.987 | 1.698 | 0.226 | 0.361 |
| butter-lowpass-8-0.02 | 2.236 | 10.472 | 2.550 | 1.163 |
| butter-lowpass-8-0.12 | 1.751 | 11.858 | 2.464 | 1.058 |
| butter-lowpass-8-0.3 | 1.595 | 12.380 | 3.088 | 1.256 |
| butter-lowpass-12-0.02 | 4.032 | 115.869 | 26.030 | 4.180 |
| butter-lowpass-12-0.12 | 2.888 | 122.973 | 29.469 | 4.371 |
| butter-lowpass-12-0.3 | 2.597 | 139.779 | 30.878 | 4.859 |
| cheby1-lowpass-4-0.05 | 1.383 | 1.617 | 0.208 | 0.329 |
| cheby1-lowpass-4-0.2 | 1.212 | 1.637 | 0.214 | 0.321 |
| cheby1-lowpass-8-0.05 | 2.784 | 10.847 | 2.484 | 1.034 |
| cheby1-lowpass-8-0.2 | 2.418 | 11.634 | 2.655 | 1.074 |
| ellip-lowpass-4 | 1.183 | 1.969 | 0.227 | 0.325 |
| ellip-lowpass-8 | 2.714 | 13.824 | 3.196 | 1.179 |
| iirpeak-0.01-100 | 0.459 | 0.993 | 0.092 | 0.180 |
| iirpeak-0.49-100 | 0.385 | 0.873 | 0.095 | 0.173 |
| iirpeak-0.01-10000 | 0.384 | 0.864 | 0.102 | 0.176 |
| iirpeak-0.49-10000 | 0.439 | 0.853 | 0.102 | 0.185 |
| hidden-peak-adversarial | 0.363 | 0.682 | 0.071 | 0.100 |
| compensating-two-sections | 0.706 | 0.960 | 0.078 | 0.126 |
| strict-unity-boundary | 0.327 | 0.354 | 0.035 | 0.035 |
| analytic-half-8 | 1.352 | 3.892 | 0.205 | 0.344 |
| analytic-unity-8 | 2.068 | 2.972 | 0.172 | 0.152 |
| analytic-half-16 | 2.317 | 9.828 | 0.416 | 0.772 |
| analytic-unity-16 | 4.880 | 7.363 | 0.316 | 0.315 |
| analytic-half-32 | 4.215 | 28.314 | 0.930 | 1.740 |
| analytic-unity-32 | 13.601 | 22.188 | 0.706 | 0.710 |
| analytic-unstable-cancellation | 0.307 | 0.125 | 0.019 | 0.022 |
| analytic-invalid-a0 | 0.011 | 0.012 | 0.012 | 0.012 |

See [screen](screen.log), [regression](regression.log), [summary](summary.json), [raw archive](timing.raw.jsonl.gz). External decisions are not portable proof equivalents. Two sampled blocks, no population tail inference. No audio or matrix performance claim. Next strict Crouzeix targets. New CI not yet qualified.
