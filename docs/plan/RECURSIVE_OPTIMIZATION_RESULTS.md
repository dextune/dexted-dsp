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

## R02: SOS leaf reuse and exact duplicate sections

**R02 and R02b rejected; R02c adopted.** Original R02 eliminated duplicate fallback preparation, but attenuation32 sample p95 regressed19.29% and11.21% in its confirmation (median approximately−0.78%). R02b additionally reused repeated sections, but source review found that accepted Biquad subclasses can override accessors. R02c routes every such input through the full original factor-bound/preparation sequence. All intermediate candidates, source patches and measurements are retained.

For exact Biquad rows, independently checked call-local leaf receipts retain normalized numerator/denominator, factor bound and exact steps/products/peak. Duplicates recreate correct node indices and replay original charges before the original sequential factor product. The fallback replays the same leaves into the original balanced tree under a fresh budget, with a separate fresh gap budget. Signedzero hex identities stay distinct. There is no global cache.

R02c local suite:285 run,264 passed,21 optional environment skips. Eight focused tests cover complete proof equality, partial prefixes, exact budgets, repeated sections, subclasses, signedzero and concurrency. Every measured proof matches the frozen old producer and passes its independent consumer. Source maps confirm the comparator is exactly adopted R01c, despite its local detached/dirty provenance.

All changed multi-section workloads have positive median reductions and sample p95 regression below5% in the initial, confirmed and lane-reversed R02c runs. Repeated sections improve8.51–24.82% in the initial R02c run. General fallback cases improve3.47–19.20%; the strongest compensation case is19.20%.

### Unchanged single-section variation (retained, not claimed as gains)

Single-section arithmetic was unchanged, but the first two R02c runs showed p95+14.84/+12.24% for butter2/0.3. A full same-source null comparison and full reversed-lane comparison were retained under the same protocol. The null run alone has8of37 apparent p95 regressions above5%; butter2/0.3 reverses to−8.75% by candidate source, with identical15386 profiled calls in both lanes. This supports sampling/lane variation rather than a persistent source-linked effect. High-Q0.01/10000 remains mixed:−17.53,+12.45,+9.09% across source comparisons, while its null value is+9.87%. No universal tail-equivalence claim is made. The original adverse results remain prominent here and in the archives.

Reversed-lane paired reductions below are recomputed trial-by-trial as1−R02/R01 before taking the median. The two central ratios are not inverted after taking an even-sample median.

| Workload | R02c paired reduction | Confirmation | Reversed lanes, by source |
|---|---:|---:|---:|
| hybrid/designed/butter-lowpass-2-0.02 | -0.89% | +0.41% | +0.29% |
| hybrid/designed/butter-lowpass-2-0.12 | +0.71% | +1.47% | -0.92% |
| hybrid/designed/butter-lowpass-2-0.3 | -2.47% | +0.53% | -1.59% |
| hybrid/designed/butter-lowpass-4-0.02 | +12.98% | +13.47% | +12.73% |
| hybrid/designed/butter-lowpass-4-0.12 | +12.77% | +12.68% | +14.51% |
| hybrid/designed/butter-lowpass-4-0.3 | +13.15% | +10.91% | +11.39% |
| hybrid/designed/butter-lowpass-8-0.02 | +4.53% | +4.60% | +5.35% |
| hybrid/designed/butter-lowpass-8-0.12 | +7.39% | +7.22% | +9.28% |
| hybrid/designed/butter-lowpass-8-0.3 | +8.08% | +8.48% | +10.67% |
| hybrid/designed/butter-lowpass-12-0.02 | +5.55% | +4.01% | +5.05% |
| hybrid/designed/butter-lowpass-12-0.12 | +4.20% | +5.13% | +4.22% |
| hybrid/designed/butter-lowpass-12-0.3 | +5.98% | +6.05% | +6.50% |
| hybrid/designed/cheby1-lowpass-4-0.05 | +7.78% | +6.71% | +7.96% |
| hybrid/designed/cheby1-lowpass-4-0.2 | +10.56% | +10.95% | +12.05% |
| hybrid/designed/cheby1-lowpass-8-0.05 | +3.47% | +5.41% | +6.52% |
| hybrid/designed/cheby1-lowpass-8-0.2 | +7.27% | +6.87% | +7.32% |
| hybrid/designed/ellip-lowpass-4 | +10.07% | +8.04% | +9.74% |
| hybrid/designed/ellip-lowpass-8 | +6.98% | +6.98% | +7.51% |
| hybrid/designed/iirpeak-0.01-100 | +0.29% | -0.04% | +4.21% |
| hybrid/designed/iirpeak-0.49-100 | -0.74% | +2.04% | +1.14% |
| hybrid/designed/iirpeak-0.01-10000 | +0.27% | -3.91% | -0.13% |
| hybrid/designed/iirpeak-0.49-10000 | +0.39% | -2.22% | -2.37% |
| hybrid/designed/hidden-peak-adversarial | -1.15% | -0.64% | -2.05% |
| hybrid/designed/compensating-two-sections | +19.20% | +20.17% | +17.89% |
| hybrid/designed/strict-unity-boundary | -2.61% | +0.52% | -1.86% |
| hybrid/attenuation-01 | -2.49% | +0.53% | -1.09% |
| hybrid/attenuation-02 | +8.51% | +9.68% | +8.13% |
| hybrid/attenuation-04 | +18.13% | +16.21% | +15.57% |
| hybrid/attenuation-08 | +21.08% | +19.60% | +20.49% |
| hybrid/attenuation-16 | +23.85% | +23.49% | +25.08% |
| hybrid/attenuation-32 | +24.82% | +24.23% | +25.29% |
| hybrid/compensating-04 | +18.68% | +18.83% | +19.58% |
| hybrid/tangent-equality | +9.43% | +8.81% | +4.11% |
| hybrid/tangent-one-ulp-above | +10.09% | +7.35% | +10.47% |
| hybrid/tangent-one-ulp-below | +7.56% | +4.52% | +8.94% |
| hybrid/exact-unity | +0.80% | -6.55% | +5.00% |
| hybrid/unstable-canceled | +2.43% | -3.22% | -0.14% |

The adopted source becomes the next baseline. R03/R04 test different producer/consumer arithmetic costs; they are not bundled into this adoption.

## R03: accepted producer integer contraction

The accepted R02 source is the new comparator. The producer retains all checked input/denominator/final scaling and Q construction, but compiles immutable transposed weight columns. The guard B_input+B_weight+ceil(log2(2(d+1)))<=current matrix_disk.MAX_BITS proves every old scalar product, complex component and running prefix fits; otherwise the original checked loop executes. Constants skip optional metadata. The independent consumer is unchanged.

**Adopted.** Dense prepared roundtrips improve8.15–12.05% in the first run and7.16–12.65% in confirmation, in addition to R01. Zero one-shot p95+8.77% did not recur (confirmation−0.29%). Small constant/control medians range around neutrality, including constant128−1.12% and−0.63%; they are retained, with p95+1.33%/+0.19%, and are not claimed as improvements. All protected confirmation p95 differences are below3%.

Both runs have34,272 timed roundtrips per lane, no proof/decision differences or old-consumer rejection, and unchanged source hashes. Eight adversarial tests cover prefix overflow before cancellation, successful conservative fallback, cap changes after preparation, distinct integer/rational caps, optional metadata failure, and concurrent reuse. Full local suite:293 run,272 passed,21 optional environment skips. R02 main CI meanwhile completed11/11 jobs successfully, including native builds; R03 main CI is recorded separately after execution.

| Workload | Initial paired reduction | Confirmation |
|---|---:|---:|
| matrix/scalar/one-shot/8 | -0.35% | +1.38% |
| matrix/scalar/prepared/32 | +2.75% | +3.28% |
| matrix/scalar/prepared/128 | +4.66% | +3.63% |
| matrix/dense2/one-shot/8 | +3.93% | +5.25% |
| matrix/dense2/prepared/32 | +9.42% | +8.09% |
| matrix/dense2/prepared/128 | +8.93% | +7.16% |
| matrix/dense3/one-shot/8 | +2.64% | +4.81% |
| matrix/dense3/prepared/32 | +9.07% | +8.31% |
| matrix/dense3/prepared/128 | +8.15% | +8.28% |
| matrix/dense4/one-shot/8 | +1.31% | +2.70% |
| matrix/dense4/prepared/32 | +9.64% | +11.07% |
| matrix/dense4/prepared/128 | +12.05% | +12.65% |
| matrix/constant/one-shot/8 | +1.81% | -1.07% |
| matrix/constant/prepared/32 | +1.32% | -0.14% |
| matrix/constant/prepared/128 | -1.12% | -0.63% |
| matrix/zero/one-shot/8 | -0.31% | -0.52% |
| matrix/zero/prepared/32 | +0.92% | +0.85% |
| matrix/zero/prepared/128 | +1.33% | +0.97% |

Candidate profile after adoption remains dominated by coefficient parsing(0.180/0.551s), producer contraction(0.093s), producer norms(0.068s) and independent norm checks(0.056s). These diagnostic times motivate the next candidates; they are not wall-time speedup measurements.

## R04–R06: integer binomial weights and immutable prepared witnesses

R03 is the fixed comparator. R04 independently derives binomial weights using checked rational powers and conservatively bounded integer contractions. Original Fraction arithmetic remains the fallback for any guard miss, including valid high-denominator cases. R05 caches canonical strings regenerated from the consumer's validated immutable numeric witness; exact built-in types, dimensions, and current numeric/string budgets are checked on each request. R06 caches the producer's fixed prepared witness as immutable strings, returns fresh mutable report containers, and falls back to the original construction if either arithmetic cap changes. Independent consumer arithmetic never imports producer contraction helpers.

**R04 alone rejected:** large one-shot gains (13.65–38.34% on dense cases across two runs) coexist with dense2/prepared128 p95+10.36% and+5.24%. **R04+R05 rejected:** dense2/prepared128 p95+17.87% and dense3/prepared32+6.18% require a correction. No intermediate candidate was adopted despite exact proof equality. Raw observations, profiles, source hashes and incremental patches for these failures remain available.

**Combined R04+R05+R06 adopted.** The first run and two separately named confirmations retain all18 original cases. All protected p95 differences are below5%; dense2/prepared128 improves its p95 by9.49/5.31/9.58%. Dense one-shot median paired reductions are12.46–38.71%, and dense prepared reductions are3.77–10.86%. These are gains of the combined source against R03, not an attribution of all gains to R06 alone. Constant prepared32/128 improves22.54–25.24%. Constant one-shot has small negative median reductions (−0.94/−1.76/−2.76%), with p95+1.22/+3.63/−14.85%; this adverse result is retained and no universal nonregression or tail guarantee is asserted. Sample p99 outliers also remain in the raw records.

The original r06-confirm report is complete and passed, but its terminal session result became unavailable at a context transition. Its launcher exit status is recorded as unknown, not inferred. A third run, r06-confirm-recorded-exit, was named and launched solely to recover independently observed exit-status provenance before inspecting its results; it completed exit0. No report was replaced. Both accepted exit0 runs have validated v2 post-run provenance manifests. All three contain34,272 timed first/warmup/measured roundtrips per lane with zero proof/decision differences, zero old-consumer rejections, and stable source/driver hashes.

Full local suites: R04 301run/280pass/21skip; R05 310run/289pass/21skip; R06 318run/297pass/21skip. Optional native/cgroup facilities account for the skips. The25 new R04/R05/R06 tests cover rational and complex cancellation, old intermediate overflow, conservative fallback success, mutable/tampered reports, numeric and string cap changes, optional allocation failure, and concurrent reuse. R03 main CI and both engineering/reproducibility workflows completed successfully; [CI](https://github.com/dextune/dexted-dsp/actions/runs/46273295558), [engineering audit](https://github.com/dextune/dexted-dsp/actions/runs/46273295625), [competitive reproducibility](https://github.com/dextune/dexted-dsp/actions/runs/46273295607).

| Workload | R04 initial | R04 confirmation | R04+R05 | R06 bundle initial | Confirmation | Recorded-exit confirmation |
|---|---:|---:|---:|---:|---:|---:|
| matrix/scalar/one-shot/8 | +26.81% | +27.61% | +27.77% | +26.52% | +27.47% | +29.02% |
| matrix/scalar/prepared/32 | +4.59% | +2.34% | +10.80% | +13.73% | +12.04% | +13.03% |
| matrix/scalar/prepared/128 | +0.19% | +0.19% | +8.39% | +11.37% | +10.96% | +12.48% |
| matrix/dense2/one-shot/8 | +22.48% | +22.87% | +20.77% | +21.96% | +21.67% | +22.14% |
| matrix/dense2/prepared/32 | +0.77% | +1.81% | +5.71% | +6.15% | +4.46% | +5.44% |
| matrix/dense2/prepared/128 | -0.38% | +1.13% | +3.38% | +5.07% | +4.23% | +5.48% |
| matrix/dense3/one-shot/8 | +15.48% | +13.65% | +13.19% | +12.46% | +14.56% | +15.97% |
| matrix/dense3/prepared/32 | +1.70% | +1.32% | +2.66% | +5.81% | +5.49% | +7.12% |
| matrix/dense3/prepared/128 | +2.17% | -0.45% | +3.89% | +4.45% | +3.77% | +6.94% |
| matrix/dense4/one-shot/8 | +38.34% | +37.35% | +37.93% | +38.32% | +37.95% | +38.71% |
| matrix/dense4/prepared/32 | +7.19% | +7.30% | +7.37% | +8.54% | +9.07% | +10.86% |
| matrix/dense4/prepared/128 | +4.02% | +3.34% | +3.79% | +6.62% | +5.39% | +7.51% |
| matrix/constant/one-shot/8 | +0.32% | +0.16% | -0.67% | -0.94% | -1.76% | -2.76% |
| matrix/constant/prepared/32 | +1.29% | -1.29% | +15.16% | +24.20% | +23.75% | +22.54% |
| matrix/constant/prepared/128 | +1.67% | -1.85% | +16.03% | +25.24% | +23.15% | +23.66% |
| matrix/zero/one-shot/8 | +26.21% | +24.20% | +23.67% | +24.08% | +23.91% | +26.84% |
| matrix/zero/prepared/32 | +4.36% | +4.22% | +11.69% | +12.49% | +13.45% | +13.56% |
| matrix/zero/prepared/128 | +1.25% | +2.19% | +6.77% | +10.62% | +9.52% | +13.09% |

### Provenance adapter and prospective supplement

`dev/tools/benchmark/archive_recursive_evidence.py` is a manual post-run adapter. It pins actual captured source/driver hashes, requires explicit observed launcher/CWD/status, preserves raw bytes in deterministic gzip, validates the v2 manifest before updating the archive index, and records adoption separately from the raw equality/completion flag. It is not retroactive bounded-runner telemetry. Manifests use the enclosing experiment workspace containing the named clones; decompress archived JSON and reconstruct those snapshots before local manifest verification. The earlier runner-generated R01b manifest remains unchanged. The separately retained unknown-exit R06 diagnostic has no fabricated v2 execution manifest.

`dev/tools/benchmark/benchmark_recursive_supplement.py` implements the already declared distinct-component and dimension3/4 cases plus four prefix-transition controls. It pins the unchanged original driver and shares its timing/worker framework. Its population digest is a pre-run expected fixture digest, not a claim of separately observed per-worker telemetry. No supplementary timing has yet been used for this adoption. Subsequent input-cache and norm candidates will be evaluated on this separate population as well as relevant original controls.

## R07: independent SOS duplicate-factor receipts — rejected

The consumer independently recomputes each unique exact built-in Biquad ratio and its budget charge, then replays the charge before the original sequential upper product for duplicates. It shares no producer receipts. Singletons, subclasses and iterators use the original path. Eight focused tests passed, including exact remaining-budget refusal behavior.

Both fixed37-case runs pass all proof/consumer comparisons and exit0. Repeated attenuation sections improve17.59–64.97% initially and19.52–64.80% in confirmation. Nevertheless, butter-lowpass-8-0.02 p95 rises21.53% and28.69%; its paired medians are−1.70% and−1.36%. **Not adopted.** Smaller adverse medians and isolated tails in other cases remain in the archives.

Profile inspection shows this particular butter8 proof uses Bernstein verification, not the changed factor routine: both lanes record433,994 total calls,8 cover checks,8 polynomial reconstructions,4,112 Fraction constructors and8,832 internal coprime constructors. Tail samples are CPU time as well as wall time; candidate process high-water RSS is about1MiB higher. No GC counters were captured, so cross-case allocation/GC causation remains a hypothesis. An upcoming duplicate-only admission prepass may remove needless receipt allocation from unique-section factor cases, but is not yet evidence of a fix to this unchanged Bernstein path.

## R08: call-local coefficient Fraction cache — rejected

A bounded value cache attempted to reuse immutable input Fractions, preserving signedzero hex identity and each current arithmetic-cap check. Four initial misses were allowed and each hit funded one additional miss; after exhaustion the original parser continued without restarting an iterator. This rule was declared before timing. Ten focused tests passed.

The18 original workloads pass exact proof comparisons but show no broad speed gain: dense prepared medians range−1.86% to+1.53%; scalar medians−2.89% to−4.49%; constant medians−3.23% to−4.52%. Only zero prepared controls improve10.13/12.47%. Protected sample p95 regressions include scalar one-shot+12.92%, scalar prepared128+12.21%, constant one-shot+19.57% and constant prepared32+22.12%. **Not adopted; no hit-rate tuning or population change was made after seeing the results.**

The already declared36-workload distinct-component/prefix-transition supplement also completed exit0 with no proof/consumer differences. It uses the same worker, resource, timing, firstcall/warmup/30-pair machinery; its results remain separately labeled and never replace original controls. All observations and source/driver/dependency hashes are archived. The table below preserves every supplementary paired median; p95/p99 and individual trials remain in raw JSON.

| Supplement workload | Median paired reduction | Sample p95 change |
|---|---:|---:|
| matrix/distinct-m1-d0/one-shot/8 | +0.13% | -0.39% |
| matrix/distinct-m1-d0/prepared/32 | -0.45% | -3.90% |
| matrix/distinct-m1-d0/prepared/128 | -2.28% | +3.70% |
| matrix/distinct-m1-d1/one-shot/8 | +0.70% | -0.90% |
| matrix/distinct-m1-d1/prepared/32 | -0.72% | -3.25% |
| matrix/distinct-m1-d1/prepared/128 | -0.32% | -0.38% |
| matrix/distinct-m2-d8/one-shot/8 | -0.30% | -1.17% |
| matrix/distinct-m2-d8/prepared/32 | -1.38% | -4.46% |
| matrix/distinct-m2-d8/prepared/128 | -3.17% | +1.03% |
| matrix/distinct-m2-d16/one-shot/8 | -0.85% | +6.09% |
| matrix/distinct-m2-d16/prepared/32 | -1.44% | -21.64% |
| matrix/distinct-m2-d16/prepared/128 | -1.63% | +0.49% |
| matrix/distinct-m3-d4/one-shot/8 | -2.43% | -0.92% |
| matrix/distinct-m3-d4/prepared/32 | +0.99% | -1.10% |
| matrix/distinct-m3-d4/prepared/128 | -0.93% | +3.47% |
| matrix/distinct-m3-d8/one-shot/8 | -1.15% | -2.91% |
| matrix/distinct-m3-d8/prepared/32 | +0.00% | +0.16% |
| matrix/distinct-m3-d8/prepared/128 | -1.54% | +2.50% |
| matrix/distinct-m4-d4/one-shot/8 | -3.88% | +4.69% |
| matrix/distinct-m4-d4/prepared/32 | -1.01% | +0.97% |
| matrix/distinct-m4-d4/prepared/128 | -1.57% | +1.94% |
| matrix/distinct-m4-d8/one-shot/8 | +0.75% | -6.94% |
| matrix/distinct-m4-d8/prepared/32 | -1.04% | +1.23% |
| matrix/distinct-m4-d8/prepared/128 | +0.46% | +1.93% |
| matrix/repeat-first-m2-d16/one-shot/8 | -2.10% | +3.14% |
| matrix/repeat-first-m2-d16/prepared/32 | -2.39% | +25.04% |
| matrix/repeat-first-m2-d16/prepared/128 | -1.52% | +1.08% |
| matrix/repeat-tail-m2-d16/one-shot/8 | +0.36% | -5.02% |
| matrix/repeat-tail-m2-d16/prepared/32 | -1.91% | -6.61% |
| matrix/repeat-tail-m2-d16/prepared/128 | -0.43% | +0.37% |
| matrix/repeat-first-m4-d8/one-shot/8 | +0.72% | -4.39% |
| matrix/repeat-first-m4-d8/prepared/32 | +0.07% | -3.36% |
| matrix/repeat-first-m4-d8/prepared/128 | +1.29% | -3.76% |
| matrix/repeat-tail-m4-d8/one-shot/8 | -0.46% | +9.90% |
| matrix/repeat-tail-m4-d8/prepared/32 | -0.76% | -0.23% |
| matrix/repeat-tail-m4-d8/prepared/128 | -0.39% | +5.28% |

The failed cache motivates a different prospective strategy: after unchanged strict finite binary64 validation, prove input Fraction component bounds once per Q construction from the representation's maximum numerator/denominator sizes. This avoids repeated bound checks regardless of repetition, retaining the normal constructor under reduced caps or an unsupported float profile. It is a new candidate, not an interpretation of R08 as successful.

R06 main CI completed successfully, including native/platform jobs: [CI](https://github.com/dextune/dexted-dsp/actions/runs/46276110772). The accepted baseline remains R06 while these candidates are rejected.

## R11: accepted independent integer Horner annihilator check

Candidate numbers identify proposals; R11 was measured next after R07/R08 failed, before the pending R09/R10 norm work. Its comparator is the accepted R06 source.

The consumer retains monic/shape checks and the original checked H=A−cI construction. For a scaled integer matrix H_int/D and q_int/E, it evaluates V0=E I and V_s=H_int V_(s−1)+q_int[n−s]D^s I. The original rational state is V_s/(E D^s). Conservative stage bounds cover every old complex product, checked prefix, diagonal coefficient addition and denominator before raw integer multiplication. Any conservative guard/compilation/allocation miss executes the literally preserved Fraction Horner function; a genuinely nonzero result False is distinct from a declined optimization None. The scalar case retains the old arithmetic. No producer Newton/contraction helper is imported.

**Adopted.** Dense one-shot median paired reductions are5.49/23.05/27.41% initially and8.12/25.48/30.83% in confirmation. Constant one-shot improves20.86/20.73%, more than recovering R06's small constant-path overhead against its prior baseline; zero one-shot improves28.43/29.18%. Prepared improvements are modest because setup is already amortized. Dense2 prepared128 has tiny adverse medians−0.26/−0.03%, retained rather than called an improvement.

Initial dense4 prepared32 p95+7.26% reverses to−4.41% in confirmation. Confirmation zero prepared128 has p95+6.81% versus−3.29% initially. These opposite-direction, different-case tails are retained; neither repeats across these two runs. We do not keep rerunning until all sampled tails happen to be favorable, and do not assert a population-tail guarantee. All proof/decision comparisons, old-consumer first checks and source/driver hashes pass, and both launcher exits are0. Each run retains34,272 roundtrips per lane.

Thirteen focused tests include general complex rational annihilators, true/false outcomes, old prefix/product overflow before cancellation, valid complex cancellation, near32768-bit denominator and LCM fallback, current budget changes, and public one-shot/prepared paths. Full local suite:331 run,310 pass,21 optional environment skips. Independent source review verified the old fallback AST and guarded invariant; this is not external human review.

| Workload | Initial paired reduction | Confirmation | Initial p95 change | Confirmation p95 change |
|---|---:|---:|---:|---:|
| matrix/scalar/one-shot/8 | +0.87% | +0.89% | +0.99% | -1.99% |
| matrix/scalar/prepared/32 | +1.49% | +1.24% | -17.57% | -0.14% |
| matrix/scalar/prepared/128 | +0.35% | +1.26% | -6.11% | -5.08% |
| matrix/dense2/one-shot/8 | +5.49% | +8.12% | -4.64% | -11.72% |
| matrix/dense2/prepared/32 | +0.75% | +2.15% | -10.64% | -1.64% |
| matrix/dense2/prepared/128 | -0.26% | -0.03% | +1.29% | -3.55% |
| matrix/dense3/one-shot/8 | +23.05% | +25.48% | -14.12% | -33.61% |
| matrix/dense3/prepared/32 | +1.54% | +3.16% | -2.02% | +1.83% |
| matrix/dense3/prepared/128 | +0.58% | +1.20% | -0.91% | -7.08% |
| matrix/dense4/one-shot/8 | +27.41% | +30.83% | -26.21% | -26.89% |
| matrix/dense4/prepared/32 | +2.85% | +3.08% | +7.26% | -4.41% |
| matrix/dense4/prepared/128 | +0.83% | +1.22% | -2.75% | +2.02% |
| matrix/constant/one-shot/8 | +20.86% | +20.73% | -19.86% | -7.29% |
| matrix/constant/prepared/32 | +1.08% | +4.16% | -6.00% | -3.35% |
| matrix/constant/prepared/128 | +1.48% | +2.35% | -5.05% | -2.34% |
| matrix/zero/one-shot/8 | +28.43% | +29.18% | -38.20% | -29.76% |
| matrix/zero/prepared/32 | +3.49% | +3.74% | -3.52% | -16.54% |
| matrix/zero/prepared/128 | +0.59% | +1.02% | -3.29% | +6.81% |

### R11 declared diagnostic closed: retain adoption

Read-only inspection also found a dense4/prepared32 measured trial11 CPU-backed event of about+7.7ms in both initial runs. It was not called scheduling noise. The two additional runs were declared in advance at commitc591fd1: one R06/R06 null and one R11/R06 lane reversal, with the full18 cases and original conditions. Both complete exit0 with all equality/provenance checks passing.

The identical-source null itself produces p95+15.75% for dense4/prepared32,+7.30% for prepared128,+32.61% for dense3 one-shot and+19.92% for constant one-shot. Source-normalized reversed R11 has no p95 regression above5% (maximum+3.50%). Its dense4/prepared32 p95 is−3.93%, and the earlier trial11 event does not follow R11: CPU35.399ms versusR06 37.045ms. Target one-shot improvements repeat: dense3/4+24.79/+30.05%, constant+21.50%, zero+29.52%.

Under the predeclared source-following/null rule, retain R11 and close this finite diagnostic. The original CPU-backed events remain archived; this supports finite sampling/phase uncertainty, not a universal tail-safety or scheduler-only claim. No more identical reruns were selected to improve a summary. Reversed reductions were normalized per trial before the median.

## R07b: duplicate-only consumer cache admission — rejected

R07b adds an exact-built-in Biquad duplicate prepass. Unique rows immediately use the literal original factor routine; optional prepass allocation failure does likewise, without swallowing/retrying an arithmetic failure. The successful repeated-row loop is unchanged from R07. Ten focused tests and the full341-test suite (320pass,21optional skips) passed. Source comparison confirms the actual measurement baseline includes R11; no held matrix/parser candidates leaked into it.

The first r07b-duplicate-admission run overlapped an unrelated focused test lasting under0.08s because the coordinator did not clearly close a runtime window. It is retained and excluded from adoption evidence. Two later quiet37-case runs, one predeclared identical-source null, and one predeclared lane reversal all completed exit0 with exact proof/consumer agreement and stable source/driver hashes.

Repeat-section median gains remain substantial:19.50–65.40% in the quiet runs and20.06–64.43% reversed by source. The originally repeated butter2/0.3 p95+6.67/+7.00% becomes+1.82% reversed. However, other adverse tails recur by source without comparable null behavior, as shown below. **Reject R07b under the declared criterion; resolving just the original case is insufficient.** No more identical favorable-seeking runs are planned. The production verifier keeps its original factor routine.

| Case, sample p95 change | Quiet initial | Quiet confirmation | Reversed by source | Identical-source null |
|---|---:|---:|---:|---:|
| butter4/0.12 | +6.48% | −0.55% | +12.45% | +0.97% |
| butter12/0.3 | +17.63% | +3.36% | +11.87% | +0.36% |

These near-neutral-median but adverse-tail results do not establish a particular GC mechanism. They fail the agreed adoption test and remain recorded alongside the rejected large duplicate gains. A new integer de Casteljau hypothesis targets the independently measured Bernstein subdivision cost; it will start from the clean accepted source without this cache.

## R10a: integer 2×2 Gram norms — original-corpus gate passed, supplement pending

R10a isolates the reviewed integer Gram helper and2×2 norm branch from the earlier R10 prototype; the3×3/4×4 branch is restored literally from R06, so unmeasured R09 changes are excluded. Its actual comparator is adopted R11. With common denominatorD, integer column square sumsX,Y and complex inner productWr+iWi, it computes exactly trace=(X+Y)/(2D²) and radicand=((X−Y)²+4(Wr²+Wi²))/(4D⁴). Guards4B+8<=current exact cap and4bits(D)+2<=cap cover the old checked prefixes; guard/compiler/allocation failure uses original Fraction arithmetic. Both128-bit upper square roots and the checked eigenvalue sum are unchanged.

Two complete original18-case runs pass exact proof/consumer comparisons, source/driver stability and observed exit0. Dense prepared median reductions are9.05–15.30% then9.04–12.58%. All confirmation p95 changes are below5%; initial scalar one-shot+36.75% and dense2/prepared32+11.53% reverse to−3.37/−11.37%. Small adverse controls remain: confirmation scalar prepared128−0.49%, constant one-shot−1.14%. No every-case or tail guarantee is asserted. Eight focused tests and full339-test suite passed (318pass,21optional skips).

**Not yet adopted:** the earlier prospective scope also promised the distinct-component/norm supplement. A draft archive-index decision was marked adopted before this outstanding scope was noticed; it was corrected to pending before publication, with history retained, and no R10a source was pushed. The already declared full36-workload supplement is now required before completion. Its result will be added without replacing these initial observations.


### R10a supplementary gate completed: standalone rejected

The two predeclared 36-workload supplement runs (`r10a-distinct-supplement`, `r10a-supplement-confirm`) both complete with exit0, exact proof/decision agreement and stable pinned inputs. Distinct m2 prepared reductions are9.70–14.23% initially and11.35–13.11% in confirmation; repeated m2 prepared reductions are6.23–10.47%. However, the unchanged distinct-m4-d8/prepared32 path has p95+9.0879/+10.3704% and paired medians+1.4807/−1.6370%. Reject standalone R10a under the protected-case criterion; no source was adopted. The original two runs and both supplement runs now carry the rejected decision, retaining the earlier pending/draft decision history.

R09's separately reviewed square reuse removes repeated norm-square work on m3/m4. It remains unmeasured by itself. A prospective bundle may combine it with the integer m2 norm and other independently reviewed exact transformations; any result will be attributed to that bundle, not used to reclassify R10a as successful.

## R14: independent integer Bernstein subdivision — standalone rejected

The consumer represents the midpoint de Casteljau triangle with common scaled integers, then creates the same exact Fraction edges. Conservative bounds cover every old checked numerator, denominator and product, including prefixes before cancellation; failed admission uses the literal old splitter with untouched logical budget. Successful arithmetic charges the original n(n+1) work once after complete edge construction. Degree0/1 retain their old route. No producer receipt or producer arithmetic is trusted.

Eight focused tests, including all37 frozen public proofs, passed; full suite339 run,318 pass,21 optional skips. The two full37-case performance runs pass equality/provenance and observed exit0. Representative Bernstein paired reductions initially/confirmation: butter8/.02 33.59/32.94%, butter12/.02 43.89/42.58%, cheby8/.05 43.18/42.49%, ellip8 41.59/41.04%.

The attenuation04 p95 excess straddled5% (+4.967/+5.136%, CPU-backed95.64/95.85µs). The finite null+reversal was declared at bcaca643 before timing. That original case resolves (reversed+3.58%, null+4.60%), but other cases retain adverse source-following tails. All four runs and every observation are preserved. Reject the standalone candidate; no more identical attempts.

| Protected case, p95 change | Initial | Confirmation | Reversed by source | Null |
|---|---:|---:|---:|---:|
| iirpeak .49/10000 | +12.59% | +1.03% | +8.78% | −5.34% |
| unstable-canceled | −6.34% | +6.90% | +9.06% | −8.76% |

## R17: subdivision plus duplicate-only factor reuse — standalone composite rejected

This is a separately pinned combination of the reviewed R14 splitter and R07b consumer duplicate receipts, on adopted R11. Only the consumer hybrid verifier and two associated tests differ. Both components preserve independent reconstruction and original logical charges. The integrated suite349 run,328 pass,21 optional skips passed. Two new full37-case comparisons and the later declared null/reversal all complete exit0 with identical canonical proofs, consumer decisions and stable source/driver hashes.

Repeated attenuation2/4/8/16/32 median reductions are18.63/40.37/50.21/60.44/64.35% initially and19.52/37.58/51.37/60.04/65.88% in confirmation; Bernstein targets improve7–43%. No case exceeds5% p95 in both initial runs. Nevertheless compensating04 is+4.457/+5.216% with CPU-backed225.06/246.37µs excess; the finite diagnostic was predeclared at b9dd593 before execution instead of relying on threshold rounding. It resolves that case (reversed−16.228%, null+0.783%) but exposes other source-following adverse cases below. Reject this composite under the same full-case gate, despite large useful gains. This is not evidence for a specific GC/scheduler cause or a universal tail guarantee.

| Protected case, p95 change | Initial | Confirmation | Reversed by source | Null |
|---|---:|---:|---:|---:|
| hybrid/designed/butter-lowpass-2-0.3 | -0.126% | +8.146% | +12.111% | -1.485% |
| hybrid/designed/iirpeak-0.01-10000 | +8.345% | -1.286% | +11.684% | -6.447% |
| hybrid/tangent-one-ulp-below | +6.777% | +0.297% | +5.185% | -0.047% |

All isolated adverse samples are retained too: initial butter2/.12+7.98%, butter8/.3+9.05%, compensating-two+27.66%, strict-unity+8.42%, attenuation01+6.40%, tangent-above+7.50%; confirmation hidden-peak+10.67%; reversed attenuation02+17.83%. High-Q .49/10000 p95+4.35/+4.28% and near-neutral medians are disclosed, not called gains. The next direct-quadratic integer hypothesis addresses butter2 and iirpeak. Tangent-below has two sections and follows polynomial/Sturm arithmetic; it is not directly optimized by that hypothesis.

## Independent-host checkpoint of adopted R11

A separate Intel N100 host with Python3.12.3 ran the unchanged full18 matrix protocol against original4ecbace and adopted R11 source atc591fd1. All18 cases pass exact proof/consumer comparisons, source-map equality with the local snapshots and observed launcher exit0; runtime129.901s. The raw driver report, lossless archive, exact launcher argv/CWD/executable/timestamps/returncode and archive hash receipt are retained. This remote run was not launched by the local v2 bounded runner; no such manifest is invented. It is a checkpoint of R11, not later candidates. Do not pool different hosts' timing samples.

| Workload | Median paired reduction | Sample p95 change |
|---|---:|---:|
| matrix/scalar/one-shot/8 | +27.69% | -23.89% |
| matrix/scalar/prepared/32 | +25.84% | -17.33% |
| matrix/scalar/prepared/128 | +26.03% | -22.50% |
| matrix/dense2/one-shot/8 | +39.35% | -38.28% |
| matrix/dense2/prepared/32 | +34.92% | -33.50% |
| matrix/dense2/prepared/128 | +35.19% | -32.54% |
| matrix/dense3/one-shot/8 | +43.41% | -42.81% |
| matrix/dense3/prepared/32 | +36.59% | -37.67% |
| matrix/dense3/prepared/128 | +35.92% | -30.41% |
| matrix/dense4/one-shot/8 | +63.44% | -58.43% |
| matrix/dense4/prepared/32 | +52.22% | -51.43% |
| matrix/dense4/prepared/128 | +51.48% | -52.21% |
| matrix/constant/one-shot/8 | +21.45% | -21.58% |
| matrix/constant/prepared/32 | +31.15% | -31.50% |
| matrix/constant/prepared/128 | +33.62% | -33.99% |
| matrix/zero/one-shot/8 | +47.67% | -48.14% |
| matrix/zero/prepared/32 | +26.72% | -29.18% |
| matrix/zero/prepared/128 | +25.31% | -23.95% |

## Next declared composites (before their timing)

R18b combines R17's reviewed split/factor changes with R18's independently scaled direct quadratic. Its comparator remains actual adopted R11. Run the integrated suite and two complete original37-case comparisons, retain every outcome and apply the unchanged gate. Only report composite performance. The direct helper keeps the original64-work debit and literal Fraction fallback for excluded types; it does not alter Jury or multi-section polynomial arithmetic.

R20 combines R09/R10 producer norm work, R13 input Q factory, R15 independent norm checking, and R12/R16 binomial setup. Build from the actual R11 source map with exactly four matrix source files changed, merging only the R12 constant wrapper into R16's helper version and preserving R11 Horner. Run the integrated focused/full suite (including cap0, subnormals, caps1074/1075, rational recurrence and original arithmetic oracles), then two full original18 and two full supplement36 runs. Preserve cohorts separately and all first-proof checks with the old consumer. Gains belong to the bundle; failed R10a/R08 observations stay rejected. Any failure-driven ablation is a new source-pinned experiment. The frozen workload, timers, repeats and acceptance rule are unchanged.


## R18b: accepted independent integer hybrid bundle

R18b combines the separately reviewed splitter and duplicate-only factor receipts with independent direct-quadratic integer arithmetic. For exact Biquad and finite built-in float gamma, it scales the five binary64 coefficients and gamma to integers and constructs the same gap polynomial up to a strictly positive common denominator. Degree, endpoint signs and interior-vertex tests are unchanged. Conservative worst-case bounds fit the existing32768-bit policy. The original64-work debit remains before arithmetic; MemoryError after the debit propagates without retry. Excluded threshold types, subclasses and admission misses use the literal original Fraction helper. Jury is untouched and no producer helper/receipt supplies the consumer's result.

**Adopted after independent source/evidence review.** Full integrated suite357 run,336 pass,21 optional environment skips; observed exit0. Both complete original37-case comparisons against adopted R11 pass exact canonical proof/decision agreement, first baseline-consumer audits, stable source/fixture/driver maps and observed exit0. Each retains10,064 roundtrips per lane. Direct Butter/iirpeak median reductions are22.39–26.34%, repeated-section19.45–64.57%, and major Bernstein targets6.85–43.26% across the two runs. These are bundle results; rejected R07b/R14/R17 records remain rejected.

No protected case has repeated p95>5% or the previous near-threshold pattern. Isolated confirmation tails remain: butter4/.3+5.989% after initial−6.513%, compensating04+10.062% after+1.418%. The latter has adverse medians−1.173/−1.120%; tangent-above has−1.564/−3.148%. These are disclosed, not called zero overhead or universal nonregression. Tangent-below p95−7.936/+3.223% is empirically protected here but its multi-section arithmetic is unchanged. No further identical favorable-seeking run is planned.

| Case | Initial paired reduction | Confirmation | Initial p95 change | Confirmation p95 change |
|---|---:|---:|---:|---:|
| hybrid/designed/butter-lowpass-2-0.02 | +24.04% | +25.46% | -21.75% | -25.73% |
| hybrid/designed/butter-lowpass-2-0.12 | +25.08% | +24.49% | -26.58% | -23.73% |
| hybrid/designed/butter-lowpass-2-0.3 | +26.34% | +25.33% | -23.97% | -27.73% |
| hybrid/designed/butter-lowpass-4-0.02 | +4.05% | +4.20% | -0.99% | -2.72% |
| hybrid/designed/butter-lowpass-4-0.12 | +4.31% | +3.46% | -0.49% | -6.84% |
| hybrid/designed/butter-lowpass-4-0.3 | +4.60% | +2.71% | -6.51% | +5.99% |
| hybrid/designed/butter-lowpass-8-0.02 | +33.54% | +32.64% | -29.66% | -42.29% |
| hybrid/designed/butter-lowpass-8-0.12 | +18.00% | +18.06% | -17.37% | -10.76% |
| hybrid/designed/butter-lowpass-8-0.3 | +8.59% | +6.85% | -17.40% | -7.80% |
| hybrid/designed/butter-lowpass-12-0.02 | +42.99% | +43.26% | -41.22% | -41.61% |
| hybrid/designed/butter-lowpass-12-0.12 | +28.52% | +28.30% | -25.31% | -25.64% |
| hybrid/designed/butter-lowpass-12-0.3 | +18.03% | +16.90% | -15.22% | -6.62% |
| hybrid/designed/cheby1-lowpass-4-0.05 | +27.83% | +25.82% | -24.82% | -21.52% |
| hybrid/designed/cheby1-lowpass-4-0.2 | +24.02% | +20.45% | -27.23% | -21.74% |
| hybrid/designed/cheby1-lowpass-8-0.05 | +43.13% | +42.40% | -43.97% | -44.12% |
| hybrid/designed/cheby1-lowpass-8-0.2 | +37.47% | +37.11% | -37.10% | -34.51% |
| hybrid/designed/ellip-lowpass-4 | +21.77% | +18.30% | -17.40% | -15.88% |
| hybrid/designed/ellip-lowpass-8 | +41.87% | +41.19% | -39.62% | -35.14% |
| hybrid/designed/iirpeak-0.01-100 | +25.68% | +24.34% | -28.05% | -17.87% |
| hybrid/designed/iirpeak-0.49-100 | +24.66% | +22.39% | -24.22% | -29.23% |
| hybrid/designed/iirpeak-0.01-10000 | +24.73% | +24.08% | -26.69% | -25.26% |
| hybrid/designed/iirpeak-0.49-10000 | +24.15% | +24.19% | -0.23% | -26.82% |
| hybrid/designed/hidden-peak-adversarial | +21.15% | +20.83% | -17.58% | -16.00% |
| hybrid/designed/compensating-two-sections | -0.15% | -0.79% | -5.39% | +0.94% |
| hybrid/designed/strict-unity-boundary | +17.82% | +17.81% | -17.32% | -17.55% |
| hybrid/attenuation-01 | +20.75% | +19.73% | -19.22% | -23.36% |
| hybrid/attenuation-02 | +20.26% | +19.45% | -21.69% | -16.02% |
| hybrid/attenuation-04 | +38.44% | +37.47% | -41.38% | -36.56% |
| hybrid/attenuation-08 | +51.66% | +51.40% | -52.38% | -50.63% |
| hybrid/attenuation-16 | +59.47% | +59.50% | -57.93% | -59.56% |
| hybrid/attenuation-32 | +64.57% | +64.36% | -64.18% | -62.48% |
| hybrid/compensating-04 | -1.17% | -1.12% | +1.42% | +10.06% |
| hybrid/tangent-equality | -1.59% | -0.68% | +3.73% | +2.36% |
| hybrid/tangent-one-ulp-above | -1.56% | -3.15% | -0.51% | -2.01% |
| hybrid/tangent-one-ulp-below | +1.54% | -0.72% | -7.94% | +3.22% |
| hybrid/exact-unity | +19.90% | +20.41% | -21.08% | -17.25% |
| hybrid/unstable-canceled | -2.35% | +0.85% | -6.43% | -2.92% |

### R20 integration correction before performance timing

The first R20 full suite ran385 tests and found one obsolete R04 optimization-admission assertion; its exit1 log is retained. With c=1/17,q=w+1/17,degree1 and cap8, all old checked intermediates fit, while R04's artificial denominator product caused an optional miss. R16's shared denominator17 safely admits the exact same result. The test is strengthened to prove the integer result equals the literal Fraction oracle and closed form at cap8, successful fallback at cap5, and actual old/wrapper budget refusal at cap4. The original actual32768-bit miss and intermediate-overflow sweeps remain. All four production source hashes are unchanged. The initial test version is preserved with its failure record.

Before R20 timing, rebase its otherwise unmeasured clone onto now-adopted R18b by copying the exact hybrid source and three tests; no matrix source, workload or timing condition changes. R20 still has exactly four matrix source changes relative to this actual comparator, plus six new tests and the strengthened existing test. Repeat the integrated suite against this final composition. The prospective two original18 and two supplement36 runs now use R18b as baseline, with identical R11 matrix source. This adjustment prevents a future branch from dropping the accepted hybrid changes.


## R20: reviewed matrix bundle — standalone rejected

R20 combines producer norm-square reuse and integer2×2 Gram arithmetic, the input Q factory, independent consumer integer2×2 principal-minor checks, and constant/integer-power binomial setup. Each consumer transformation reconstructs its result independently. The final source map inherits adopted R18b hybrid code exactly and changes only four matrix source files. Six focused test modules plus the strengthened older admission test are included. Final integrated suite411 run,390 pass,21 optional skips, observed exit0; the earlier385-test failure and original test version remain recorded above.

All four predeclared performance runs complete with equality/provenance checks passing and observed exit0: two original18-case runs and two separate supplement36-case runs. No workload or timer changed. General dense original medians improve20.94–28.87% initially and23.77–29.59% in confirmation. However, original constant/prepared128 has median−2.99/−0.43% and p95+6.06/+16.65%. **Reject the standalone bundle under the protected-case rule.** Do not retroactively adopt R10a, R13 or any component from these composite gains; do not add identical favorable-seeking runs.

| Original workload | Initial paired reduction | Confirmation | Initial p95 change | Confirmation p95 change |
|---|---:|---:|---:|---:|
| matrix/scalar/one-shot/8 | +13.15% | +14.57% | -11.43% | -40.63% |
| matrix/scalar/prepared/32 | +5.99% | +4.95% | -7.10% | -3.11% |
| matrix/scalar/prepared/128 | +4.83% | +4.76% | -2.62% | -4.40% |
| matrix/dense2/one-shot/8 | +23.52% | +23.89% | -21.90% | -23.07% |
| matrix/dense2/prepared/32 | +24.34% | +24.37% | -24.13% | -24.22% |
| matrix/dense2/prepared/128 | +25.42% | +24.85% | -27.15% | -24.68% |
| matrix/dense3/one-shot/8 | +20.94% | +23.77% | -17.46% | -5.80% |
| matrix/dense3/prepared/32 | +27.78% | +28.57% | -27.52% | -28.32% |
| matrix/dense3/prepared/128 | +28.87% | +29.59% | -14.70% | -32.86% |
| matrix/dense4/one-shot/8 | +24.34% | +24.30% | -25.83% | -29.84% |
| matrix/dense4/prepared/32 | +27.27% | +26.60% | -24.69% | -27.00% |
| matrix/dense4/prepared/128 | +27.28% | +28.24% | -25.53% | -26.61% |
| matrix/constant/one-shot/8 | +6.28% | +3.85% | -7.72% | -11.31% |
| matrix/constant/prepared/32 | -0.62% | +1.85% | +0.27% | +0.14% |
| matrix/constant/prepared/128 | -2.99% | -0.43% | +6.06% | +16.65% |
| matrix/zero/one-shot/8 | +18.32% | +18.10% | -12.40% | -19.54% |
| matrix/zero/prepared/32 | +17.01% | +16.13% | -19.10% | -15.48% |
| matrix/zero/prepared/128 | +17.51% | +18.56% | -15.39% | -18.66% |

The full supplementary data are retained independently below. Initial repeat-tail-m4-d8 one-shot has an isolated p95+10.14%; all first-run supplement paired medians are positive (+0.03 to+28.73%). Regardless of supplementary outcomes, the repeated original constant gate blocks this candidate.

| Supplement workload | Initial paired reduction | Confirmation | Initial p95 change | Confirmation p95 change |
|---|---:|---:|---:|---:|
| matrix/distinct-m1-d0/one-shot/8 | +4.76% | +4.60% | -3.85% | -4.92% |
| matrix/distinct-m1-d0/prepared/32 | +1.06% | +1.76% | -2.14% | -2.64% |
| matrix/distinct-m1-d0/prepared/128 | +1.51% | +2.14% | -1.09% | -3.28% |
| matrix/distinct-m1-d1/one-shot/8 | +3.58% | +4.33% | -2.44% | -14.61% |
| matrix/distinct-m1-d1/prepared/32 | +0.55% | +0.58% | -7.28% | -30.36% |
| matrix/distinct-m1-d1/prepared/128 | +0.03% | +0.27% | -1.44% | -1.70% |
| matrix/distinct-m2-d8/one-shot/8 | +26.40% | +25.41% | -25.43% | -9.95% |
| matrix/distinct-m2-d8/prepared/32 | +28.73% | +29.40% | -31.67% | -32.90% |
| matrix/distinct-m2-d8/prepared/128 | +28.26% | +29.97% | -29.14% | -32.54% |
| matrix/distinct-m2-d16/one-shot/8 | +25.24% | +25.36% | -22.51% | -23.48% |
| matrix/distinct-m2-d16/prepared/32 | +23.47% | +24.14% | -20.89% | -20.99% |
| matrix/distinct-m2-d16/prepared/128 | +23.87% | +24.41% | -23.45% | -23.07% |
| matrix/distinct-m3-d4/one-shot/8 | +9.28% | +9.84% | -10.12% | -7.62% |
| matrix/distinct-m3-d4/prepared/32 | +8.47% | +10.34% | -19.77% | -11.61% |
| matrix/distinct-m3-d4/prepared/128 | +8.23% | +8.19% | -7.32% | -13.71% |
| matrix/distinct-m3-d8/one-shot/8 | +10.32% | +10.72% | -2.94% | -12.38% |
| matrix/distinct-m3-d8/prepared/32 | +8.51% | +9.58% | -1.89% | -13.39% |
| matrix/distinct-m3-d8/prepared/128 | +8.93% | +9.14% | -14.61% | -7.63% |
| matrix/distinct-m4-d4/one-shot/8 | +10.18% | +9.22% | -11.80% | -1.51% |
| matrix/distinct-m4-d4/prepared/32 | +7.62% | +8.20% | -6.38% | -15.79% |
| matrix/distinct-m4-d4/prepared/128 | +8.30% | +8.60% | -10.92% | -7.03% |
| matrix/distinct-m4-d8/one-shot/8 | +10.10% | +10.06% | -11.59% | -12.11% |
| matrix/distinct-m4-d8/prepared/32 | +8.18% | +6.93% | -1.65% | -7.55% |
| matrix/distinct-m4-d8/prepared/128 | +7.10% | +6.61% | -8.35% | -7.37% |
| matrix/repeat-first-m2-d16/one-shot/8 | +23.63% | +25.03% | -25.37% | -23.01% |
| matrix/repeat-first-m2-d16/prepared/32 | +23.36% | +25.02% | -31.22% | -19.49% |
| matrix/repeat-first-m2-d16/prepared/128 | +24.72% | +24.75% | -25.30% | -23.41% |
| matrix/repeat-tail-m2-d16/one-shot/8 | +19.33% | +20.61% | -21.58% | -21.41% |
| matrix/repeat-tail-m2-d16/prepared/32 | +21.34% | +21.39% | -8.05% | -5.90% |
| matrix/repeat-tail-m2-d16/prepared/128 | +20.34% | +19.47% | -27.45% | -16.83% |
| matrix/repeat-first-m4-d8/one-shot/8 | +9.87% | +12.19% | -22.65% | -21.20% |
| matrix/repeat-first-m4-d8/prepared/32 | +8.14% | +9.25% | -7.52% | -7.84% |
| matrix/repeat-first-m4-d8/prepared/128 | +8.07% | +8.46% | -8.80% | -8.08% |
| matrix/repeat-tail-m4-d8/one-shot/8 | +9.42% | +9.47% | +10.14% | +3.94% |
| matrix/repeat-tail-m4-d8/prepared/32 | +6.61% | +8.17% | -6.39% | -13.19% |
| matrix/repeat-tail-m4-d8/prepared/128 | +6.62% | +6.98% | -5.28% | -9.15% |

### Prototype validation provenance

Standalone R09/R10b/R12/R13/R15/R16/R18 source patches are retained as reviewed, unmeasured prototypes; they do not establish isolated speed effects. Their corresponding focused logs remain available. R13's earlier full349-test suite used provisional R10a+R11; it is not the R20 final composition. R16's private list-q compatibility issue was found and fixed during static review before its focused run; no timed result was discarded. R20's integration caught and strengthened the older conservative-admission assertion rather than suppressing a real arithmetic refusal. These pre-benchmark validation logs are not represented as pre/post-hashed performance manifests.

### Next declared experiments

R19 is an independent integer expansion of multi-section consumer polynomials, on adopted R18b. Exact built-in admission and sufficient cap/work guards prove all original prefix checks fit before entering the new route; sequential row order, trimmed lengths, zero-term work, final exact polynomial and Jury metadata are retained. Literal original Fraction fallback handles misses. After independent source review and the integrated suite, run two full37-case original comparisons against R18b under the unchanged gate. No component of the rejected R20 matrix bundle is included.

R20b will test the input-factory hypothesis by restoring the exact adopted parser from R20 and omitting only its unadopted factory-specific test, retaining all other reviewed matrix improvements and original input tests. The original constant path also changes R12's once-per-batch setup, so this ablation does not presume that R13 caused every earlier tail. Use the actual adopted baseline, preserve exactly its unrelated hybrid changes, run the integrated suite and two full18 plus two full36 matrix comparisons, and attribute any gain to the resulting bundle. No performance threshold/population/timer change is planned.

R21 raw coefficient design remains prospective: initial R20 dense4/prepared128 profile still spends0.135/0.389s (34.7%) parsing coefficients, while its input-Q factory accounts for only0.008s. Avoiding intermediate Fraction/Q objects may remove structural work; merely retuning bound checks has insufficient measured scope. Any implementation must preserve an owned snapshot and original accepted-value semantics when a later report hook mutates caller input or lowers caps, with independent producer/consumer scaling and original parser fallback. Degree0 requires final Q/Fraction values and will retain the original route. No R21 speedup is claimed from profiles.

Adopted R18b main CI and additional audits completed successfully, including native/platform jobs: [CI](https://github.com/dextune/dexted-dsp/actions/runs/46287083519), [engineering audit](https://github.com/dextune/dexted-dsp/actions/runs/46287083463), [competitive reproducibility](https://github.com/dextune/dexted-dsp/actions/runs/46287083471). This is validation, not a new public superiority or release-qualification claim.

R19 pre-benchmark validation completed: full365 tests,344 pass,21 optional skips, observed exit0. Independent source/test audit approved source `e95d8c8d93e9eebc40cab26a2764dc51619e8bed85c137de71c43f75d22aa88b`; exact original fallback and all other R18b definitions are retained. The candidate patch and suite log are archived before its timing.


### R19 original comparisons: substantial gains, unchanged-path tail pending

Both full37 runs pass equality/provenance and observed exit0. Compensating-two median reductions are32.909/31.049%, compensating04 41.133/39.857%, tangent-equality17.134/16.073%, tangent-above13.358/14.061%, tangent-below13.795/13.188%. The unchanged direct iirpeak .49/100 path nevertheless has wall p95+18.361/+27.424% and CPU p95+18.381/+28.724%, with medians+1.886/−2.338%. The largest extra CPU shifts from trial4 (+2.055ms) to trial19 (+1.302ms); both lanes have12,034 profile calls. This does not establish a scheduler/GC cause or a stable arithmetic slowdown. Keep R19 pending for the exact finite full37 null/reversal declared in the protocol before timing. Inspect every case, preserve all observations, and close afterward without extra identical attempts.

R20b pre-benchmark suite401 run,380 pass,21 optional skips completed with observed exit0. Relative to R18b it has exactly three matrix source changes, five new tests and the strengthened existing guard test. Its input parser is the exact adopted original. This tests the input-factory hypothesis without asserting sole causality: R12 also changes constant setup, and the norm functions' surrounding local-frame sizes differ even where n1 arithmetic is unchanged. The candidate patch and suite are retained before any performance timing.


### R19 finite diagnostic closed: adopted

Both declared full37 diagnostic runs complete with equality/provenance checks passing and observed exit0. The earlier iirpeak .49/100 concern does not follow the source in reversal: wall p95+0.197%, CPU+0.209%, versus null+0.799%, after original+18.361/+27.424%. None of the original/confirmation cases above5% remains above5% in source-normalized reversal. All six null tails above5% and the isolated reverse tails remain: butter2/.12+5.006% (null+4.231%) and iirpeak .01/100+9.405% (null−3.826%, median−3.642%). This is finite phase/sampling evidence; no scheduler-only cause or universal tail guarantee is asserted.

**Adopt R19** under the predeclared source-following/null rule, following independent source/evidence review and full365-test validation (344pass,21optional skips). Close this diagnostic with no further identical runs. Multi-section targets retain approximately13–41% median reductions in the two original comparisons; all source-normalized reverse paired reductions below are computed trial by trial before taking their median. Small adverse untouched controls remain visible. Existing R18b changes are preserved; the rejected R20 matrix bundle remains excluded.

| Case | Initial median reduction | Confirmation | Reversed by source | Initial p95 change | Confirmation p95 change | Reversed p95 change |
|---|---:|---:|---:|---:|---:|---:|
| hybrid/designed/butter-lowpass-2-0.02 | +0.31% | -0.94% | +2.90% | -7.22% | +8.15% | -2.53% |
| hybrid/designed/butter-lowpass-2-0.12 | +0.03% | -1.55% | +0.10% | +3.43% | -1.73% | +5.01% |
| hybrid/designed/butter-lowpass-2-0.3 | +1.47% | -0.22% | +1.84% | -0.95% | +2.60% | +0.44% |
| hybrid/designed/butter-lowpass-4-0.02 | +25.53% | +24.13% | +24.67% | -22.86% | -21.10% | -15.19% |
| hybrid/designed/butter-lowpass-4-0.12 | +23.39% | +24.45% | +25.42% | -24.01% | -28.75% | -23.72% |
| hybrid/designed/butter-lowpass-4-0.3 | +25.25% | +23.29% | +24.98% | -26.93% | -21.89% | -21.24% |
| hybrid/designed/butter-lowpass-8-0.02 | +21.76% | +21.08% | +22.71% | -25.23% | -23.78% | -20.33% |
| hybrid/designed/butter-lowpass-8-0.12 | +25.53% | +26.47% | +27.74% | -26.46% | -29.33% | -24.57% |
| hybrid/designed/butter-lowpass-8-0.3 | +28.70% | +28.31% | +30.23% | -30.91% | -28.73% | -30.02% |
| hybrid/designed/butter-lowpass-12-0.02 | +23.38% | +24.03% | +24.71% | -21.94% | -18.33% | -22.69% |
| hybrid/designed/butter-lowpass-12-0.12 | +27.91% | +28.83% | +28.21% | -26.69% | -30.28% | -27.31% |
| hybrid/designed/butter-lowpass-12-0.3 | +29.42% | +30.14% | +31.10% | -27.87% | -26.14% | -28.81% |
| hybrid/designed/cheby1-lowpass-4-0.05 | +14.35% | +18.29% | +16.94% | +3.79% | -23.89% | -16.28% |
| hybrid/designed/cheby1-lowpass-4-0.2 | +17.41% | +19.09% | +17.95% | -0.31% | -18.43% | -2.30% |
| hybrid/designed/cheby1-lowpass-8-0.05 | +18.99% | +17.96% | +19.29% | -19.30% | -17.71% | -18.32% |
| hybrid/designed/cheby1-lowpass-8-0.2 | +21.28% | +21.05% | +21.34% | -29.51% | -20.65% | -12.17% |
| hybrid/designed/ellip-lowpass-4 | +20.46% | +19.87% | +21.27% | -30.42% | -16.61% | -20.88% |
| hybrid/designed/ellip-lowpass-8 | +20.20% | +20.63% | +21.16% | -10.95% | -20.51% | -16.81% |
| hybrid/designed/iirpeak-0.01-100 | +0.20% | +2.27% | -3.64% | +2.19% | -4.72% | +9.40% |
| hybrid/designed/iirpeak-0.49-100 | +1.89% | -2.34% | +1.01% | +18.36% | +27.42% | +0.20% |
| hybrid/designed/iirpeak-0.01-10000 | -0.70% | +0.27% | +0.23% | -0.11% | -0.21% | -1.51% |
| hybrid/designed/iirpeak-0.49-10000 | +0.87% | -1.62% | +0.41% | -3.32% | +2.57% | +0.36% |
| hybrid/designed/hidden-peak-adversarial | +0.36% | -1.54% | +0.36% | -7.38% | -1.20% | -0.37% |
| hybrid/designed/compensating-two-sections | +32.91% | +31.05% | +33.30% | -32.92% | -31.64% | -35.00% |
| hybrid/designed/strict-unity-boundary | +2.05% | +0.26% | +4.09% | -5.00% | -1.33% | -4.63% |
| hybrid/attenuation-01 | -3.28% | +0.14% | -1.06% | -4.50% | +6.79% | +0.44% |
| hybrid/attenuation-02 | -0.96% | -1.43% | +0.49% | -1.06% | -1.43% | -3.64% |
| hybrid/attenuation-04 | -1.48% | -0.24% | +0.34% | -0.07% | +12.23% | -0.21% |
| hybrid/attenuation-08 | +0.54% | +1.19% | +1.57% | -3.06% | -5.31% | -0.38% |
| hybrid/attenuation-16 | -1.61% | -0.58% | +1.56% | -1.71% | -3.09% | -0.92% |
| hybrid/attenuation-32 | +0.13% | +0.12% | +0.25% | -1.73% | +1.31% | +0.41% |
| hybrid/compensating-04 | +41.13% | +39.86% | +40.46% | -42.45% | -40.96% | -40.51% |
| hybrid/tangent-equality | +17.13% | +16.07% | +17.47% | -17.02% | -15.37% | -17.01% |
| hybrid/tangent-one-ulp-above | +13.36% | +14.06% | +15.01% | -16.03% | -11.11% | -14.43% |
| hybrid/tangent-one-ulp-below | +13.80% | +13.19% | +16.87% | -15.15% | -11.26% | -17.87% |
| hybrid/exact-unity | -2.46% | -1.43% | -0.30% | -3.33% | +7.06% | -0.95% |
| hybrid/unstable-canceled | -0.24% | -0.84% | +5.55% | +2.46% | +0.17% | -20.07% |

Before the as-yet unmeasured R20b matrix ablation, integrate the exact newly adopted R19 hybrid source/test into a new candidate snapshot, preserving the original R18b-based prototype and401-test log. Repeat the integrated suite. Its actual comparator will be R19, with unchanged matrix source relative to the earlier R18b comparator; only the same three reviewed matrix files and their tests differ. The predeclared two original18/two supplement36 workloads, timers and acceptance rule remain unchanged.


## R20b: restore original input parser — standalone ablation rejected

The runtime snapshot inherits adopted R19 exactly and changes only the three reviewed matrix modules plus five new tests and the strengthened existing guard test. Final integrated suite409 run,388 pass,21 optional skips, observed exit0. The earlier R18b-based prototype401-test result remains separate and preserved. All four planned comparisons complete with exact proof/decision agreement, stable source/driver inputs and observed exit0.

The original constant/prepared128 problem does not repeat: medians−0.131/+0.622%, p95+1.739/−6.570%. Dense original median reductions remain18.35–27.04%. This supports continuing without the input factory; it does not isolate the cause of every earlier timing event or assign its speed cost across different runs.

**Reject the standalone ablation** because two protected supplementary tails repeat: repeat-tail-m2-d16/prepared32 p95+9.737/+31.848% despite medians+14.914/+16.273%, and repeat-tail-m4-d8/one-shot p95+8.643/+5.415% despite medians+5.985/+6.425%. No additional identical runs are planned. Original zero/prepared32+11.418% and confirmation scalar/prepared128+5.595% are isolated, with no repeated/near-threshold original cases; all observations remain. The supplementary degree1 initial tails resolve in confirmation, but resolving one control is insufficient for adoption.

| Original workload | Initial paired reduction | Confirmation | Initial p95 change | Confirmation p95 change |
|---|---:|---:|---:|---:|
| matrix/scalar/one-shot/8 | +12.30% | +14.25% | -13.19% | -16.70% |
| matrix/scalar/prepared/32 | +1.37% | +0.41% | -1.09% | -6.33% |
| matrix/scalar/prepared/128 | +1.73% | -0.88% | -3.33% | +5.60% |
| matrix/dense2/one-shot/8 | +19.26% | +19.67% | -15.46% | -38.57% |
| matrix/dense2/prepared/32 | +20.02% | +19.36% | -21.00% | -22.07% |
| matrix/dense2/prepared/128 | +19.83% | +19.25% | -17.87% | -25.26% |
| matrix/dense3/one-shot/8 | +20.29% | +18.35% | -20.47% | -19.85% |
| matrix/dense3/prepared/32 | +26.09% | +24.81% | -25.07% | -21.25% |
| matrix/dense3/prepared/128 | +27.04% | +26.10% | -21.82% | -25.51% |
| matrix/dense4/one-shot/8 | +23.06% | +21.86% | -28.78% | -17.76% |
| matrix/dense4/prepared/32 | +24.19% | +21.93% | -23.86% | -19.67% |
| matrix/dense4/prepared/128 | +24.41% | +23.16% | -23.82% | -24.63% |
| matrix/constant/one-shot/8 | +4.84% | +3.43% | -4.78% | -1.84% |
| matrix/constant/prepared/32 | +0.90% | +0.50% | -0.33% | -1.83% |
| matrix/constant/prepared/128 | -0.13% | +0.62% | +1.74% | -6.57% |
| matrix/zero/one-shot/8 | +14.78% | +16.32% | -14.78% | -18.16% |
| matrix/zero/prepared/32 | +12.00% | +10.80% | +11.42% | -12.13% |
| matrix/zero/prepared/128 | +11.19% | +10.33% | -12.72% | -12.42% |

| Supplement workload | Initial paired reduction | Confirmation | Initial p95 change | Confirmation p95 change |
|---|---:|---:|---:|---:|
| matrix/distinct-m1-d0/one-shot/8 | +2.89% | +2.87% | -6.87% | +7.44% |
| matrix/distinct-m1-d0/prepared/32 | -0.69% | +0.61% | -0.44% | +6.44% |
| matrix/distinct-m1-d0/prepared/128 | +0.27% | +0.05% | -0.83% | -0.90% |
| matrix/distinct-m1-d1/one-shot/8 | +3.17% | +1.73% | -6.66% | +4.45% |
| matrix/distinct-m1-d1/prepared/32 | -0.41% | -0.53% | +5.29% | -1.16% |
| matrix/distinct-m1-d1/prepared/128 | +0.02% | -0.05% | +20.51% | +0.60% |
| matrix/distinct-m2-d8/one-shot/8 | +22.60% | +22.29% | -17.80% | -28.08% |
| matrix/distinct-m2-d8/prepared/32 | +25.05% | +24.19% | -25.48% | -24.79% |
| matrix/distinct-m2-d8/prepared/128 | +25.56% | +24.60% | -22.29% | -28.66% |
| matrix/distinct-m2-d16/one-shot/8 | +21.38% | +22.08% | -22.49% | -20.92% |
| matrix/distinct-m2-d16/prepared/32 | +18.49% | +18.58% | -20.60% | -18.68% |
| matrix/distinct-m2-d16/prepared/128 | +19.61% | +18.90% | -18.15% | -20.02% |
| matrix/distinct-m3-d4/one-shot/8 | +7.09% | +5.27% | -11.88% | -3.57% |
| matrix/distinct-m3-d4/prepared/32 | +6.00% | +6.56% | +1.74% | -2.78% |
| matrix/distinct-m3-d4/prepared/128 | +4.32% | +4.64% | +0.54% | -5.49% |
| matrix/distinct-m3-d8/one-shot/8 | +7.68% | +7.92% | -7.93% | -6.90% |
| matrix/distinct-m3-d8/prepared/32 | +3.80% | +4.71% | -3.55% | -8.44% |
| matrix/distinct-m3-d8/prepared/128 | +4.75% | +4.18% | -4.27% | -4.41% |
| matrix/distinct-m4-d4/one-shot/8 | +6.64% | +4.97% | -4.66% | -11.46% |
| matrix/distinct-m4-d4/prepared/32 | +3.83% | +4.05% | +0.91% | -5.31% |
| matrix/distinct-m4-d4/prepared/128 | +3.20% | +3.51% | -0.24% | -6.59% |
| matrix/distinct-m4-d8/one-shot/8 | +7.32% | +5.94% | -4.71% | -6.50% |
| matrix/distinct-m4-d8/prepared/32 | +3.36% | +3.16% | -5.73% | -2.38% |
| matrix/distinct-m4-d8/prepared/128 | +3.26% | +2.93% | -3.25% | -3.09% |
| matrix/repeat-first-m2-d16/one-shot/8 | +21.47% | +21.26% | -24.84% | -18.54% |
| matrix/repeat-first-m2-d16/prepared/32 | +20.11% | +18.73% | -29.40% | -18.19% |
| matrix/repeat-first-m2-d16/prepared/128 | +19.35% | +18.84% | -20.08% | -15.97% |
| matrix/repeat-tail-m2-d16/one-shot/8 | +18.88% | +18.59% | -18.15% | -17.21% |
| matrix/repeat-tail-m2-d16/prepared/32 | +14.91% | +16.27% | +9.74% | +31.85% |
| matrix/repeat-tail-m2-d16/prepared/128 | +15.34% | +15.18% | -15.90% | -13.45% |
| matrix/repeat-first-m4-d8/one-shot/8 | +6.93% | +6.88% | -3.81% | -6.05% |
| matrix/repeat-first-m4-d8/prepared/32 | +2.91% | +3.68% | -1.47% | -3.19% |
| matrix/repeat-first-m4-d8/prepared/128 | +3.20% | +3.39% | -6.18% | -2.13% |
| matrix/repeat-tail-m4-d8/one-shot/8 | +5.99% | +6.42% | +8.64% | +5.41% |
| matrix/repeat-tail-m4-d8/prepared/32 | +2.54% | +3.79% | -0.84% | -1.99% |
| matrix/repeat-tail-m4-d8/prepared/128 | +3.18% | +3.00% | -3.37% | -4.48% |

## R22 endpoint and remainder bundle: declared before timing

R19 profiles retain material tangent-control costs in remainder construction (approximately14–20% of profiled roundtrip time) and endpoint evaluation (approximately18–20%). R22 changes only these independent consumer helpers. Exact Fraction endpoints x=±1 use one bounded common denominator and checked-prefix bounds, charging exactly2n original operations. Unit-leading-divisor remainders use positive-denominator integer elimination, rescaling untouched coefficients and preserving degree drops, zero terms, normalization sign and exact logical work. The whole `_sturm` function is unchanged. Both literal old Fraction helpers remain for unsupported inputs, conservative bound/work misses and optional allocation failures; final debits are outside optional exception handling.

Independent proof/source/test audit approved source `f1838c03a8f8e52d8727c9c1ceb2b16004f8c9db3cf8f1f6bc5628b4928ce153` and test `c2c28a3e4e0c386cc43b535a80f905afdf7b015d4aaf17b7b203bcf8581d13b8`. Full integrated suite377 run,356 pass,21 optional skips, observed exit0, including12 new tests for exact oracles, signs, cap/work boundaries, pre-cancellation refusal, normalized output, allocation faults and all37 frozen proofs. Run exactly two complete original37 comparisons against actual adopted R19 under the unchanged gate and report only bundle gains.

R21 remains a separate prospective matrix composite: reviewed R20b arithmetic plus a new owned raw-coefficient route, compared against the actual adopted source. Its generic/constant-degree route is the exact original parser, without R13. Before timing, validate its final source and integration; run two original18 and two supplement36 comparisons, preserve old-consumer first checks and all outcomes. Failed R20/R20b records remain rejected; a successful future composite will not retroactively qualify them.

R19 main CI completed successfully, including native/platform jobs: [CI](https://github.com/dextune/dexted-dsp/actions/runs/46289766246), [engineering audit](https://github.com/dextune/dexted-dsp/actions/runs/46289766195), [competitive reproducibility](https://github.com/dextune/dexted-dsp/actions/runs/46289766210). The separate N100 clone was updated by fast-forward after its existing checkpoint files were preserved and their restored hashes verified; no remote benchmark data was overwritten.


### R22 first measurement: diagnostic only because launcher exit is unavailable

The complete first37-case raw report passes equality/provenance checks and shows tangent-equality/above/below median reductions19.520/23.529/21.940%. However, the execution service returned `Unknown process id 83561` when the launcher was polled, so its actual exit status is unknown. Preserve this report losslessly as diagnostic only, with no invented exit0 or v2 manifest. This is an execution-recording failure, not discarded unfavorable timing.

Before further timing, the protocol declares the originally planned confirmation plus exactly one additional recorded-exit recovery run. A passive launcher now persists the actual child returncode without changing the benchmark driver/inputs/timing/resource settings. Its focused bookkeeping checks verify child0, child3 and refusal to overwrite existing receipts/logs; the validation log is retained. Require both new full37 reports and observed exits for adoption, keeping the first report and all later adverse results.


### R22 recorded-exit comparisons: target gains repeat, tail diagnosis pending

The planned confirmation and single declared recovery run both complete all37 cases with exact proof/decision agreement, stable source/driver maps, actual child exit0 in durable receipts and tool-observed exit0. Receipt argv/CWD, wrapper-before/after hashes and stdout hashes were checked before archival. Tangent-equality/above/below medians improve20.649/20.798/23.486% then19.221/19.900/19.071% against R19.

Keep R22 pending: butter8/.12 p95+11.942/+10.609% repeats with medians+0.160/+0.011%; attenuation08 has+5.543/+12.972% with medians+0.260/−0.449%. The full37 null/reversal is predeclared before execution. All isolated tails remain too: confirmation strict-unity+7.760%, attenuation02+13.693%, exact-unity+5.045%; recovery butter2/.12+10.928%, butter4/.02+8.450%, ellip4+5.707%. The unknown-exit first report remains diagnostic and is not substituted for either required recorded-exit comparison.


### R22 finite diagnostic closed: standalone rejected

Both declared full37 diagnostic runs complete with passed equality/provenance and durable observed child exit0. Receipt command/CWD, source-wrapper hashes and stdout hashes were checked. The original butter8/.12 concern resolves (reversed p95+1.239%, null+6.100%); attenuation08 resolves too (−11.687%, null−1.314%). However, attenuation02 has p95+13.693% in confirmation, +0.567% in recovery, +15.545% source-normalized reversed, versus null−3.865%. Its paired medians are+1.150/+1.089/−1.047%, null+0.600%. Resolving only the initially repeated cases is insufficient.

**Reject standalone R22** under the same all-case source-following rule despite repeated19–23% tangent gains. No more identical attempts are planned, and no R22 source is on main. R19 remains accepted. Preserve every new isolated reversed tail as well: butter4/.3+12.178%, butter12/.3+11.838%, cheby4/.2+15.328%, iirpeak .49/100+6.799%, hidden-peak+50.193%, attenuation01+8.324%, attenuation16+14.066%. The identical-source null also has adverse tails, including iirpeak .49/10000+36.649%, attenuation32+10.356% and exact-unity+10.523%; these do not match the remaining attenuation02 source effect. No cause or population-tail guarantee is inferred.

The complete first R22 report with unavailable launcher exit remains diagnostic only, and both required recorded-exit reports retain their changed pending-to-rejected history. Future residual analysis may use their profiles as experimental evidence, but a new substantive strategy must qualify independently against the actual accepted baseline.


## Independent-host cumulative hybrid checkpoint of adopted R19

The separate Intel N100/Python3.12.3 host compared original4ecbace with adopted R19 source using the unchanged full37 hybrid protocol. All37 cases pass exact proof/decision and old-consumer first checks, stable driver/fixture/source hashes, and durable observed child exit0. Runtime45.3828s;10,064 recorded roundtrips per lane. All38 source hashes per lane exactly match the local original and R19 snapshots. Downloaded gzip/raw SHA256, launcher command/CWD, stdout hash and archive receipt were verified. This is a separately labeled host checkpoint, not pooled with local data and not attributed to later candidates; no local v2 bounded-runner manifest is claimed.

Thirty-six of37 median paired reductions are positive,13.47–73.21%. The unchanged unstable-canceled case is−0.853% (slower), with p95+0.397%; this is retained explicitly. Every other sampled p95 improves. Representative cumulative reductions: repeated attenuation32 73.21%, compensating04 49.43%, compensating-two40.59%, tangent controls19.55–22.15%. These compare actual complete roundtrips to the original source, not products of per-stage percentages. They do not constitute a universal tail/nonregression or public-comparator superiority claim.

| Case | Cumulative median paired reduction | Sample p95 change |
|---|---:|---:|
| hybrid/designed/butter-lowpass-2-0.02 | +22.04% | -22.73% |
| hybrid/designed/butter-lowpass-2-0.12 | +23.66% | -21.48% |
| hybrid/designed/butter-lowpass-2-0.3 | +22.59% | -20.75% |
| hybrid/designed/butter-lowpass-4-0.02 | +35.21% | -33.96% |
| hybrid/designed/butter-lowpass-4-0.12 | +35.62% | -35.65% |
| hybrid/designed/butter-lowpass-4-0.3 | +35.40% | -35.04% |
| hybrid/designed/butter-lowpass-8-0.02 | +50.60% | -50.12% |
| hybrid/designed/butter-lowpass-8-0.12 | +44.05% | -42.99% |
| hybrid/designed/butter-lowpass-8-0.3 | +40.19% | -39.83% |
| hybrid/designed/butter-lowpass-12-0.02 | +58.66% | -60.08% |
| hybrid/designed/butter-lowpass-12-0.12 | +50.79% | -51.99% |
| hybrid/designed/butter-lowpass-12-0.3 | +45.74% | -45.56% |
| hybrid/designed/cheby1-lowpass-4-0.05 | +41.74% | -41.89% |
| hybrid/designed/cheby1-lowpass-4-0.2 | +40.55% | -37.87% |
| hybrid/designed/cheby1-lowpass-8-0.05 | +55.32% | -47.55% |
| hybrid/designed/cheby1-lowpass-8-0.2 | +54.12% | -53.38% |
| hybrid/designed/ellip-lowpass-4 | +39.80% | -24.57% |
| hybrid/designed/ellip-lowpass-8 | +56.90% | -53.78% |
| hybrid/designed/iirpeak-0.01-100 | +21.50% | -20.97% |
| hybrid/designed/iirpeak-0.49-100 | +22.11% | -22.28% |
| hybrid/designed/iirpeak-0.01-10000 | +23.14% | -23.36% |
| hybrid/designed/iirpeak-0.49-10000 | +23.49% | -22.37% |
| hybrid/designed/hidden-peak-adversarial | +18.97% | -18.52% |
| hybrid/designed/compensating-two-sections | +40.59% | -42.67% |
| hybrid/designed/strict-unity-boundary | +13.47% | -18.08% |
| hybrid/attenuation-01 | +19.00% | -19.93% |
| hybrid/attenuation-02 | +23.70% | -22.07% |
| hybrid/attenuation-04 | +44.75% | -55.00% |
| hybrid/attenuation-08 | +59.38% | -58.52% |
| hybrid/attenuation-16 | +66.83% | -69.80% |
| hybrid/attenuation-32 | +73.21% | -72.93% |
| hybrid/compensating-04 | +49.43% | -47.56% |
| hybrid/tangent-equality | +22.15% | -20.84% |
| hybrid/tangent-one-ulp-above | +19.55% | -20.27% |
| hybrid/tangent-one-ulp-below | +20.33% | -22.56% |
| hybrid/exact-unity | +17.49% | -17.64% |
| hybrid/unstable-canceled | -0.85% | +0.40% |


## R21 owned raw-input composite: integration repair and frozen measurement plan

The first integrated run executes428 tests with12 errors and21 optional skips, observed exit1. Its first error occurs in the unchanged parser before the new raw path: an earlier test temporarily patches inherited `Q.__new__`; restoring the visible attributes leaves CPython allocation-slot state changed. A single isolated reproducer against unchanged adopted R11 code confirms that Fraction construction still succeeds, all visible constructor identities restore, but normal Q construction fails with the same TypeError. Preserve the first log, original frozen test SHA256 `43b1d75ea00bdb1ecda188891d8cdda956b4adb56328bedc123df765d9699091`, reproducer and its observed exit0 output. This is a test-isolation failure, not evidence to relax production behavior.

The revised test isolates each of three invasive constructor-hook cases in its own fresh interpreter, pins the exact source/test paths, checks actual child exit/output/timeout and successful parent construction. All19 original test methods and assertions remain. Revised SHA256 `8fdee6f851d1908b120fbefe23359a367c8e4224286ff92914fe78f0625cd594`; independent review approves the test-only repair. No production source changed. The integrated suite now executes428 tests:407 pass,21 optional skips, actual child exit0 in a durable receipt. Native CMake/CTest is not claimed from this local environment.

R21 is a new composite against actual adopted R19: reviewed R20b norm/binomial arithmetic plus owned bounded built-in raw coefficient ratios, avoiding intermediate Fraction/Q input objects. Producer and consumer retain independent integer scaling. Generic/custom inputs and degree0 retain the original parser, with added dispatch overhead explicitly included. Fallback materialization uses the owned input snapshot and captured original constructors without reapplying a later input cap; subsequent arithmetic still applies current caps. Constructor instrumentation, cap boundaries, allocation faults, caller mutation, signed zero, binary64 extremes, forgery and independent wire proof equality are covered.

Final12 changed source/test paths and hashes are in `r21-integrated-changes.json`; the exact complete diff is `r21-owned-raw-input.patch`. Before any performance execution, freeze exactly two full original18 comparisons (`r21-owned-raw-input`, `r21-matrix-confirm`) and two full supplement36 comparisons (`r21-distinct-supplement`, `r21-supplement-confirm`). Both lanes inherit identical accepted R19 hybrid source. Preserve the original driver, corpus, limits,30pairs, first-call/warmups, old-consumer checks and all observations, with durable actual-exit receipts. Apply the unchanged full-population adoption gate; report only composite gains, and keep standalone R20/R20b rejected.


### R21 complete full-population comparison: standalone rejected

All four declared reports complete with exact proof/decision agreement, stable source/driver inputs and durable observed child exit0. The supplement wrapper retains its original behavior of appending `--family matrix`; this exact argument transformation, receipt CWD, wrapper hashes and stdout hashes were verified. All18 original and36 supplementary rows, profiles, first calls, warmups and30pairs remain.

Original scalar/dense/zero median reductions repeat approximately20–48%, and the m2..m4 supplement approximately17–43%. Neither supplementary run has a sampled p95 increase above5%. Nevertheless **reject standalone R21**: original constant one-shot p95 increases5.437% and25.515% in the two runs, with CPU p95+5.455/+25.518%. Largest excess positions differ; this proves CPU-backed adverse observations, not their cause. Confirmation also has isolated scalar/prepared32 p95+16.476% and constant/prepared128+20.483%, the latter with median−3.886%. Initial constant/prepared128 median−0.772% is also retained.

The constant route is not wholly unchanged: extra input/receipt dispatch exists and earlier binomial setup changes remain. Fewer total one-shot profile calls do not excuse the tails. The independent reviewer recommends closing this candidate as rejected and investigating a substantive producer constant-reducer identity, avoiding favorable-seeking identical reruns. R25 will be a separately frozen composite qualified against the actual accepted source. R19 remains adopted; no R21 production source is on main.

| Original workload | Initial median paired reduction | Confirmation | Initial p95 change | Confirmation p95 change |
|---|---:|---:|---:|---:|
| matrix/scalar/one-shot/8 | +19.75% | +22.18% | -20.03% | -23.86% |
| matrix/scalar/prepared/32 | +20.77% | +21.10% | -23.77% | +16.48% |
| matrix/scalar/prepared/128 | +21.70% | +21.57% | -21.40% | -28.05% |
| matrix/dense2/one-shot/8 | +31.93% | +31.42% | -28.91% | -34.65% |
| matrix/dense2/prepared/32 | +40.18% | +40.95% | -37.43% | -41.29% |
| matrix/dense2/prepared/128 | +42.28% | +42.85% | -44.65% | -38.86% |
| matrix/dense3/one-shot/8 | +27.23% | +27.15% | -21.59% | -28.65% |
| matrix/dense3/prepared/32 | +40.82% | +40.48% | -37.48% | -37.23% |
| matrix/dense3/prepared/128 | +41.80% | +42.02% | -42.04% | -39.33% |
| matrix/dense4/one-shot/8 | +30.46% | +30.81% | -29.79% | -35.04% |
| matrix/dense4/prepared/32 | +42.09% | +41.80% | -34.77% | -33.36% |
| matrix/dense4/prepared/128 | +43.11% | +43.66% | -44.16% | -42.75% |
| matrix/constant/one-shot/8 | +1.31% | +0.70% | +5.44% | +25.51% |
| matrix/constant/prepared/32 | +0.65% | +0.65% | +1.00% | -12.93% |
| matrix/constant/prepared/128 | -0.77% | -3.89% | -3.98% | +20.48% |
| matrix/zero/one-shot/8 | +26.32% | +25.44% | -25.98% | -30.90% |
| matrix/zero/prepared/32 | +44.56% | +45.38% | -45.48% | -49.30% |
| matrix/zero/prepared/128 | +46.64% | +48.08% | -47.30% | -47.94% |

| Supplement workload | Initial median paired reduction | Confirmation | Initial p95 change | Confirmation p95 change |
|---|---:|---:|---:|---:|
| matrix/distinct-m1-d0/one-shot/8 | +3.37% | +3.18% | +1.42% | -16.64% |
| matrix/distinct-m1-d0/prepared/32 | -0.22% | +1.13% | -1.85% | -0.12% |
| matrix/distinct-m1-d0/prepared/128 | +0.47% | +1.50% | -10.38% | -3.03% |
| matrix/distinct-m1-d1/one-shot/8 | +3.01% | +1.37% | -3.08% | +2.28% |
| matrix/distinct-m1-d1/prepared/32 | -0.07% | +1.34% | -0.54% | -2.44% |
| matrix/distinct-m1-d1/prepared/128 | +0.84% | +1.30% | -1.31% | -0.82% |
| matrix/distinct-m2-d8/one-shot/8 | +32.61% | +33.41% | -31.51% | -31.91% |
| matrix/distinct-m2-d8/prepared/32 | +43.08% | +41.52% | -38.37% | -37.94% |
| matrix/distinct-m2-d8/prepared/128 | +42.43% | +42.10% | -45.73% | -49.94% |
| matrix/distinct-m2-d16/one-shot/8 | +34.75% | +33.95% | -33.57% | -39.11% |
| matrix/distinct-m2-d16/prepared/32 | +41.56% | +41.32% | -29.63% | +1.76% |
| matrix/distinct-m2-d16/prepared/128 | +42.29% | +43.11% | -35.27% | -46.98% |
| matrix/distinct-m3-d4/one-shot/8 | +18.27% | +17.45% | -10.55% | -9.53% |
| matrix/distinct-m3-d4/prepared/32 | +20.26% | +20.78% | -30.54% | -17.27% |
| matrix/distinct-m3-d4/prepared/128 | +19.57% | +19.58% | -21.12% | -20.78% |
| matrix/distinct-m3-d8/one-shot/8 | +22.16% | +22.68% | -21.60% | -22.20% |
| matrix/distinct-m3-d8/prepared/32 | +25.06% | +25.82% | -26.35% | -27.35% |
| matrix/distinct-m3-d8/prepared/128 | +25.97% | +25.79% | -28.37% | -24.01% |
| matrix/distinct-m4-d4/one-shot/8 | +19.20% | +20.30% | -15.99% | -25.39% |
| matrix/distinct-m4-d4/prepared/32 | +22.80% | +19.52% | -26.32% | -0.14% |
| matrix/distinct-m4-d4/prepared/128 | +22.69% | +22.61% | -24.15% | -19.25% |
| matrix/distinct-m4-d8/one-shot/8 | +24.82% | +26.34% | -38.07% | -37.83% |
| matrix/distinct-m4-d8/prepared/32 | +27.32% | +27.23% | -35.13% | -26.86% |
| matrix/distinct-m4-d8/prepared/128 | +28.21% | +27.40% | -26.79% | -28.20% |
| matrix/repeat-first-m2-d16/one-shot/8 | +33.35% | +33.53% | -38.64% | -32.05% |
| matrix/repeat-first-m2-d16/prepared/32 | +40.82% | +40.32% | -46.88% | -43.42% |
| matrix/repeat-first-m2-d16/prepared/128 | +41.19% | +40.68% | -37.93% | -39.05% |
| matrix/repeat-tail-m2-d16/one-shot/8 | +30.15% | +31.40% | -23.50% | -30.70% |
| matrix/repeat-tail-m2-d16/prepared/32 | +40.25% | +41.15% | -38.06% | -38.79% |
| matrix/repeat-tail-m2-d16/prepared/128 | +41.18% | +41.38% | -38.80% | -42.60% |
| matrix/repeat-first-m4-d8/one-shot/8 | +26.39% | +25.44% | -38.41% | -39.66% |
| matrix/repeat-first-m4-d8/prepared/32 | +27.38% | +27.14% | -33.07% | -27.31% |
| matrix/repeat-first-m4-d8/prepared/128 | +28.04% | +28.97% | -30.43% | -30.14% |
| matrix/repeat-tail-m4-d8/one-shot/8 | +28.87% | +27.58% | -44.84% | -40.57% |
| matrix/repeat-tail-m4-d8/prepared/32 | +30.60% | +31.15% | -39.38% | -28.16% |
| matrix/repeat-tail-m4-d8/prepared/128 | +32.38% | +30.83% | -35.74% | -30.16% |


## R23 integer Bernstein composite: frozen before timing

R23 adds an independently guarded integer Bernstein basis transform to the previously rejected R22 endpoint/remainder bundle, compared afresh against adopted R19. Existing profiles identify Bernstein conversion as approximately30–35% of broad-case profiled time; that scope is not a predicted speedup. Two integer basis triangles with bounded common denominators reconstruct exactly the old normalized Fractions. Every old operand, factor, product/sum denominator estimate, zero term and checked prefix is conservatively covered; logical work remains `2(n+1)(n+2)`. Unsupported types, insufficient quota, conservative guard misses and optional allocation failures fall back to the literal old function with untouched budget. The final debit is outside optional retry handling.

Independent static audit confirms every other R22 definition/import/docstring is unchanged, with source SHA256 `4ed7b466cafbaf8801229f737bcdcce033c1375f6ec43a6e1b016a665406b5a5` and new8-method test SHA256 `1ef4eeb082b1bb1cc9f208b95f06e8d16012abe6c78d6e91943c46c4bc88b56a`. Integrated source differs from accepted R19 only in verify_hybrid and the R22/R23 focused tests; map and full diff are retained. Full suite385 run,364 pass,21 optional skips, observed child exit0 in a durable receipt. Tests include zero factors too large for budget, exact second-stage product and sum refusal boundaries, actual262144-bit guard misses, original quota/state semantics, allocation faults, forged proofs, all37 frozen cases and concurrent ownership.

Before timing, declare exactly two complete original37 comparisons, `r23-integer-bernstein` and `r23-confirm`, using actual R19 as baseline and immutable R23 as candidate, unchanged frozen driver/corpus/limits/30pairs and durable receipts. Apply the same all-case median/tail/equality gate and retain every adverse result. Any gain belongs to the new composite only; R22 stays rejected.


### R23 initial and confirmation: large target gains, tail decision pending

Both37-case runs pass equality, stable source/driver and actual exit0 receipt checks. Bernstein target median reductions13–40% and tangent reductions19–22% repeat. Unchanged high-Q direct controls retain repeated p95 increases: iirpeak0.01/10000+18.628/+5.049%, iirpeak0.49/10000+6.343/+5.237%. Their first medians are−6.576/−5.631%; confirmation+0.546/−1.946%. Hidden-peak p95+14.016/+4.627%, and isolated confirmation butter2/.02+116.844%, are not omitted.

Keep R23 pending and declare the finite full-case null/reversal in the protocol before either executes. Apply the existing rule to every case, normalize reversal by source, retain every observation and close the decision without more identical attempts. R19 remains on main.


### R23 finite diagnosis closed: standalone rejected

Both diagnostic reports pass all37 equality/source checks and durable observed exit0; receipt command/CWD, stdout and wrapper hashes were verified. Initial iirpeak0.01/10000 resolves under reversal (p95+0.888%, null+0.637%), and hidden-peak reverses to+2.030% against null+5.804%. The isolated butter2/.02+116.844% does not recur (reverse+0.288%, null+1.339%).

**Reject R23** because iirpeak0.49/10000 remains adverse by source: original p95+6.343/+5.237%, reversed+50.720%, null+3.458%. Its reversed median is−1.197%. Butter2/.3 also has original+6.644/−3.278%, reversed+12.562%, null+6.880%; this does not erase the stronger unresolved high-Q blocker. Reversed isolated adverse tails (compensating-two+7.799%, attenuation01+7.039%, attenuation08+8.642%) and negative near-neutral medians remain. R19 stays adopted; no R23 code is on main. No more identical R23 attempts are planned.

The integer basis transformation is mathematically exact and its broad13–40% gains are retained, but isolated target improvements cannot override the full-population gate. R24 is a separate producer endpoint candidate compared directly to R19, without rejected R22/R23 consumer changes. Any future composite must make a substantive change and qualify afresh.

| Case | Initial median reduction | Confirmation median | Initial p95 change | Confirmation p95 | Reversed source p95 | Null p95 |
|---|---:|---:|---:|---:|---:|---:|
| hybrid/designed/butter-lowpass-2-0.02 | +0.69% | -1.61% | +1.64% | +116.84% | +0.29% | +1.34% |
| hybrid/designed/butter-lowpass-2-0.12 | +0.08% | +0.21% | -3.30% | -6.33% | -1.85% | +5.22% |
| hybrid/designed/butter-lowpass-2-0.3 | -0.43% | +0.32% | +6.64% | -3.28% | +12.56% | +6.88% |
| hybrid/designed/butter-lowpass-4-0.02 | +24.44% | +24.16% | -21.40% | -27.21% | -14.88% | -3.50% |
| hybrid/designed/butter-lowpass-4-0.12 | +23.46% | +23.26% | -18.17% | -26.18% | -15.92% | +16.20% |
| hybrid/designed/butter-lowpass-4-0.3 | +23.01% | +23.32% | -26.67% | -25.14% | -28.02% | -19.05% |
| hybrid/designed/butter-lowpass-8-0.02 | +25.63% | +25.92% | -25.49% | -24.70% | -24.77% | -1.06% |
| hybrid/designed/butter-lowpass-8-0.12 | +31.30% | +31.35% | -32.13% | -29.61% | -33.54% | +1.15% |
| hybrid/designed/butter-lowpass-8-0.3 | +36.15% | +35.37% | -35.96% | -35.38% | -38.79% | -0.36% |
| hybrid/designed/butter-lowpass-12-0.02 | +29.42% | +30.22% | -31.52% | -29.86% | -25.81% | -0.59% |
| hybrid/designed/butter-lowpass-12-0.12 | +37.32% | +36.38% | -38.89% | -33.80% | -38.17% | +2.13% |
| hybrid/designed/butter-lowpass-12-0.3 | +40.32% | +40.14% | -45.00% | -38.80% | -36.86% | +2.81% |
| hybrid/designed/cheby1-lowpass-4-0.05 | +12.97% | +15.28% | -29.05% | -13.41% | -15.69% | +6.05% |
| hybrid/designed/cheby1-lowpass-4-0.2 | +18.10% | +15.31% | -24.81% | -17.73% | -16.65% | -0.90% |
| hybrid/designed/cheby1-lowpass-8-0.05 | +21.09% | +18.52% | -17.33% | -14.36% | -18.64% | +1.52% |
| hybrid/designed/cheby1-lowpass-8-0.2 | +22.79% | +22.96% | -11.20% | -20.08% | -23.92% | +0.19% |
| hybrid/designed/ellip-lowpass-4 | +17.29% | +14.24% | -16.28% | -19.10% | -16.45% | -15.27% |
| hybrid/designed/ellip-lowpass-8 | +20.25% | +20.56% | -19.06% | -15.60% | -18.27% | -0.28% |
| hybrid/designed/iirpeak-0.01-100 | -2.62% | -0.61% | +2.82% | +0.83% | +3.35% | +0.99% |
| hybrid/designed/iirpeak-0.49-100 | +1.67% | -0.34% | -23.33% | -1.24% | +2.06% | -2.94% |
| hybrid/designed/iirpeak-0.01-10000 | -6.58% | +0.55% | +18.63% | +5.05% | +0.89% | +0.64% |
| hybrid/designed/iirpeak-0.49-10000 | -5.63% | -1.95% | +6.34% | +5.24% | +50.72% | +3.46% |
| hybrid/designed/hidden-peak-adversarial | -5.23% | +1.82% | +14.02% | +4.63% | +2.03% | +5.80% |
| hybrid/designed/compensating-two-sections | +0.62% | -0.39% | -4.69% | +1.43% | +7.80% | +1.87% |
| hybrid/designed/strict-unity-boundary | -1.28% | +1.28% | -9.81% | -0.85% | -4.65% | +2.49% |
| hybrid/attenuation-01 | +4.56% | -4.36% | -6.37% | +3.14% | +7.04% | -6.27% |
| hybrid/attenuation-02 | -2.31% | +0.99% | +6.32% | -0.77% | +0.08% | -2.86% |
| hybrid/attenuation-04 | -0.92% | +0.16% | +2.19% | +0.65% | -24.59% | -1.20% |
| hybrid/attenuation-08 | +0.95% | +0.47% | +4.09% | -2.16% | +8.64% | -1.81% |
| hybrid/attenuation-16 | -3.11% | -1.40% | +5.88% | +3.27% | +0.51% | +4.30% |
| hybrid/attenuation-32 | -0.27% | -0.71% | +0.98% | +3.10% | -1.00% | +1.80% |
| hybrid/compensating-04 | +21.96% | +23.21% | -22.58% | -20.37% | -19.01% | -8.77% |
| hybrid/tangent-equality | +20.05% | +20.70% | -20.74% | -24.14% | -14.21% | -0.25% |
| hybrid/tangent-one-ulp-above | +19.40% | +21.25% | -20.18% | -22.02% | -18.47% | +4.75% |
| hybrid/tangent-one-ulp-below | +21.76% | +19.77% | -22.12% | -18.15% | -24.47% | +1.22% |
| hybrid/exact-unity | +1.43% | +0.09% | -6.58% | +1.07% | -4.99% | +4.65% |
| hybrid/unstable-canceled | +3.13% | +0.25% | +6.12% | -0.24% | -21.53% | +1.85% |


## R24 producer unit-endpoint Horner: frozen before timing

The adopted R19 and later experimental tangent profiles retain a producer `_exact_poly.evaluate` scope of approximately7–15% at millisecond profile resolution. R24 changes this producer helper only. Exact built-in integer endpoints±1, integer coefficients, supported containers of length2..65 and exact WorkBudget state may use one fused Horner pass. A bound on every intermediate prefix and full available quota proves the skipped old checks safe. The result preserves exactly2n steps, n products and the maximum bits of all coefficients and intermediate prefixes; an all-zero polynomial retains prior peak0. Tight bounds, insufficient quota, unsupported or instrumented types and optional precharge allocation failures use the literal original evaluation with original partial refusal state. No retry occurs after charging.

Independent audit approves source SHA256 `4d933de7776d70cb0d52e8e103fc573e429abe01856eb5f5b70ec346ac1271bc` and nine-method test SHA256 `468a29775fdf48386a8c8a925e2977b6ed02629abd9846d791a832fd4cfaf737`. Every other R19 definition/import/docstring is unchanged. The exact two-path map and full patch are retained. Integrated suite374 run,353 pass,21 optional skips; actual child exit0 in a verified durable receipt. Tests cover original error order and partial counters, zero/cancellation peaks, actual cap boundaries, missing budget slots, callbacks/subclasses, allocation faults, complete Sturm state and all37 public proof/resource bytes.

Before timing, declare exactly two complete original37 comparisons, `r24-unit-endpoint-horner` and `r24-confirm`, against actual adopted R19, with the frozen driver/corpus/CPU/limits/30pairs and durable receipts. R22/R23 helpers are absent from both lanes. Apply the unchanged all-case gain/nonregression gate; this scope estimate is not a promised speedup.


### R24 complete comparison: insufficient material gain, rejected

Both37-case reports pass equality/source checks, original cadence and durable observed child exit0, independently audited. No workload achieves at least5% median paired reduction in both runs. Target tangent equality/above/below reductions are2.243/6.432/3.919% initially but1.778/0.440/−0.322% in confirmation. The coarse profile scope did not translate into a repeatable material end-to-end improvement. The guard/state work remains real work and scope alone is not a speedup estimate.

Reject standalone R24 for insufficient gain, also retaining repeated attenuation02 p95+5.850/+7.914% and all isolated adverse tails. No further identical diagnostic is needed to establish that the required gain gate fails. The exact source/tests remain archived as an experiment; R19 is unchanged.

| Case | Initial median reduction | Confirmation median | Initial p95 change | Confirmation p95 |
|---|---:|---:|---:|---:|
| hybrid/designed/butter-lowpass-2-0.02 | +0.14% | -0.45% | +17.91% | -4.44% |
| hybrid/designed/butter-lowpass-2-0.12 | +1.66% | -1.23% | +3.04% | +15.02% |
| hybrid/designed/butter-lowpass-2-0.3 | -1.51% | -1.83% | +23.12% | +3.59% |
| hybrid/designed/butter-lowpass-4-0.02 | +2.30% | -1.12% | -1.53% | +1.53% |
| hybrid/designed/butter-lowpass-4-0.12 | +1.89% | +1.18% | -9.37% | -38.58% |
| hybrid/designed/butter-lowpass-4-0.3 | +0.92% | +1.51% | -0.63% | -0.30% |
| hybrid/designed/butter-lowpass-8-0.02 | -0.79% | -1.21% | +1.52% | +6.17% |
| hybrid/designed/butter-lowpass-8-0.12 | -1.51% | +0.08% | +1.98% | -1.66% |
| hybrid/designed/butter-lowpass-8-0.3 | +2.10% | -0.09% | -2.69% | +5.62% |
| hybrid/designed/butter-lowpass-12-0.02 | +0.21% | +0.07% | +1.27% | +3.13% |
| hybrid/designed/butter-lowpass-12-0.12 | -0.10% | -0.72% | +8.04% | -0.39% |
| hybrid/designed/butter-lowpass-12-0.3 | -0.38% | +0.34% | +1.39% | -1.07% |
| hybrid/designed/cheby1-lowpass-4-0.05 | -0.91% | -2.78% | +5.20% | +3.13% |
| hybrid/designed/cheby1-lowpass-4-0.2 | +0.84% | -0.47% | -5.49% | +8.18% |
| hybrid/designed/cheby1-lowpass-8-0.05 | +0.25% | +0.40% | +2.13% | -14.32% |
| hybrid/designed/cheby1-lowpass-8-0.2 | +1.16% | -0.07% | +10.67% | +3.28% |
| hybrid/designed/ellip-lowpass-4 | +0.49% | -0.22% | -4.52% | -2.57% |
| hybrid/designed/ellip-lowpass-8 | -2.40% | +0.63% | +3.01% | -2.75% |
| hybrid/designed/iirpeak-0.01-100 | +0.49% | -1.12% | +1.83% | +15.15% |
| hybrid/designed/iirpeak-0.49-100 | -2.39% | -0.35% | -0.60% | +9.09% |
| hybrid/designed/iirpeak-0.01-10000 | +1.75% | +1.00% | -4.06% | -2.65% |
| hybrid/designed/iirpeak-0.49-10000 | -0.12% | -1.42% | +0.73% | -0.24% |
| hybrid/designed/hidden-peak-adversarial | +3.65% | -2.13% | -7.55% | +6.09% |
| hybrid/designed/compensating-two-sections | -1.13% | -0.46% | +1.22% | -8.49% |
| hybrid/designed/strict-unity-boundary | +0.13% | -0.59% | -1.11% | -22.99% |
| hybrid/attenuation-01 | -3.08% | -1.97% | -11.47% | -0.65% |
| hybrid/attenuation-02 | -1.45% | -0.39% | +5.85% | +7.91% |
| hybrid/attenuation-04 | +0.80% | -2.59% | -0.29% | +9.67% |
| hybrid/attenuation-08 | -0.77% | -3.63% | +4.85% | -9.90% |
| hybrid/attenuation-16 | +1.76% | +0.47% | -0.50% | -10.72% |
| hybrid/attenuation-32 | +0.97% | -0.69% | -4.36% | -5.24% |
| hybrid/compensating-04 | +0.53% | +2.11% | +2.47% | -7.78% |
| hybrid/tangent-equality | +2.24% | +1.78% | +2.45% | +0.31% |
| hybrid/tangent-one-ulp-above | +6.43% | +0.44% | -12.69% | -1.66% |
| hybrid/tangent-one-ulp-below | +3.92% | -0.32% | -1.95% | +6.83% |
| hybrid/exact-unity | -2.23% | +0.22% | -1.34% | -32.70% |
| hybrid/unstable-canceled | +5.50% | +0.70% | -16.29% | -9.90% |


## R25 producer constant identity composite: frozen before timing

R25 adds a substantive constant-degree producer reduction to the rejected R21 composite. It keeps original weight/power setup (including apparently unused power-budget refusals), checked per-cell denominator LCM and integral conversion, then exploits the exact constant basis identity. These checks prove the omitted multiplication by0/1 and addition with0 safe. Nonzero output components retain real/imag bound checks in original order; zero outputs retain the old skipped constructor checks, including cap0. Native containers/metadata/basis plan and original constructors/bounded callable are required. Unsupported or instrumented inputs use the literal complete old reducer. Optional admission allocation failure falls back without repeating setup, while mandatory arithmetic remains outside the catch.

Independent source/test/oracle audit approves producer SHA256 `d5bbfbddfd48842dc8ab89d3aa16b982f996849a4262ef104002ab57e8fa0e19` and new ten-method test SHA256 `1f13a866cdd3a3f70bd73da3900895ac61f78539fc3d06854cf048fdcf47bc83`. Compared with frozen R21, only that producer file and the new focused test differ; compared with actual adopted R19, the13-path map and full composite patch are retained. All other R21 source/test bytes, including the isolated constructor tests, are unchanged. Integrated suite438 run,417 pass,21 optional skips, observed child exit0 in a verified durable receipt. Tests include432 cap outcomes, exact old oracle equality, error order, constructor hooks, setup-once failures, alias/ownership and public proof bytes.

Before timing, freeze exactly two full original18 comparisons (`r25-constant-identity`, `r25-matrix-confirm`) and two full supplement36 comparisons (`r25-distinct-supplement`, `r25-supplement-confirm`) against actual accepted R19. Retain frozen drivers/corpora/limits/CPU/30pairs, old-consumer checks and durable exit receipts. Report only composite effects. R20/R20b/R21 remain rejected; rejected R22/R23/R24 hybrid changes are absent from both lanes. Any remaining adverse control blocks adoption under the same gate.


### R25 four comparisons complete: isolated supplemental tail held for diagnosis

Both original18 runs pass the exactness/provenance gate and improve every paired median (6.389–47.611%, then5.457–47.522%) and sampled p95. Constant one-shot/prepared32/prepared128 medians are6.389/9.244/7.155% then5.457/8.741/7.931%; all their p95 values improve. Both supplement36 runs pass and every median improves (0.785–42.839%, then1.154–42.940%).

Keep pending due to one large isolated tail: distinct-m1-d1/prepared32 p95+2.639% then+33.943%, medians+0.785/+1.154%. CPU p95+2.644/+33.947%. Confirmation candidate/base CPU milliseconds at trials16,24,18 are7.027/4.256,6.270/4.025,6.206/4.542; first-run excesses occur at other positions. Both runs have47229 baseline and41688 candidate profiled calls for this workload. Call-count reduction and positive medians do not establish the cause of the tail. The raw-input route is active on degree1, so it is not an unchanged parser path. Supplement confirmation constant/prepared128 p95+2.781% is also retained.

The protocol declares exactly one full36 null and one full36 reversal before execution, retaining all original and supplementary observations. No production R25 source is on main until this finite all-case decision is closed.


### R25 finite diagnostic closed: composite adopted

Independent audit confirms both complete36-case diagnostic reports, exact source/proof/status/byte equality, original cadence, wrapper dependency, command transformation and durable actual exit0. Every reversed source-normalized paired median is positive0.130–43.239%, and no reversed source p95 exceeds5% (maximum+0.792%). The original distinct-m1-d1/prepared32 concern reverses to p95−3.366%, median+1.750%; null p95+0.268%. The prior+33.943% observation is retained without assigning a GC/scheduling cause or inferring population-tail safety.

**Adopt the exact frozen R25 composite** after the declared finite gate and final438-test/source-map audit. Both original18 runs improve every median/p95, both full supplements have positive medians, and no adverse tail follows the source in the finite reversal. The13-path change set contains five production files, seven new tests and one strengthened existing test; there are no removals. Earlier R20/R20b/R21 remain rejected. Their algorithms are qualified here only as part of this new composite, not as standalone effects. The corrected19-method raw-input test remains SHA256 `8fdee6f851d1908b120fbefe23359a367c8e4224286ff92914fe78f0625cd594`; no assertion was relaxed.

Measured incremental reductions versus R19: original dense matrices26.43–43.54%, scalar20.26–22.84%, zero26.31–47.61%, original constants5.46–9.24%. Supplement coefficient dimensions2..4 improve17.76–42.94% in confirmation; scalar degree1 controls improve only1.15–2.39%. These are full roundtrip/composite measurements with fresh prepared setup and independent wire consumers, not multiplied stage percentages. R25 becomes the new baseline for future candidates. No release/public-comparator qualification is asserted.

| Original workload | Initial median reduction | Confirmation median | Initial p95 change | Confirmation p95 |
|---|---:|---:|---:|---:|
| matrix/scalar/one-shot/8 | +22.84% | +21.05% | -23.72% | -7.76% |
| matrix/scalar/prepared/32 | +20.69% | +20.26% | -20.43% | -17.83% |
| matrix/scalar/prepared/128 | +20.77% | +21.40% | -20.59% | -17.89% |
| matrix/dense2/one-shot/8 | +33.25% | +31.78% | -33.20% | -32.14% |
| matrix/dense2/prepared/32 | +41.87% | +41.30% | -36.77% | -40.85% |
| matrix/dense2/prepared/128 | +42.35% | +41.61% | -43.76% | -40.08% |
| matrix/dense3/one-shot/8 | +26.72% | +26.43% | -24.76% | -26.33% |
| matrix/dense3/prepared/32 | +40.96% | +41.42% | -41.19% | -45.63% |
| matrix/dense3/prepared/128 | +42.34% | +42.49% | -41.27% | -43.41% |
| matrix/dense4/one-shot/8 | +30.82% | +30.70% | -36.28% | -32.06% |
| matrix/dense4/prepared/32 | +41.89% | +41.44% | -34.97% | -33.02% |
| matrix/dense4/prepared/128 | +43.54% | +42.14% | -43.09% | -39.58% |
| matrix/constant/one-shot/8 | +6.39% | +5.46% | -11.49% | -3.04% |
| matrix/constant/prepared/32 | +9.24% | +8.74% | -15.42% | -10.33% |
| matrix/constant/prepared/128 | +7.15% | +7.93% | -12.33% | -5.46% |
| matrix/zero/one-shot/8 | +26.31% | +27.13% | -29.32% | -28.56% |
| matrix/zero/prepared/32 | +45.16% | +45.29% | -42.62% | -39.89% |
| matrix/zero/prepared/128 | +47.61% | +47.52% | -45.52% | -48.43% |

| Supplement workload | Initial median reduction | Confirmation median | Initial p95 change | Confirmation p95 |
|---|---:|---:|---:|---:|
| matrix/distinct-m1-d0/one-shot/8 | +4.15% | +1.74% | +1.14% | -2.23% |
| matrix/distinct-m1-d0/prepared/32 | +8.82% | +10.62% | -6.82% | -9.63% |
| matrix/distinct-m1-d0/prepared/128 | +9.29% | +11.22% | -11.09% | +2.78% |
| matrix/distinct-m1-d1/one-shot/8 | +1.94% | +2.39% | -3.68% | -13.67% |
| matrix/distinct-m1-d1/prepared/32 | +0.79% | +1.15% | +2.64% | +33.94% |
| matrix/distinct-m1-d1/prepared/128 | +2.07% | +1.94% | -0.37% | -1.76% |
| matrix/distinct-m2-d8/one-shot/8 | +33.67% | +32.06% | -32.78% | -31.12% |
| matrix/distinct-m2-d8/prepared/32 | +42.84% | +41.94% | -40.33% | -44.06% |
| matrix/distinct-m2-d8/prepared/128 | +41.85% | +41.79% | -42.72% | -37.67% |
| matrix/distinct-m2-d16/one-shot/8 | +34.29% | +33.29% | -33.85% | -28.00% |
| matrix/distinct-m2-d16/prepared/32 | +41.49% | +41.88% | -47.07% | -41.18% |
| matrix/distinct-m2-d16/prepared/128 | +42.32% | +42.94% | -36.17% | -44.20% |
| matrix/distinct-m3-d4/one-shot/8 | +19.33% | +17.76% | -14.82% | -41.41% |
| matrix/distinct-m3-d4/prepared/32 | +19.97% | +19.23% | -13.18% | -20.24% |
| matrix/distinct-m3-d4/prepared/128 | +20.55% | +19.24% | -15.73% | -22.36% |
| matrix/distinct-m3-d8/one-shot/8 | +22.95% | +23.24% | -23.45% | -11.51% |
| matrix/distinct-m3-d8/prepared/32 | +25.56% | +26.05% | -22.68% | -32.67% |
| matrix/distinct-m3-d8/prepared/128 | +26.45% | +26.54% | -26.20% | -29.10% |
| matrix/distinct-m4-d4/one-shot/8 | +20.20% | +18.99% | -17.25% | -17.83% |
| matrix/distinct-m4-d4/prepared/32 | +22.77% | +21.09% | -22.99% | -23.94% |
| matrix/distinct-m4-d4/prepared/128 | +22.73% | +21.65% | -22.90% | -23.28% |
| matrix/distinct-m4-d8/one-shot/8 | +26.40% | +26.19% | -41.38% | -31.10% |
| matrix/distinct-m4-d8/prepared/32 | +28.38% | +27.44% | -36.81% | -32.82% |
| matrix/distinct-m4-d8/prepared/128 | +30.03% | +29.70% | -28.37% | -29.32% |
| matrix/repeat-first-m2-d16/one-shot/8 | +34.07% | +34.07% | -28.90% | -31.96% |
| matrix/repeat-first-m2-d16/prepared/32 | +39.75% | +41.18% | -34.26% | -38.73% |
| matrix/repeat-first-m2-d16/prepared/128 | +41.46% | +41.95% | -38.87% | -40.56% |
| matrix/repeat-tail-m2-d16/one-shot/8 | +31.33% | +29.91% | -33.98% | -17.35% |
| matrix/repeat-tail-m2-d16/prepared/32 | +38.75% | +40.68% | -39.29% | -49.11% |
| matrix/repeat-tail-m2-d16/prepared/128 | +41.32% | +41.10% | -41.09% | -14.70% |
| matrix/repeat-first-m4-d8/one-shot/8 | +27.25% | +25.69% | -38.75% | -43.49% |
| matrix/repeat-first-m4-d8/prepared/32 | +27.57% | +28.46% | -30.18% | -33.55% |
| matrix/repeat-first-m4-d8/prepared/128 | +28.96% | +30.02% | -26.62% | -28.46% |
| matrix/repeat-tail-m4-d8/one-shot/8 | +27.80% | +28.28% | -35.46% | -44.02% |
| matrix/repeat-tail-m4-d8/prepared/32 | +31.66% | +30.63% | -40.01% | -42.73% |
| matrix/repeat-tail-m4-d8/prepared/128 | +29.98% | +31.33% | -28.62% | -31.94% |

| Supplement diagnostic | Reversed source median reduction | Reversed source p95 change | Null p95 change |
|---|---:|---:|---:|
| matrix/distinct-m1-d0/one-shot/8 | +5.42% | -3.24% | -1.07% |
| matrix/distinct-m1-d0/prepared/32 | +8.48% | -7.48% | -1.57% |
| matrix/distinct-m1-d0/prepared/128 | +9.12% | -5.76% | -0.81% |
| matrix/distinct-m1-d1/one-shot/8 | +0.13% | +0.79% | +1.47% |
| matrix/distinct-m1-d1/prepared/32 | +1.75% | -3.37% | +0.27% |
| matrix/distinct-m1-d1/prepared/128 | +0.78% | -7.19% | +0.18% |
| matrix/distinct-m2-d8/one-shot/8 | +31.49% | -31.07% | -3.55% |
| matrix/distinct-m2-d8/prepared/32 | +42.59% | -43.38% | -1.04% |
| matrix/distinct-m2-d8/prepared/128 | +43.24% | -45.75% | +2.34% |
| matrix/distinct-m2-d16/one-shot/8 | +34.70% | -31.66% | +5.79% |
| matrix/distinct-m2-d16/prepared/32 | +41.14% | -37.65% | +3.75% |
| matrix/distinct-m2-d16/prepared/128 | +41.45% | -37.12% | +1.56% |
| matrix/distinct-m3-d4/one-shot/8 | +17.47% | -14.49% | -1.65% |
| matrix/distinct-m3-d4/prepared/32 | +20.94% | -24.91% | -0.26% |
| matrix/distinct-m3-d4/prepared/128 | +20.12% | -19.92% | -0.26% |
| matrix/distinct-m3-d8/one-shot/8 | +21.83% | -20.22% | +0.66% |
| matrix/distinct-m3-d8/prepared/32 | +25.53% | -23.08% | -2.69% |
| matrix/distinct-m3-d8/prepared/128 | +25.44% | -20.20% | -0.69% |
| matrix/distinct-m4-d4/one-shot/8 | +20.34% | -18.25% | -9.44% |
| matrix/distinct-m4-d4/prepared/32 | +22.29% | -19.47% | +1.16% |
| matrix/distinct-m4-d4/prepared/128 | +20.22% | -16.71% | -0.64% |
| matrix/distinct-m4-d8/one-shot/8 | +27.85% | -51.45% | +2.07% |
| matrix/distinct-m4-d8/prepared/32 | +28.30% | -35.66% | +1.16% |
| matrix/distinct-m4-d8/prepared/128 | +28.75% | -20.98% | +0.41% |
| matrix/repeat-first-m2-d16/one-shot/8 | +34.20% | -35.33% | -0.37% |
| matrix/repeat-first-m2-d16/prepared/32 | +40.82% | -39.29% | +1.58% |
| matrix/repeat-first-m2-d16/prepared/128 | +41.59% | -41.72% | -1.76% |
| matrix/repeat-tail-m2-d16/one-shot/8 | +31.68% | -33.54% | +8.77% |
| matrix/repeat-tail-m2-d16/prepared/32 | +40.85% | -40.77% | -3.97% |
| matrix/repeat-tail-m2-d16/prepared/128 | +41.24% | -41.20% | +3.22% |
| matrix/repeat-first-m4-d8/one-shot/8 | +25.75% | -35.10% | +4.20% |
| matrix/repeat-first-m4-d8/prepared/32 | +27.59% | -28.19% | -0.97% |
| matrix/repeat-first-m4-d8/prepared/128 | +29.33% | -30.91% | -2.86% |
| matrix/repeat-tail-m4-d8/one-shot/8 | +28.64% | -42.16% | +1.56% |
| matrix/repeat-tail-m4-d8/prepared/32 | +29.68% | -37.01% | -2.83% |
| matrix/repeat-tail-m4-d8/prepared/128 | +31.06% | -31.99% | -2.91% |

## R35b-1522 — admission correctness diagnostic (not latency)

The R35 arithmetic screen is retained separately. R35b frozen standalone
admission passed the initial 17-group comparison, including the 37
unchanged canonical roundtrips, but independent superclass constructor
review found two callback/exception mismatches. No paired p50/p95/p99,
CPU/RSS timing qualification or new speedup claim. Production unchanged.
The [decision](../../validation/performance/recursive-v1/r35b-1522-decision.md)
links the observed exits and raw evidence. Earlier R25/R32 measurements
remain attached to their own source/host cohorts.

## R36-1628 — quotient-to-norm feasibility diagnostic (not latency)

Current repaired-R32 N100/CPython3.12.3 profile: 54 instrumented
matrix batches. The standalone candidate passes 3,024 fixture proof
observations, 792 synthetic norm comparisons and 480 late-cap
comparisons, but three independent hook mismatches make it ineligible
for production integration. No paired p50/p95/p99, CPU/RSS timing
qualification or new speedup claim. Production unchanged.
[Decision and raw evidence](../../validation/performance/recursive-v1/r36-1628-decision.md).

## R37-1735 — separate native proof roundtrip (rejected)

N100/Python3.12.3, 66 fixed cases, 2 comparisons, 7,920 measured
lane samples; all proof bytes and both consumer decisions match.
Dense32 f32 producer paired median reductions 14.1678%/15.6697%,
full roundtrip -0.0147%/+0.4410%; f64 producer 13.4624%/10.8529%,
full -0.3880%/+0.0678%. No repeated full median >=5% or repeated
>5% full median/p95 regression. [Decision and evidence](../../validation/performance/recursive-v1/r37-1735-decision.md).
Not a Python frozen-corpus comparison or audio throughput claim.

## R38-1822 — separate native consumer roundtrip (rejected)

N100/CPython3.12.3, 66 fixed cases, 2 comparisons, 7920 measured lane
samples. f32 dense16 full paired reductions 5.9522/5.9097%, f32 dense32
6.0158/5.8029%, f64 dense32 5.3160/5.2985%; corresponding native subinterval
reductions 22.34–24.31%. Three f32 denominator_not_schur cases repeat p95
increases over 5% (8.86/10.74%, 23.34/34.62%, 24.98/42.87%). All exact
proof bytes/decisions match. Reject; no production change or source/host
pooling. [Decision and retained evidence](../../validation/performance/recursive-v1/r38-1822-decision.md).

## R39-1919 — separate native dyadic convolution roundtrip (rejected)

N100/CPython3.12.3 CPU0, 66 fixed cases x 2 comparisons, 7,920 measured
lane samples. f32/f64 32-section-scale full paired reductions
14.38/14.70% and 17.75/14.21%, dense32 6.45/5.89% and 6.94/5.40%.
Four repeated material gains, one repeat full-median regression and eight
repeat full p95 regressions (largest repeated case f64 random-000008
+36.79/+27.13%). All exact proof bytes/decisions match, exact and ABI
screens passed. Reject under frozen gate, no source change or pooling.
[Decision and retained evidence](../../validation/performance/recursive-v1/r39-1919-decision.md).

## R40-2025 — borrowed native magnitude roundtrip (rejected)

N100/CPython3.12.3 CPU0, 66 fixed cases x 2, 7,920 measured lane samples.
f32/f64 32-section-scale full paired reductions 11.57/11.12% and
10.93/10.10%; dense32 7.27/6.89% and 6.66/6.77%. Eight repeated full
median gains >=5%, zero repeated full median regressions >5%, four
repeated full p95 increases >5% (maximum observation among them 32.34%).
All proof bytes and decisions match. Reject under frozen gate. Isolated
allocation probe not whole-verifier memory. [Decision and retained
evidence](../../validation/performance/recursive-v1/r40-2025-decision.md).

## R41-2126 — separate cold-batch scheduling feasibility (not adoption)

N100/CPython3.12.3, 66 fixed native proof fixtures per batch, one CPU0
worker versus two CPU0/CPU1 workers. All producer canonical bytes and
both independent decisions equal, with preparation, startup, IPC and
teardown included. Two 30-pair comparisons: p50 365.652/365.690 ms serial
versus 268.681/268.686 ms parallel; paired reductions 26.56/26.64%;
p95 reductions 23.61/29.12%. Paired total CPU median increases
35.04/33.77%, sum of worker peak RSS doubles (not simultaneous
aggregate physical memory). All 7,920 measured and 9,240 total job
observations retained, 210 actual worker exits zero.
[Decision and evidence](../../validation/performance/recursive-v1/r41-2126-decision.md).
Extra-core feasibility, not single-core or audio acceleration, no
production adoption.
