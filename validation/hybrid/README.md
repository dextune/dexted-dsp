# Exact hybrid pilot, 2026-11-29

The complete frozen 37-case corpus ran for 30 untrimmed warm trials per method (3,330 observations), from clean source `f1bc2f4f322df17a24e0679c647f8ed859f12a7d`. All independently checked PASS/rejection claims agreed with frozen expected verdicts. This is one shared Linux host; no field data, RSS evidence or external reproduction.

Raw observations: [20261129-exact-pilot-v1.json.gz](20261129-exact-pilot-v1.json.gz). Lossless gzip, timestamp zero. Compact provenance and all summaries: [20261129-exact-pilot-v1.summary.json](20261129-exact-pilot-v1.summary.json).

Producer preparation is excluded only from the explicitly prepared-warm method and is separately recorded. Every pipeline includes JSON serialization/decoding and the independent checker. Legacy failures do not have the v2 rejection-checking contract, so their timing is not equivalent proof work.

The general SOS baseline is not the strongest existing baseline for one section. The dedicated `certify`/`verify_biquad` comparison below finds that existing API faster for every tested one-section PASS; the SOS-dispatch gain is not a new advantage over that dedicated path.

## Every case, including slower and unresolved outcomes

Times below are case p50 in milliseconds. Speedup is legacy SOS / hybrid prepared; below 1 means the prepared hybrid was slower. These sample quantiles do not establish a release SLO.

| Case | SOS | Precision | Expected | Legacy status | Hybrid status | Legacy ms | Hybrid warm ms | Hybrid cold ms | Warm ratio |
|---|---:|---|---|---|---|---:|---:|---:|---:|
| designed/butter-lowpass-2-0.02 | 1 | float32 | certified | certified | certified | 0.2432 | 0.3041 | 0.3752 | 0.800x |
| designed/butter-lowpass-2-0.12 | 1 | float32 | certified | certified | certified | 0.2348 | 0.2637 | 0.3425 | 0.890x |
| designed/butter-lowpass-2-0.3 | 1 | float32 | certified | certified | certified | 0.3117 | 0.3055 | 0.4841 | 1.020x |
| designed/butter-lowpass-4-0.02 | 2 | float32 | certified | certified | certified | 0.7501 | 0.8569 | 1.2763 | 0.875x |
| designed/butter-lowpass-4-0.12 | 2 | float32 | certified | certified | certified | 0.6748 | 0.7595 | 1.0960 | 0.888x |
| designed/butter-lowpass-4-0.3 | 2 | float32 | certified | certified | certified | 0.6740 | 0.7432 | 1.0985 | 0.907x |
| designed/butter-lowpass-8-0.02 | 4 | float32 | certified | certified | certified | 7.9067 | 3.9252 | 4.8655 | 2.014x |
| designed/butter-lowpass-8-0.12 | 4 | float32 | certified | certified | certified | 3.6867 | 2.6814 | 3.4284 | 1.375x |
| designed/butter-lowpass-8-0.3 | 4 | float32 | certified | certified | certified | 2.0938 | 2.1379 | 2.7586 | 0.979x |
| designed/butter-lowpass-12-0.02 | 6 | float32 | certified | certified | certified | 21.0771 | 9.9753 | 11.0873 | 2.113x |
| designed/butter-lowpass-12-0.12 | 6 | float32 | certified | certified | certified | 10.7149 | 6.2082 | 7.3146 | 1.726x |
| designed/butter-lowpass-12-0.3 | 6 | float32 | certified | certified | certified | 6.6746 | 4.6484 | 5.8838 | 1.436x |
| designed/cheby1-lowpass-4-0.05 | 2 | float32 | certified | certified | certified | 3.3781 | 1.6548 | 1.9956 | 2.041x |
| designed/cheby1-lowpass-4-0.2 | 2 | float32 | certified | certified | certified | 2.3174 | 1.3326 | 1.6790 | 1.739x |
| designed/cheby1-lowpass-8-0.05 | 4 | float32 | certified | certified | certified | 12.9383 | 5.7733 | 6.5492 | 2.241x |
| designed/cheby1-lowpass-8-0.2 | 4 | float32 | certified | certified | certified | 9.3996 | 4.7232 | 5.5754 | 1.990x |
| designed/ellip-lowpass-4 | 2 | float32 | certified | certified | certified | 2.2439 | 1.3785 | 1.7791 | 1.628x |
| designed/ellip-lowpass-8 | 4 | float32 | certified | certified | certified | 11.7879 | 5.6953 | 6.5222 | 2.070x |
| designed/iirpeak-0.01-100 | 1 | float32 | certified | certified | certified | 2.1842 | 0.3468 | 0.6119 | 6.298x |
| designed/iirpeak-0.49-100 | 1 | float32 | certified | certified | certified | 1.0543 | 0.2886 | 0.3682 | 3.653x |
| designed/iirpeak-0.01-10000 | 1 | float32 | certified | certified | certified | 2.6217 | 0.3759 | 0.5217 | 6.975x |
| designed/iirpeak-0.49-10000 | 1 | float32 | certified | certified | certified | 1.9563 | 0.3390 | 0.4018 | 5.772x |
| designed/hidden-peak-adversarial | 1 | float32 | condition_failed | condition_failed | condition_failed | 0.0683 | 0.2356 | 0.4013 | 0.290x |
| designed/compensating-two-sections | 2 | float32 | certified | certified | certified | 0.2756 | 0.3790 | 0.7235 | 0.727x |
| designed/strict-unity-boundary | 1 | float32 | condition_failed | condition_failed | condition_failed | 0.0492 | 0.1845 | 0.2995 | 0.266x |
| attenuation-01 | 1 | float64 | certified | certified | certified | 0.1492 | 0.1593 | 0.2017 | 0.937x |
| attenuation-02 | 2 | float64 | certified | certified | certified | 0.2606 | 0.2470 | 0.3334 | 1.055x |
| attenuation-04 | 4 | float64 | certified | certified | certified | 0.5096 | 0.4616 | 0.6034 | 1.104x |
| attenuation-08 | 8 | float64 | certified | certified | certified | 1.3377 | 0.7971 | 1.1633 | 1.678x |
| attenuation-16 | 16 | float64 | certified | certified | certified | 4.2914 | 1.5275 | 2.0733 | 2.809x |
| attenuation-32 | 32 | float64 | certified | certified | certified | 14.8868 | 2.7885 | 3.6337 | 5.339x |
| compensating-04 | 4 | float64 | certified | certified | certified | 0.4855 | 0.6744 | 1.1025 | 0.720x |
| tangent-equality | 2 | float64 | condition_failed | unknown | condition_failed | 0.3277 | 0.9258 | 1.1920 | 0.354x |
| tangent-one-ulp-above | 2 | float64 | certified | certified | certified | 5.4768 | 1.1693 | 1.5621 | 4.684x |
| tangent-one-ulp-below | 2 | float64 | condition_failed | condition_failed | condition_failed | 0.2346 | 1.2919 | 1.6216 | 0.182x |
| exact-unity | 1 | float64 | condition_failed | condition_failed | condition_failed | 0.0410 | 0.1405 | 0.2139 | 0.292x |
| unstable-canceled | 1 | float64 | denominator_not_schur | denominator_not_schur | denominator_not_schur | 0.0301 | 0.0547 | 0.0600 | 0.551x |

## Reproduce and audit

The fixture is frozen in [the protocol](../../benchmarks/suites/HYBRID_PROTOCOL_V1.md). Run saved-data audits with `--allow-source-drift` for historical artifacts: the output lists every changed file; this does not rerun or independently reproduce the benchmark.

```sh
python benchmarks/suites/audit_hybrid_v1.py validation/hybrid/20261129-exact-pilot-v1.json.gz --allow-source-drift
python -c 'import gzip,sys;sys.stdout.buffer.write(gzip.open(sys.argv[1],"rb").read())' validation/hybrid/20261129-exact-pilot-v1.json.gz
```

Interpretation: some higher-order designs and the near-equality control improve; low-order and compensating cases also regress. The opt-in API remains explicit. External review, independent hardware, stronger competing libraries and release gates remain open.

## Strong existing single-biquad baseline

A second clean-source run at `2e18368d55abe61595b2c40e0e6337bda1a29621` includes **all 12** frozen one-section cases, 30 raw observations for four methods each (1,440 observations). It does not omit unfavorable cases. Full data: [20261129-strong-biquad-v1.json.gz](20261129-strong-biquad-v1.json.gz); summary: [20261129-strong-biquad-v1.summary.json](20261129-strong-biquad-v1.summary.json).

The existing dedicated quadratic API wins on every one-section PASS. The new hybrid is retained as an opt-in uniform SOS/rejection interface; these results do not support claiming a single-section performance improvement over the best existing API. Failure-path times also include different rejection-checking work.

| Case | Dedicated biquad p50 ms | Hybrid prepared p50 ms | Dedicated / hybrid |
|---|---:|---:|---:|
| designed/butter-lowpass-2-0.02 | 0.1821 | 0.2784 | 0.654x |
| designed/butter-lowpass-2-0.12 | 0.1882 | 0.2704 | 0.696x |
| designed/butter-lowpass-2-0.3 | 0.1784 | 0.3110 | 0.573x |
| designed/iirpeak-0.01-100 | 0.2060 | 0.3467 | 0.594x |
| designed/iirpeak-0.49-100 | 0.1853 | 0.2860 | 0.648x |
| designed/iirpeak-0.01-10000 | 0.2224 | 0.3476 | 0.640x |
| designed/iirpeak-0.49-10000 | 0.1930 | 0.2942 | 0.656x |
| designed/hidden-peak-adversarial | 0.0445 | 0.2978 | 0.149x |
| designed/strict-unity-boundary | 0.0359 | 0.2130 | 0.168x |
| attenuation-01 | 0.1035 | 0.1540 | 0.672x |
| exact-unity | 0.0308 | 0.1390 | 0.222x |
| unstable-canceled | 0.0284 | 0.0576 | 0.493x |

The exact nondyadic equality case remains a new SOS rejection capability, independently of the timing conclusions. No population coverage, memory or independent-host claim follows from either pilot.
