# Scale and preset validation

Tested published main `45d5513ddd038badb51d5c8080e9b528ca782709` on one pinned Linux VM. Current Python v1 SOS only, no engine changes. The primary results below count **9,680 offline policy checks** and exclude the four over-limit API rejection controls. These are not hardware tests, acceptance rates for other users' audio, or proof of runtime arithmetic after deployment.

## Exact decisions at scale

| Input family | Checks | Exact matches | Unresolved (ref / DSP) | Proofs rechecked |
| :-- | --: | --: | --: | --: |
| AutoEq presets | 768 | 768 | 0 / 0 | 499 |
| Synthetic EQ | 8,192 | 8,192 | 0 / 0 | 3,226 |
| High-Q stress | 256 | 256 | 0 / 0 | 128 |
| Analytic chains · 4–32 sections | 320 | 320 | 0 / 0 | 160 |
| Preset-derived chains · 16–32 sections | 144 | 144 | 0 / 0 | 72 |
| Total | 9,680 | 9,680 | 0 / 0 | 4,085 |

All **4,085** positive proofs passed separate wire-format revalidation. All **4,085** failed revalidation when the caller's cap was changed to the next representable binary64 value. Dexted recorded no false accepts, false rejects or unknowns on this suite. Exact references: primitive FLINT Sturm for the presets and short policies, exact DC triangle bound for the analytic chains, separately checked product bounds and dyadic counterexamples for the layered chains. The last two reference types do not reuse Dexted's Bernstein proof generator.

The normalized chain parser refused **33, 64, 256 and 1,024 sections** with the same 32-section-limit diagnostic. This does not establish throughput on unsupported input. The first fixture invocation accidentally passed text instead of the byte-oriented parser contract; its traceback and exit are archived. The corrected run sent JSON bytes and all four expected length refusals passed.

## Numerical comparators

| Cohort | SciPy 1,024: false pass / evaluated | SciPy 65,537 | SciPy grid + local peak search | Dexted exact |
| :-- | --: | --: | --: | --: |
| AutoEq | 7 / 768 | 1 / 768 | 1 / 768 | 0 / 768 |
| Synthetic EQ | 12 / 8,192 | 0 / 256 | 0 / 256 | 0 / 8,192 |
| High-Q | 128 / 256 | 128 / 256 | 0 / 256 | 0 / 256 |
| Analytic long | 0 / 320 | 0 / 80 | 0 / 80 | 0 / 320 |
| Preset-derived long | 33 / 144 | 0 / 144 | 0 / 144 | 0 / 144 |
| All evaluated cases | 180 / 9,680 | 129 / 1,504 | 1 / 1,504 | 0 / 9,680 |

SciPy produced no false rejects here. Denser and local-refinement lanes evaluate all presets, high-Q and layered checks, but only fixed subsets of the large bulk and analytic cohorts. The high-Q fixtures deliberately cluster around the decision threshold; their miss counts must not be treated as real-world rates. A local peak search caught all high-Q and layered violations here, but still falsely passed one published-preset policy and does not supply a whole-band bound.

![AutoEq false passes](preset-accuracy.svg)

## Fixed-panel latency

Each cell is the range of process-level p50 values (milliseconds) across two fresh pinned processes, computed from per-case medians of five randomized-order timings after two warmups. p95 is the percentile across case medians, not a service-tail claim. Primary Dexted timing excludes altered-cap tests. The AutoEq row is the separate profile-balanced panel: 48 distinct profiles, 12 per stratum. The first-48 timing panel is retained in the raw and summary data. No comparative memory measurement, upstream runtime, native code, or hardware benchmark.

| Timed panel | Cases | Dexted p50 | Dexted p95 | SciPy 1,024 p50 | SciPy 65,537 p50 | SciPy + peaks p50 | Exact FLINT p50 |
| :-- | --: | --: | --: | --: | --: | --: | --: |
| Preset-balanced AutoEq | 48 | 3.56–3.61 | 5.84–5.90 | 1.01–1.05 | 23.18–23.44 | 7.84–7.85 | 26.64–26.89 |
| Synthetic EQ | 48 | 0.164–0.171 | 0.318–0.364 | 0.177–0.180 | 2.91–2.93 | 1.13–1.22 | 0.082–0.090 |
| High-Q | 40 | 0.306–0.317 | 0.537–0.562 | 0.184–0.191 | 2.74–2.83 | 3.22–3.38 | 0.092–0.095 |
| Analytic · 4 sections | 16 | 0.369–0.395 | 0.564–0.610 | 0.428–0.487 | 9.42–10.35 | 2.64–2.77 | not timed |
| Analytic · 8 sections | 16 | 0.854–0.880 | 1.38–1.50 | 0.734–0.766 | 16.75–17.79 | 4.35–4.76 | not timed |
| Analytic · 16 sections | 16 | 2.75–2.87 | 4.83–5.22 | 1.33–1.40 | 32.98–35.88 | 8.24–8.94 | not timed |
| Analytic · 24 sections | 16 | 6.25–6.37 | 11.17–11.33 | 1.91–1.96 | 47.76–49.39 | 11.97–12.34 | not timed |
| Analytic · 32 sections | 16 | 12.16–12.37 | 23.18–23.78 | 2.54–2.60 | 64.16–67.42 | 15.81–16.73 | not timed |

![Full proof workflow scaling](chain-scaling.svg)

## Data provenance

- [AutoEq pinned source](https://github.com/jaakkopasanen/AutoEq/tree/7ae0f56d53074872b028649617a22bbb4232feb7/results), four source/form-factor strata: oratory1990 over-ear and in-ear, crinacle 711 in-ear, and Rtings HMS II.3 over-ear. [Extracted numeric settings and source blob IDs](autoeq.json) · [Included MIT notice](AUTOEQ-LICENSE.txt). Coefficients were derived from the [pinned filter formulas](https://github.com/jaakkopasanen/AutoEq/blob/7ae0f56d53074872b028649617a22bbb4232feb7/autoeq/peq.py). This is not a claim that any playback engine used these coefficient bits.
- [Primary protocol](protocol.md) and [supplementary protocol](layered-protocol.md) specify all sample rules and caps. Published 96 profiles give 768 policy checks. Layered presets use portions of these profiles, so they are derived stress cases, not 72 additional published presets. The 8,192 new EQs are deterministic synthetic designs. All raw samples are kept.
- [Summary and disagreements](summary.json) · [Run manifest](manifest.json) · [Primary per-case CSV](quality.csv.gz) · [Layered CSV and reference witnesses](layered.csv.gz) · [Timing run 1](0.csv.gz) · [Timing run 2](1.csv.gz) · [Balanced 1](balanced-0.csv.gz) · [Balanced 2](balanced-1.csv.gz) · [Unsupported-length diagnostics](length.raw).

## Reproduce

From a clone, set `EVIDENCE` to this evidence directory and use Python 3.12 with NumPy 2.3.5, SciPy 1.17.0, SymPy 1.14.0 and python-flint 0.9.0. The package itself does not depend on these benchmark libraries. Outputs below target a separate directory. Time varies by host. Drivers read the archived numeric profile data and use no network.

```bash
export PYTHONPATH=src/python SYMPY_GROUND_TYPES=flint
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
OUT="$(mktemp -d)"
for mode in length quality 0 1; do
  taskset -c 0 python3 "$EVIDENCE/run_scale.txt" "$mode" > "$OUT/$mode.raw"
done
taskset -c 0 python3 "$EVIDENCE/layered.txt" > "$OUT/layered.raw"
for rep in 0 1; do
  taskset -c 0 python3 "$EVIDENCE/balanced_preset_timing.txt" "$rep" > "$OUT/balanced-$rep.raw"
done
python3 "$EVIDENCE/summarize.txt" "$OUT"
python3 "$EVIDENCE/charts.txt" "$OUT"
```
