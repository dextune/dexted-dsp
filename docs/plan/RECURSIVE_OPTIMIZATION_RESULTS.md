# Recursive optimization evidence ledger

Starting source: `4ecbace4d9d986bf664c6bc15c35bdf2ba615bf0`. Protocol: [RECURSIVE_OPTIMIZATION_V1.md](RECURSIVE_OPTIMIZATION_V1.md).

## Reading the evidence

All observations, first calls, warmups, paired trials, proof hashes, profiles, source hashes and failures are retained in losslessly compressed JSON under `validation/performance/recursive-v1/`. Decompress `.json.gz` before inspecting the JSON; no observations were trimmed. Timing percentages below are median paired wall-time reductions, so negative means slower. p95/p99 are linearly interpolated summaries of 30 samples, not confidence bounds. RSS is a process lifetime high-water mark including corpus, earlier workloads, validation and profiles.

The v2 computation-audit manifest for `r01b-confirm` uses the enclosing experiment workspace as its root, containing `dexted-dsp`, `dexted-baseline-4ecbace`, and `dexted-r01b`. Recreate the baseline at its recorded commit and candidate at `27e530c` plus `r01b-control-dispatch.patch`; decompress the observations beside the manifest. It pins the actual executed source files and driver before/after. The earlier custom reports retain the same source/driver observations but were not launched by that wrapper.

## R01: independent integer contraction

Hypothesis: eliminate repeated Fraction normalization in the independent consumer while preserving its modular/binomial derivation. A conservative common-denominator bound proves every original checked prefix fits. Guard misses use the unchanged Fraction fallback. General rational annihilators remain supported.

**Initial candidate not adopted.** Dense prepared workloads improved, but protected zero one-shot regressed: median paired -3.61%, sample p95 +18.49%. Constant one-shot also regressed -3.48% (p95 +4.90%). Raw evidence and the exact source patch are retained.

## R01b: avoid useless integer preparation

Degree-zero requests use the original Fraction reduction without integer compilation; zero-polynomial requests collapse only after independently constructing weights, preserving earlier arithmetic-budget refusal.

**Not adopted yet.** Zero controls improve, but constant prepared128 sample p95 regressed +7.58% and +15.77% in the separately named confirmation. Its median was nearly neutral (+1.76% then -0.14%). CPU-time spikes also occur, so this is not dismissed as wall-clock scheduling noise. A direct exact constant identity with explicit budget checks is the next correction.

All three runs completed with zero proof-byte differences or old-consumer rejections; this does not itself satisfy the performance adoption gate.

| Workload | R01 initial | R01b | R01b confirmation |
|---|---:|---:|---:|
| matrix/scalar/one-shot/8 | +3.30% | +3.02% | +3.90% |
| matrix/scalar/prepared/32 | +13.00% | +14.79% | +13.40% |
| matrix/scalar/prepared/128 | +13.52% | +12.94% | +14.79% |
| matrix/dense2/one-shot/8 | +13.59% | +13.84% | +14.33% |
| matrix/dense2/prepared/32 | +30.00% | +30.29% | +29.25% |
| matrix/dense2/prepared/128 | +30.69% | +30.06% | +30.91% |
| matrix/dense3/one-shot/8 | +10.90% | +10.27% | +10.49% |
| matrix/dense3/prepared/32 | +28.23% | +27.55% | +28.52% |
| matrix/dense3/prepared/128 | +29.94% | +30.01% | +30.33% |
| matrix/dense4/one-shot/8 | +10.74% | +11.60% | +12.69% |
| matrix/dense4/prepared/32 | +39.34% | +39.39% | +38.64% |
| matrix/dense4/prepared/128 | +41.67% | +41.72% | +41.80% |
| matrix/constant/one-shot/8 | -3.48% | -0.70% | -2.04% |
| matrix/constant/prepared/32 | -0.24% | +1.03% | +0.21% |
| matrix/constant/prepared/128 | -1.61% | +1.76% | -0.14% |
| matrix/zero/one-shot/8 | -3.61% | +2.89% | +2.95% |
| matrix/zero/prepared/32 | -1.20% | +13.37% | +14.36% |
| matrix/zero/prepared/128 | -0.05% | +13.19% | +15.43% |

## Retained failures and limitations

- R01/R01b performance failures above remain available; corrected measurements will use new filenames.
- The first new dispatch unit-test invocation had a misplaced mock block causing `NameError` in the test itself. The test was corrected and all 9 targeted tests then passed. No production failure was inferred from this test-construction error.
- Initial local native configure failed because `cmake` was absent (exit127); the captured log is retained. Native builds are also being checked in GitHub preflight CI.
- The frozen protocol said “128 distinct” requests. Constant degree-zero scalar inputs have only81 possible values; this generator yields7/28/66 unique requests in the first8/32/128 inputs. Zero requests intentionally repeat. The generator is unchanged; this is a wording correction, not a population change.
- Independent AI cross-review found no mathematical blocker in the contraction or SOS reuse design. This is not external human review or universal correctness proof.
- No public comparator superiority, qualification score, release readiness or global optimization-exhaustion claim is made.

## R01c: accepted constant identity and integer contraction

The constant remainder is exactly B0. After independent weight construction, explicitly bound every real/imaginary component, then return the already owned immutable matrix. This preserves the old component checks, including reduced dynamic budgets. Zero input still computes independent weights before its shortcut.

**Adopted.** All18 workload medians improve; dense prepared workloads improve28.29–42.21%. Constant one-shot/prepared32/prepared128 improve3.06/10.02/9.04%, and zero prepared32/128 improve13.79/14.57%. All protected sample p95 values improve. Zero/prepared32 has an adverse sample p99 outlier (20.42ms vs14.81ms); this is retained and is not presented as a tail guarantee.

34,272 timed canonical roundtrips per lane: zero proof/decision differences, zero old-consumer rejections, unchanged source/driver hashes. Local suite:277 run,256 passed,21 skipped (optional native library/cgroup facilities); logs retained. Exact-source preflight:11/11 jobs passed on Linux, Windows and macOS, Python3.10/3.13, including native CMake/CTest jobs. [CI run](https://github.com/dextune/dexted-dsp/actions/runs/46269367912). Repository layout, documentation consistency and875 local links passed; external links were not checked by that local checker.

| Workload | Baseline p50 ms | R01c p50 ms | Median paired reduction |
|---|---:|---:|---:|
| matrix/scalar/one-shot/8 | 3.0496 | 2.9551 | +3.66% |
| matrix/scalar/prepared/32 | 5.5788 | 4.8312 | +13.46% |
| matrix/scalar/prepared/128 | 21.3139 | 18.3508 | +14.23% |
| matrix/dense2/one-shot/8 | 11.9775 | 10.2531 | +13.96% |
| matrix/dense2/prepared/32 | 26.3129 | 18.6368 | +29.42% |
| matrix/dense2/prepared/128 | 99.3838 | 68.8369 | +30.82% |
| matrix/dense3/one-shot/8 | 15.9785 | 14.1511 | +9.78% |
| matrix/dense3/prepared/32 | 31.5731 | 23.1136 | +28.29% |
| matrix/dense3/prepared/128 | 115.9096 | 80.8699 | +30.19% |
| matrix/dense4/one-shot/8 | 54.0489 | 47.6529 | +11.87% |
| matrix/dense4/prepared/32 | 73.0746 | 44.3114 | +39.65% |
| matrix/dense4/prepared/128 | 282.5991 | 162.4223 | +42.21% |
| matrix/constant/one-shot/8 | 2.3741 | 2.2936 | +3.06% |
| matrix/constant/prepared/32 | 2.8843 | 2.6153 | +10.02% |
| matrix/constant/prepared/128 | 10.8442 | 9.8407 | +9.04% |
| matrix/zero/one-shot/8 | 13.0453 | 12.6948 | +3.15% |
| matrix/zero/prepared/32 | 12.4247 | 10.6527 | +13.79% |
| matrix/zero/prepared/128 | 44.4006 | 38.1038 | +14.57% |

Next baseline is this accepted source. Remaining profiles motivate producer integer contraction, independent binomial transform, and SOS leaf reuse; they are separate subsequent experiments.
