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

## Native verified pipeline on clean public source

The third run uses public source `8b2a8961e7df27fdd19abc3400dd621aa34ed028` and the rebuilt Release native library with SHA-256 `9b6e6051598577703b76ddcc66f91a36521013e972baea51600a8f20d4ac6515`. All 37 cases ran 30 untrimmed trials for four methods: **4,440 observations**, zero execution errors, zero oracle disagreements, and every claimed PASS independently checked. The saved-data audit found complete samples and no source-file drift. This is still one shared host and an internal run, not independent benchmark reproduction.

Raw observations: [20261129-native-verified-v1.json.gz](20261129-native-verified-v1.json.gz). Compact provenance, p50/p95/p99 and status counts: [20261129-native-verified-v1.summary.json](20261129-native-verified-v1.summary.json). The raw JSON SHA-256 is `108a16519e98a3df4a2049b364438184e12d7bba3fdfec6b593ef04a8a22046a`.

All four methods in this run use the bounded `parse_certificate_json` decoder. The native producer stage includes coefficient snapshots, all C ABI calls including any buffer retry, and canonical JSON generation; its separately listed serialization stage is zero because that work is already inside the producer stage. Library loading is excluded. Producer preparation is separately measured and excluded only for the explicitly prepared hybrid method. Because the earlier pilots used `json.loads`, their absolute times are not interchangeable with this lane.

The native v1 pipeline is faster than the hybrid on most ordinary 2–6-section designed filters in this run. The hybrid wins the 16/32-section attenuation controls and the one-ULP-above tangency control. Its exact equality rejection is additional capability: both v1 pipelines return UNKNOWN there. The high-Q one-section gains below are relative to general cascade subdivision; the dedicated `certify`/`verify_biquad` baseline above remains the stronger single-section comparator. No universal acceleration follows.

Legacy/native failures are predicate results with no independent rejection proof. Hybrid failure times include its rejection checker; UNKNOWN and rejection rows are therefore not equivalent verified output contracts. Native uses depth 48 / 20,000 nodes, hybrid depth 12 / 255 nodes plus bounded Sturm fallback; these distinct budgets are recorded in full.

Times are full pipeline p50 milliseconds; ratio is native / hybrid prepared, so values below 1 favor native. All cases, including adverse results, follow.

| Case | SOS | Precision | Native status | Hybrid status | Legacy ms | Native ms | Hybrid warm ms | Hybrid cold ms | Native / hybrid |
|---|---:|---|---|---|---:|---:|---:|---:|---:|
| designed/butter-lowpass-2-0.02 | 1 | float32 | certified | certified | 0.2884 | 0.2289 | 0.3286 | 0.4114 | 0.697x |
| designed/butter-lowpass-2-0.12 | 1 | float32 | certified | certified | 0.3086 | 0.2605 | 0.3368 | 0.4670 | 0.773x |
| designed/butter-lowpass-2-0.3 | 1 | float32 | certified | certified | 0.3873 | 0.2777 | 0.3862 | 0.6086 | 0.719x |
| designed/butter-lowpass-4-0.02 | 2 | float32 | certified | certified | 0.8113 | 0.4962 | 0.8844 | 1.2297 | 0.561x |
| designed/butter-lowpass-4-0.12 | 2 | float32 | certified | certified | 0.9364 | 0.4852 | 0.9315 | 1.4224 | 0.521x |
| designed/butter-lowpass-4-0.3 | 2 | float32 | certified | certified | 0.8168 | 0.4788 | 0.9217 | 1.2556 | 0.519x |
| designed/butter-lowpass-8-0.02 | 4 | float32 | certified | certified | 8.7699 | 2.5112 | 4.1804 | 4.9540 | 0.601x |
| designed/butter-lowpass-8-0.12 | 4 | float32 | certified | certified | 3.8434 | 1.4536 | 2.7817 | 3.8017 | 0.523x |
| designed/butter-lowpass-8-0.3 | 4 | float32 | certified | certified | 2.2790 | 0.9963 | 2.1567 | 2.9252 | 0.462x |
| designed/butter-lowpass-12-0.02 | 6 | float32 | certified | certified | 20.7375 | 5.2411 | 9.4953 | 10.4189 | 0.552x |
| designed/butter-lowpass-12-0.12 | 6 | float32 | certified | certified | 10.5154 | 2.9765 | 5.9837 | 7.1336 | 0.497x |
| designed/butter-lowpass-12-0.3 | 6 | float32 | certified | certified | 6.5931 | 2.2155 | 4.7248 | 5.7734 | 0.469x |
| designed/cheby1-lowpass-4-0.05 | 2 | float32 | certified | certified | 3.4505 | 1.3841 | 1.7899 | 2.1516 | 0.773x |
| designed/cheby1-lowpass-4-0.2 | 2 | float32 | certified | certified | 2.3931 | 1.0856 | 1.3886 | 1.7748 | 0.782x |
| designed/cheby1-lowpass-8-0.05 | 4 | float32 | certified | certified | 13.0952 | 3.6270 | 5.6232 | 6.0604 | 0.645x |
| designed/cheby1-lowpass-8-0.2 | 4 | float32 | certified | certified | 9.6981 | 2.8074 | 4.4191 | 5.4122 | 0.635x |
| designed/ellip-lowpass-4 | 2 | float32 | certified | certified | 2.1800 | 0.9333 | 1.3642 | 1.8305 | 0.684x |
| designed/ellip-lowpass-8 | 4 | float32 | certified | certified | 12.4512 | 3.5687 | 5.4405 | 6.3164 | 0.656x |
| designed/iirpeak-0.01-100 | 1 | float32 | certified | certified | 2.1504 | 0.9213 | 0.3816 | 0.6303 | 2.414x |
| designed/iirpeak-0.49-100 | 1 | float32 | certified | certified | 1.1899 | 0.5949 | 0.3714 | 0.4704 | 1.602x |
| designed/iirpeak-0.01-10000 | 1 | float32 | certified | certified | 2.7984 | 1.1500 | 0.4198 | 0.6446 | 2.740x |
| designed/iirpeak-0.49-10000 | 1 | float32 | certified | certified | 1.9505 | 0.7985 | 0.3730 | 0.4648 | 2.141x |
| designed/hidden-peak-adversarial | 1 | float32 | condition_failed | condition_failed | 0.1049 | 0.1032 | 0.3244 | 0.4907 | 0.318x |
| designed/compensating-two-sections | 2 | float32 | certified | certified | 0.3140 | 0.2465 | 0.4384 | 0.7110 | 0.562x |
| designed/strict-unity-boundary | 1 | float32 | condition_failed | condition_failed | 0.0792 | 0.0898 | 0.2592 | 0.3592 | 0.347x |
| attenuation-01 | 1 | float64 | certified | certified | 0.1894 | 0.1806 | 0.2289 | 0.2794 | 0.789x |
| attenuation-02 | 2 | float64 | certified | certified | 0.3017 | 0.2555 | 0.3089 | 0.4501 | 0.827x |
| attenuation-04 | 4 | float64 | certified | certified | 0.6029 | 0.3994 | 0.4927 | 0.6317 | 0.811x |
| attenuation-08 | 8 | float64 | certified | certified | 1.4739 | 0.8345 | 0.8729 | 1.2874 | 0.956x |
| attenuation-16 | 16 | float64 | certified | certified | 4.2402 | 2.0976 | 1.5936 | 2.4259 | 1.316x |
| attenuation-32 | 32 | float64 | certified | certified | 16.0775 | 6.9449 | 3.0837 | 4.4614 | 2.252x |
| compensating-04 | 4 | float64 | certified | certified | 0.5804 | 0.4346 | 0.8134 | 1.3037 | 0.534x |
| tangent-equality | 2 | float64 | unknown | condition_failed | 0.3809 | 0.2575 | 1.0772 | 1.3394 | 0.239x |
| tangent-one-ulp-above | 2 | float64 | certified | certified | 6.1936 | 1.8858 | 1.4196 | 1.7346 | 1.328x |
| tangent-one-ulp-below | 2 | float64 | condition_failed | condition_failed | 0.3239 | 0.3635 | 1.4737 | 1.8912 | 0.247x |
| exact-unity | 1 | float64 | condition_failed | condition_failed | 0.0824 | 0.0901 | 0.2095 | 0.3284 | 0.430x |
| unstable-canceled | 1 | float64 | denominator_not_schur | denominator_not_schur | 0.0660 | 0.0887 | 0.1180 | 0.1406 | 0.751x |


```sh
python benchmarks/suites/audit_hybrid_v1.py validation/hybrid/20261129-native-verified-v1.json.gz --allow-source-drift
```

Future runs should keep the measured source checkout clean, retain all raw trials, and compare the same parsing and verification boundaries. RSS, independent hardware, external mathematical review and population coverage remain unmeasured.

## Direct quadratic follow-up against the strongest biquad baseline

The direct single-section path and guarded independent rational checker were measured from clean source `ef342fb3011f426cd3216c6349f58daa250ceec0`. The same **all 12** frozen one-section cases and four methods ran for 30 trials each (**1,440 observations**), with zero execution/warmup errors, zero claim disagreements and no source-file drift in the saved-data audit. The earlier raw pilot remains unchanged.

Raw observations: [20261129-direct-quadratic-biquad-v1.json.gz](20261129-direct-quadratic-biquad-v1.json.gz); provenance and all p50/p95/p99 values: [20261129-direct-quadratic-biquad-v1.summary.json](20261129-direct-quadratic-biquad-v1.summary.json). The raw JSON SHA-256 is `d4b2725adb0b967e1d20a0f9521795eceafca8f0de0a577d65eaa4e82a5198a1`.

The dedicated legacy biquad pipeline remains faster on every tested PASS. Its p50 divided by the prepared-hybrid p50 is now 0.847–0.983, compared with 0.573–0.696 in the earlier run. Thus these observations show a narrower gap, **not a win over the strongest existing API**. Both cold and prepared times, all failure cases and both before/after artifacts are retained. The runs were collected at different times on the same shared host, so this comparison is not a paired independent experiment or a population claim.

This lane keeps the earlier strongest-biquad pipeline boundary: canonical JSON serialization, `json.loads`, and the independent checker. It must not be directly conflated with the bounded-parser native lane. Prepared construction is excluded only for the prepared method and measured separately; hybrid rejection checking remains additional work that legacy failures do not perform.

| Case | Expected | Dedicated biquad p50 ms | Hybrid prepared p50 ms | Hybrid cold p50 ms | Dedicated / prepared | Dedicated / cold |
|---|---|---:|---:|---:|---:|---:|
| designed/butter-lowpass-2-0.02 | certified | 0.1723 | 0.1979 | 0.2686 | 0.870x | 0.641x |
| designed/butter-lowpass-2-0.12 | certified | 0.1663 | 0.1927 | 0.2597 | 0.863x | 0.640x |
| designed/butter-lowpass-2-0.3 | certified | 0.1753 | 0.2012 | 0.2545 | 0.871x | 0.689x |
| designed/iirpeak-0.01-100 | certified | 0.1997 | 0.2117 | 0.2977 | 0.943x | 0.671x |
| designed/iirpeak-0.49-100 | certified | 0.1764 | 0.2083 | 0.2658 | 0.847x | 0.664x |
| designed/iirpeak-0.01-10000 | certified | 0.2002 | 0.2161 | 0.2800 | 0.926x | 0.715x |
| designed/iirpeak-0.49-10000 | certified | 0.1916 | 0.2076 | 0.2924 | 0.923x | 0.655x |
| designed/hidden-peak-adversarial | condition_failed | 0.0443 | 0.1703 | 0.2181 | 0.260x | 0.203x |
| designed/strict-unity-boundary | condition_failed | 0.0346 | 0.1204 | 0.1754 | 0.288x | 0.197x |
| attenuation-01 | certified | 0.1055 | 0.1073 | 0.1455 | 0.983x | 0.725x |
| exact-unity | condition_failed | 0.0306 | 0.0985 | 0.1163 | 0.311x | 0.263x |
| unstable-canceled | denominator_not_schur | 0.0292 | 0.0548 | 0.0624 | 0.532x | 0.468x |


The direct route is a structural improvement to the opt-in uniform v2 interface: it reaches the already-known exact quadratic decision without factor-bound/product-tree work. It preserves strict rejection evidence and smaller caller-budget fallback. It does not establish a speed or proof-size advantage for every single-section request; for example the attenuation proof grew from 676 to 742 bytes when its witness changed from factorized to explicit quadratic. The default consumer still independently reconstructs caller inputs.

```sh
python benchmarks/suites/audit_hybrid_v1.py validation/hybrid/20261129-direct-quadratic-biquad-v1.json.gz --allow-source-drift
```
