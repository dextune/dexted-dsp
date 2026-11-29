# Compact proof transport pilot: smaller packets, measured overhead

The explicit zlib transport reduced the aggregate bytes for all 37 frozen v2
proofs from **37,969 to 19,529 bytes**, a **48.5659%** reduction. The master
plan's 70% average-proof-byte target is **not met**. This uses
`1 - sum(compact bytes)/sum(JSON bytes)`, the reduction in mean packet size,
not the mean of case-specific percentages. The 52-byte header is included.

## Preserved source and observations

- Source: `ac11e6b6c5034c26ddfc3a1e3a74af48445e8ea1`, clean at run start.
- [Frozen protocol](../../benchmarks/mathematics/PROOF_TRANSPORT_PROTOCOL.md).
- [Raw archive](20261129-ac11e6.json.gz): 2,220 untrimmed timed observations,
  plus 74 first calls and 370 warmups; exact original proofs and compact wire
  bytes are retained. Uncompressed SHA-256
  `27402d353f12eb9884b7a808fc9a23ce166b853c892e81ebb07f2ad990912165`.
- [Summary](20261129-ac11e6.summary.json): p50/p95/p99, sizes, source hashes,
  statuses and environment. Fixture SHA-256
  `500d2e106af784e28b777ce896d4d8d50ab8309d688235dabf2936cd516cf5a3`.

The population contains 31 PASS proofs, five strict-gain rejections and one
unstable-section rejection. There were zero execution errors and zero UNKNOWN
proofs. This experiment therefore does not itself exercise UNKNOWN transport;
the separate regression suite does. Both consumers approved exactly the 31
matching PASS cases. Definitive rejection witnesses are independently checked
outside timing by the run/auditor and never count as gain approvals.

PASS packets alone fell from 33,175 to 16,485 bytes (50.3090%). Strict-gain
rejection packets fell from 4,040 to 2,568 bytes (36.4356%); the unstable
rejection fell from 754 to 476 bytes (36.8700%). These synthetic results do not
establish an average reduction for a field population.

## Timing boundary and adverse observations

Each method includes canonical JSON serialization, bounded parsing and the
same independent PASS consumer. Compact additionally includes the public
encoder's JSON validation, compression, framing/digest work and bounded decode.
Exact restored-byte comparison is outside timing. Producer work, I/O, process
startup and worker supervision are excluded from both lanes. First calls are
in-process observations after imports, not process-cold latency.

Compact had a higher observed case p50 in **37/37 cases**. The median of per-case compact/JSON p50 ratios was **1.414**, with a range **1.031–3.894**. These are one shared-host observations, not paired confidence estimates or a universal slowdown claim. Compression trades bytes for additional work; no engine-speed improvement is claimed.

The host was Intel Xeon Platinum 8573C, Linux x86-64, Python 3.12.14 and zlib 1.3.2. CPU affinity/frequency and ambient load were not controlled. No concurrent local benchmark was intentionally run. Neither RSS nor network transfer time was measured.

## Every frozen case

Times are transport/consumer p50 milliseconds. Ratios greater than one favor JSON latency.

| Case | Status | JSON bytes | Compact bytes | Byte reduction | JSON ms | Compact ms | Compact / JSON |
|---|---|---:|---:|---:|---:|---:|---:|
| designed/butter-lowpass-2-0.02 | certified | 779 | 512 | 34.27% | 0.2089 | 0.3786 | 1.812 |
| designed/butter-lowpass-2-0.12 | certified | 776 | 515 | 33.63% | 0.2093 | 0.4215 | 2.014 |
| designed/butter-lowpass-2-0.3 | certified | 776 | 511 | 34.15% | 0.2018 | 0.3872 | 1.919 |
| designed/butter-lowpass-4-0.02 | certified | 854 | 519 | 39.23% | 0.6467 | 0.9796 | 1.515 |
| designed/butter-lowpass-4-0.12 | certified | 854 | 522 | 38.88% | 0.6880 | 0.9732 | 1.414 |
| designed/butter-lowpass-4-0.3 | certified | 851 | 519 | 39.01% | 0.7213 | 0.9167 | 1.271 |
| designed/butter-lowpass-8-0.02 | certified | 1142 | 577 | 49.47% | 3.6912 | 3.9942 | 1.082 |
| designed/butter-lowpass-8-0.12 | certified | 1102 | 561 | 49.09% | 2.4362 | 2.6059 | 1.070 |
| designed/butter-lowpass-8-0.3 | certified | 1090 | 555 | 49.08% | 1.9018 | 2.1672 | 1.140 |
| designed/butter-lowpass-12-0.02 | certified | 1387 | 605 | 56.38% | 8.5343 | 8.7967 | 1.031 |
| designed/butter-lowpass-12-0.12 | certified | 1347 | 594 | 55.90% | 5.6785 | 5.8646 | 1.033 |
| designed/butter-lowpass-12-0.3 | certified | 1333 | 583 | 56.26% | 4.3590 | 4.8979 | 1.124 |
| designed/cheby1-lowpass-4-0.05 | certified | 947 | 568 | 40.02% | 1.4345 | 1.7416 | 1.214 |
| designed/cheby1-lowpass-4-0.2 | certified | 900 | 547 | 39.22% | 1.3068 | 1.5179 | 1.161 |
| designed/cheby1-lowpass-8-0.05 | certified | 1205 | 604 | 49.88% | 5.5894 | 6.1644 | 1.103 |
| designed/cheby1-lowpass-8-0.2 | certified | 1157 | 582 | 49.70% | 4.2449 | 4.5401 | 1.070 |
| designed/ellip-lowpass-4 | certified | 898 | 554 | 38.31% | 1.0725 | 1.3373 | 1.247 |
| designed/ellip-lowpass-8 | certified | 1187 | 617 | 48.02% | 4.9105 | 5.2205 | 1.063 |
| designed/iirpeak-0.01-100 | certified | 767 | 513 | 33.12% | 0.1979 | 0.3976 | 2.009 |
| designed/iirpeak-0.49-100 | certified | 765 | 515 | 32.68% | 0.1853 | 0.3924 | 2.117 |
| designed/iirpeak-0.01-10000 | certified | 767 | 516 | 32.72% | 0.2131 | 0.3829 | 1.797 |
| designed/iirpeak-0.49-10000 | certified | 767 | 515 | 32.86% | 0.1710 | 0.3274 | 1.915 |
| designed/hidden-peak-adversarial | condition_failed | 762 | 508 | 33.33% | 0.0550 | 0.1837 | 3.341 |
| designed/compensating-two-sections | certified | 840 | 511 | 39.17% | 0.4143 | 0.6270 | 1.513 |
| designed/strict-unity-boundary | condition_failed | 737 | 493 | 33.11% | 0.0567 | 0.1841 | 3.248 |
| attenuation-01 | certified | 742 | 491 | 33.83% | 0.1229 | 0.2870 | 2.335 |
| attenuation-02 | certified | 758 | 464 | 38.79% | 0.2610 | 0.3973 | 1.522 |
| attenuation-04 | certified | 923 | 462 | 49.95% | 0.4815 | 0.7270 | 1.510 |
| attenuation-08 | certified | 1251 | 471 | 62.35% | 0.8378 | 1.0596 | 1.265 |
| attenuation-16 | certified | 1907 | 476 | 75.04% | 1.5723 | 1.9436 | 1.236 |
| attenuation-32 | certified | 3220 | 487 | 84.88% | 2.9262 | 3.4040 | 1.163 |
| compensating-04 | certified | 988 | 488 | 50.61% | 0.6908 | 0.9126 | 1.321 |
| tangent-equality | condition_failed | 901 | 536 | 40.51% | 0.0616 | 0.1905 | 3.093 |
| tangent-one-ulp-above | certified | 895 | 531 | 40.67% | 0.8366 | 1.0940 | 1.308 |
| tangent-one-ulp-below | condition_failed | 903 | 540 | 40.20% | 0.0662 | 0.2578 | 3.894 |
| exact-unity | condition_failed | 737 | 491 | 33.38% | 0.0565 | 0.1838 | 3.252 |
| unstable-canceled | denominator_not_schur | 754 | 476 | 36.87% | 0.0541 | 0.1623 | 2.999 |

## Saved-data audit and qualification

```sh
PYTHONPATH=src python benchmarks/suites/run_proof_transport_v1.py \
  --audit validation/proof_transport_v1/20261129-ac11e6.json.gz
```

The auditor verifies retained wire bytes, original-input PASS and rejection
claims, trial coverage and positive timings, raw hashes/lengths, every quantile,
per-case/status-group/aggregate byte counts, and hashes against the recorded
Git revision. That revision must be available locally. Later source changes
require explicit `--allow-source-drift`; this does not skip the measured Git
blob check. The run's saved-data audit passed with no source drift.

A [separate internal archive review](../reviews/2026-11-29-proof-transport-crossreview.md)
also checked all 31 source hashes, 37 proof bindings and frames, 2,220 timed
observations, 74 first calls and 370 warmups. All 12 mutated archives were
rejected, including forged witnesses whose frames and aggregate byte records
had been resealed consistently. No new timing samples were collected. Its
[full result](../reviews/2026-11-29-proof-transport-crossreview.json) and
[execution manifest](../reviews/2026-11-29-proof-transport-crossreview.manifest.json)
are preserved separately. To repeat that review from the repository root:

```sh
PYTHONPATH=src python tools/review_proof_transport_archive.py \
  validation/proof_transport_v1/20261129-ac11e6.json.gz \
  --summary validation/proof_transport_v1/20261129-ac11e6.summary.json \
  --output /tmp/new-proof-transport-review.json
```

The codec's bounded format and independent consumers are implemented and
regression-tested. Internal reviews and this finite measurement do not meet
external audit, long soak, field-data or release requirements. The smaller
wire size does not by itself make a certificate mathematically valid.
